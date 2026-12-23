"""`vss queue` -- THE QUEUE'S WATCHMAN (owner, 2026-11-05): every name we
have valued, read every night against its lines, and ONE ntfy message when
something changed. It writes reports/QUEUE-<date>.md and data/queue_state.json
and NOTHING ELSE -- never the watchlist, never a store, never a value.

    vss queue                 # the nightly run (timer vss-queue, after vss run)
    vss queue --no-notify     # write the report, POST nothing
    vss queue --only EVO.ST   # one name, for a check

WHAT IS READ (config/queue.yaml, built by tools/build_queue.py):

* the BUY line -- base x the E90 cushion of the name's tier (0.85 / 0.75 /
  0.65), the MBP `vss run` computes. Only a kind=strike row with a tier has
  one.
* the LOOK line -- a name with no tier: base x 0.85 for a strike, x 0.75 for
  a machine or rough value (a rougher number needs the wider margin). It
  means "strike it properly now", never "buy".
* the SELL lines of a held name -- every `sell_at` written by hand, and the
  bull case.
* the GATE -- `gate_until` / `gate_event`: once the date has passed, the
  event is due to be read, and the queue says so once.
* NEW REPORTS -- a US filer's 8-K 2.02 / 10-Q / 10-K from EDGAR; a Nordic
  issuer's report from the Nasdaq Nordic feed; London and Paris from the
  regulator's archive (vss/oam.py); anything else by the vendor's earnings
  date passing. And the
  week's headlines naming the company (Google News), in the report only --
  headlines are context, not an alert.
* THE COMPANY'S OWN NEWS (owner 2026-12-04, after Proact's Move deal was
  missed) -- every release on the issuer's own feed (EDGAR 8-K / 13D / bids,
  Nasdaq Nordic, Oslo NewsWeb), whatever the name's status. All of it is in
  the report; a MAR inside-information release or a non-routine 8-K is SENT
  as BESKED, once. London and Paris are read off the regulator's archive;
  a listing without any feed (Xetra, Amsterdam) says so in the report.

WHAT IS SENT. A line goes out only on a CHANGE: a name enters a zone it
was not in last night (buy, look, sell), a gate date passes, a report
appears. A name sitting under its line is not re-announced every night --
a watcher that repeats itself trains its reader to ignore it.

What is NOT a buy signal here: a DROPPED name gets no price lines at all
(it failed the quality bar; only a new report brings it back for a re-read),
and a WATCH-GATED name in a zone is shown in the report but not sent until
its gate has lifted.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Callable

from . import atomic, notify as sender
from . import yamlio
from .valuation import TIER_CUSHION_E90, absurd_cases
from .trace import section as unread, swallowed

ROOT = Path(__file__).resolve().parents[1]
QUEUE_PATH = ROOT / "config" / "queue.yaml"
STATE_PATH = ROOT / "data" / "queue_state.json"
REPORT_DIR = ROOT / "reports"
#: one source with the MBP (E90); a copy here could drift from it (review 2026-11-07 L2)
TIER_CUSHION = TIER_CUSHION_E90
LOOK_STRIKE = 0.85
LOOK_ROUGH = 0.75
NORDIC_SUFFIXES = (".ST", ".HE", ".CO")
NO_PRICE_LINES = ("DROPPED",)
GATED = ("WATCH-GATED",)
FIRST_RUN_DAYS = 3


@dataclass
class Row:
    ticker: str
    kind: str
    ccy: str | None
    base: float
    bear: float | None = None
    bull: float | None = None
    status: str = "OFF-WATCHLIST"
    tier: int | None = None
    stop: float | None = None
    gate_until: str | None = None
    gate_event: str | None = None
    sell_at: list = field(default_factory=list)
    note: str | None = None
    look_at: float | None = None      # hand line: overrides base x cushion (a name's own revisit level)
    source: str | None = None
    name: str | None = None
    #: a LOWER base a later ruling gives before the name is struck again
    #: (E154's working capital): every line reads the lower one, and the
    #: struck base is kept beside it. Dropped by the builder at the next strike.
    base_cap: float | None = None
    base_cap_why: str | None = None
    base_struck: float | None = None
    bear_cap: float | None = None
    bull_cap: float | None = None
    #: a HELD position, for the section 7 ceiling (H4 of the review 2026-11-07)
    shares: float | None = None
    entry: float | None = None
    #: a sell decided but not yet executed: {since: date, why: text} (L3)
    exit_pending: dict | None = None
    #: the owner set a rule aside for this name (2026-11-08): {rule: owner,
    #: overrides: E-number, reason, standing, expires, since}. Written, never
    #: inferred; the line it touches still prints, with the override beside it.
    override: dict | None = None
    #: a value correction the owner must hear of (E166, 2026-11-08): {since,
    #: text}. Said ONCE, in the report and the ntfy message -- a signal sent
    #: earlier on a value since corrected is withdrawn, or confirmed, here.
    correction: dict | None = None
    #: the share was divided after the day of the value: ((day, ratio), ...).
    #: Set by the run, never in the file; no line is drawn until the value is
    #: written per share of today, with a source of a later day
    split: tuple = ()
    #: the day of the value the run held the splits against (`value_day`)
    valued_on: date | None = None
    #: the caps are a DATA-ERROR correction (E152(1): fixed at once either
    #: way), so they bind upward as well as downward.
    cap_binds_both_ways: bool = False
    #: the watchlist's `fv_void` reason: the value is not read at all
    void: str | None = None
    #: B7: a declared cyclical with no downturn in its history -- the bear is
    #: DATA MISSING and no buy or look line is drawn
    bear_missing: str | None = None
    #: a machine row valued again on the filings of today (`machine_refresh`):
    #: when, and what the queue file holds
    refreshed: str | None = None

    def per_old_share(self, price: float) -> float | None:
        """Tonight's price in the share the value and the levels are written
        in. After a spin-off the old share would cost at least what the divisions
        alone give (what left is worth something), so a level met now is met; a
        reverse split no ratio explains gives nothing."""
        from .splits import factor, is_division
        divided = [x for x in self.split if is_division(x[1])]
        return price * factor(divided) if all(k >= 1 for _, k in self.split if not is_division(k)) else None

    @classmethod
    def from_dict(cls, d: dict) -> "Row":
        kw = {k: d[k] for k in cls.__dataclass_fields__ if k in d}
        kw["sell_at"] = kw.get("sell_at") or []
        cap = kw.get("base_cap")
        both = bool(kw.get("cap_binds_both_ways"))
        if kw.get("bear_missing"):
            kw["bear"] = None
        if cap is not None and kw.get("base") is not None and (
                float(cap) < float(kw["base"]) or (both and float(cap) != float(kw["base"]))):
            kw["base_struck"], kw["base"] = kw["base"], float(cap)
            for case in ("bear", "bull"):        # the same ruling moves the other cases
                c = kw.get(f"{case}_cap")
                if c is not None and kw.get(case) is not None and (
                        float(c) < float(kw[case]) or both):
                    kw[case] = float(c)
        return cls(**kw)


def load_queue(path: Path = QUEUE_PATH) -> list[Row]:
    return [Row.from_dict(d) for d in (yamlio.load(path.read_text()) or {}).get("names", [])]


def portfolio_sek(path: Path = QUEUE_PATH) -> float | None:
    """The portfolio's securities in SEK (queue.yaml's top-level
    `portfolio_sek`, from the owner's Avanza overview; the savings-account
    buffer is not in it), for the section 7 ceiling."""
    v = (yamlio.load(path.read_text()) or {}).get("portfolio_sek")
    return float(v) if v else None


#: FRAMEWORK section 7 as E157 rules it (2026-11-08): one name is at most 6%
#: of the whole portfolio -- a fifth of the ~30% satellite. The old ceiling
#: (1% / the distance to the stop) went with the -8 to -12% stop (E156).
POSITION_SHARE = 0.06
REMIND_DAYS = 7
#: a buy or look line crossed again within this many days is said again only
#: at a price this much lower (LOPE 2026-11-17 and 11-19, EVO.ST three times:
#: a price resting on its line is not news)
REPEAT_DAYS = 14
REPEAT_DROP = 0.05


def ceiling_line(r: Row, price: float | None, portfolio: float | None,
                 rate: float | None = 1.0) -> str | None:
    """A HELD position above the section 7 ceiling (E157), in words; None if
    within it or not measurable (no shares, portfolio, price or rate).
    `rate` is SEK per unit of the row's trading currency (0.01 x for GBX):
    until 2026-12-21 only positions in SEK were measured, and GNTX, 162
    shares in dollars, was never held against the ceiling."""
    if r.status != "HELD" or not r.shares or not portfolio or price is None or not rate or r.split:
        return None      # after a split the count is of the old shares until it is read again
    ceiling = POSITION_SHARE * portfolio
    price = price * rate
    value = r.shares * price
    if value <= ceiling:
        return None
    keep = int(ceiling // price)
    line = (f"STORLEK {r.ticker}: positionen {value:,.0f} SEK är {value / ceiling:.1f}x "
            f"§7-taket {ceiling:,.0f} SEK ({POSITION_SHARE:.0%} av {portfolio:,.0f}, E157) "
            f"-- sälj ner till ~{keep} aktier")
    o = r.override or {}
    if str(o.get("overrides", "")).strip() == "E157":
        line += (f" [ÄGARENS UNDANTAG: {o.get('reason', '')}, {o.get('standing', '')} "
                 f"{o.get('expires', '')}; ingen säljorder]").replace("  ", " ")
    return line


def size_override_stands(r: Row, asof: date) -> bool:
    """The owner has ruled on this position's size and the ruling has not
    run out. The line then belongs in the report, not on the phone: it was
    sent weekly from 2026-11-08 about a choice already made (ACAD.ST)."""
    o = r.override or {}
    if str(o.get("overrides", "")).strip() != "E157":
        return False
    until = re.findall(r"\d{4}-\d{2}-\d{2}", str(o.get("expires", "")))
    return not until or asof.isoformat() <= max(until)


def sek_rate(ccy: str | None, price: Callable) -> float | None:
    """SEK per unit of a trading currency, off the vendor's daily close."""
    if ccy in (None, "", "SEK"):
        return 1.0 if ccy == "SEK" else None
    pence = ccy in ("GBX", "GBp")
    _, rate = price(f"{'GBP' if pence else ccy}SEK=X")
    return None if not rate else rate / 100 if pence else rate


def _due(prev_iso: str | None, asof: date) -> bool:
    return prev_iso is None or (asof - date.fromisoformat(prev_iso)).days >= REMIND_DAYS


# --- lines -----------------------------------------------------------------

def buy_line(r: Row) -> float | None:
    if r.bear_missing:
        return None
    if r.kind == "strike" and r.tier in TIER_CUSHION and r.base and r.base > 0:
        return round(r.base * TIER_CUSHION[r.tier], 2)
    return None


def look_line(r: Row) -> float | None:
    if r.bear_missing:
        return None
    if buy_line(r) is not None or not r.base or r.base <= 0:
        return None
    if r.look_at is not None:
        return float(r.look_at)
    return round(r.base * (LOOK_STRIKE if r.kind == "strike" else LOOK_ROUGH), 2)


def gate_open(r: Row, asof: date) -> bool:
    if r.status not in GATED:
        return True
    return bool(r.gate_until) and date.fromisoformat(str(r.gate_until)) <= asof


def zone(r: Row, price: float | None) -> str:
    """The one zone a price puts a name in tonight."""
    if price is None:
        return "no-price"
    if r.void:
        return "void"
    if r.split and (r.status != "HELD" or r.per_old_share(price) is None):
        return "split"
    if r.status != "HELD" and absurd_cases(r.bear, r.base):
        return "absurd"                  # B6: no line from a broken value
    if r.status != "HELD" and r.bear_missing:
        return "bear-missing"            # B7: no line without a bear
    if r.status == "HELD":
        price = r.per_old_share(price)            # the levels are of before a split
        hits = [s for s in (r.sell_at or []) if price >= float(s["price"])]
        if r.bull and price >= r.bull:
            return "sell:bull"
        if hits:
            return f"sell:{max(float(s['price']) for s in hits):g}"
        return "split" if r.split else "held"
    if r.status in NO_PRICE_LINES:
        return "dropped"
    b, lk = buy_line(r), look_line(r)
    if b is not None and price <= b:
        return "buy"
    if lk is not None and price <= lk:
        return "look"
    return "above"


# --- the world (each one replaceable in a test) ------------------------------

#: the series `last_close` read last for a name, so that the splits are read
#: off the same answer and the vendor is asked once
_SERIES: dict = {}


def _series(ticker: str):
    from datetime import datetime
    from .fetch import get_history
    _SERIES[ticker] = get_history(ticker, ROOT / "data" / "cache", now=datetime.now(), write=False).frame
    return _SERIES[ticker]


def value_day(r: Row, machine: dict | None = None) -> date | None:
    """The day of the row's value: the newest date its source names, or the
    day the machine valued it again."""
    said = [machine["on"]] if machine else re.findall(r"20\d\d-\d\d-\d\d", r.source or "")
    return date.fromisoformat(max(said)) if said else None


def splits_since(ticker: str, day: date) -> tuple:
    from .splits import in_frame
    try:
        return in_frame(_SERIES[ticker] if ticker in _SERIES else _series(ticker), day)
    except Exception as lost:  # noqa: BLE001 -- the price is missing then too
        swallowed("a share split", lost, of=ticker)
        return ()


def last_close(ticker: str) -> tuple[str | None, float | None]:
    """The last settled close, read the way `vss run` reads it: the live
    response MERGED into the nightly cache (E122), never written back. The
    vendor blanks a day's close it served the night before (ZZ-B.ST
    2026-11-04: 115.50 in the cache, NaN live the next morning); the merge
    keeps it."""
    import logging
    logging.getLogger("vss.fetch").setLevel(logging.WARNING)   # the merge narrates every retained day
    try:
        frame = _series(ticker)
        h = frame["Close"].dropna() if frame is not None else []
    except Exception as lost:  # noqa: BLE001
        swallowed("the price", lost, of=ticker)
        return None, None
    if not len(h):
        return None, None
    d = h.index[-1]
    return (d.date() if hasattr(d, "date") else d).isoformat(), float(h.iloc[-1])


#: how a check that failed opens the one line it answers with
REPORT_FAILED = "(report check failed"
RELEASE_FAILED = "(release check failed"


def _why(exc: BaseException) -> str:
    """What a check failed on, in the words of what lies under it: a reader
    wraps the refusal in its own name and an address (`NordicError fetching
    https://...`), and the phone said only `NordicError` (2026-12-23)."""
    while exc.__cause__ is not None:
        exc = exc.__cause__
    said = " ".join(str(getattr(exc, "reason", None) or exc).split())
    return f"{type(exc).__name__}: {said}"[:110] if said else type(exc).__name__


#: a close older than this many sessions of the name's own exchange is said:
#: the zone still stands on it, and nothing would tell that it does
OLD_CLOSE_SESSIONS = 3


@lru_cache(maxsize=1)
def _calendars():
    from .calendars import load_market_calendars
    return load_market_calendars(ROOT / "config" / "exchange_calendars.yaml")


def sessions_old(ticker: str, close_date: str, asof: date) -> int:
    from .rules import trading_days_between
    day, closed = date.fromisoformat(close_date), None
    try:
        calendars = _calendars()
        closed = calendars.closed_weekdays(calendars.market_of_ticker(ticker), day, asof)
    except Exception as lost:  # noqa: BLE001 -- Monday to Friday then
        swallowed("the exchange calendar", lost, of=ticker)
    return trading_days_between(day, asof, holidays=closed or frozenset())


def _old_prices(stale: list["Seen"]) -> None:
    """One line for the names without a new close, said once a streak. With the
    vendor silent the queue kept its zones on the last close and said nothing."""
    if stale:
        newest = max((s.close_date for s in stale if s.close_date), default=None)
        stale[0].lines.append(
            f"KURS SAKNAS för {len(stale)} namn ({', '.join(s.row.ticker for s in stale)}): "
            + (f"ingen ny sedan {newest}" if newest else "ingen alls") + " -- zonerna står på den gamla kursen")


def _failed_checks(broken: list[tuple["Seen", str, date]]) -> None:
    """The failed report checks, one line per CAUSE: with the exchange's news
    page down, sixteen names each sent the same line."""
    causes: dict[str, list[tuple[Seen, date]]] = {}
    for s, why, since in broken:
        causes.setdefault(why, []).append((s, since))
    for why, hit in causes.items():
        first, since = hit[0][0], min(d for _, d in hit)
        who = (first.row.ticker if len(hit) == 1 else
               f"för {len(hit)} namn ({', '.join(s.row.ticker for s, _ in hit)})")
        first.lines.append(f"RAPPORTKONTROLL FELADE {who}: {why} -- söks om nästa natt från {since.isoformat()}")


def reports_since(r: Row, since: date, until: date) -> list[str]:
    """The company's own reports in (since, until], in words."""
    from . import newsdrop as N, oam as O
    t = r.ticker
    try:
        entry = O.issuer_for(t) if "." in t else None
        if "." not in t or (entry and entry["service"] == "sec"):
            cik = int(entry["id"]) if entry else N.sec_ciks().get(t.upper())
            if cik is None:
                return []
            own = N.sec_filings(cik, since, until)
            hits = [(d, f, i) for d, f, i in own
                    if f in N.REPORT_FORMS or f == "6-K"
                    or (f.startswith("8-K") and "2.02" in i)]
            return [f"{d} {f}{' item 2.02 (results)' if '2.02' in i else ''}" for d, f, i in hits]
        if t.endswith(NORDIC_SUFFIXES):
            # the reports alone: all the day's releases stood here once one of them
            # was a report, and an acquisition told the same morning was then
            # "the report", read for figures and never sent (2026-12-23)
            from . import nordic as NN
            issuer, _ = N.feed_issuer(t, r.name or t)
            if issuer is not None:
                rels, _ = NN.fetch_releases(issuer, limit=40)
                return [f"{x.released_date} {x.category}: {x.headline}" for x in in_one_language(rels)
                        if since.isoformat() < x.released_date <= until.isoformat() and N.is_report_or_warning(x)]
        if entry:
            return [f"{a.released} {a.category}: {a.headline}"
                    for a in O.announcements(entry, since, until) if a.is_report]
        # no filing feed for this exchange: the vendor's earnings date passing
        import pandas as pd
        import yfinance as yf
        cal = yf.Ticker(t).calendar
        for d in (cal.get("Earnings Date") if isinstance(cal, dict) else None) or []:
            d = d if isinstance(d, date) else pd.Timestamp(d).date()
            if since < d <= until:
                return [f"{d.isoformat()} report day (vendor calendar -- no filing feed for this exchange)"]
    except Exception as exc:  # noqa: BLE001
        return [f"(report check failed: {_why(exc)})"]
    return []


#: 8-K items that say nothing new on their own: results (the report path
#: carries them), meeting votes, exhibits, a Reg FD slide deck
ROUTINE_8K = frozenset({"2.02", "5.07", "7.01", "9.01"})
#: a Nordic / Oslo release under MAR -- price-sensitive by law
MAR_CATEGORIES = ("inside information", "insiderinformation", "innsideinformasjon")
OSLO_SUFFIX = ".OL"
#: First North labels a deal and a nomination committee alike, and has no "inside
#: information" of its own: ZZ-B's It Works! (2026-01-26) would have stayed in the
#: report. There everything is sent but what these words name.
FIRST_NORTH_CATEGORY = "company announcement"
FIRST_NORTH_ROUTINE = ("valberedning", "nomination committee", "certified adviser", "stämma", "general meeting",
                       "invitation", "inbjudan", "kalender", "calendar", "teckningsoption", "warrant")


def in_one_language(releases: list) -> list:
    """A Swedish company files each release twice, both in the same minute (142
    of 144 pairs, 2026-12-23). In a minute and a category with as many of the
    one as of the other, the Swedish ones; two that only share the day are two."""
    count = Counter((x.released[:16], x.category, x.language) for x in releases)
    return [x for x in releases if x.language != "en"
            or count[x.released[:16], x.category, "sv"] != count[x.released[:16], x.category, "en"]]


def releases_since(r: Row, since: date, until: date) -> list[tuple[str, bool]]:
    """The company's OWN announcements in (since, until] that are not
    reports, as (line, material). A material one is sent; the rest is in the
    report only.

    Owner 2026-12-04: Proact's acquisition of Move went out on 2026-12-03 as
    *Inside information*. The Nordic feed had it -- `reports_since` read the
    release and threw it away, because the queue kept only reports, and the
    Google headlines that night were two unrelated market wraps. "Se till så
    att detta inte händer igen." So every name in the queue, whatever its
    status, now has its issuer's own feed read for everything it says:

    * US: every 8-K and 8-K/A on EDGAR; material unless its items are all
      routine (``ROUTINE_8K``). A SCHEDULE 13D (an activist stake), the first
      paper of a bid and a notice that a report is late are material.
    * Nasdaq Nordic (.ST/.HE/.CO): every release on the exchange's feed;
      material if its category is MAR inside information or the headline
      warns. A report category is left to the report path.
    * Oslo (.OL): NewsWeb, the Norwegian OAM, where `config/oslo_issuers.yaml`
      maps the name; material on the same MAR category.
    * London and Paris: the regulator's own archive (`vss/oam.py`), where
      `config/oam_issuers.yaml` maps the name; material unless the category
      is routine there. A European issuer mapped to EDGAR (SAP) is read there.
    * Anything else (Xetra, Amsterdam): NO issuer feed here -- returns [] and
      the report says so beside the name (``has_feed``).

    A failed check returns one "(release check failed: ...)" line and the
    caller keeps the window where it was, as for reports.
    """
    from . import newsdrop as N, oam as OAM
    t = r.ticker
    out: list[tuple[str, bool]] = []
    try:
        entry = OAM.issuer_for(t) if "." in t else None
        if entry and entry["service"] != "sec":
            return [(f"{a.released} {a.category}: {a.headline}", not a.is_routine)
                    for a in OAM.announcements(entry, since, until) if not a.is_report]
        if "." not in t or entry:
            cik = int(entry["id"]) if entry else N.sec_ciks().get(t.upper())
            if cik is None:
                return []
            for d, form, items in N.sec_filings(cik, since, until):
                own = items.startswith(N.IN_ANOTHER)       # the company's holding in, or bid for, another
                if form.startswith(N.STAKE_FORMS):
                    out.append((f"{d} {form}: post över 5 % {items}".rstrip(), not own))
                elif form.startswith(N.BID_FORMS):
                    # the first paper of a bid is news; the weekly amendment is not
                    out.append((f"{d} {form}: bud {items}".rstrip(), not own and not form.endswith("/A")))
                elif form.startswith(N.LATE_FORMS):
                    out.append((f"{d} {form}: RAPPORTEN BLIR FÖRSENAD", True))
                if not form.startswith("8-K"):
                    continue
                its = [i.strip() for i in items.split(",") if i.strip()]
                if its and set(its) <= {"2.02", "9.01"}:
                    continue          # results: the report path says it
                words = ", ".join(f"{i} {N.ITEM_WORDS.get(i, '')}".strip() for i in its) or "utan item"
                # a results 8-K that also files the release under 8.01 is still results
                quiet = ROUTINE_8K | ({"8.01"} if "2.02" in its else set())
                out.append((f"{d} {form}: {words}", bool(set(its) - quiet) or not its))
            return out
        if t.endswith(NORDIC_SUFFIXES):
            from . import nordic as NN
            issuer, how = N.feed_issuer(t, r.name or t)
            if issuer is None:
                return [(f"(release check failed: inte på Nasdaq Nordics flöde -- {how})", False)]
            rels, _ = NN.fetch_releases(issuer, limit=40)
            for x in in_one_language(rels):
                if not (since.isoformat() < x.released_date <= until.isoformat()):
                    continue
                if x.is_report_category:
                    continue
                cat = x.category.strip().lower()
                head = x.headline.lower()
                material = (cat in MAR_CATEGORIES or any(w in head for w in N.NORDIC_WARNING_WORDS)
                            or cat == FIRST_NORTH_CATEGORY and not any(w in head for w in FIRST_NORTH_ROUTINE))
                out.append((f"{x.released_date} {x.category}: {x.headline}", material))
            return out
        if t.endswith(OSLO_SUFFIX):
            from . import oslo as O
            try:
                issuer = O.issuer_for(t)
            except O.NotMapped:
                return [("(release check failed: inte i config/oslo_issuers.yaml)", False)]
            except Exception as lost:  # noqa: BLE001 -- the file itself is broken
                swallowed("config/oslo_issuers.yaml", lost, of=t)
                return [("(release check failed: config/oslo_issuers.yaml går inte att läsa)", False)]
            rels, _ = O.fetch_releases(issuer, since=since + timedelta(days=1), until=until)
            for x in rels:
                cat = x.category.strip().lower()
                if "financial report" in cat:
                    continue
                out.append((f"{x.released[:10]} {x.category}: {x.headline}",
                            any(c in cat for c in MAR_CATEGORIES)))
            return out
    except Exception as exc:  # noqa: BLE001
        return [(f"(release check failed: {_why(exc)})", False)]
    return []


def has_feed(ticker: str) -> bool:
    """Whether `releases_since` reads an issuer feed for this listing."""
    from . import oam
    return ("." not in ticker or ticker.endswith(NORDIC_SUFFIXES + (OSLO_SUFFIX,))
            or oam.issuer_for(ticker) is not None)


def news(r: Row, until: date, n: int = 4) -> list[str]:
    from .headlines import asked, names_company, search
    if not r.name:      # a bare ticker searches the world (KO: Korean pop; MMS: spam)
        return []
    try:
        found = search(f'{asked(r.name, r.ticker)} when:3d', nordic=r.ticker.endswith(NORDIC_SUFFIXES), until=until, timeout=20)
    except Exception as lost:  # noqa: BLE001
        swallowed("the news search", lost, of=r.ticker)
        return []
    # the search answers a rare name with whatever is new (HP: outboard motors;
    # Betsson: football tips): a line that does not name the company is not about it
    return [f"{d.isoformat()} {t}" for d, t in found if names_company(t, r.name, r.ticker)][:n]


#: a machine value is read again this often
MACHINE_DAYS = 7


def machine_refresh(r: Row, asof: date, price: float | None) -> dict:
    """A `kind: machine` row's value on the SEC facts of today: {base, bear,
    on} or {error}. The queue file keeps the value of the day the name was
    added; HPQ stood at 22.67 from November while its FY2026 10-K gave 43.9
    (2026-12-21). A figure over three times the price is not a value
    (newsdrop's own line), and a refused one leaves the last one standing."""
    from . import newsdrop as N
    cik = N.sec_ciks().get(r.ticker.replace("-", ".").upper()) or N.sec_ciks().get(r.ticker.upper())
    if cik is None or not price:
        return {"error": "no SEC filer number" if price else "no price"}
    m = N.machine_value(r.ticker, int(cik), asof, price)
    base = m.get("fv_base")
    if m.get("status") != "ok" or base is None:
        return {"error": str(m.get("status"))[:120]}
    if base > N.ABSURD_FV_OVER_PRICE * price:
        return {"error": f"base {base:,.2f} is over {N.ABSURD_FV_OVER_PRICE:g}x the price"}
    bear = m.get("fv_bear")
    return {"base": round(base, 2), "bear": None if bear is None else round(bear, 2),
            "on": asof.isoformat()}


# --- the run ---------------------------------------------------------------

@dataclass
class Seen:
    row: Row
    close_date: str | None
    price: float | None
    zone: str
    reports: list[str]
    headlines: list[str]
    gate_due: bool
    lines: list[str] = field(default_factory=list)   # what goes to ntfy
    outlook: list[str] = field(default_factory=list)  # the outlook check's notes, report only
    releases: list[tuple[str, bool]] = field(default_factory=list)  # the issuer's own news


def _fmt(x) -> str:
    return "--" if x is None else f"{x:,.2f}"




_SENS: dict = {}


def _pct(x) -> str:
    return "–" if x is None else f"{100 * x:.1f}".replace(".", ",") + " %"


def sensitivity_for(r: "Row", price: float | None) -> dict | None:
    """B9 (owner, 2026-11-08): the name's newest run record (by run_ts),
    struck at the registered g, the derived g and g -/+ 1.5 pp, and the g
    the price implies -- in the queue's TRADING unit (a GBX listing's record
    is in pounds: scaled by the struck base it reproduces). None for a name
    with no record or a void value."""
    if r.kind != "strike" or r.void or not r.base:
        return None
    key = (r.ticker, price)
    if key in _SENS:
        return _SENS[key]
    out = None
    try:
        from . import strike as ST
        _, rec = ST.latest_record(r.ticker)
        if rec is not None:
            reg = _registered_g().get(r.ticker)
            fv0 = rec._strike_unchecked(rec.growth.base, case="base")
            # The record is in the money its accounts are in, the row and the
            # price in the money the share trades in: another currency takes
            # the strike's own frozen rate (the row's base over the record's).
            # Until 2026-12-21 only pence were scaled: BETS-B.ST (kronor on a
            # euro record) said the price implied 22.3 % growth at 0.70x base.
            ratio = (r.base_struck or r.base) / fv0 if fv0 and fv0 > 0 else 1.0
            foreign = bool(r.ccy and rec.currency) and r.ccy != rec.currency
            scale = 100.0 if 99 < ratio < 101 else ratio if foreign else 1.0
            out = ST.sensitivity(rec, price / scale if price else None, reg)
            for k in ("fv_g", "fv_minus", "fv_plus", "fv_registered"):
                if out.get(k) is not None:
                    out[k] *= scale
    except Exception as exc:  # noqa: BLE001 -- display only; the reason is printed
        out = {"error": f"{type(exc).__name__}: {exc}"[:80]}
    _SENS[key] = out
    return out


def _registered_g() -> dict[str, float]:
    p = ROOT / "config" / "watchlist.yaml"
    return {e["ticker"]: float(e["growth"]["base"]) for e in yamlio.load(p.read_text())["tickers"]
            if isinstance(e.get("growth"), dict) and e["growth"].get("base") is not None}


def implied_text(r: "Row", price: float | None) -> str:
    """B9: replaces 'price/base 3.40x' -- what growth the price implies,
    set against the return the owner requires."""
    sv = sensitivity_for(r, price)
    if not sv or "error" in sv or sv.get("implied") is None:
        return "--"
    return f"kursen implicerar {_pct(sv['implied'])} tillväxt; kravet är {_pct(sv['rate'])}"


def _bear(x) -> str:
    """Review 2026-11-08 L1: a share is worth no less than zero to its owner;
    a negative bear (a bear flow floored at zero, net debt left over) prints
    as that, not as a downside figure."""
    return "≤0" if x is not None and x <= 0 else _fmt(x)


def _voids(path: Path | None = None) -> dict[str, str]:
    """The watchlist's VOID values (`fv_void`): ticker -> reason. Read
    fail-closed -- a watchlist that cannot be read stops the queue rather
    than letting a voided value through."""
    p = path or ROOT / "config" / "watchlist.yaml"
    return {e["ticker"]: str(e["fv_void"]) for e in yamlio.load(p.read_text())["tickers"]
            if e.get("fv_void")}


def apply_voids(rows: list[Row], voids: dict[str, str]) -> list[Row]:
    """Review 3, L1: the queue never reads a value the watchlist marks void
    -- no base, no bear or bull, no buy or look line."""
    for r in rows:
        if r.ticker in voids:
            r.void = voids[r.ticker]
            r.base = r.bear = r.bull = None
            r.base_struck = None
    return rows


def _company_names() -> dict[str, str]:
    p = ROOT / "config" / "watchlist.yaml"
    try:
        return {e["ticker"]: e.get("name") for e in yamlio.load(p.read_text())["tickers"]}
    except Exception as lost:  # noqa: BLE001
        swallowed("the watchlist's company names", lost)
        return {}


#: what a step of the night adds: the lines for the phone, and what the state
#: file is to remember of it
Told = tuple[list[str], dict]


@dataclass
class Night:
    """One evening's run over the names. `look_at` takes one name through the
    steps in the order the phone shows them; each step answers with its lines
    and with its own part of the name's memory. (One function of 230 lines
    until 2026-12-23.)"""

    asof: date
    since: date                       # the last whole run: a name's window where it has none of its own
    portfolio: float | None
    ostate: dict                      # the outlook check's own memory
    price: Callable
    reports: Callable
    headlines: Callable | None = None
    releases: Callable | None = None
    outlook_read: Callable | None = None
    report_reader: Callable | None = None
    machine: Callable | None = None
    splits: Callable | None = None
    sessions: Callable | None = None
    broken: list[tuple[Seen, str, date]] = field(default_factory=list)   # report checks that failed
    stale: list[Seen] = field(default_factory=list)                      # names without a new close

    def look_at(self, r: Row, prev: dict) -> tuple[Seen, dict]:
        close_day, p = self.price(r.ticker)
        note, memory = self.value(r, prev, p)
        z = zone(r, p)
        reports, failed, window = self.read_reports(r, prev)
        due = bool(r.gate_until) and date.fromisoformat(str(r.gate_until)) <= self.asof
        s = Seen(r, close_day, p, z, reports, self.headlines(r, self.asof) if self.headlines else [], due)
        if note:
            s.outlook.append(note)
        for step in (self.zone_line, self.split_line, self.correction_line, self.gate_line, self.news, self.weekly):
            lines, part = step(s, prev)
            s.lines += lines
            memory |= part
        # said once per streak (it is retried every night)
        if failed and not prev.get("check_failed_told"):
            self.broken.append((s, failed, window))
        old = (self.sessions is not None and r.status not in NO_PRICE_LINES
               and (p is None or not close_day or self.sessions(r.ticker, close_day, self.asof) > OLD_CLOSE_SESSIONS))
        if old and not prev.get("old_price_told"):
            self.stale.append(s)
        return s, memory | {
            # a night without a price is not a zone: the last one stands, or the
            # line would be "entered" again when the price is back
            "zone": prev.get("zone") if p is None and prev.get("zone") else z,
            "reports": sorted(set(prev.get("reports", [])) | set(reports))[-20:], "close": p, "close_date": close_day,
            "reports_checked": (window if failed else self.asof).isoformat(),
            "check_failed_told": bool(failed), "old_price_told": old}

    def value(self, r: Row, prev: dict, p: float | None) -> tuple[str | None, dict]:
        """The row's value as it stands tonight: a machine's read again once a
        week, and the splits since the day of the value. IN PLACE; answers with
        a note where the machine refused, and the machine's value to keep."""
        kept, note = prev.get("machine"), None
        if self.machine is not None and r.kind == "machine" and "." not in r.ticker:
            if not kept or (self.asof - date.fromisoformat(kept["on"])).days >= MACHINE_DAYS:
                try:
                    got = self.machine(r, self.asof, p)
                except Exception as exc:  # noqa: BLE001 -- the last value stands; asked again tomorrow
                    got = {"error": f"{type(exc).__name__}: {exc}"[:120]}
                if "base" in got:
                    kept = got
                else:
                    note = f"maskinvärdet lästes inte om: {got['error']}"
            if kept:
                r.refreshed = f"maskin {kept['on']}; i köfilen {_fmt(r.base)}"
                r.bull = None      # the machine gives none; the file's belongs to the old base
                r.base, r.bear = kept["base"], kept["bear"]
        day = r.valued_on = value_day(r, kept if r.kind == "machine" else None)
        r.split = self.splits(r.ticker, day) if self.splits and day else ()
        return note, {"machine": kept} if kept else {}

    def read_reports(self, r: Row, prev: dict) -> tuple[list[str], str | None, date]:
        """(the new reports, why the check failed or None, the window's start).
        Granskning 2026-11-09 (2.5): each name keeps its own window, moved
        forward only by a check that WORKED -- a failed night is searched
        again, never skipped."""
        own = prev.get("reports_checked")
        window = date.fromisoformat(own) if own else self.since
        found = self.reports(r, window, self.asof)
        failed = next((x[1:-1].removeprefix(REPORT_FAILED[1:]).lstrip(": ") for x in found
                       if x.startswith(REPORT_FAILED)), None)
        return [x for x in found if not x.startswith(REPORT_FAILED)], failed, window

    def zone_line(self, s: Seen, prev: dict) -> Told:
        """A zone entered tonight."""
        r, p, z = s.row, s.price, s.zone
        told = dict(prev.get("zone_told") or {})
        said = told.get(z)
        fresh = (said is None or (self.asof - date.fromisoformat(said[0])).days >= REPEAT_DAYS
                 or (p is not None and p <= said[1] * (1 - REPEAT_DROP)))
        line = None
        if z != prev.get("zone") and (fresh or z.startswith("sell")):
            if z == "buy" and gate_open(r, self.asof):
                line = (f"UNDER MBP {r.ticker} {_fmt(p)} <= {_fmt(buy_line(r))} "
                        f"(base {_fmt(r.base)}, tier {r.tier}; information, "
                        f"E168: kudden är inte visad att hjälpa) -- läs innan order")
            elif z == "look" and gate_open(r, self.asof):
                line = (f"TITTA {r.ticker} {_fmt(p)} <= {_fmt(look_line(r))} "
                        f"(base {_fmt(r.base)}, {r.kind}; {implied_text(r, p)}) "
                        + ("-- värderad, dags att granska" if r.kind == "strike" else "-- strike den ordentligt"))
            elif z.startswith("sell"):
                what = "bull" if z == "sell:bull" else z.split(":")[1]
                act = next((x.get("action") for x in r.sell_at or []
                            if f"{float(x['price']):g}" == what), "bull reached")
                old = r.per_old_share(p)
                line = (f"SÄLJ {r.ticker} {_fmt(p)}" + (f" ({_fmt(old)} per gammal aktie)" if old != p else "")
                        + f" >= {what}: {act}")
        if line:
            told[z] = [self.asof.isoformat(), p]
        return [line] if line else [], {"zone_told": told}

    def split_line(self, s: Seen, prev: dict) -> Told:
        r, told = s.row, prev.get("split_told") if s.row.split else None
        if not r.split or not _due(told, self.asof):
            return [], {"split_told": told}
        from .splits import factor, is_division, words
        per_new = (f", {_fmt(r.base / factor(r.split))} per ny"
                   if r.base and all(is_division(x) for _, x in r.split) else "")
        return ([f"AKTIEN DELAD {r.ticker}: {words(r.split, swedish=True)}, efter värdet av {r.valued_on}. Base "
                 f"{_fmt(r.base)} är per gammal aktie{per_new} -- inga köp- eller tittlinjer förrän värdet är omräknat"],
                {"split_told": self.asof.isoformat()})

    def correction_line(self, s: Seen, prev: dict) -> Told:
        """A value correction, said once (E166)."""
        r, told = s.row, prev.get("correction_told")
        if not r.correction or told == str(r.correction.get("since")):
            return [], {"correction_told": told}
        return ([f"RÄTTELSE {r.ticker}: {r.correction.get('text', '')}"],
                {"correction_told": str(r.correction.get("since"))})

    def gate_line(self, s: Seen, prev: dict) -> Told:
        """A gate's date passing, said once PER GATE DATE: the state holds the
        date that was told, so a gate renewed to a later date speaks again when
        that one passes (as a bare flag it stayed set for good and a second gate
        was silent -- MEKKO.HE's 2027-02-11, found 2026-11-12). True is the old
        flag: told, for whichever gate was due then."""
        r, told = s.row, prev.get("gate_told")
        key = str(r.gate_until) if s.gate_due else None
        said = not s.gate_due or told is True or told == key
        return ([] if said else [f"SPÄRR {r.ticker}: {r.gate_until} har passerat -- läs "
                                 f"{r.gate_event or 'händelsen'}; kurs {_fmt(s.price)}, base {_fmt(r.base)} ({s.zone})"],
                {"gate_told": key})

    def news(self, s: Seen, prev: dict) -> Told:
        """The company's own news (owner 2026-12-04, Proact/Move): every release
        is in the report; a MAR / material one is SENT, once. A report is read
        and re-valued by the outlook check, and sent ONLY if it changes the
        outcome (owner 2026-11-09)."""
        from . import outlook as OL
        r, lines = s.row, []
        # its own window, moved only by a check that worked
        own = prev.get("releases_checked")
        window = date.fromisoformat(own) if own else self.since
        found = self.releases(r, window, self.asof) if self.releases else []
        failed = [x for x, _ in found if x.startswith(RELEASE_FAILED)]
        found = [(x, m) for x, m in found if not x.startswith(RELEASE_FAILED)]
        if self.outlook_read is not None:
            # A name whose own feed answered tonight sends its news as BESKED;
            # the press about it stays in the report (12 headline alerts to
            # 2026-12-18: one true, and MAR had said it).
            press = s.headlines if not self.releases or failed or not has_feed(r.ticker) else []
            told = set(prev.get("reports", []))
            alerts, notes = OL.check(r.ticker, asof=self.asof, new_reports=[x for x in s.reports if x not in told],
                                     headlines=press, state=self.ostate, read=self.outlook_read,
                                     report_reader=self.report_reader, name=r.name or "", ccy=r.ccy or "")
            lines += alerts
            s.outlook += notes
        s.releases = found + [(x, False) for x in failed]
        sent = set(prev.get("releases", []))
        # a profit warning is in the reports as well, for its figures: it is sent
        lines += [f"BESKED {r.ticker} ({r.status}): {x[:220]}" for x, material in found if material and x not in sent]
        recent = [x for x in prev.get("releases_recent", [])
                  if x[0][:10] >= (self.asof - timedelta(days=14)).isoformat()]
        recent += [[x, m] for x, m in found if x not in sent]
        return lines, {"releases": sorted(sent | {x for x, _ in found})[-40:],
                       "releases_checked": (window if failed else self.asof).isoformat(),
                       "releases_recent": recent[-10:]}

    def weekly(self, s: Seen, prev: dict) -> Told:
        """Once a week: a binding size rule broken, a sell not carried out."""
        r, lines = s.row, []
        size_told, exit_told = prev.get("size_told"), prev.get("exit_told")
        over = (ceiling_line(r, s.price, self.portfolio, sek_rate(r.ccy, self.price))
                if r.status == "HELD" and r.shares and self.portfolio else None)
        if over and size_override_stands(r, self.asof):
            s.outlook.append(over)
        elif over and _due(size_told, self.asof):
            lines.append(over)
            size_told = self.asof.isoformat()
        if r.status == "HELD" and r.exit_pending and _due(exit_told, self.asof):
            decided = str(r.exit_pending.get("since", "?"))
            age = ((self.asof - date.fromisoformat(decided)).days if decided[:4].isdigit() else None)
            lines.append(f"SÄLJ EJ UTFÖRD {r.ticker}: beslutad {decided}"
                         + (f" ({age} dagar)" if age is not None else "")
                         + f" -- {r.exit_pending.get('why', '')}".rstrip(" -"))
            exit_told = self.asof.isoformat()
        return lines, {"size_told": size_told, "exit_told": exit_told}


def report_name(asof: date, only: list[str] | None = None) -> str:
    """Some names alone get a file of their own: the night's whole report was
    written over by `vss queue --only HPQ` (2026-12-23)."""
    return f"QUEUE-{asof.isoformat()}{'.' + '-'.join(sorted(only))[:60] if only else ''}.md"


def run_queue(*, asof: date, notify: bool = True, only: list[str] | None = None,
              queue_path: Path = QUEUE_PATH, state_path: Path = STATE_PATH,
              report_dir: Path = REPORT_DIR,
              price: Callable = last_close, reports: Callable = reports_since,
              headlines: Callable = news, poster: Callable | None = None,
              releases: Callable | None = None,
              save: bool = True, remember: bool = True, voids: dict[str, str] | None = None,
              outlook_read: Callable | None = None, outlook_path: Path | None = None,
              report_reader: Callable | None = None,
              machine: Callable | None = None, splits: Callable | None = None,
              sessions: Callable | None = None
              ) -> tuple[list[Seen], str, str]:
    from . import outlook as OL
    if queue_path == QUEUE_PATH:      # the network is for the real queue; any other is read by what the caller hands in
        from .reportread import read_latest
        outlook_read, outlook_path = outlook_read or OL.reading, outlook_path or OL.STATE_PATH
        report_reader, releases = report_reader or read_latest, releases or releases_since
        machine, splits, sessions = machine or machine_refresh, splits or splits_since, sessions or sessions_old
    ostate = OL.load_state(outlook_path) if outlook_path else {}
    rows = apply_voids(load_queue(queue_path), _voids() if voids is None else voids)
    if only:
        rows = [r for r in rows if r.ticker in only]
    names = _company_names()
    for r in rows:
        r.name = r.name or names.get(r.ticker)
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    last = state.get("_last_run")
    since = date.fromisoformat(last) if last else asof - timedelta(days=FIRST_RUN_DAYS)
    night = Night(asof=asof, since=since, portfolio=portfolio_sek(queue_path), ostate=ostate,
                  # one close per name and run: the dollar's rate was fetched once per holding
                  price=lru_cache(maxsize=None)(price), reports=reports, headlines=headlines, releases=releases,
                  outlook_read=outlook_read, report_reader=report_reader, machine=machine, splits=splits,
                  sessions=sessions)
    out: list[Seen] = []
    for r in rows:
        s, state[r.ticker] = night.look_at(r, state.get(r.ticker, {}))
        out.append(s)
    _failed_checks(night.broken)
    _old_prices(night.stale)
    lines = [ln for s in out for ln in s.lines]
    sent = "not sent (--no-notify)"
    if notify:
        from .watch import post_ntfy
        sent = (poster or post_ntfy)(lines, title=f"vss kö: {len(lines)} händelse(r)")
    # what neither left nor was kept is not said: the report is written, the
    # memory is not, and the next run says it again (2026-12-23; before, a
    # refused message took the night's report with it)
    remember = remember and not sender.unsent(sent)
    text = render(asof, out, sent)
    report = report_dir / report_name(asof, only)
    if save and not remember:
        # `--no-notify`: nothing was sent, so nothing is marked as said. The
        # report is written and tonight's alerts wait for the run that sends
        report_dir.mkdir(parents=True, exist_ok=True)
        atomic.write_text(report, text)
    elif save:
        if not only:
            state["_last_run"] = asof.isoformat()
        state_path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_text(state_path, json.dumps(state, indent=1, ensure_ascii=False))
        if outlook_path:
            OL.save_state(ostate, outlook_path)
        report_dir.mkdir(parents=True, exist_ok=True)
        atomic.write_text(report, text)
        if not only and report_dir == REPORT_DIR:
            _rebuild_master_list()
    if sender.failed(sent):
        from .config import ConfigError
        raise ConfigError(f"the queue's {len(lines)} line(s) did not reach the phone and wait for "
                          f"the next run; the report is written: {sent}")
    return out, text, sent


def _rebuild_master_list() -> None:
    """reports/HUVUDLISTA.md, the morning-paper list (tools/master_list.py),
    rebuilt on the closes just saved. A failure there never fails the queue."""
    try:
        import importlib.util
        path = Path(__file__).resolve().parents[1] / "tools" / "master_list.py"
        spec = importlib.util.spec_from_file_location("master_list", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.build(write=True)
    except Exception as exc:  # noqa: BLE001 -- the list is a view; the queue's alerts matter more
        print(f"master list not rebuilt: {type(exc).__name__}: {exc}", file=sys.stderr)


def render(asof: date, seen: list[Seen], sent: str) -> str:
    lines = [f"# Kön {asof.isoformat()}", "",
             f"{len(seen)} namn. Notis: {sent}.", ""]
    alerts = [ln for s in seen for ln in s.lines]
    head = "Skickat i kväll" if not sender.failed(sent) else "INTE SKICKAT -- väntar på nästa körning"
    lines += [f"## {head}", ""] + ([f"- {a}" for a in alerts] or ["- inget nytt"]) + [""]

    def ratio(s: Seen):
        return (s.price / s.row.base) if s.price and s.row.base and s.row.base > 0 else 99.0
    lines += ["## Alla namn, billigast mot base först", "",
              "| Namn | Status | Kind | Kurs | Datum | Bear | Base | Bull | Kursen implicerar | Linje | Zon | Spärr |",
              "|---|---|---|---:|---|---:|---:|---:|---:|---|---|---|"]
    for s in sorted(seen, key=ratio):
        r = s.row
        b, lk = buy_line(r), look_line(r)
        line = (f"köp {_fmt(b)}" if b else f"titta {_fmt(lk)}" if lk else "--")
        if r.void:
            line = f"ogiltigt värde: {r.void[:80]}"
        elif r.status != "HELD" and absurd_cases(r.bear, r.base):
            line = "stoppad: " + absurd_cases(r.bear, r.base)
        elif r.bear_missing:
            line = f"bear DATA MISSING: {r.bear_missing[:80]}"
        if r.status == "HELD":
            line = "sälj " + ", ".join([f"{float(x['price']):g}" for x in r.sell_at or []]
                                       + ([f"bull {_fmt(r.bull)}"] if r.bull else []))
        gate = (f"{r.gate_until} {r.gate_event or ''}".strip() if r.gate_until else
                ("utan datum" if r.status in GATED else ""))
        lines.append(f"| {r.ticker} | {r.status} | {r.kind} | {_fmt(s.price)} | {s.close_date or '--'} | "
                     f"{_bear(r.bear)} | {_fmt(r.base)}{' (' + (r.base_cap_why or 'tak') + '; struck ' + _fmt(r.base_struck) + ')' if r.base_struck else ' (' + r.refreshed + ')' if r.refreshed else ''} | {_fmt(r.bull)} | "
                     f"{implied_text(r, s.price)} | {line} | {s.zone} | {gate} |")
    lines += ["", "## Känslighet (B9): base vid olika tillväxt, och den tillväxt kursen implicerar", "",
              "| Namn | Kurs | Registrerad g → base | Härledd g → base | g − 1,5 pp | g + 1,5 pp | Kursen implicerar | Krav |",
              "|---|---:|---|---|---:|---:|---:|---:|"]
    for s in sorted(seen, key=ratio):
        sv = sensitivity_for(s.row, s.price)
        if not sv:
            continue
        if "error" in sv:
            lines.append(f"| {s.row.ticker} | {_fmt(s.price)} | {sv['error']} | | | | | |")
            continue
        reg = (f"{_pct(sv['registered'])} → {_fmt(sv['fv_registered'])}"
               if sv["registered"] is not None else "–")
        lines.append(f"| {s.row.ticker} | {_fmt(s.price)} | {reg} | {_pct(sv['g'])} → {_fmt(sv['fv_g'])} | "
                     f"{_fmt(sv['fv_minus'])} | {_fmt(sv['fv_plus'])} | {_pct(sv['implied'])} | {_pct(sv['rate'])} |")
    lines += ["", "## Rapporter, bolagens egna besked och rubriker", "",
              "BESKED = bolagets eget pressmeddelande eller 8-K (! = MAR/väsentligt, skickat). "
              "Rubriker är Google News och bara sammanhang.", ""]
    for s in seen:
        if s.reports or s.headlines or s.outlook or s.releases:
            lines.append(f"### {s.row.ticker}" + (f" -- {s.row.name}" if s.row.name else ""))
            lines += ([f"- RAPPORT {x}" for x in s.reports] + [f"- UTSIKT {x}" for x in s.outlook]
                      + [f"- BESKED{'!' if m else ''} {x}" for x, m in s.releases]
                      + [f"- {x}" for x in s.headlines] + [""])
    blind = [s.row.ticker for s in seen if not has_feed(s.row.ticker)]
    if blind:
        lines += [f"*Inget bolagsflöde läses för {', '.join(blind)} (London, Paris, Xetra, "
                  "Amsterdam): där finns bara rubrikerna.*", ""]
    lines += unread()
    lines += ["", "*Kön skriver ingenting annat än den här filen och data/queue_state.json. "
              "UNDER MBP är information (E168, försök #25: kudden skilde inte avkastningen) "
              "och kräver en läsning innan order; TITTA betyder att "
              "namnet ska strikas ordentligt, aldrig köp.*", ""]
    return "\n".join(lines)
