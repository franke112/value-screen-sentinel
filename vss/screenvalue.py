"""The weekly screen's value pass: every ranked SEC filer valued by the machine
and listed cheapest against its base first (owner, 2026-11-15).

WHY THIS EXISTS. Since E167 (2026-11-09) the screener's order is a seeded
draw: none of the three ordering keys tried (E43, fv/price, Q1-Q4) sorted in
both markets. A top 10 of a draw names nothing, so the change pointer on it
("PLTR jumped into the top 10") reported a lottery. The Nordic screen,
decided by the session 2026-11-09, keeps the method's own buy line
(fv/price) as its order, without claiming that it is a proven selection.
This module does the same for the weekly screen. The owner, 2026-11-15:
"ja kör bygg det".

WHAT THE VALUE IS. The machine fv: the method's rules on SEC companyfacts
(`tools/backtest/method.evaluate`, the backtest's own counter, the same call
the news-drop track makes). It has no hand legs, no event log and no growth
view. It is a screen, never a value to buy on: a buy needs a real strike.
Q1-Q4 are printed as information (E168). The bar is the sift's 1.18 (price
at most ~85 % of base), the one the master list uses.

EUROPE, since 2026-12-21: a London, Paris, Frankfurt, Zurich, Amsterdam,
Milan, Madrid, Warsaw, Brussels, Lisbon, Dublin or Vienna listing is valued by
the same engine on Yahoo's statements (`vss/yahoofacts.py`), and its row says
so. The Nordic lists have a screen of their own (`tools/nordic_screen.py`).

It reads SEC and writes one CSV beside the ranking. It never writes the
watchlist (E93), and it moves no rank.
"""

from __future__ import annotations

import csv
import logging
from dataclasses import asdict, dataclass, fields
from datetime import date
from pathlib import Path
from typing import Callable, Mapping, Sequence

from . import atomic

log = logging.getLogger(__name__)

#: The sift's bar, as in `tools/master_list.BAR` (a test holds the two equal).
BAR = 1.18

#: An fv this many times the price is a share count or a series that does not
#: match the price, not a bargain (`vss.newsdrop.ABSURD_FV_OVER_PRICE`).
ABSURD = 3.0

#: Rows printed under the bar, so the owner sees what is just short of it.
NEAR_N = 10

VALUES_FILE = "values.csv"

#: The machine's note when it read the debt at an earlier balance sheet than
#: the newest (TMUS: the 10-K's, its 10-Qs tag debt in their own elements).
#: Since 2026-11-15 a name whose debt cannot carry its interest is not
#: valued at all (AKAM and TMUS read as 1.44x and 1.76x on short-term debt
#: alone); this one is valued, and says where its debt came from.
DEBT_EARLIER = "the newest end that tags long-term debt"

#: What the machine says against its own figure: (words of its note, in the
#: weekly table, on the news-drop page). Until 2026-12-23 the notes stood in
#: values.csv alone, cut at 300 characters, and the table showed the figure bare.
RESERVATIONS = (
    ("operations sold since brought in", "cash flow still holds operations since sold",
     "kassaflödet innehåller verksamhet som sålts sedan dess"),
    ("operations sold since may still stand", "cash flow may still hold operations since sold",
     "kassaflödet kan innehålla verksamhet som sålts sedan dess"),
    ("lends to its customers", "lends to its customers: reads LOW", "lånar ut till sina kunder: värdet läses LÅGT"),
    ("interest paid is not tagged", "interest paid not tagged: reads LOW",
     "betald ränta saknas i siffrorna: värdet läses LÅGT"),
    ("no interest income is tagged", "interest income not tagged beside much cash: may read HIGH",
     "ränteintäkt på stor kassa saknas: värdet kan läsas HÖGT"),
    ("stock compensation is not tagged", "stock compensation not tagged: may read HIGH",
     "aktieersättning saknas i siffrorna: värdet kan läsas HÖGT"),
    ("debt read as short-term only", "no long-term debt tagged: only the short-term is counted",
     "ingen långfristig skuld finns i siffrorna: bara den kortfristiga är räknad"),
    ("the value is per share of today", "split since the last filing: divided to today's share",
     "aktien delad sedan senaste rapporten: värdet är omräknat till dagens aktie"),
    ("left after the accounts of", "part of the company spun off since the accounts: may read HIGH",
     "en del av bolaget är avknoppad sedan bokslutet: värdet kan läsas HÖGT"),
    ("could not be looked for", "a split since the last filing could not be looked for",
     "det gick inte att se om aktien delats sedan senaste rapporten"),
)


def reservations(notes, *, swedish: bool = False) -> list[str]:
    said = notes if isinstance(notes, str) else "; ".join(str(n) for n in notes or ())
    # the table says the older balance sheet with its date, in `_row_line`
    older = ["skulden är läst i en äldre balansräkning"] if swedish and DEBT_EARLIER in said else []
    return older + [(sv if swedish else en) for words, en, sv in RESERVATIONS if words in said]

STATUS_OK = "ok"


@dataclass
class Valued:
    """One ranked name and what the machine made of it."""

    ticker: str
    price: float | None = None
    currency: str | None = None
    fv_base: float | None = None
    fv_bear: float | None = None
    ratio: float | None = None
    quality: str = ""           # "Q1✓ Q2✗ Q3✓ Q4✓", information only (E168)
    kills: str = ""             # the 4.2 kills still in force that FAIL
    cyclical: bool = False      # E143: the machine values a peak
    status: str = STATUS_OK     # "ok", or why there is no value
    notes: str = ""             # the machine's own notes, "; "-joined

    @property
    def valued(self) -> bool:
        return self.status == STATUS_OK and self.ratio is not None

    @property
    def over_bar(self) -> bool:
        return self.valued and self.ratio >= BAR


Valuer = Callable[[str, int, date, float], dict]

#: the same answer for a European listing: (ticker, as_of, price) -> dict
EuropeValuer = Callable[[str, date, float], dict]

#: How `vss/yahoofacts.py` opens its notes: the row is printed as Yahoo's.
FROM_YAHOO = "Yahoo statements"


def _default_valuer(ticker: str, cik: int, as_of: date, price: float) -> dict:
    from .newsdrop import machine_value
    return machine_value(ticker, cik, as_of, price)


def europe_valuer(frames: Mapping[str, tuple] | None = None) -> EuropeValuer:
    """Values a European listing off the statements the run fetched, and asks
    Yahoo itself for a name it did not keep."""
    from . import yahoofacts as Y
    held, rates = frames or {}, Y.Rates()

    def value(ticker: str, as_of: date, price: float) -> dict:
        info, statements = held.get(ticker) or _read(ticker)
        return Y.machine_value(ticker, statements, info, as_of=as_of, price=price, rate=rates)

    def _read(ticker: str) -> tuple:
        from .fundamentals import default_reader
        info, statements, _ = default_reader(ticker)
        return info, statements

    return value


def quality_words(quality: Mapping | None) -> str:
    """`Q1✓ Q2✗ Q3✓ Q4?`: a test nobody could make is a question mark. Until
    2026-12-23 it was printed as a failed one."""
    return " ".join(f"{k}{'✓' if v is True else '✗' if v is False else '?'}" for k, v in (quality or {}).items())


def value_one(ticker: str, price: float | None, currency: str | None, *,
              as_of: date, ciks: Mapping[str, int],
              valuer: Valuer = _default_valuer,
              europe: EuropeValuer | None = None) -> Valued:
    """The machine's value for one ranked name. Never raises: a name that
    cannot be valued says why, and the run goes on."""
    row = Valued(ticker=ticker, price=price, currency=currency)
    if not price or price <= 0:
        row.status = "no price"
        return row
    from .yahoofacts import COUNTRY, NORDIC
    listed = ticker.rsplit(".", 1)[-1].upper() if "." in ticker else ""
    if listed in NORDIC:
        row.status = "Nordic listing: valued in the Nordic screen, not here"
        return row
    if listed in COUNTRY and europe is not None:
        def ask():
            return europe(ticker, as_of, price)
    elif (currency or "").upper() != "USD":
        row.status = f"quoted in {currency or 'unknown'}: no SEC machine value"
        return row
    else:
        cik = ciks.get(ticker.replace("-", ".").upper()) or ciks.get(ticker.upper())
        if not cik:
            row.status = "not in SEC's ticker list"
            return row

        def ask():
            return valuer(ticker, cik, as_of, price)
    try:
        m = ask() or {}
    except Exception as exc:  # noqa: BLE001 -- one name never breaks the run
        row.status = f"{type(exc).__name__}: {exc}"[:160]
        return row
    row.quality = quality_words(m.get("quality"))
    row.kills = ", ".join(m.get("kills") or [])
    row.cyclical = bool(m.get("cyclical"))
    row.notes = "; ".join(str(n) for n in (m.get("notes") or []))
    if m.get("status") != STATUS_OK or not m.get("fv_base"):
        row.status = str(m.get("status") or "no fv")[:160]
        return row
    row.fv_base = float(m["fv_base"])
    row.fv_bear = float(m["fv_bear"]) if m.get("fv_bear") is not None else None
    if row.fv_base <= 0:
        row.status = f"machine base {row.fv_base:.2f} is not above zero"
        return row
    row.ratio = row.fv_base / price
    if row.ratio > ABSURD:
        row.status = (f"base {row.fv_base:.2f} is over {ABSURD:.0f}x the price: "
                      "read the series and the share count by hand")
    return row


def value_ranked(result, *, as_of: date, valuer: Valuer = _default_valuer,
                 ciks: Mapping[str, int] | None = None,
                 europe: EuropeValuer | None = None) -> list[Valued]:
    """Every name in the ranked section, valued where the machine can.

    The price is the settled close the ranking used, else the vendor's quote
    at the fetch. Returned in ranking order; `ordered` sorts them.
    """
    if ciks is None:
        try:
            from .newsdrop import sec_ciks
            ciks = sec_ciks()
        except Exception as exc:  # noqa: BLE001
            log.warning("SEC ticker list unavailable (%s): nothing valued", exc)
            ciks = {}
    out = []
    for ranked in result.main:
        inputs = getattr(ranked.scored, "inputs", None)
        price = (getattr(inputs, "settled_close", None)
                 or getattr(inputs, "fetch_day_price", None))
        out.append(value_one(ranked.ticker, price,
                             getattr(inputs, "quote_currency", None),
                             as_of=as_of, ciks=ciks, valuer=valuer, europe=europe))
    return out


def ordered(rows: Sequence[Valued]) -> list[Valued]:
    """Valued names, the highest base/price first; ties by ticker."""
    return sorted((r for r in rows if r.valued),
                  key=lambda r: (-r.ratio, r.ticker))


# --- the stored file, and last week's ------------------------------------


def write_values(runs_root: Path, as_of: date, rows: Sequence[Valued]) -> Path:
    path = Path(runs_root) / as_of.isoformat() / VALUES_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    names = [f.name for f in fields(Valued)]
    with atomic.opened(path) as fh:
        writer = csv.DictWriter(fh, fieldnames=names)
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))
    return path


def read_values(path: Path) -> list[Valued]:
    def num(text):
        return float(text) if text not in (None, "") else None

    out = []
    with Path(path).open(encoding="utf-8") as fh:
        for rec in csv.DictReader(fh):
            out.append(Valued(ticker=rec["ticker"], price=num(rec["price"]),
                              currency=rec["currency"] or None,
                              fv_base=num(rec["fv_base"]), fv_bear=num(rec["fv_bear"]),
                              ratio=num(rec["ratio"]), quality=rec["quality"],
                              kills=rec["kills"], cyclical=rec["cyclical"] == "True",
                              status=rec["status"], notes=rec.get("notes") or ""))
    return out


def previous_values(runs_root: Path, as_of: date) -> tuple[str | None, list[Valued]]:
    """The latest stored value pass strictly before `as_of`, or (None, [])."""
    root = Path(runs_root)
    if not root.exists():
        return None, []
    dated = []
    for child in root.iterdir():
        try:
            when = date.fromisoformat(child.name)
        except ValueError:
            continue
        if when < as_of and (child / VALUES_FILE).exists():
            dated.append(when)
    if not dated:
        return None, []
    last = max(dated)
    return last.isoformat(), read_values(root / last.isoformat() / VALUES_FILE)


def filled_back(runs_root: Path, as_of: date, was_short: Callable[[str], bool]
                ) -> tuple[str | None, list[Valued], str | None]:
    """What each name read last: the latest pass, and where that week was
    INCOMPLETE the pass before it for the names it left out or could not value,
    back to a whole week. Else the names a throttled Saturday dropped are all
    "new over the bar" the Saturday after, the phantom E93 withholds the short
    week for (2026-12-23; five of the seventeen weeks to date were short).
    Third: the day of the oldest pass read, for what has changed since."""
    latest, rows = previous_values(runs_root, as_of)
    held, day, oldest = {r.ticker: r for r in rows}, latest, latest
    while day and was_short(day):
        day, rows = previous_values(runs_root, date.fromisoformat(day))
        oldest = day or oldest
        for r in rows:
            if r.ticker not in held or not held[r.ticker].valued:
                held[r.ticker] = r
    return latest, list(held.values()), oldest


def new_over_bar(previous: Sequence[Valued], current: Sequence[Valued]) -> list[Valued]:
    """Names over the bar now that were not over it last time (absent, under
    it, or without a value). Highest base/price first."""
    before = {r.ticker for r in previous if r.over_bar}
    return [r for r in ordered(current) if r.over_bar and r.ticker not in before]


# --- the report and the message ------------------------------------------


def _ours(r: Valued, ours: Mapping[str, tuple]) -> str:
    """Our own value of the name, where the master list holds one, on the
    screen's price: the machine is not our strike (AOS 2026-11-14: machine
    114.09, struck 64.30)."""
    got = ours.get(r.ticker.upper())
    if not got or not got[0] or not r.price:
        return ""
    base, kind = got
    return f"{base:.2f} ({kind}) = {base / r.price:.2f}x"


def _row_line(i: int, r: Valued, watchlist: Mapping[str, str],
              ours: Mapping[str, tuple] | None = None) -> str:
    flags = []
    if r.notes.startswith(FROM_YAHOO):
        flags.append(r.notes.split(";")[0])
        flags += [part.split(":")[0] for part in r.notes.split("; ")
                  if part.startswith("debt read at")]
    if DEBT_EARLIER in r.notes:
        end = r.notes.split("balance sheet at ")[-1][:10]
        flags.append(f"debt read at {end}: the later filings tag it in their own elements")
    flags += reservations(r.notes)
    if r.fv_bear is not None and r.fv_bear <= 0:
        flags.append("bear at or below zero: a strike would stop here (S-B6)")
    if r.cyclical:
        flags.append("cyclical: the machine values a peak (E143)")
    if r.kills:
        flags.append(f"4.2 kill: {r.kills}")
    bear = f"{r.fv_bear:.2f}" if r.fv_bear is not None else "--"
    return (f"| {i} | `{r.ticker}` | {watchlist.get(r.ticker.upper(), '')} | "
            f"{r.price:.2f}{'' if r.currency in (None, 'USD') else ' ' + r.currency} | "
            f"{r.fv_base:.2f} | {bear} | **{r.ratio:.2f}** | "
            f"{_ours(r, ours or {})} | {r.quality or '--'} | {'; '.join(flags)} |")


_HEADER = ("| # | Ticker | Status | Price | Machine base | Bear | Base/price | "
           "Our base (kind) | Q1-Q4 (information) | Note |",
           "|---:|---|---|---:|---:|---:|---:|---|---|---|")


def _reason(status: str) -> str:
    """A not-valued reason, grouped: the figure that follows the colon is
    the name's own, not the reason."""
    if status.startswith("machine base"):
        return "machine base not above zero"
    return status.split(":")[0] if ":" in status else status


def render_section(rows: Sequence[Valued], *, previous_as_of: str | None,
                   newly: Sequence[Valued] | None,
                   withheld: str = "",
                   watchlist: Mapping[str, str] | None = None,
                   ours: Mapping[str, tuple] | None = None) -> list[str]:
    """The report's value section. `newly` is None when there is nothing to
    compare against; `withheld` says why a comparison was not made.
    `watchlist` is ticker -> status, `ours` ticker -> (our base, its kind)."""
    watchlist, ours = watchlist or {}, ours or {}
    good = ordered(rows)
    over = [r for r in good if r.over_bar]
    near = [r for r in good if not r.over_bar][:NEAR_N]
    hand = [r for r in rows if r.ratio is not None and r.ratio > ABSURD]
    no_value = [r for r in rows if not r.valued and r not in hand]

    out = [f"## CHEAPEST AGAINST THE MACHINE'S BASE -- {len(over)} at or over {BAR}", ""]
    out.append(f"{len(rows)} ranked; **{len(good)} valued by the machine** "
               f"(SEC filers on their tags, European listings on Yahoo's "
               f"statements), {len(over)} at or over {BAR} "
               f"(price at most ~85 % of base), {len(no_value) + len(hand)} not valued.")
    out.append("")
    out.append("*The machine fv is the method's rules on SEC tags (the backtest's "
               "counter, as in the news-drop track): no hand legs, no event log, "
               "no growth view. It points at names; a buy needs a real strike. "
               "Q1-Q4 are information only (E168). Where we have valued a name "
               "ourselves, our base stands beside the machine's and is the one "
               "that counts. A row marked Yahoo stands on four or five years: its "
               "growth is capped lower, so its base is usually the lower for it. "
               "The screener's own order is a draw since E167 and is not used here.*")
    out.append("")

    if withheld:
        out.append(f"**Nothing compared with last week:** {withheld}.")
        out.append("")
    elif newly is None:
        out.append("**First valued run:** nothing to compare against; from next "
                   "week, names new over the bar are listed here and sent.")
        out.append("")
    elif newly:
        out.append(f"### NEW OVER {BAR} SINCE {previous_as_of} -- {len(newly)}")
        out.append("")
        for r in newly:
            out.append(f"- `{r.ticker}` {r.ratio:.2f}x (price {r.price:.2f}, "
                       f"machine base {r.fv_base:.2f})"
                       + (f" [{watchlist[r.ticker.upper()]} on the watchlist]"
                          if r.ticker.upper() in watchlist else ""))
        out.append("")
    else:
        out.append(f"**Nothing new over {BAR} since {previous_as_of}.**")
        out.append("")

    out.append(f"### At or over {BAR} -- {len(over)}")
    out.append("")
    if over:
        out.extend(_HEADER)
        out.extend(_row_line(i, r, watchlist, ours) for i, r in enumerate(over, start=1))
    else:
        out.append("None this week.")
    out.append("")

    if near:
        out.append(f"### The next {len(near)} under {BAR}")
        out.append("")
        out.extend(_HEADER)
        out.extend(_row_line(i, r, watchlist, ours)
                   for i, r in enumerate(near, start=len(over) + 1))
        out.append("")

    if hand:
        out.append(f"### Read by hand -- base over {ABSURD:.0f}x the price ({len(hand)})")
        out.append("")
        for r in sorted(hand, key=lambda r: r.ticker):
            out.append(f"- `{r.ticker}` price {r.price:.2f}, machine base "
                       f"{r.fv_base:.2f}: a share count or a series that does not "
                       f"match the price, until read")
        out.append("")

    if no_value:
        reasons: dict[str, int] = {}
        for r in no_value:
            key = _reason(r.status)
            reasons[key] = reasons.get(key, 0) + 1
        out.append(f"<details><summary>{len(no_value)} not valued, by reason</summary>")
        out.append("")
        for reason, n in sorted(reasons.items(), key=lambda kv: (-kv[1], kv[0])):
            out.append(f"- {n} -- {reason}")
        out.append("")
        out.append("</details>")
        out.append("")
    return out


def message_lines(rows: Sequence[Valued], *, newly: Sequence[Valued] | None,
                  withheld: str = "", limit: int = 6) -> list[str]:
    """The Saturday message's value lines, short enough for a lock screen."""
    over = [r for r in ordered(rows) if r.over_bar]
    lines = [f"Valued {len(ordered(rows))}; {len(over)} over {BAR}."]
    if withheld:
        return lines
    if newly is None:
        shown = over[:limit]
        if shown:
            lines.append("First valued run. Over the bar: "
                         + ", ".join(f"{r.ticker} {r.ratio:.2f}x" for r in shown)
                         + (f" (+{len(over) - limit})" if len(over) > limit else ""))
        return lines
    if newly:
        lines.append(f"New over {BAR}: "
                     + ", ".join(f"{r.ticker} {r.ratio:.2f}x" for r in newly[:limit])
                     + (f" (+{len(newly) - limit})" if len(newly) > limit else ""))
    else:
        lines.append(f"Nothing new over {BAR}.")
    return lines
