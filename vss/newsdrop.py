"""THE NEWS-DROP SCREEN (reference/NEWS-DROP-DESIGN-2026-10-29.md, §5) --
SHADOW MODE: it finds and sorts, writes no watchlist and places nothing.

    vss newsdrop [--asof YYYY-MM-DD] [--limit N] [--no-notify]

NOTIFY (owner, 2026-10-29: "skapa ntfy om ngt e värt för mig att titta på").
One ntfy message per run, and only when a DROP or EARLY flag survived the
machine's sorting -- class no-news, own-other, series or unread. Every B is
sorted away and every rise is logged only, so a day of report drops sends
nothing. Same topic and secret as `vss watch` (VSS_NTFY_URL).

Every name of the S&P 500 and Stockholm lists under ``config/universe/`` is
read off the vendor for the last three months. A name is FLAGGED when, at
the last close:

- **drop**: its 5-day total return less its index's is -10% or worse
  (design decision 1);
- **early**: its 1-day return less its index's is -5% or worse -- watched,
  classified now, but the drop rule still governs a buy;
- **rise**: +10% over 5 days -- LOGGED ONLY; the backtest
  (reference/news-drops/BACKTEST.md) found no support for buying it.

and it TRADES like a large company: a median daily turnover of 50m in its
own currency over the 60 days before (the backtest's size check -- a
mis-tagged float or a recycled ticker cannot pass it).

Index: ^SP500TR for US names, ^OMX (price, the only OMXS30 series with
history at the vendor, as the shadow book's benchmark note says) for Stockholm.

THE MECHANICAL CLASS (design §2, rule 1), from the company's own filings in
the 5-day window: an SEC 8-K item 2.02 or a 10-Q/10-K, or a Nordic
interim/annual report or profit warning, is **B-report**; 8-K items 1.03,
2.06, 4.01, 4.02, 5.02 are **B-other**; any other own filing is
**own-other**; nothing is **no-news**. A Stockholm name with no issuer in
``config/nordic_issuers.yaml`` is **unread**. B is a hard no in this track;
the rest goes to a session for the fine class (A1-A3, C) before any fair
value is looked at.

THE DEEP READ (owner 2026-10-30): every fall the sorting keeps gets the
week's headlines and the method's fv off the SEC tags (Q1-Q4, §4.2 kills,
buy line 0.80 x fv). Only a fall under fv, or one the machine cannot value,
reaches the phone.

Writes ``reports/NEWSDROP-<date>.md`` (the owner's morning read, a summary
first), ``data/newsdrop/<date>.json`` and ``data/newsdrop/NEWSDROP-<date>.md``
and appends every flag to ``data/newsdrop/log.jsonl`` -- the shadow log the
six-month test is read from (design §8b).
"""
from __future__ import annotations

import csv
import gzip
import html
import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from . import atomic, bounded
from .trace import section as unread, swallowed

OUT_DIR = Path("data/newsdrop")
#: the morning paper: where the owner reads every run's reports
REPORTS_DIR = Path("reports")
UNIVERSE_DIR = Path("config/universe")
LISTS = (("sp500-", "US", "^SP500TR"), ("omxs-large-mid-", "Stockholm", "^OMX"))
#: no close in this many days: bought, merged or delisted. Eight of the 819 in
#: December 2026 -- one was flagged on 13 November on a price of 16 October
GONE_DAYS = 7
DROP = -0.10
EARLY = -0.05
RISE = 0.10
WINDOW = 5
MIN_TURNOVER = 50e6
B_OTHER_ITEMS = frozenset({"1.03", "2.06", "4.01", "4.02", "5.02"})
REPORT_FORMS = frozenset({"10-Q", "10-K", "10-Q/A", "10-K/A", "10-KT", "20-F", "20-F/A", "40-F", "40-F/A"})
#: What else is news ABOUT a name on its own EDGAR page. EDGAR renamed the
#: stake form on 2024-12-18, `SC 13D` to `SCHEDULE 13D`: under the old name
#: alone no stake was ever read (13 in 44 names since, 12 more in KSPI; found
#: 2026-12-23), nor a foreign filer's 20-F, a bid, or a report that is late.
STAKE_FORMS = ("SCHEDULE 13D", "SC 13D")
BID_FORMS = ("SC TO-T", "SC TO-I", "SC 14D9", "SC14D9", "SC 13E3", "DEFM14A")
LATE_FORMS = ("NT 10-K", "NT 10-Q", "NT 20-F")
NORDIC_WARNING_WORDS = ("profit warning", "vinstvarning", "revised guidance",
                        "lowers", "sänker", "justerar ned")
NEW_YORK = ZoneInfo("America/New_York")
#: A drop in the days before a report is mostly the market guessing at the
#: report -- information (2026-10-29: FICO, RDDT and CTVA all reported within
#: a week of their flag). Read as B until the report is out.
PRE_REPORT_DAYS = 10
#: A one-day move this large inside the window is what an unadjusted
#: spin-off or split looks like in a vendor series (CTVA's "-84%" on its
#: 2026-10-01 separation). The flag stands with the class `series` until the
#: series is read.
SERIES_BREAK = -0.40
#: 8-K item 2.01, completion of an acquisition or DISPOSITION: a spin-off
#: is filed under it.
DISPOSITION_ITEM = "2.01"
MATCH_CACHE = OUT_DIR / "nordic_matches.json"


@dataclass
class Flag:
    ticker: str
    name: str
    market: str
    kind: str                     # drop | early | rise
    close_date: str
    move_5d: float
    move_1d: float
    turnover: float
    mclass: str = ""              # B-report | B-other | B-pre-report | series | own-other | no-news | unread
    own: list = field(default_factory=list)
    #: the next report date the vendor knows of, where it is within
    #: PRE_REPORT_DAYS of the close
    report_soon: str = ""
    #: a split, or a one-day move a spin-off would make, inside the window
    series_note: str = ""
    #: how a Stockholm name was found on the Nordic feed when it has no
    #: entry in config/nordic_issuers.yaml
    feed_match: str = ""
    #: the close on the flag day, the price the machine's fv is read against
    close: float = 0.0
    #: news headlines from the window (Google News), for the ones worth a look
    headlines: list = field(default_factory=list)
    #: why there are none: the search was refused. A fault, never a reason for the fall
    no_headlines: str = ""
    #: the method's fv off the SEC tags (tools/backtest/method.py, M1-M8)
    machine: dict = field(default_factory=dict)
    #: under-buy-line | under-fv | over-fv | quality-fails | hard-kill | no-fv
    verdict: str = ""


# --- the universe ------------------------------------------------------------

def universe(directory: Path = UNIVERSE_DIR) -> list[tuple[str, str, str, str]]:
    """(yahoo ticker, name, market, index) from the newest file of each list
    that has names in it: a build that failed halfway leaves a heading alone."""
    from .universe import list_dates
    out, dates = [], list_dates(directory)
    for prefix, market, index in LISTS:
        day = dates.get(prefix.rstrip("-"))
        if day is None:
            raise FileNotFoundError(f"no {prefix}*.csv with names in it under {directory}")
        with (directory / f"{prefix}{day}.csv").open(newline="") as fh:
            for row in csv.DictReader(fh):
                if row.get("instrumenttyp", "EQUITY") != "EQUITY":
                    continue
                out.append((row["ticker_yahoo"], row["namn"], market, index))
    return out


def universe_dates(directory: Path = UNIVERSE_DIR) -> list[str]:
    """The day each list `universe` reads was taken."""
    from .universe import list_dates
    return sorted({day for name, day in list_dates(directory).items() if f"{name}-" in {ls[0] for ls in LISTS}})


# --- prices --------------------------------------------------------------------

def _history(ticker: str) -> pd.DataFrame | None:
    from .fetch import fetch_live
    try:
        frame = fetch_live(ticker, period="3mo")
    except Exception as lost:  # noqa: BLE001 -- a miss is counted, not fatal
        swallowed("the live price", lost, of=ticker)
        return None
    frame.index = pd.to_datetime([pd.Timestamp(i).date() for i in frame.index])
    return frame[~frame.index.duplicated()]


def moves(frame: pd.DataFrame, index: pd.Series, asof: date):
    """(close date, 5-day excess, 1-day excess, median 60-day turnover) at
    the last close on or before ``asof``; None where the series is short."""
    px = frame["Close"].astype(float)
    both = pd.concat([px, index], axis=1, join="inner").dropna()
    both = both[both.index <= pd.Timestamp(asof)]
    if len(both) < WINDOW + 2:
        return None
    p, i = both.iloc[:, 0], both.iloc[:, 1]
    r5 = p.iloc[-1] / p.iloc[-1 - WINDOW] - i.iloc[-1] / i.iloc[-1 - WINDOW]
    r1 = p.iloc[-1] / p.iloc[-2] - i.iloc[-1] / i.iloc[-2]
    turnover = (frame["Close"] * frame["Volume"]).astype(float)
    turnover = turnover[turnover.index < both.index[-1]].tail(60).median()
    return both.index[-1].date(), float(r5), float(r1), float(turnover)


def series_note(frame: pd.DataFrame, close_day: date) -> str:
    """A split or a spin-off-sized one-day move in the 5-day window, or ""."""
    win = frame[frame.index <= pd.Timestamp(close_day)].tail(WINDOW + 1)
    notes = []
    if "Stock Splits" in win.columns:
        for day, ratio in win["Stock Splits"].items():
            if ratio and float(ratio) not in (0.0, 1.0):
                notes.append(f"split {float(ratio):g} on {day.date()}")
    one_day = win["Close"].astype(float).pct_change().dropna()
    for day, r in one_day.items():
        if r <= SERIES_BREAK:
            notes.append(f"{r:+.0%} in one day on {day.date()} (spin-off or unadjusted split?)")
    return "; ".join(notes)


def next_report(ticker: str, close_day: date) -> str:
    """The vendor's next earnings date where it falls within PRE_REPORT_DAYS
    after the close, else "". A missing calendar is "" -- not evidence."""
    import yfinance as yf
    try:
        cal = yf.Ticker(ticker).calendar
        dates = cal.get("Earnings Date") if isinstance(cal, dict) else None
    except Exception as lost:  # noqa: BLE001
        swallowed("the next report date", lost, of=ticker)
        return ""
    for d in dates or []:
        d = d if isinstance(d, date) else pd.Timestamp(d).date()
        # the close day itself counts: a report after the close (RDDT
        # 2026-10-29) is still to come for the price that was read
        if close_day <= d <= close_day + timedelta(days=PRE_REPORT_DAYS):
            return d.isoformat()
    return ""


# --- the company's own filings ---------------------------------------------------

def _sec_get(url: str) -> bytes:
    from .xbrl import user_agent
    req = urllib.request.Request(url, headers={"User-Agent": user_agent(),
                                               "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = bounded.read(r)
        if (r.headers.get("Content-Encoding") or "") == "gzip":
            raw = gzip.decompress(raw)
    time.sleep(0.12)
    return raw


def sec_ciks(cache: Path = OUT_DIR / "company_tickers.json") -> dict[str, int]:
    """Ticker -> CIK from SEC's own list, refreshed once a day."""
    if not cache.exists() or date.fromtimestamp(cache.stat().st_mtime) < date.today():
        cache.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_bytes(cache, _sec_get("https://www.sec.gov/files/company_tickers.json"))
    rows = json.loads(cache.read_text()).values()
    return {r["ticker"].upper(): int(r["cik_str"]) for r in rows}


#: `sec_filings` puts this before the other company's name where the paper is
#: the filer's own holding in somebody else, or its own bid for them
IN_ANOTHER = "i annat bolag: "


def concerns(cik: int, accession: str) -> str:
    """Whom a stake or a bid concerns. The same paper stands on the page of the
    company it is about and on that of the one who filed it: twelve in two years
    on KSPI's are its own shares in Hepsiburada. The filing's header names both."""
    text = _sec_get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/"
                    f"{accession}-index-headers.html").decode("utf-8", "replace")
    def party(tag: str) -> list[tuple[int, str]]:
        return [(int(c), " ".join(html.unescape(n).split())) for n, c in re.findall(
            rf"<{tag}>\s*<COMPANY-DATA>\s*<CONFORMED-NAME>([^\n]*)\s*<CIK>(\d+)", text)]
    about, by = party("SUBJECT-COMPANY"), party("FILED-BY")
    if about and cik not in {c for c, _ in about}:
        return IN_ANOTHER + about[0][1]
    return "från " + by[0][1] if by else ""


def sec_filings(cik: int, since: date, until: date) -> list[tuple[str, str, str]]:
    """(effective trading date, form, items) filed in (since, until]: after
    16:00 New York counts for the next day. A stake or a bid carries no items;
    whom it concerns stands in their place."""
    recent = json.loads(_sec_get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))["filings"]["recent"]
    out = []
    for form, filed, acc, items, number in zip(recent["form"], recent["filingDate"], recent["acceptanceDateTime"],
                                               recent["items"], recent["accessionNumber"]):
        day = filed
        try:
            t = datetime.fromisoformat(acc.replace("Z", "+00:00")).astimezone(NEW_YORK)
            day = (t.date() + timedelta(days=1)).isoformat() if t.hour >= 16 else t.date().isoformat()
        except ValueError:
            pass
        # insider and holder forms (3/4/5, 144, 13G) are other people's
        # filings about the company, not the company saying something
        if since.isoformat() < day <= until.isoformat() and form.startswith(
                ("8-K", "10-", "6-K", "20-F", "40-F", *STAKE_FORMS, *BID_FORMS, *LATE_FORMS)):
            if form.startswith(STAKE_FORMS + BID_FORMS):
                try:
                    items = concerns(cik, number)
                except Exception as lost:  # noqa: BLE001 -- said without the name, never left out
                    swallowed("whom a filing concerns", lost, of=f"{cik} {form} {day}")
            out.append((day, form, items or ""))
    return out


READ_FAILED = "read failed: "


def sec_class(own: list[tuple[str, str, str]]) -> str:
    items = {i.strip() for _, form, it in own if form.startswith("8-K")
             for i in it.split(",") if i.strip()}
    if "2.02" in items or any(form in REPORT_FORMS for _, form, _ in own):
        return "B-report"
    if items & B_OTHER_ITEMS or any(form.startswith(LATE_FORMS) for _, form, _ in own):
        return "B-other"
    if DISPOSITION_ITEM in items:
        return "series"
    if any(form.startswith(("8-K", "6-K", *BID_FORMS)) for _, form, _ in own):
        return "own-other"
    return "no-news"


def _norm(name: str) -> str:
    s = re.sub(r"\((publ\.?|PUBL\.?)\)", "", name).lower()
    s = re.sub(r"[^a-z0-9åäöæø]+", " ", s).strip()
    # the feed writes "Intrum" for the universe's "Intrum AB (publ)": a legal
    # form at the end is not part of the name
    return re.sub(r"\s+(ab|asa|a s|oyj|plc|ltd|inc|sa|nv|se)$", "", s).strip()


def feed_issuer(ticker: str, name: str):
    """The Nordic feed's issuer for a Stockholm name: the stored entry where
    there is one, else the ONE candidate whose company string equals the
    universe name once '(publ)' and punctuation are taken out, on a
    Stockholm market. `nordic.resolve` lets the owner pick because the
    strings can differ ("PANDORA" / "Pandora A/S"); here nothing is written
    to config -- an exact match is used for the shadow class and named on
    the row, and no match leaves the name `unread`. Cached per ticker."""
    from . import nordic as N
    try:
        return N.issuer_for(ticker), "config"
    except N.NotMapped:        # looked up below
        pass
    except Exception as lost:  # noqa: BLE001 -- a broken file does not stop the scan
        swallowed("the configured issuer", lost, of=ticker)
    cache = json.loads(MATCH_CACHE.read_text()) if MATCH_CACHE.exists() else {}
    hit = cache.get(ticker)
    if hit is None:
        search = name.replace("(publ)", "").replace("(publ.)", "").strip()
        cands = [c for c in N.resolve(ticker, search)
                 if _norm(c.company) == _norm(name) and "Stockholm" in c.market]
        hit = {"market": cands[0].market, "company": cands[0].company} if len(cands) == 1 else {}
        cache[ticker] = hit
        MATCH_CACHE.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_text(MATCH_CACHE, json.dumps(cache, indent=1, ensure_ascii=False))
    if not hit:
        return None, "no exact match on the feed"
    return N.Issuer(ticker=ticker, market=hit["market"], company=hit["company"]), \
        f"auto: '{hit['company']}' ({hit['market']})"


def is_report_or_warning(release) -> bool:
    return release.is_report_category or any(w in release.headline.lower() for w in NORDIC_WARNING_WORDS)


def nordic_class(ticker: str, since: date, until: date, name: str = "") -> tuple[str, list, str]:
    from . import nordic as N
    issuer, how = feed_issuer(ticker, name or ticker)
    if issuer is None:
        return "unread", [], how
    releases, _ = N.fetch_releases(issuer, limit=40)
    rels = [r for r in releases
            if since.isoformat() < r.released_date <= until.isoformat()]
    own = [f"{r.released_date} {r.category}: {r.headline}" for r in rels]
    if any(is_report_or_warning(r) for r in rels):
        return "B-report", own, how
    return ("own-other" if rels else "no-news"), own, how


#: under this share of the names priced within the week the page has not looked
#: at the market. In the forty nights to 2026-12-22 every name had a price, and
#: 8 of 819 an old one
ENOUGH_READ = 0.90


def too_few_read(counts: dict) -> str | None:
    """What the page says instead of "nothing to look at" when the vendor had
    no prices, or old ones: 829 names were called delisted (2026-12-23)."""
    names, unread = counts["names"], counts["no_prices"] + len(counts.get("gone") or ())
    behind = counts.get("behind", 0)
    if not names or 1 - (unread + behind) / names >= ENOUGH_READ:
        return None
    if behind > unread:
        return (f"KURSERNA ÄR INTE DAGENS för {behind} av {names} bolag: de slutar {counts['behind_to']} eller tidigare. "
                "Fall bland dem är från den dagen, inte från i kväll")
    return (f"KURSERNA SAKNAS: bara {names - unread} av {names} bolag hade en kurs från den senaste veckan. "
            "Kvällens lista säger inget om resten")


def unread_filings(flags: list[Flag]) -> str | None:
    """The falls whose own releases could not be read: a report may explain
    every one of them, and the page asked the owner to judge them as unexplained."""
    lost = [f for f in flags if f.kind in ("drop", "early") and f.mclass == "unread" and f.own[:1]
            and f.own[0].startswith(READ_FAILED)]
    if not lost:
        return None
    return (f"BESKEDEN GICK INTE ATT LÄSA för {', '.join(f.ticker for f in lost)} "
            f"({lost[0].own[0].removeprefix(READ_FAILED)[:90]}): fallet kan ha en egen förklaring")


# --- the run -------------------------------------------------------------------

def scan(asof: date, limit: int | None = None, workers: int = 4) -> tuple[list[Flag], dict]:
    from .queue import sessions_old
    names = universe()[:limit] if limit else universe()
    indexes = {ix: _history(ix) for ix in {n[3] for n in names}}
    idx_close = {k: (v["Close"].astype(float) if v is not None else None) for k, v in indexes.items()}
    with ThreadPoolExecutor(workers) as pool:
        frames = list(pool.map(lambda n: _history(n[0]), names))
    flags, counts = [], {"names": len(names), "no_prices": 0, "too_small": 0, "short": 0, "gone": [], "days": {}, "behind": 0}
    for (ticker, name, market, ix), frame in zip(names, frames):
        if frame is None or idx_close[ix] is None:
            counts["no_prices"] += 1
            continue
        closes = frame["Close"].dropna().index
        last = closes[closes <= pd.Timestamp(asof)][-1:]
        if len(last) and (asof - last[0].date()).days > GONE_DAYS:
            counts["gone"].append(ticker)
            continue
        if len(last):
            day = last[0].date().isoformat()
            counts["days"][day] = counts["days"].get(day, 0) + 1
            if sessions_old(ticker, day, asof) > 0:
                counts["behind"] += 1
                counts["behind_to"] = max(day, counts.get("behind_to", ""))
        got = moves(frame, idx_close[ix], asof)
        if got is None:
            counts["short"] += 1
            continue
        day, r5, r1, turnover = got
        kind = ("drop" if r5 <= DROP else "early" if r1 <= EARLY else
                "rise" if r5 >= RISE else "")
        if not kind:
            continue
        if not turnover >= MIN_TURNOVER:
            counts["too_small"] += 1
            continue
        f = Flag(ticker, name, market, kind, day.isoformat(), r5, r1, turnover,
                 close=float(frame["Close"].loc[pd.Timestamp(day)]))
        f.series_note = series_note(frame, day)
        flags.append(f)
    _classify(flags)
    for f in flags:
        if f.series_note and not f.mclass.startswith("B-"):
            f.mclass = "series"
        if f.kind != "rise" and f.mclass in ("no-news", "own-other", "unread"):
            f.report_soon = next_report(f.ticker, date.fromisoformat(f.close_date))
            if f.report_soon:
                f.mclass = "B-pre-report"
    deepen(flags)
    return flags, counts


def _classify(flags: list[Flag]) -> None:
    ciks = None
    for f in flags:
        until = date.fromisoformat(f.close_date)
        since = until - timedelta(days=8)        # five trading days, with a weekend
        try:
            if f.market == "US":
                ciks = ciks if ciks is not None else sec_ciks()
                cik = ciks.get(f.ticker.replace("-", ".").upper()) or ciks.get(f.ticker.upper())
                if cik is None:
                    f.mclass, f.own = "unread", ["not in SEC's ticker list: read by hand"]
                    continue
                own = sec_filings(cik, since, until)
                f.mclass, f.own = sec_class(own), [f"{d} {form} {it}".strip() for d, form, it in own]
            else:
                f.mclass, f.own, f.feed_match = nordic_class(f.ticker, since, until, f.name)
        except Exception as exc:  # noqa: BLE001 -- the flag stands, unread
            f.mclass, f.own = "unread", [f"{READ_FAILED}{type(exc).__name__}: {exc}"[:200]]


# --- the deep read: why it fell, and what the method says it is worth ------------
#
# Owner 2026-10-30: read the news, read the reports, and say whether the
# price is under the base fv by the Warren method. Done for every fall the
# sorting kept (`worth_a_look`). The fv is the backtest's rules on the SEC
# tags (M1-M8), not a strike: no hand legs, no events ledger, no growth view.
# It decides what reaches the owner's phone; a buy still needs the session's
# fine class and a real strike (design §2, §4).

#: design §4: buy at or under 0.80 x fv
BUY_LINE = 0.80
FACTS_DIR = OUT_DIR / "companyfacts"
ITEM_WORDS = {"1.01": "avtal", "1.02": "avtal sagt upp", "1.03": "konkurs", "1.04": "gruvsäkerhet",
              "1.05": "dataintrång", "2.01": "förvärv/avyttring klar", "2.02": "rapport", "2.03": "ny skuld",
              "2.04": "skuld förfaller i förtid", "2.05": "omstrukturering", "2.06": "nedskrivning",
              "3.01": "börsnotering", "3.02": "nya aktier", "3.03": "aktieägarnas rättigheter",
              "4.01": "revisor byts", "4.02": "räkenskaper gäller inte", "5.01": "ny kontrollägare",
              "5.02": "VD/CFO/styrelse", "5.03": "bolagsordning", "5.05": "uppförandekod",
              "5.07": "stämma", "5.08": "nominering", "7.01": "presentation (Reg FD)",
              "8.01": "övrigt besked", "9.01": "bilagor"}
#: where a fall is worth the owner's phone: under fv, or the machine could
#: not say (then only a person can)
NOTIFY_VERDICTS = ("under-buy-line", "under-fv", "no-fv")
VERDICT_WORDS = {"under-buy-line": "UNDER KÖPGRÄNS (0,80 × fv)", "under-fv": "under fv",
                 "over-fv": "över fv", "quality-fails": "faller på Q1-Q4",
                 "hard-kill": "hårt stopp (§4.2)", "no-fv": "inget maskin-fv"}


def headlines(name: str, until: date, n: int = 6, market: str = "US", ticker: str = "") -> list[str]:
    """The newest headlines naming the company in the week to ``until``."""
    from .headlines import asked, names_company, search
    # the bare name is a word too often (HP: horsepower); ask for the market's news
    found = search(f'{asked(name, ticker)} (stock OR shares OR aktie OR aktien) when:7d',
                   nordic=market == "Stockholm", until=until)
    return [f"{d.isoformat()} {t}" for d, t in found if names_company(t, name, ticker)][:n]


def items_in_words(own: list[str]) -> list[str]:
    """'2026-10-28 8-K 5.02,9.01' -> '2026-10-28 8-K: VD/CFO/styrelse'."""
    out = []
    for line in own:
        parts = line.split(" ", 2)
        if len(parts) == 3 and parts[1].startswith("8-K"):
            words = [ITEM_WORDS.get(i.strip(), i.strip()) for i in parts[2].split(",")
                     if i.strip() != "9.01"]
            out.append(f"{parts[0]} {parts[1]}: {', '.join(words)}")
        else:
            out.append(line)
    return out


def company_facts(cik: int) -> tuple[dict, int | None]:
    """SEC companyfacts and the SIC code, cached for the day."""
    gz = FACTS_DIR / f"CIK{cik:010d}.json.gz"
    if not gz.exists() or date.fromtimestamp(gz.stat().st_mtime) < date.today():
        gz.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_bytes(gz, gzip.compress(_sec_get(
            f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")))
    sub = json.loads(_sec_get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))
    sic = int(sub["sic"]) if str(sub.get("sic") or "").isdigit() else None
    return json.loads(gzip.decompress(gz.read_bytes())), sic


#: SIC codes whose balance sheet the machine cannot net: a bank's deposits and
#: loans, an insurer's investments held against its claims reserves and
#: statutory capital. ELV 2026-11-16: 36.9bn of cash and securities read as
#: net cash of 4.8bn (1.25x), while 18.0bn of claims payable stand against
#: them -- 0.93-1.17x read as an insurer. CNC alike.
BALANCE_SHEET_UNREADABLE_SIC = ((6000, 6099, "bank"), (6300, 6399, "insurer"))


def unreadable_kind(sic) -> str | None:
    try:
        code = int(sic)
    except (TypeError, ValueError):
        return None
    return next((kind for lo, hi, kind in BALANCE_SHEET_UNREADABLE_SIC if lo <= code <= hi), None)


def machine_value(ticker: str, cik: int, asof: date, price: float) -> dict:
    from tools.backtest import method as ME     # the repo root is the working directory
    facts, sic = company_facts(cik)
    kind = unreadable_kind(sic)
    if kind:
        return {"status": f"{kind}: SIC {sic}, net debt not machine-readable -- "
                          "its investments back deposits, claims and capital, not free cash",
                "kills": []}
    row = ME.with_price(ME.evaluate(facts, asof, ticker=ticker, cik=cik, sic=sic),
                        price, None)
    keep = ("status", "fv_base", "fv_bear", "g_base", "growth_source", "cyclical",
            "net_debt", "quality", "fv_over_price", "notes")
    out = {k: row.get(k) for k in keep}
    out["kills"] = [k["rule"] for k in row.get("kills") or [] if k["state"] == "FAIL"]
    if out["status"] == "ok" and out["fv_base"] and out["fv_base"] > price > 0:
        to_todays_share(ticker, out, row, facts, asof)
    return out


def to_todays_share(ticker: str, out: dict, row: dict, facts: dict, asof: date) -> None:
    """`per_share_of_today` on a machine value, from the evaluated `row`."""
    from tools.backtest import method as ME
    year = row["fcf_years"][-1]["year"]
    accounts = date.fromisoformat(ME.year_end_of(facts, year) or f"{year}-12-31")
    per_share_of_today(ticker, out, counted_on(facts, row["shares_filed"], asof), accounts, asof)


def counted_on(facts: dict, filed: str, asof: date) -> date:
    """The day whose shares the count is in: the newest filing's, on the cover
    or in the quarter's average (which a filer restates for a split before it
    files; the average itself carries only the day its quarter ended)."""
    days = [r["filed"] for tag, block in (("us-gaap", "WeightedAverageNumberOfDilutedSharesOutstanding"),
                                          ("dei", "EntityCommonStockSharesOutstanding"))
            for r in facts.get("facts", {}).get(tag, {}).get(block, {}).get("units", {}).get("shares", [])
            if r["filed"] <= asof.isoformat()]
    return date.fromisoformat(max([filed, *days]))


#: a spin-off that took more than this of the share's value leaves accounts of
#: another company; a smaller one is said beside the value
SPUN_OFF = 0.10


def per_share_of_today(ticker: str, m: dict, counted: date, accounts: date, asof: date) -> None:
    """The machine divides by the shares of the last filing (`counted`) what
    the last year's `accounts` earned; the price is of today's share in today's
    company. Asked only where the value stands over the price: that is the way
    a 2:1 split and a spin-off lie, and the way that costs. A reverse split
    since the last filing therefore still reads low."""
    from . import splits as SP
    try:
        known = [s for s in SP.recent(ticker) if s[0] <= asof]
    except Exception as lost:  # noqa: BLE001 -- the value stands and says it was not checked
        swallowed("a share split since the last filing", lost, of=ticker)
        m["notes"] = [*(m.get("notes") or []), "a share split since the last filing could not be looked for"]
        return
    left = [s for s in known if s[0] > accounts and not SP.is_division(s[1])]
    gone = 1 - 1 / SP.factor(left)
    if left and not 0 < gone <= SPUN_OFF:
        m["status"] = (f"part of the company left after the accounts of {accounts.isoformat()} "
                       f"({SP.words(left)}): they are of another company than the price")
        return
    if left:
        m["notes"] = [*(m.get("notes") or []), f"{SP.words(left)}: part of the company, about {gone:.0%} by the "
                                               f"price, left after the accounts of {accounts.isoformat()}"]
    since = [s for s in known if s[0] > counted and SP.is_division(s[1])]
    if not since:
        return
    k = SP.factor(since)
    for name in ("fv_base", "fv_bear", "fv_bull"):
        if m.get(name) is not None:
            m[name] /= k
    if m.get("fv_over_price"):
        m["fv_over_price"] /= k
    m["notes"] = [*(m.get("notes") or []), f"split {SP.words(since)}, after the share count of "
                                           f"{counted.isoformat()}: the value is per share of today"]


#: an fv this many times the price is a share count or a series that does not
#: match the price (CTVA 2026-10-29: fv 50.72 at 11.47 after the Vylor
#: spin-off), not a bargain -- a person reads it
ABSURD_FV_OVER_PRICE = 3.0


def verdict(m: dict, price: float) -> str:
    if not m or m.get("status") != "ok" or not m.get("fv_base"):
        return "no-fv"
    if m.get("kills"):
        return "hard-kill"
    if any(v is False for v in m.get("quality", {}).values()):      # not tested is not failed
        return "quality-fails"
    if price > 0 and m["fv_base"] / price > ABSURD_FV_OVER_PRICE:
        m["status"] = (f"fv {m['fv_base']:.2f} is over {ABSURD_FV_OVER_PRICE:.0f}x the price: "
                       "read the series and the share count")
        return "no-fv"
    if price <= BUY_LINE * m["fv_base"]:
        return "under-buy-line"
    return "under-fv" if price < m["fv_base"] else "over-fv"


def deepen(flags: list[Flag]) -> None:
    ciks = None
    for f in worth_a_look(flags):
        close_day = date.fromisoformat(f.close_date)
        try:
            f.headlines = headlines(f.name, close_day, market=f.market, ticker=f.ticker)
        except Exception as exc:  # noqa: BLE001 -- the read goes on without them
            f.no_headlines = f"nyheterna kunde inte läsas: {type(exc).__name__} {getattr(exc, 'code', '')}".rstrip()
        if f.market != "US":
            f.machine = {"status": "no machine fv outside SEC filers: strike by hand"}
        else:
            try:
                ciks = ciks if ciks is not None else sec_ciks()
                cik = ciks.get(f.ticker.replace("-", ".").upper()) or ciks.get(f.ticker.upper())
                f.machine = (machine_value(f.ticker, cik, close_day, f.close) if cik
                             else {"status": "not in SEC's ticker list"})
            except Exception as exc:  # noqa: BLE001
                f.machine = {"status": f"{type(exc).__name__}: {exc}"[:200]}
        f.verdict = verdict(f.machine, f.close)


def deep_lines(f: Flag) -> list[str]:
    """The morning paper's paragraph on one fall."""
    m = f.machine
    L = [f"### {f.ticker} {f.name[:40]} -- {verdict_words(f)}", "",
         f"{f.move_5d * 100:+.1f} % på 5 dagar mot index ({f.move_1d * 100:+.1f} % sista dagen), "
         f"stängning {f.close:.2f}, klass {f.mclass}."]
    if m.get("fv_base") and f.verdict != "no-fv":
        from .screenvalue import quality_words, reservations
        L += ["", f"Maskin-fv {m['fv_base']:.2f} (bear {m['fv_bear']:.2f}), köpgräns "
              f"{BUY_LINE * m['fv_base']:.2f}; tillväxt {m['g_base'] * 100:.1f} % "
              f"({m['growth_source']}){', cyklisk' if m.get('cyclical') else ''}. "
              f"Q1-Q4: {quality_words(m.get('quality')) or '–'}. "
              f"Hårda stopp: {', '.join(m['kills']) or 'inga'}."]
        if against := reservations(m.get("notes"), swedish=True):
            L += ["", "Maskinens förbehåll: " + "; ".join(against) + "."]
    else:
        L += ["", f"Inget maskin-fv: {m.get('status') or '–'}."]
    if f.own:
        L += ["", "Egna besked: " + "; ".join(items_in_words(f.own))]
    if f.headlines:
        L += ["", "Nyheter:"] + [f"- {h}" for h in f.headlines]
    else:
        L += ["", f"Nyheter: {f.no_headlines or 'ingen rubrik den veckan nämner bolaget'}."]
    return L + [""]


SORTED_AWAY = {"B-report": "rapport i fönstret", "B-pre-report": "rapport inom 10 dagar",
               "B-other": "bokföring, revisor eller VD/CFO"}


def today(flags: list[Flag], blind: str | None = None) -> list[str]:
    """The morning-paper summary: what to read, what was sorted away and why."""
    look = sorted(worth_a_look(flags), key=lambda f: f.move_5d)
    falls = [f for f in flags if f.kind in ("drop", "early")]
    L = ["## I dag", ""] + [x for said in (blind, unread_filings(flags)) if said for x in (f"**{said}.**", "")]
    if look:
        hot = [f for f in look if f.verdict in NOTIFY_VERDICTS]
        L.append(f"**{len(hot)} av {len(look)} under maskin-fv eller utan fv** -- be sessionen "
                 "klassa dem:" if hot else
                 f"**{len(look)} fall utan egen förklaring, men inget under maskin-fv.**")
        L += [f"- **{f.ticker}** {f.name[:40]}: {f.move_5d * 100:+.1f} % på 5 dagar "
              f"({f.move_1d * 100:+.1f} % i går), {f.mclass} -- "
              f"{verdict_words(f)}" + _fv_note(f) for f in look]
    elif falls:
        L.append("**Inget att titta på.** Varje fall hade en egen förklaring i bolagets besked.")
    elif not blind:
        L.append("**Inget att titta på.** Inget bolag föll 10 % på fem dagar eller 5 % på en dag.")
    away = {}
    for f in falls:
        if f.mclass in SORTED_AWAY:
            away.setdefault(SORTED_AWAY[f.mclass], []).append(f.ticker)
    if away:
        L += ["", "Bortsorterat:"]
        L += [f"- {why}: {', '.join(t)}" for why, t in away.items()]
    rises = sorted((f for f in flags if f.kind == "rise"), key=lambda f: -f.move_5d)[:5]
    if rises:
        L += ["", "Störst upp (bara för kännedom): " + ", ".join(
            f"{f.ticker} {f.move_5d * 100:+.0f} %" for f in rises)]
    return L + [""]


def our_value(ticker: str) -> tuple[float, str, str] | None:
    """(base, kind, status) where we have valued the name ourselves: a
    strike or a rough by hand, off the queue. That is the figure that
    counts, not the machine's (PHM 2026-12-21: the machine 178.09, our own
    77.00, at 112.00, and the phone said UNDER KÖPGRÄNS)."""
    from .queue import load_queue
    try:
        for r in load_queue():
            if r.ticker == ticker and r.kind in ("strike", "rough") and r.base and not r.void:
                return r.base, r.kind, r.status or ""
    except Exception as lost:  # noqa: BLE001 -- a help beside the machine's figure, never a stop
        swallowed("our own value from the queue", lost, of=ticker)
        return None
    return None


def verdict_words(f: Flag) -> str:
    """The machine's verdict, and ours first where we have one that says no:
    the phone kept PulteGroup back while the page went on shouting UNDER
    KÖPGRÄNS at 112.00 against our own 77.00 (2026-12-23)."""
    said, ours = VERDICT_WORDS.get(f.verdict, f.verdict or "–"), our_value(f.ticker)
    if ours and f.close > ours[0] and f.verdict in NOTIFY_VERDICTS:
        return "över VÅR base" + ("" if f.verdict == "no-fv" else f" (bara maskinen: {said.lower()})")
    return said


def _fv_note(f: Flag) -> str:
    fv = (f.machine or {}).get("fv_base")
    ours = our_value(f.ticker)
    parts = [f"kurs {f.close:.2f}"] if fv or ours else []
    if fv:
        parts.append(f"{'maskin-' if ours else ''}fv {fv:.2f}")
    if ours:
        parts.append(f"VÅR base {ours[0]:.2f}, {'full' if ours[1] == 'strike' else 'grov'}"
                     + (f", {ours[2]}" if ours[2] else ""))
    return f" ({', '.join(parts)})" if parts else ""


def render(asof: date, flags: list[Flag], counts: dict) -> str:
    look = sorted(worth_a_look(flags), key=lambda f: f.move_5d)
    deep = (["## Varför det föll och vad det är värt", "",
             "Maskin-fv: metodens regler på SEC-taggarna (M1-M8, backtestets räknare) -- inga "
             "handben, ingen händelselogg, ingen tillväxtsyn. Ett köp kräver sessionens klass "
             "och en riktig strike.", ""] + [x for f in look for x in deep_lines(f)]
            if look else [])
    blind, gone = too_few_read(counts), counts.get("gone")
    days = sorted((counts.get("days") or {}).items(), reverse=True)
    L = [f"# Nyhetsfall {asof.isoformat()} -- SKUGGLÄGE", ""] + today(flags, blind) + deep + [
         "## Detaljer", "",
         f"{counts['names']} namn lästa; utan kurs {counts['no_prices']}, för kort serie "
         f"{counts['short']}, flaggade men för små {counts['too_small']}."
         + (f" Senaste kurs: {', '.join(f'{d} ({n})' for d, n in days)}." if days else "")
         + (f" Ingen ny kurs på en vecka{'' if blind else ', uppköpta eller avnoterade'} ({len(gone)}): "
            f"{', '.join(gone[:40])}{' ...' if len(gone) > 40 else ''}." if gone else "")
         + f" Namnlistorna är från {', '.join(universe_dates())}: bolag som kommit med senare läses inte.", "",
         "Klass B är ett hårt nej i spåret (B-pre-report: rapport inom "
         f"{PRE_REPORT_DAYS} dagar). `series`: split eller avknoppning i fönstret -- läs "
         "serien först. Övriga går till sessionen för den fina klassen (design §2) "
         "innan något fv tittas på.", ""]
    for kind, title in (("drop", "Fall ≥ 10 % på 5 dagar (köpregeln)"),
                        ("early", "Tidig flagga: ≥ 5 % på en dag"),
                        ("rise", "Uppgång ≥ 10 % (loggas bara)")):
        rows = [f for f in flags if f.kind == kind]
        L += [f"### {title} -- {len(rows)}", ""]
        if not rows:
            L += ["Inga.", ""]
            continue
        L += ["| Ticker | Bolag | Marknad | 5 d | 1 d | Klass | Egna besked i fönstret | Övrigt |",
              "|---|---|---|---:|---:|---|---|---|"]
        for f in sorted(rows, key=lambda f: f.move_5d):
            L.append(f"| {f.ticker} | {f.name[:30]} | {f.market} | {f.move_5d * 100:+.1f} | "
                     f"{f.move_1d * 100:+.1f} | {f.mclass} | {'; '.join(f.own)[:160] or '–'} | "
                     + "; ".join(x for x in (f.report_soon and f"rapport {f.report_soon}",
                                             f.series_note, f.feed_match) if x) + " |")
        L.append("")
    return "\n".join(L)


#: the classes a person should look at; everything else is sorted away
LOOK_AT = ("no-news", "own-other", "series", "unread")


def worth_a_look(flags: list[Flag]) -> list[Flag]:
    return [f for f in flags if f.kind in ("drop", "early") and f.mclass in LOOK_AT]


#: a headline that speaks of a fall or of what makes one; the newest is as
#: often a page on tokenized stock or an officer's tax sale
OF_A_FALL = re.compile(r"\b(why|falls?|fell|falling|drops?|dropped|sinks?|sinking|plunge[sd]?|tumbl\w+|slid\w*|slump\w*|"
                       r"cuts?|lowers?|miss(es|ed)?|warn\w*|downgrade[sd]?|probe|recall|lawsuit|breach|resigns?|"
                       r"varför|faller|föll|rasar|rasade|sänker|sänkt|varnar|störtdyker|backar|tynger|avgår)\b", re.I)


def reason(f: Flag) -> str:
    """The one line the phone has room for: a headline on the fall, else what
    the company itself filed, else the newest headline, else why there is none."""
    of_it = [h for h in f.headlines if OF_A_FALL.search(h)]
    own = [x for x in f.own[:1] if not x.startswith(READ_FAILED)]
    return (of_it[:1] or items_in_words(own) or f.headlines[:1] or [f.series_note or f.no_headlines])[0]


def notify_lines(asof: date, flags: list[Flag]) -> list[str]:
    out = []
    for f in sorted(worth_a_look(flags), key=lambda f: f.move_5d):
        if f.verdict not in NOTIFY_VERDICTS:
            continue
        ours = our_value(f.ticker)
        if ours and f.close > ours[0]:
            continue                    # over our own value: in the report, not on the phone
        why = reason(f)
        out.append(f"{f.ticker} {f.name[:28]}: {f.move_5d * 100:+.1f}% 5d -- "
                   f"{VERDICT_WORDS[f.verdict]}{_fv_note(f)}" + (f" -- {why[:90]}" if why else ""))
    if out:
        out.append(f"reports/NEWSDROP-{asof.isoformat()}.md -- be sessionen klassa")
    return out


def log_night(path: Path, asof: date, flags: list[Flag]) -> None:
    """The shadow log the track is judged on: each fall once a night, as the
    night's last run read it. The first day, 2026-10-29, was run four times and
    stood four times in it. A fall a later run did not find stands as it was."""
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else ():
        try:
            row = json.loads(line)
            rows[row["logged"], row["ticker"], row["kind"]] = line
        except (ValueError, KeyError) as lost:       # half a line of a run that died: kept, never in the way
            swallowed("a line of the shadow log", lost)
            rows[line] = line
    for f in flags:
        rows[asof.isoformat(), f.ticker, f.kind] = json.dumps({"logged": asof.isoformat(), **asdict(f)})
    atomic.write_text(path, "".join(f"{line}\n" for line in rows.values()))


def run_newsdrop(*, asof: date, limit: int | None = None, notify: bool = True,
                 out_dir: Path = OUT_DIR,
                 reports_dir: Path | None = REPORTS_DIR) -> tuple[int, str]:
    flags, counts = scan(asof, limit=limit)
    if limit:                 # a trial of a few names wrote over the night's page
        return 0, "\n".join([render(asof, flags, counts), *unread()])
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {"asof": asof.isoformat(), "counts": counts, "flags": [asdict(f) for f in flags]}
    atomic.write_text(out_dir / f"{asof.isoformat()}.json", json.dumps(payload, indent=1))
    text = "\n".join([render(asof, flags, counts), *unread()])
    atomic.write_text(out_dir / f"NEWSDROP-{asof.isoformat()}.md", text + "\n")
    if reports_dir is not None:
        reports_dir.mkdir(parents=True, exist_ok=True)
        atomic.write_text(reports_dir / f"NEWSDROP-{asof.isoformat()}.md", text + "\n")
    log_night(out_dir / "log.jsonl", asof, flags)
    if notify:
        from .notify import failed
        from .watch import post_ntfy
        lines = notify_lines(asof, flags)
        title = f"vss newsdrop: {len(lines) - 1} under fv" if lines else "vss newsdrop"
        lines = [said for said in (too_few_read(counts), unread_filings(flags)) if said] + lines
        sent = post_ntfy(lines, title=title if lines else None)
        text += f"\n\nntfy: {sent}"
        return int(failed(sent)), text
    return 0, text
