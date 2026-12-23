"""The issuer's own multi-year history, and what E142-E145 derive from it.

`config/history/<TICKER>.yaml` carries up to ten fiscal years read from the
issuer's multi-year summaries (two annual reports) or from SEC companyfacts.
Nothing here values a company: it derives the four things the rulings take
from history and the record cannot -- the organic growth (E144), the
acquirer's return on added capital (E142), the cycle and the bear level
(E143), and the quality tests (E145) -- and states how each was formed.

A hand-read row carries the row as printed; `check` reads the PDF text and
confirms every value is in it, in order (E131's principle: the machine does
the read-back). A companyfacts row carries its tag and no quote.
"""

from __future__ import annotations

import re
import statistics
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from . import atomic, usdebt
from .manual import UNIT_SCALE

HISTORY_DIR = Path("config/history")
PDF_TEXT_CACHE = Path("data/cache/history-text")

MONEY_FIELDS = ("revenue", "operating_profit", "operating_profit_adjusted",
                "invested_capital", "goodwill", "equity", "net_debt",
                "operating_cash_flow", "capex", "acquisitions_paid",
                # the year before's sales on the basis of the year itself, where
                # the filer has restated only one of the two (`yearly_growth`)
                "revenue_year_before")
FIELDS = MONEY_FIELDS + ("organic_growth_pct", "shares")

#: E144(1): a year counts as deal-free, and its revenue growth as an
#: organic PROXY, where neither it nor the year before paid more than this
#: share of revenue for acquisitions.
PROXY_DEAL_SHARE = 0.01
#: E144(2)-(4).
GROWTH_CAP = 0.04
GROWTH_CAP_HIGH = 0.08
GROWTH_CAP_HIGH_YEARS = 7
GROWTH_FLOOR = -0.03
MIN_ORGANIC_YEARS = 5
#: E143(3).
CYCLICAL_REVENUE_FALL = 0.10
CYCLICAL_MARGIN_RATIO = 2.0
#: E145.
Q1_TANGIBLE_ROIC = 0.15
Q3_LEVERAGE = 3.0
Q3_LEVERAGE_STABLE = 4.5
Q3_STABLE_FALL = 0.15
Q2_PEAK_FALL = 0.50
#: E142(5): the bear window.
WORST_WINDOW = 5


class HistoryError(Exception):
    """A history file that cannot be read, or one whose rows do not check."""


@dataclass(frozen=True)
class Row:
    field: str
    source: str
    years: tuple[int, ...]
    values: tuple[float, ...]
    quote: str = ""
    unit: str | None = None
    tag: str = ""
    #: E147: a printed line ADDED to the same source's figure for the
    #: year (pre-tax profit plus each stated interest expense line).
    add: bool = False
    #: A printed line SUBTRACTED from the same source's figure for the year
    #: (cash out of net debt: leases + borrowings - cash). The values stay
    #: as printed, so the read-back checks them; implies `add`.
    subtract: bool = False
    #: organic growth the issuer prints as its PARTS (CTSH: "10.0% on a
    #: constant currency basis ... acquisitions contributed 320 basis
    #: points"): the figures as printed, in the quote's order, and the
    #: value they make -- constant currency less acquisitions plus disposals.
    stated: tuple[float, ...] = ()


@dataclass(frozen=True)
class History:
    ticker: str
    currency: str
    money_unit: str
    sources: dict[str, dict[str, Any]]
    rows: tuple[Row, ...]
    business: dict[str, Any] | None = None
    fiscal_year_end: str = "12-31"
    path: str = ""
    #: E141 decision on one name: revenue that passes a commodity price
    #: through (a fuel retailer) is not a measure of growth or of the
    #: cycle. The reason is written in the file; the effect is that the
    #: organic PROXY and the revenue/margin cycle tests are not run.
    revenue_pass_through: str = ""
    #: B7 (owner, 2026-11-08): the business is DECLARED cyclical, with the
    #: reason (a homebuilder). Where the history holds no downturn, the cycle
    #: cannot be normalised from it: the bear is DATA MISSING and the name
    #: gets no buy line, until the downturn years are entered by hand.
    declared_cyclical: str = ""
    #: B7(2) as amended by granskning 2026-11-09 (2.3): the ONE year whose
    #: fall is forgiven, with its NON-ECONOMIC cause written out (HRB FY2020:
    #: the filing deadline moved into the next fiscal year). Never automatic:
    #: in a 2015-2025 window a fast-repaired COVID year is the only downturn
    #: many cyclical names show, and forgiving it would take their cycle away.
    one_year_forgiven: dict = field(default_factory=dict)
    #: E148.1: owner earnings (operating cash flow less capex, WHOLE units)
    #: of up to three filed years BEFORE the window. Read only by Q2's
    #: repair clause, for the earlier best a negative first year must
    #: regain; no other test sees these years, so the window's medians,
    #: CAGRs and means are unchanged.
    owner_earnings_before_window: dict[int, float] = field(default_factory=dict)
    #: year -> field -> value in WHOLE units (money) or a whole count
    #: (shares) or a FRACTION (organic growth). Newer source wins.
    years: dict[int, dict[str, float]] = field(default_factory=dict)

    def series(self, name: str) -> dict[int, float]:
        return {y: v[name] for y, v in sorted(self.years.items()) if name in v}

    @property
    def span(self) -> tuple[int, int] | None:
        ys = sorted(self.years)
        return (ys[0], ys[-1]) if ys else None


def _scale(unit: str | None, where: str) -> float:
    if unit is None:
        return 1.0
    if unit not in UNIT_SCALE:
        raise HistoryError(f"{where}: unit {unit!r} is not one of {'|'.join(UNIT_SCALE)}")
    return UNIT_SCALE[unit]


def _source_rank(rows: list[Row]) -> dict[str, int]:
    """Newer report wins: a source ranks by the latest year it prints."""
    latest: dict[str, int] = {}
    for r in rows:
        latest[r.source] = max(latest.get(r.source, 0), max(r.years))
    return latest


def parse(raw: dict[str, Any], *, path: str = "") -> History:
    ticker = raw.get("ticker")
    if not ticker:
        raise HistoryError(f"{path}: no ticker")
    money_unit = raw.get("money_unit")
    if money_unit not in UNIT_SCALE:
        raise HistoryError(f"{path}: money_unit {money_unit!r} is not one of "
                           f"{'|'.join(UNIT_SCALE)}")
    sources = dict(raw.get("sources") or {})
    rows: list[Row] = []
    for i, r in enumerate(raw.get("rows") or ()):
        where = f"{path} row {i + 1} ({r.get('field')})"
        if r.get("field") not in FIELDS:
            raise HistoryError(f"{where}: field is not one of {', '.join(FIELDS)}")
        if r.get("source") not in sources:
            raise HistoryError(f"{where}: source {r.get('source')!r} is not in sources:")
        years = tuple(int(y) for y in r.get("years") or ())
        values = tuple(float(v) for v in r.get("values") or ())
        if not years or len(years) != len(values):
            raise HistoryError(f"{where}: {len(years)} years against {len(values)} values")
        kind = sources[r["source"]].get("kind", "pdf")
        if kind == "pdf" and not r.get("quote"):
            raise HistoryError(f"{where}: a hand-read row carries its row as printed (quote:)")
        stated: tuple[float, ...] = ()
        if r.get("organic_from"):
            o = r["organic_from"]
            cc, acq, disp = (float(o.get(k) or 0) for k in
                             ("constant_currency_pct", "acquisitions_bps", "disposals_bps"))
            made = round(cc - acq / 100 + disp / 100, 4)
            if r["field"] != "organic_growth_pct" or len(values) != 1 or abs(values[0] - made) > 1e-9:
                raise HistoryError(f"{where}: organic_from makes {made:g}, the row says {values}")
            stated = tuple(v for v in (cc, acq, disp) if v or v is cc)
        rows.append(Row(field=r["field"], source=r["source"], years=years,
                        values=values, quote=str(r.get("quote") or ""),
                        unit=r.get("unit"), tag=str(r.get("tag") or ""),
                        add=bool(r.get("add")) or bool(r.get("subtract")),
                        subtract=bool(r.get("subtract")), stated=stated))
    rank = _source_rank(rows)
    years: dict[int, dict[str, float]] = {}
    won: dict[tuple[int, str], int] = {}
    summed: dict[tuple[int, str], str] = {}
    for r in rows:
        if r.field == "organic_growth_pct":
            scale, name = 0.01, "organic_growth"
        elif r.field == "shares":
            scale, name = _scale(r.unit or "whole", f"{path} {r.field}"), "shares"
        else:
            scale, name = _scale(r.unit or money_unit, f"{path} {r.field}"), r.field
        for y, v in zip(r.years, r.values):
            v = -v if r.subtract else v
            key = (y, name)
            if key in won and won[key] > rank[r.source]:
                continue
            # Capex printed as two lines of ONE statement (property and
            # intangibles) is their sum, as is a row marked `add` (E147);
            # any other repeat replaces.
            if (key in summed and summed[key] == r.source
                    and (name in ("capex", "acquisitions_paid") or r.add)):
                years[y][name] += v * scale
                continue
            won[key] = rank[r.source]
            summed[key] = r.source
            years.setdefault(y, {})[name] = v * scale
    return History(ticker=ticker, currency=str(raw.get("currency") or ""),
                   money_unit=money_unit, sources=sources, rows=tuple(rows),
                   business=raw.get("business"),
                   fiscal_year_end=str(raw.get("fiscal_year_end") or "12-31"),
                   path=path, years=years,
                   revenue_pass_through=str(raw.get("revenue_pass_through") or ""),
                   declared_cyclical=str(raw.get("declared_cyclical") or ""),
                   one_year_forgiven={int(y): str(v) for y, v in
                                      (raw.get("one_year_forgiven") or {}).items()},
                   owner_earnings_before_window={
                       int(y): float(v) for y, v in
                       (raw.get("owner_earnings_before_window") or {}).items()})


def load(ticker: str, *, directory: Path = HISTORY_DIR) -> History | None:
    """The history file, or None where the name has none."""
    p = Path(directory) / f"{ticker}.yaml"
    if not p.exists():
        return None
    return parse(yaml.safe_load(p.read_text(encoding="utf-8")) or {}, path=str(p))


# --- the read-back -------------------------------------------------------

def _norm(text: str) -> str:
    text = (text.replace("–", "-").replace("−", "-")
            .replace("—", "-").replace(" ", " ").replace(" ", " ")
            .replace("’", "'"))
    return re.sub(r"\s+", " ", text).strip()


def pdf_text(file: str, *, cache: Path = PDF_TEXT_CACHE) -> str:
    """pdftotext -layout, whitespace collapsed; cached by file name."""
    src = Path(file)
    if not src.exists():
        raise HistoryError(f"{file}: the source file is not on disk")
    cache.mkdir(parents=True, exist_ok=True)
    out = cache / (src.name + ".txt")
    if not out.exists() or out.stat().st_mtime < src.stat().st_mtime:
        if src.suffix.lower() == ".pdf":
            subprocess.run(["pdftotext", "-layout", str(src), str(out)], check=True)
        else:
            import html as _html
            atomic.write_text(out, _html.unescape(re.sub(r"<[^>]+>", " ",
                                                 src.read_text(errors="replace"))))
    return _norm(out.read_text(errors="replace"))


def _forms(v: float) -> list[str]:
    """The ways a printed number can look."""
    a = abs(v)
    out = []
    for dec in (0, 1, 2, 3):
        if abs(round(a, dec) - a) > 1e-9:
            continue
        s = f"{a:,.{dec}f}"
        out += [s, s.replace(",", " "), s.replace(",", ""), s.replace(",", "."),
                s.replace(",", " ").replace(".", ","), s.replace(",", "").replace(".", ",")]
    seen, res = set(), []
    for s in out:
        if s not in seen:
            seen.add(s)
            res.append(s)
    return res


def _find_values(quote: str, values: tuple[float, ...]) -> str | None:
    """None where every value is in the quote in order, else what failed."""
    q = _norm(quote)
    pos = 0
    for v in values:
        best = None
        for f in _forms(v):
            pats = [re.escape(f)] if v >= 0 else [r"-\s?" + re.escape(f), r"\(\s?" + re.escape(f) + r"\s?\)"]
            for p in pats:
                m = re.compile(r"(?<![\d.,])" + p + r"(?![\d])").search(q, pos)
                if m and (best is None or m.start() < best.start()):
                    best = m
        if best is None and v == 0:
            # a nil printed as a dash
            best = re.compile(r"(?<![\d\w])-(?![\d])").search(q, pos)
        if best is None:
            return f"{v:g} not found in the quote after position {pos}"
        pos = best.end()
    return None


def check(h: History) -> list[str]:
    """Every hand-read row against its PDF. Empty is a PASS."""
    fails: list[str] = []
    texts: dict[str, str] = {}
    for r in h.rows:
        src = h.sources[r.source]
        if src.get("kind", "pdf") != "pdf":
            continue
        f = src.get("file")
        try:
            texts.setdefault(f, pdf_text(f))
        except (HistoryError, subprocess.CalledProcessError) as exc:
            fails.append(f"{r.field} [{r.source}]: {exc}")
            continue
        if _norm(r.quote) not in texts[f]:
            fails.append(f"{r.field} [{r.source}]: the quote is not in {f}: {r.quote!r}")
            continue
        bad = _find_values(r.quote, tuple(abs(x) for x in r.stated) or r.values)
        if bad:
            fails.append(f"{r.field} [{r.source}]: {bad}: {r.quote!r}")
    if h.business:
        src = h.sources.get(h.business.get("source"), {})
        if src.get("kind", "pdf") == "pdf" and h.business.get("quote"):
            f = src.get("file")
            try:
                if _norm(h.business["quote"]) not in texts.setdefault(f, pdf_text(f)):
                    fails.append(f"business: the quote is not in {f}")
            except (HistoryError, subprocess.CalledProcessError) as exc:
                fails.append(f"business: {exc}")
    return fails


# --- E144: organic growth and the derived view ---------------------------

@dataclass(frozen=True)
class OrganicYear:
    year: int
    growth: float
    proxy: bool


def yearly_growth(h: History) -> dict[int, float]:
    """Each year's sales over the year before's, the two on ONE basis.

    A 10-K restates only the years it prints, so a business spun off or sold
    leaves a seam in the series: DLTR 2023 is without Family Dollar and 2022
    with it, and until 2026-12-23 that was read as sales falling 41 % -- in the
    organic growth and in the cycle test, whose limit is 10 %."""
    return _grew(h.series("revenue"), h.series("revenue_year_before"))


def _grew(rev: dict[int, float], before: dict[int, float]) -> dict[int, float]:
    return {y: v / b - 1 for y, v in rev.items() if (b := before.get(y, rev.get(y - 1))) and b > 0}


def organic_years(h: History) -> list[OrganicYear]:
    """E144(1): the issuer's own organic growth, else the deal-free PROXY."""
    out: list[OrganicYear] = []
    rev = h.series("revenue")
    acq = h.series("acquisitions_paid")
    stated, grew = h.series("organic_growth"), yearly_growth(h)
    ys = sorted(set(rev) | set(stated))
    for y in ys:
        if y in stated:
            out.append(OrganicYear(y, stated[y], False))
            continue
        if h.revenue_pass_through:
            continue
        if y in grew and (y - 1) in rev:
            def share(yy):
                if yy not in acq or yy not in rev or rev[yy] <= 0:
                    return None
                return abs(acq[yy]) / rev[yy]
            s0, s1 = share(y), share(y - 1)
            if s0 is not None and s1 is not None and s0 <= PROXY_DEAL_SHARE and s1 <= PROXY_DEAL_SHARE:
                out.append(OrganicYear(y, grew[y], True))
    return out


def _cagr(rates: list[float]) -> float:
    p = 1.0
    for r in rates:
        p *= 1 + r
    return p ** (1 / len(rates)) - 1


def _rolling(rates: list[float], n: int) -> list[float]:
    return [_cagr(rates[i:i + n]) for i in range(0, len(rates) - n + 1)]


def owner_earnings(h: History) -> dict[int, float]:
    """Operating cash flow less capex, per year, where both are stated."""
    ocf, capex = h.series("operating_cash_flow"), h.series("capex")
    return {y: ocf[y] - abs(capex[y]) for y in ocf if y in capex}


def oe_per_share_cagr(h: History) -> float | None:
    oe, sh = owner_earnings(h), h.series("shares")
    ys = [y for y in sorted(oe) if y in sh and sh[y] > 0]
    if len(ys) < 6:
        return None
    first, last = ys[:3], ys[-3:]
    a = statistics.mean(oe[y] / sh[y] for y in first)
    b = statistics.mean(oe[y] / sh[y] for y in last)
    n = statistics.mean(last) - statistics.mean(first)
    if a <= 0 or b <= 0 or n <= 0:
        return None
    return (b / a) ** (1 / n) - 1


@dataclass(frozen=True)
class DerivedGrowth:
    bear: float
    base: float
    bull: float
    how: str


def derived_growth(h: History) -> DerivedGrowth | None:
    """E144. None where fewer than five organic years: the view stands."""
    org = organic_years(h)
    if len(org) < MIN_ORGANIC_YEARS:
        return None
    rates = [o.growth for o in org]
    organic = _cagr(rates)
    oe = oe_per_share_cagr(h)
    high = sum(1 for r in rates if r > GROWTH_CAP) >= GROWTH_CAP_HIGH_YEARS
    cap = GROWTH_CAP_HIGH if high else GROWTH_CAP
    recent = _cagr(rates[-5:])
    raw = min(organic, recent) if oe is None else min(organic, recent, oe)
    base = max(GROWTH_FLOOR, min(cap, raw))
    worst3 = min(_rolling(rates, 3)) if len(rates) >= 3 else min(rates)
    best5 = max(_rolling(rates, 5)) if len(rates) >= 5 else max(rates)
    bear = min(base, max(GROWTH_FLOOR, worst3))
    bull = max(base, min(cap, best5))
    proxies = sum(1 for o in org if o.proxy)
    how = (f"E144: organic {organic:.2%}/yr over {len(org)} years, last five {recent:.2%} "
           f"({org[0].year}-{org[-1].year}"
           + (f", {proxies} of them PROXY from deal-free years" if proxies else "")
           + ")"
           + (f"; owner earnings per share {oe:.2%}/yr" if oe is not None else
              "; owner earnings per share not derivable")
           + f"; cap {cap:.0%}; worst 3-year {worst3:.2%}, best 5-year {best5:.2%}")
    return DerivedGrowth(bear=bear, base=base, bull=bull, how=how)


# --- E142: return on incremental invested capital ------------------------

def _profit_series(h: History) -> tuple[dict[int, float], str]:
    adj, rep = h.series("operating_profit_adjusted"), h.series("operating_profit")
    if adj and set(rep) <= set(adj):
        return adj, "adjusted operating profit"
    # E150: the issuer began presenting an adjusted measure part-way through
    # the window (Olvi from 2021). Its own adjusted figure from the first
    # year it states one, unbroken to the newest year; the reported figure
    # only for the years BEFORE it existed. A gap or a later reported-only
    # year is not this case and reads the reported series as before.
    if adj:
        first = min(adj)
        if all(y in adj for y in rep if y >= first) and max(adj) >= max(rep, default=0):
            merged = {y: v for y, v in rep.items() if y < first}
            merged.update(adj)
            return merged, (f"operating profit to {first - 1}, the issuer's adjusted "
                            f"operating profit from {first} (E150)")
    return rep, "operating profit"


def _invested_capital(h: History) -> dict[int, float]:
    ic = h.series("invested_capital")
    if ic:
        return ic
    eq, nd = h.series("equity"), h.series("net_debt")
    return {y: eq[y] + nd[y] for y in eq if y in nd}


@dataclass(frozen=True)
class Roiic:
    value: float
    start: int
    end: int
    how: str


def roiic_window(h: History, first: list[int], last: list[int], tax: float,
                 organic_fallback: float) -> Roiic | None:
    """E142(2) over one window. Each end is the MEAN of its years (three
    for the full window, one for a bear window): a single endpoint year
    carries its one-offs into the answer."""
    profit, label = _profit_series(h)
    ic = _invested_capital(h)
    if any(y not in profit or y not in ic for y in first + last):
        return None
    p0 = statistics.mean(profit[y] for y in first)
    p1 = statistics.mean(profit[y] for y in last)
    c0 = statistics.mean(ic[y] for y in first)
    c1 = statistics.mean(ic[y] for y in last)
    m0, m1 = round(statistics.mean(first)), round(statistics.mean(last))
    org = {o.year: o.growth for o in organic_years(h)}
    factor, assumed = 1.0, 0
    for y in range(m0 + 1, m1 + 1):
        if y in org:
            factor *= 1 + org[y]
        else:
            factor *= 1 + organic_fallback
            assumed += 1
    gain = (p1 - p0 * factor) * (1 - tax)
    acq = h.series("acquisitions_paid")
    spent = sum(abs(acq.get(y, 0.0)) for y in range(m0 + 1, m1 + 1))
    added = c1 - c0
    denom = max(added, spent)
    if denom <= 0:
        return None
    value = gain / denom
    def span(ys):
        return f"{ys[0]}" if len(ys) == 1 else f"{ys[0]}-{ys[-1]} mean"
    how = (f"{label} {p0:,.0f} ({span(first)}) -> {p1:,.0f} ({span(last)}); "
           f"organic x{factor:.3f}"
           + (f" ({assumed} of {m1 - m0} years at the view's {organic_fallback:.1%})" if assumed else "")
           + f"; after tax {tax:.1%}: {gain:,.0f} on "
           + (f"capital added {added:,.0f}" if denom == added else f"acquisitions {spent:,.0f}")
           + f" = {value:.2%}")
    return Roiic(value=value, start=first[0], end=last[-1], how=how)


def roiic(h: History, tax: float, organic_fallback: float) -> tuple[Roiic | None, Roiic | None]:
    """E142(2), (5): the full window (three-year means at each end) and the
    worst five-year window (single years)."""
    profit, _ = _profit_series(h)
    ic = _invested_capital(h)
    ys = sorted(y for y in profit if y in ic)
    if len(ys) < 2:
        return None, None
    if len(ys) >= 6:
        full = roiic_window(h, ys[:3], ys[-3:], tax, organic_fallback)
    else:
        full = roiic_window(h, ys[:1], ys[-1:], tax, organic_fallback)
    worst = None
    for s0 in ys:
        e = s0 + WORST_WINDOW
        if e in ys:
            w = roiic_window(h, [s0], [e], tax, organic_fallback)
            if w is not None and (worst is None or w.value < worst.value):
                worst = w
    return full, worst or full


# --- E143: the cycle and the bear level ----------------------------------

@dataclass(frozen=True)
class Cycle:
    cyclical: bool
    level_base: float
    level_bear: float | None   # None: the record's own three years decide
    how: str
    #: B7: declared cyclical with no downturn in the history -- the bear
    #: cannot be struck and the name gets no buy line
    bear_missing: bool = False


def _one_repaired_year(rev: dict, margins: dict, grew: dict | None = None) -> int | None:
    """The one year E148's reading forgives, or None: the ONLY year whose
    revenue fell more than the cycle threshold or whose margin fell below
    half its earlier peak, with both repaired the very next year."""
    if grew is None:
        grew = _grew(rev, {})
    bad = []
    peak = None
    for y in sorted(rev):
        fell = grew.get(y, 0.0) < -CYCLICAL_REVENUE_FALL
        m = margins.get(y)
        trough = (m is not None and peak is not None and peak > 0
                  and (m <= 0 or peak > CYCLICAL_MARGIN_RATIO * m))
        if fell or trough:
            bad.append(y)
        if m is not None:
            peak = m if peak is None else max(peak, m)
    if len(bad) != 1:
        return None
    y = bad[0]
    nxt = y + 1
    if nxt not in grew or y not in grew or (1 + grew[nxt]) * (1 + grew[y]) < 1:
        return None
    pk = max((margins[k] for k in margins if k < y), default=None)
    if pk is None or margins.get(nxt) is None or margins[nxt] * CYCLICAL_MARGIN_RATIO < pk:
        return None
    return y


def cycle(h: History, *,
          wc_out: "dict[int, tuple[float, float]] | None" = None) -> Cycle:
    """E143(3)-(4). ``wc_out`` (E172, data rule 2026-11-22): by fiscal year,
    the operating cash flow FCF0 was formed from and the cash effect of the
    working capital FCF0 STRIPS from it (E140(1) where E154 does not keep
    it). The bear and base LEVELS then read those years' owner-earnings
    margins on FCF0's own basis, ex that working capital: a swing the flow
    leaves out cannot set the level the flow is cut to (MMS FY2026, the VA
    receivable build). A year is applied ONLY where this history's own
    operating cash flow is that same figure (within 0.5 %): a store on
    another basis (GM's automotive legs under E171 against a consolidated
    history) is not netted against it. None, or a record whose working
    capital E154 keeps, reads the margins as before. The cycle TEST itself
    reads the operating margin and is untouched."""
    rev = h.series("revenue")
    profit, _ = _profit_series(h)
    grew = yearly_growth(h)
    falls = list(grew.values())
    margins = {y: profit[y] / rev[y] for y in profit if y in rev and rev[y] > 0}
    why = []
    if h.revenue_pass_through:
        # the cycle read on profit alone: a fall below half its peak
        peak, worst = None, 0.0
        for y in sorted(profit):
            if peak is not None and peak > 0:
                worst = max(worst, 1 - profit[y] / peak)
            peak = profit[y] if peak is None else max(peak, profit[y])
        if worst <= 0.5:
            return Cycle(False, 1.0, None, "not cyclical on profit (revenue is a pass-through: "
                         + h.revenue_pass_through + ")")
        return Cycle(True, 1.0, None, f"CYCLICAL on profit (fell {worst:.0%} from a peak); "
                     "revenue is a pass-through, no margin normalisation")
    # B7 (owner, 2026-11-08), E148's reading: ONE year whose fall is
    # REPAIRED the next year -- revenue back above the year before the fall,
    # the margin back above half its earlier peak -- is forgiven, as Q2
    # forgives one repaired year. A single repaired year is not a cycle
    # (HRB FY2020: the filing deadline moved into the next fiscal year).
    forgiven = _one_repaired_year(rev, margins, grew)
    if forgiven is not None and forgiven not in h.one_year_forgiven:
        forgiven = None      # repaired, but no non-economic cause is declared
    if forgiven is not None:
        rev = {y: v for y, v in rev.items() if y != forgiven}
        margins = {y: v for y, v in margins.items() if y != forgiven}
        falls = [g for y, g in grew.items() if forgiven not in (y, y - 1)]
    if falls and min(falls) < -CYCLICAL_REVENUE_FALL:
        why.append(f"revenue fell {min(falls):.0%} in a year")
    # A margin that ROSE is not a cycle (GDDY, LII, DECK): only a fall
    # from an EARLIER peak to a later trough below half of it counts.
    peak, fall = None, None
    for y in sorted(margins):
        m = margins[y]
        if peak is not None and peak > 0 and (m <= 0 or peak > CYCLICAL_MARGIN_RATIO * m):
            fall = (peak, m) if fall is None or m < fall[1] else fall
        peak = m if peak is None else max(peak, m)
    if fall is not None:
        why.append(f"operating margin fell from {fall[0]:.1%} to {fall[1]:.1%}")
    if not why:
        if h.declared_cyclical:
            return Cycle(True, 1.0, None,
                         f"DECLARED CYCLICAL ({h.declared_cyclical}) and the history "
                         f"{min(rev, default='?')}-{max(rev, default='?')} holds no downturn: "
                         f"the cycle cannot be normalised from it -- bear DATA MISSING, "
                         f"no buy line (B7)", bear_missing=True)
        note = (f"; FY{forgiven} forgiven as one repaired year (E148, B7)"
                if forgiven is not None else "")
        return Cycle(False, 1.0, None, "not cyclical (E143(3))" + note)
    oe = owner_earnings(h)
    ocf_h = h.series("operating_cash_flow")
    aligned = sorted(
        y for y, (ocf, _wc) in (wc_out or {}).items()
        if y in oe and y in ocf_h
        and abs(ocf_h[y] - ocf) <= 0.005 * max(abs(ocf), 1.0))
    for y in aligned:
        oe[y] -= float(wc_out[y][1])
    oem = {y: oe[y] / rev[y] for y in oe if y in rev and rev[y] > 0}
    ys = sorted(oem)
    if len(ys) < 5:
        return Cycle(True, 1.0, None,
                     f"CYCLICAL ({'; '.join(why)}), but fewer than five owner-earnings "
                     f"years: no cycle normalisation")
    recent = statistics.mean(oem[y] for y in ys[-3:])
    median = statistics.median(oem.values())
    low = min(oem.values())
    if recent <= 0:
        return Cycle(True, 1.0, 0.0, f"CYCLICAL ({'; '.join(why)}); recent margin not positive")
    base = min(1.0, median / recent)
    bear = max(0.0, low / recent)
    ex_wc = (f"; FY{aligned[0]}-{aligned[-1]} read ex the working capital FCF0 strips (E172)"
             if aligned else "")
    return Cycle(True, base, bear,
                 f"CYCLICAL ({'; '.join(why)}): owner-earnings margin median "
                 f"{median:.1%}, last three {recent:.1%}, lowest {low:.1%} -> base "
                 f"level x{base:.3f}, bear x{bear:.3f}" + ex_wc)


# --- E145: the quality tests ---------------------------------------------

@dataclass(frozen=True)
class Test:
    name: str
    passed: bool | None      # None: not determinable from the history
    figure: str


def quality(h: History, *, tax: float, fcf0: float, net_debt: float,
            roiic_base: float | None, repeat_buyer: bool, rate: float,
            q1_years: int = 1) -> tuple[Test, ...]:
    """E145 Q1-Q5. `q1_years`: on fewer years than this Q1 is not judged. A
    document prints the years beside the verdict; a table of the machine's
    prints the verdict alone and asks for five. `fcf0` and the net debt are in WHOLE units. The net
    debt is the bridge's: under E117 the rent is already in FCF0, so the
    lease liability is not added a second time."""
    out: list[Test] = []
    profit, label = _profit_series(h)
    ic, gw = _invested_capital(h), h.series("goodwill")
    rocs = []
    for y in profit:
        # with a goodwill row, only the years it covers: a year on all
        # capital beside years on tangible capital is two measures
        if y in ic and (not gw or y in gw):
            tangible = ic[y] - gw.get(y, 0.0)
            rocs.append(float("inf") if tangible <= 0 else profit[y] * (1 - tax) / tangible)
    if 0 < len(rocs) < q1_years:
        out.append(Test("Q1 tangible ROIC", None,
                        f"{len(rocs)} year(s) with a profit, a capital" + (" and a goodwill" if gw else "")
                        + f" stated: under {q1_years}, not judged"))
    elif rocs:
        med = statistics.median(rocs)
        shown = ("above any rate (tangible capital at or below zero)"
                 if med == float("inf") else f"{med:.1%}")
        out.append(Test("Q1 tangible ROIC", med >= Q1_TANGIBLE_ROIC,
                        f"median {shown} over {len(rocs)} years"
                        + (" (goodwill taken out)" if gw else " (no goodwill row: on all invested capital)")
                        + f" against {Q1_TANGIBLE_ROIC:.0%}"))
    else:
        out.append(Test("Q1 tangible ROIC", None, "no profit and capital years"))
    oe = owner_earnings(h)
    ys = sorted(profit)
    peak, worst_fall, unrecovered = None, 0.0, []
    for i, y in enumerate(ys):
        p = profit[y]
        if peak is not None and peak > 0:
            fall = 1 - p / peak
            worst_fall = max(worst_fall, fall)
            if fall > Q2_PEAK_FALL:
                # a fall the business REPAIRED inside three years (a shut-down
                # year) is not a moat failing; one it did not repair is
                later = [profit[z] for z in ys[i + 1:i + 4]]
                if not later or max(later) < peak:
                    unrecovered.append(y)
        peak = p if peak is None else max(peak, p)
    neg = [y for y, v in oe.items() if v <= 0]
    # E148: ONE year of negative owner earnings is forgiven where the
    # business regained its earlier best inside three years -- the same
    # shut-down year repaired. A first year has no earlier best to regain.
    oys, repaired = sorted(oe), []
    for y in neg:
        # E148.1: the earlier best may lie before the window. A window that
        # happens to OPEN on the negative year (PHM 2015) is the cut of the
        # data, not the business having no earlier best.
        before = [oe[z] for z in oys if z < y] + [
            v for z, v in h.owner_earnings_before_window.items() if z < y]
        later = [oe[z] for z in oys if y < z <= y + 3]
        if before and later and max(before) > 0 and max(later) >= max(before):
            repaired.append(y)
    # "never two": a negative year read from before the window counts as
    # the second (LOPE and CROX: 2014 and 2015 both at or below zero)
    pre_neg = [z for z, v in h.owner_earnings_before_window.items() if v <= 0]
    forgiven = repaired[:1] if len(neg) == 1 and not pre_neg else []
    if profit:
        q2 = not [y for y in neg if y not in forgiven] and not unrecovered
        out.append(Test("Q2 stability", q2,
                        f"owner earnings negative in {neg or 'no year'}"
                        + (" (repaired within three years, E148)" if forgiven else "")
                        + (f" (and {sorted(pre_neg)} before the window: two years, a pattern, E148.1)"
                           if neg and pre_neg else "")
                        + f"; {label} at most "
                        f"{worst_fall:.0%} below its running peak"
                        + (f", not regained within three years after {unrecovered}"
                           if unrecovered else
                           (", regained within three years" if worst_fall > Q2_PEAK_FALL else ""))))
    else:
        out.append(Test("Q2 stability", None, "no profit years"))
    stable = bool(profit) and worst_fall <= Q3_STABLE_FALL
    limit = Q3_LEVERAGE_STABLE if stable else Q3_LEVERAGE
    if fcf0 > 0:
        lev = net_debt / fcf0
        out.append(Test("Q3 debt", lev <= limit,
                        f"net debt {lev:.1f}x FCF0 against {limit:.1f}x"
                        + (" (stable class)" if stable else "")))
    else:
        out.append(Test("Q3 debt", False, "FCF0 not positive"))
    if repeat_buyer:
        out.append(Test("Q4 capital allocation",
                        None if roiic_base is None else roiic_base >= rate,
                        "ROIIC not derivable" if roiic_base is None
                        else f"ROIIC {roiic_base:.1%} against r {rate:.1%}"))
    else:
        out.append(Test("Q4 capital allocation", True, "not a repeat buyer"))
    b = h.business or {}
    out.append(Test("Q5 understandable", bool(b.get("text")),
                    str(b.get("text") or "no sentence in the history file")))
    return tuple(out)


def dump(raw: dict[str, Any]) -> str:
    return yaml.safe_dump(raw, sort_keys=False, allow_unicode=True, width=200)


# --- SEC companyfacts ----------------------------------------------------

XBRL_TAGS: dict[str, tuple[str, ...]] = {
    # the INCLUDING tag last: VLO, ODFL, HRL, TOL, CMC, ARMK and CRWD state
    # their top line in it alone and had no revenue at all (2026-12-21)
    "revenue": ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                "SalesRevenueNet", "RevenuesNetOfInterestExpense",
                "SalesRevenueGoodsNet",
                "RevenueFromContractWithCustomerIncludingAssessedTax"),
    "operating_profit": ("OperatingIncomeLoss",),
    "operating_cash_flow": ("NetCashProvidedByUsedInOperatingActivities",
                            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"),
    "capex": ("PaymentsToAcquirePropertyPlantAndEquipment",
              "PaymentsToAcquireProductiveAssets"),
    "acquisitions_paid": ("PaymentsToAcquireBusinessesNetOfCashAcquired",
                          "PaymentsToAcquireBusinessesAndInterestInAffiliates",
                          "PaymentsToAcquireBusinessesGross"),
    "equity": ("StockholdersEquity",
               "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"),
    "goodwill": ("Goodwill",),
    "shares": ("WeightedAverageNumberOfDilutedSharesOutstanding",),
}
#: E147: a filer that tags no operating profit -- pre-tax profit plus
#: interest expense, as tagged.
XBRL_PRETAX = ("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
               "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
               # a domestic-only filer (NVR) tags its whole pre-tax line here
               "IncomeLossFromContinuingOperationsBeforeIncomeTaxesDomestic")
XBRL_INTEREST = ("InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt")
#: the interest income less the expense: a cost is negative here
XBRL_INTEREST_NET = ("InterestIncomeExpenseNet", "InterestIncomeExpenseNonoperatingNet")
#: a homebuilder's interest goes into the houses and out through the cost of sales (DHI)
XBRL_INTEREST_IN_COSTS = ("RealEstateInventoryCapitalizedInterestCostsCostOfSales1", "InterestCostsIncurred")
#: E23 for a us-gaap filer, as for an ifrs-full one: PP&E and intangibles
#: are two lines of ONE statement and are summed in a year whose PP&E line
#: is tagged; `PaymentsToAcquireProductiveAssets` (one combined line) only
#: where PP&E is not. TMUS 2026-11-15: 1.0-3.5bn a year of spectrum sat in
#: PaymentsToAcquireIntangibleAssets and outside the machine's capex.
XBRL_CAPEX_PPE = ("PaymentsToAcquirePropertyPlantAndEquipment",)
#: Read, and SUMMED, only in a year with neither the PP&E line nor the
#: combined one: Snap-on, Corning, Gartner and VF state their spend as
#: PaymentsForCapitalImprovements, ADP as Other PP&E, and Churchill Downs
#: as both -- maintenance 78m and projects 599m (2026-12-21: none of the
#: first five had a capex, so none had a value).
#: Knight-Swift and Ralph Lauren moved the line to MachineryAndEquipment,
#: Verizon, Graphic Packaging and Roper to OtherProductiveAssets.
XBRL_CAPEX_OTHER_PPE = ("PaymentsForCapitalImprovements",
                        "PaymentsToAcquireOtherPropertyPlantAndEquipment",
                        "PaymentsToAcquireMachineryAndEquipment",
                        "PaymentsToAcquireOtherProductiveAssets")
#: The lines beside it on the same statement, summed with it. Software since
#: 2026-12-21: Macy's prints 373m of property and 367m of capitalised
#: software for FY2025 and the machine read only the first (1.32x the price
#: on a flow a third too high); Akamai 312m and Jack Henry 188m alike. The
#: note tag CapitalizedComputerSoftwareAdditions is NOT read: at WEX it is
#: the same 141m the PP&E line already carries.
XBRL_CAPEX_BESIDE = ("PaymentsToAcquireIntangibleAssets", "PaymentsForSoftware",
                     "PaymentsToDevelopSoftware", "PaymentsToAcquireSoftware")
XBRL_CAPEX_COMBINED = ("PaymentsToAcquireProductiveAssets",)
#: Equipment bought to be leased out, less what selling it brought (CAT 1,465m
#: less 708m, DE 2,684m, PCAR, FOUR 125m beside a capex of 10m): its rent and
#: its depreciation are in the operating cash flow and its cost was in neither.
XBRL_LEASED_OUT = (
    ("PaymentsToAcquireEquipmentOnLease", ("ProceedsFromSaleOfPropertyPlantAndEquipment",
                                           "ProceedsFromSaleOfProductiveAssets")),
    ("PaymentsToAcquireLeasesHeldForInvestment", ("ProceedsFromLeasesHeldForInvestment",)))
#: The intangibles line can be another purchase under the wrong name: SNPS
#: tagged the 16,681m it paid for Ansys there (its goodwill rose by 23,450m and
#: no company is stated as bought), RVTY 1,222m of securities it tagged as such too.
XBRL_INTANGIBLES = "PaymentsToAcquireIntangibleAssets"
TAKEOVER_GOODWILL = 0.5
#: a smaller one is left: goodwill also moves with currency (RTX 492m, KDP 56m)
TAKEOVER_OF_SALES = 0.1
#: under this two lines in whole millions can agree by chance (HLT 2017: 75m twice)
SAME_FIGURE_FROM = 100e6
XBRL_INTEREST_PAID = ("InterestPaidNet", "InterestPaid")
#: two filings of one year's share count this far apart are a split
SPLIT_RATIO = 1.5
XBRL_CASH = ("CashAndCashEquivalentsAtCarryingValue",
             "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents")

#: HANDOFF A5 (2026-11-07): the same rows from `ifrs-full` facts -- an ESEF
#: package read into companyfacts shape (`vss/esef.py`) or a 20-F filer's
#: companyfacts. The tags are the ones `xbrl.IFRS_ANNUAL_FIELDS` reads, so
#: a history and a manual store of one name agree on what a line is.
IFRS_TAGS: dict[str, tuple[str, ...]] = {
    "revenue": ("Revenue", "RevenueFromContractsWithCustomers"),
    "operating_profit": ("ProfitLossFromOperatingActivities",),
    "operating_cash_flow": ("CashFlowsFromUsedInOperatingActivities",),
    # capex is handled apart: PP&E and intangibles are two lines of ONE
    # statement and are written as two rows, which `parse` sums (E23; the
    # hand-read Nordic histories already do this); the combined element
    # only where neither is tagged.
    "capex": (),
    # the manual map's own element (xbrl.IFRS_E140_ACQUISITION_TAGS); a test
    # holds the two equal
    "acquisitions_paid": ("CashFlowsUsedInObtainingControlOfSubsidiariesOrOtherBusinesses"
                          "ClassifiedAsInvestingActivities",),
    "equity": ("EquityAttributableToOwnersOfParent", "Equity"),
    "goodwill": ("Goodwill",),
    "shares": ("AdjustedWeightedAverageShares",),
}
IFRS_CAPEX_SPLIT = ("PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
                    "PurchaseOfIntangibleAssetsClassifiedAsInvestingActivities")
IFRS_CAPEX_COMBINED = ("PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwill"
                       "InvestmentPropertyAndOtherNoncurrentAssets",)
IFRS_PRETAX = ("ProfitLossBeforeTax",)
IFRS_INTEREST = ("InterestExpense",)
#: E14 as in the IFRS manual map: borrowings alone, the split as tagged; the
#: consolidated `Borrowings` line is not read.
IFRS_DEBT_CURRENT = ("CurrentBorrowingsAndCurrentPortionOfNoncurrentBorrowings",
                     "ShorttermBorrowings")
IFRS_DEBT_NONCURRENT = ("LongtermBorrowings", "NoncurrentBorrowings")
IFRS_CASH = ("CashAndCashEquivalents",)
US_FORMS = ("10-K", "10-K/A")
IFRS_FORMS = ("20-F", "20-F/A", "40-F", "ESEF")


def _annual_facts(gaap: dict, tag: str, *, duration: bool,
                  splits: bool = True, currency: str = "USD",
                  forms: tuple[str, ...] = US_FORMS) -> dict[str, float]:
    """end date -> value, from annual-report FY facts; the latest filing
    wins. An ESEF entry carries no `fp`: its form says it is the annual
    report."""
    import datetime as _dt
    best: dict[str, tuple[str, float]] = {}
    seen: dict[str, list[tuple[str, float]]] = {}
    unit_rows = gaap.get(tag, {}).get("units", {})
    for unit, rows in unit_rows.items():
        if unit not in (currency, "shares"):
            continue
        for r in rows:
            if r.get("form") not in forms or r.get("fp", "FY" if r.get("form") == "ESEF" else None) != "FY":
                continue
            if duration:
                if "start" not in r:
                    continue
                d = (_dt.date.fromisoformat(r["end"]) - _dt.date.fromisoformat(r["start"])).days
                if not 350 <= d <= 380:
                    continue
            elif "start" in r:
                continue
            prev = best.get(r["end"])
            if prev is None or r["filed"] > prev[0]:
                best[r["end"]] = (r["filed"], float(r["val"]))
            if unit == "shares":
                seen.setdefault(r["end"], []).append((r["filed"], float(r["val"])))
    out = {e: v for e, (_, v) in best.items()}
    if seen and splits:
        # A share split: a 10-K restates only the years it prints, so the
        # older years keep the old count (DECK, 6-for-1 in 2024: 27.8m in
        # 2022 against 160.1m in 2023). A year printed again with a count
        # at least half again apart marks the split and its first filing;
        # every year last filed before it takes the ratio.
        # Two splits of the same ratio are two splits (NKE, 2:1 in 2012 and
        # again in 2015): a split is its ratio AND its first filing, and the
        # same ratio seen again within a year is the same split.
        found: list[tuple[str, float]] = []
        for obs in seen.values():
            obs.sort()
            for (_, a), (f, b) in zip(obs, obs[1:]):
                if a > 0 and b > 0 and not 1 / SPLIT_RATIO < b / a < SPLIT_RATIO:
                    found.append((f, round(b / a, 1)))
        splits: list[tuple[float, str]] = []
        for f, k in sorted(found):
            same = [i for i, (k0, w) in enumerate(splits) if k0 == k
                    and abs((_dt.date.fromisoformat(f) - _dt.date.fromisoformat(w)).days) <= 366]
            if not same:
                splits.append((k, f))
        for ratio, when in splits:
            for e, (f, v) in best.items():
                if f < when:
                    out[e] = out[e] * ratio
    return out


#: E148.1: filed years before the window that Q2's repair clause may read.
PRE_WINDOW_YEARS = 3


def fiscal_year(end: str) -> int:
    """The fiscal year an ISO year end names -- `xbrl.fiscal_label`, the
    store's own rule: a 52/53-week year closing 1-7 January is the year
    before it. Until 2026-12-21 the history labelled by calendar year. SFM's
    fiscal 2022 (ended 2023-01-01) and fiscal 2023 (ended 2023-12-31) both
    became 2023, the first was dropped, and the growth from fiscal 2021 to
    2023 was read as ONE year's; SWK, LHX, TXT and seven more had a hole
    where fiscal 2025 should stand and got no value at all."""
    from datetime import date as _date
    from .xbrl import fiscal_label
    return fiscal_label(_date.fromisoformat(end))


XBRL_COST_OF_SALES = ("CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold", "CostOfServices",
                      "CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization")
#: two sales lines nearer than this are one; a sum this near a line proves it
SALES_APART, SALES_PROVEN = 0.03, 0.005
#: a line below this share of another is a part of it, out of a note (GIS 2.0bn of 19.9bn: its joint ventures)
SALES_IN_PART = 0.25


def _top_line(annual, tags, end: str) -> str | None:
    """The tag that states the whole company's sales for the year to `end`.

    The first tag that answers, unless the tags disagree. Then the income
    statement settles it: gross profit and the cost of sales, or operating
    profit and all costs, add up to one of them (TAP before excise duties,
    HAS before its own segments' purchases). Of 392 such years over 718
    filers the sum names the second source's figure in 364."""
    near = lambda a, b, by: abs(a - b) <= by * max(abs(a), abs(b))  # noqa: E731
    lines = {t: v for t in tags if (v := annual(t, duration=True).get(end))}
    if not lines:
        return None
    first = next(iter(lines))
    if near(min(lines.values()), max(lines.values()), SALES_APART):
        return first
    at = lambda t: annual(t, duration=True).get(end)  # noqa: E731
    gross, profit, costs = at("GrossProfit"), at("OperatingIncomeLoss"), at("CostsAndExpenses")
    sums = [gross + c for t in XBRL_COST_OF_SALES if gross is not None and (c := at(t)) is not None]
    if profit is not None and costs is not None:
        sums.append(profit + costs)
    proven = next((t for t, v in lines.items() if any(near(v, s, SALES_PROVEN) for s in sums)), None)
    if proven:
        return proven
    largest = max(lines, key=lambda t: lines[t])
    return largest if lines[first] < SALES_IN_PART * lines[largest] else first


#: the year before restated by more than this leaves a seam
SEAM = 0.005


def _in_one_filing(gaap: dict, tags, end: str, *, currency: str, forms) -> tuple[float, float] | None:
    """(the year to `end`, the year before) off the newest annual report that
    prints both under one tag. The first tag is the year's own line; another is
    asked only where no report prints both under it (ENS 2018 read 31 % for 9 %
    off a note's line)."""
    from datetime import date as _date
    best: tuple[str, float, float] | None = None
    for tag in tags:
        if best:
            break
        by_report: dict[tuple[str, str], dict[str, float]] = {}
        for r in gaap.get(tag, {}).get("units", {}).get(currency, ()):
            if r.get("form") not in forms or "start" not in r or not r["val"]:
                continue
            if 350 <= (_date.fromisoformat(r["end"]) - _date.fromisoformat(r["start"])).days <= 380:
                by_report.setdefault((r["filed"], r.get("accn", "")), {})[r["end"]] = float(r["val"])
        for (filed, _), years in by_report.items():
            now = years.get(end)
            # the year that ended a year earlier: TKR also tags one to September 2015
            then = next((v for e, v in years.items() if 350 <= (
                _date.fromisoformat(end) - _date.fromisoformat(e)).days <= 380), None)
            if now and then and now > 0 and then > 0 and (best is None or filed > best[0]):
                best = (filed, now, then)
    return best and best[1:]


def _not_intangibles(gaap: dict, annual) -> tuple[dict[str, float], set[str]]:
    """(end -> value: a company bought, ends: another line's own figure) among
    what stands on `XBRL_INTANGIBLES`."""
    line = {e: v for e, v in annual(XBRL_INTANGIBLES, duration=True).items() if v > 0}
    if not line:
        return {}, set()
    others = [annual(t, duration=True) for t in gaap if t != XBRL_INTANGIBLES
              and (t in XBRL_CAPEX_BESIDE or t.startswith("PaymentsToAcquire"))]
    twice = {e for e, v in line.items() if v >= SAME_FIGURE_FROM and any(o.get(e) == v for o in others)}
    stated = {e for t in XBRL_TAGS["acquisitions_paid"] for e, v in annual(t, duration=True).items() if v}
    goodwill = annual("Goodwill", duration=False)
    ends = sorted(goodwill)
    rise = {e: goodwill[e] - goodwill[ends[i - 1]] for i, e in enumerate(ends) if i}
    sales = [annual(t, duration=True) for t in XBRL_TAGS["revenue"]]
    bought = {e: v for e, v in line.items() if e not in twice | stated
              and rise.get(e, 0.0) >= TAKEOVER_GOODWILL * v
              and v >= TAKEOVER_OF_SALES * max((s.get(e, 0.0) for s in sales), default=0.0) > 0}
    return bought, twice


def _capex_lines(annual, *, ifrs: bool, not_intangibles=frozenset()) -> list[tuple[str, dict[str, float]]]:
    """(tag, end -> value): the statement lines that TOGETHER are the capex.

    E23: property and intangibles (and software) are lines of ONE statement
    and are summed -- but only in a year whose PP&E line is tagged:
    intangibles alone are not the capex (ACAD.ST tags its PP&E spend in its
    own concepts and only 3-13m of intangibles in the standard one). One
    combined line stands only where no PP&E line does.

    Equipment bought to be leased out is counted net of what its sale brought
    (2026-12-23)."""
    ppe, beside, combined, other = (
        (IFRS_CAPEX_SPLIT[:1], IFRS_CAPEX_SPLIT[1:], IFRS_CAPEX_COMBINED, ()) if ifrs
        else (XBRL_CAPEX_PPE, XBRL_CAPEX_BESIDE, XBRL_CAPEX_COMBINED, XBRL_CAPEX_OTHER_PPE))
    read = {t: annual(t, duration=True) for t in ppe + beside + combined + other}
    if not_intangibles:
        read[XBRL_INTANGIBLES] = {e: v for e, v in read[XBRL_INTANGIBLES].items() if e not in not_intangibles}
    out: list[tuple[str, dict[str, float]]] = []
    main = {e for t in ppe for e in read[t]}
    whole = {e for t in combined for e in read[t]} - main
    parts = {e for t in other for e in read[t]} - main - whole
    out += [(t, read[t]) for t in ppe]
    out += [(t, {e: v for e, v in read[t].items() if e in parts}) for t in other]
    out += [(t, {e: v for e, v in read[t].items() if e in main | parts}) for t in beside]
    out += [(t, {e: v for e, v in read[t].items() if e in whole}) for t in combined]
    if ifrs:
        return out
    for bought, sold in XBRL_LEASED_OUT:
        cost = annual(bought, duration=True)
        # a line of the statement is printed with its earlier years; GD states
        # 490m once, in a note, beside an investing section that adds up without it
        if len(cost) < 2:
            continue
        back = next((b for b in (annual(t, duration=True) for t in sold) if b), {})
        net = {e: max(0.0, v - abs(back.get(e, 0.0))) for e, v in cost.items() if e in main}
        if net:
            out.append((f"{bought} less its sales", net))
    return out


def _interest_borne(pretax: float, net: float | None, paid: float | None, sales: float | None) -> float | None:
    """What a year's pre-tax profit bore in interest where no expense is stated:
    the net interest, else what was paid. None for a lender, whose interest is
    its business (the net is half the profit or more, or what it pays is three
    tenths of its sales): JPM's profit "before interest" read -22.8bn, ALLY's
    ten times what it earned (2026-12-23)."""
    if net is not None:
        if net > 0 and paid and abs(net - paid) <= 0.25 * paid and sales and net < 0.05 * sales:
            return net                          # BURL to 2020: the cost under its own sign
        return None if net >= 0.5 * abs(pretax) else -net
    if paid is None or (sales and paid > 0.3 * sales):
        return None
    return paid


def _answers(annual, tags, *, duration: bool = True) -> dict[str, tuple[float, str]]:
    """At each end the first of the tags that answers, and which it was."""
    out: dict[str, tuple[float, str]] = {}
    for t in tags:
        for e, v in annual(t, duration=duration).items():
            out.setdefault(e, (v, t))
    return out


def _values(answers: dict[str, tuple[float, str]]) -> dict[str, float]:
    return {e: v for e, (v, _) in answers.items()}


def _fiscal_ends(flows: dict[str, float], years: int) -> tuple[list[str], list[str]]:
    """The last `years` year ends, and the few before them. One fiscal year per
    label: a filer that moved its year end (HRB, April -> June in 2021) keeps
    both runs, the later end winning a label."""
    by_year = {fiscal_year(e): e for e in sorted(flows)}
    ends = [by_year[y] for y in sorted(by_year)]
    return ends[-years:], ends[:-years][-PRE_WINDOW_YEARS:]


def _sales_restated(filled: dict[str, float], label: dict[str, int], line, reports: dict, *,
                    currency: str, forms) -> dict[str, float]:
    """The year before's sales as the newest report that prints both years
    states them, where that moves the growth: a unit sold or a new basis.
    `line(end)`: the tags to look under, the statement's own first."""
    seams = {}
    for e in filled:
        pair = _in_one_filing(reports, dict.fromkeys(line(e)), e, currency=currency, forms=forms)
        before = next((v for b, v in filled.items() if label[b] == label[e] - 1), None)
        if pair and before and abs(filled[e] * pair[1] / pair[0] / before - 1) > SEAM:
            seams[e] = filled[e] * pair[1] / pair[0]
    return seams


def _profit_before_interest(annual, ends: list[str], filled: dict[str, float], *,
                            ifrs: bool) -> dict[str, dict[str, float]]:
    """E147, year by year, where no operating line is tagged: the first pre-tax
    tag and the first interest-expense tag that answer at each end. {how it was
    put together: {end: profit}}."""
    pre = _answers(annual, IFRS_PRETAX if ifrs else XBRL_PRETAX)
    intr = _answers(annual, IFRS_INTEREST if ifrs else XBRL_INTEREST + ("InterestExpenseBorrowings",))
    groups: dict[str, dict[str, float]] = {}
    lacking = [e for e in ends if e not in filled and e in pre]
    for e in lacking:
        if e in intr:
            groups.setdefault(f"E147: {pre[e][1]} + {intr[e][1]}", {})[e] = pre[e][0] + intr[e][0]
    if ifrs:
        return groups
    # No expense stated: the net interest, else the interest paid. Against the
    # filers' own operating line these miss by 2.1 % (1,577 years) and 3.7 %
    # (4,669) in the middle, the expense by 3.6 % (3,956). EMR, GE, HON, DHI,
    # LEN and 22 more were judged on the few years that had one (2026-12-23).
    net = _answers(annual, XBRL_INTEREST_NET)
    paid = _answers(annual, XBRL_INTEREST_IN_COSTS[:1] + XBRL_INTEREST_PAID + XBRL_INTEREST_IN_COSTS[1:])
    sales = _answers(annual, XBRL_TAGS["revenue"])
    for e in lacking:
        if e in intr:
            continue
        cost = _interest_borne(pre[e][0], net.get(e, (None,))[0], paid.get(e, (None,))[0], sales.get(e, (None,))[0])
        if cost is not None:
            how = f"less {net[e][1]}" if e in net else f"+ {paid[e][1]}"
            groups.setdefault(f"E147: {pre[e][1]} {how}", {})[e] = pre[e][0] + cost
    return groups


def _ifrs_debt(gaap: dict, annual, ends: list[str]) -> tuple[dict[str, float], str]:
    """Borrowings by year, and how. NOT the us-gaap nil: an ESEF issuer may state
    its borrowings in its OWN extension concepts (Olvi: OLV:LongTermBorrowings-
    AndNonCurrentLeaseLiabilities), so a year with neither standard leg tagged
    has no net debt -- DATA MISSING, never zero debt. And a balance-sheet
    borrowing concept OUTSIDE the two legs at that end (ACAD.ST tags its current
    leg 2024-2026 as CurrentPortionOfLongtermBorrowings, 1,240m at 2026-06-30)
    means the legs are not the whole: that year is DATA MISSING too."""
    cur, non = (_values(_answers(annual, tags, duration=False)) for tags in (IFRS_DEBT_CURRENT, IFRS_DEBT_NONCURRENT))
    legs = {*IFRS_DEBT_CURRENT, *IFRS_DEBT_NONCURRENT}
    foreign = {e for t in gaap if "Borrowings" in t and t not in legs and not re.search(
                   r"Proceeds|Repayments|Payments|Interest|Cost|Gain|Loss|Increase|Decrease", t)
               for e in annual(t, duration=False)}
    debt = {e: cur.get(e, 0.0) + non.get(e, 0.0) for e in ends if (e in cur or e in non) and e not in foreign}
    return debt, ("derived: " + " / ".join(IFRS_DEBT_CURRENT) + " + " + " / ".join(IFRS_DEBT_NONCURRENT)
                  + " (borrowings alone, E14; a year with neither leg tagged is DATA MISSING) - " + IFRS_CASH[0])


def _us_debt(facts: dict, annual, ends: list[str]) -> tuple[dict[str, float], str]:
    paid = _values(_answers(annual, XBRL_INTEREST_PAID + XBRL_INTEREST))
    return (usdebt.debt_by_year(facts, {e: paid.get(e) for e in ends}),
            "derived: the debt lines of vss/usdebt.py, each debt once (a year with no debt "
            "line and signs of borrowing is DATA MISSING) - " + XBRL_CASH[0])


def from_companyfacts(ticker: str, facts: dict, *, years: int = 11,
                      fetched: str = "", taxonomy: str = "us-gaap",
                      source: dict[str, Any] | None = None,
                      reports: dict | None = None) -> dict[str, Any]:
    """A history file's raw form from companyfacts: one row per field per
    tag, the tag named, no quote (the provenance is the tag).

    ``taxonomy="ifrs-full"`` (HANDOFF A5) reads `IFRS_TAGS` -- an ESEF
    package in companyfacts shape, or a 20-F filer -- in the currency the
    facts themselves state; ``source`` then names where the facts came
    from (the packages and their digests). ``reports``: the sales as every
    report printed them, where `facts` has been cut to the first filing."""
    ifrs = taxonomy == "ifrs-full"
    gaap = facts.get("facts", {}).get(taxonomy, {})
    if ifrs:
        from .xbrl import IFRS_TAXONOMY, reporting_currency
        currency = reporting_currency(facts, IFRS_TAXONOMY)
        forms, tagset = IFRS_FORMS, IFRS_TAGS
    else:
        currency, forms, tagset = "USD", US_FORMS, XBRL_TAGS

    def annual(tag: str, *, duration: bool, splits: bool = True) -> dict[str, float]:
        return _annual_facts(gaap, tag, duration=duration, splits=splits,
                             currency=currency, forms=forms)

    ocf = _values(_answers(annual, tagset["operating_cash_flow"]))
    ends, before_ends = _fiscal_ends(ocf, years)
    if not ends:
        raise HistoryError(f"{ticker}: companyfacts has no annual operating cash flow")
    label = {e: fiscal_year(e) for e in ends}
    rows: list[dict[str, Any]] = []

    def add(fld: str, tag: str, got: dict[str, float], *, unit: str | None = None,
            negate_abs: bool = False):
        ys = [e for e in ends if e in got]
        if not ys:
            return
        row = {"field": fld, "source": "xbrl", "tag": tag,
               "years": [label[e] for e in ys],
               "values": [abs(got[e]) if negate_abs else got[e] for e in ys]}
        if unit:
            row["unit"] = unit
        rows.append(row)

    bought, twice = ({}, set()) if ifrs else _not_intangibles(gaap, annual)
    for fld, tags in tagset.items():
        dur = fld not in ("equity", "goodwill")
        filled: dict[str, float] = {}
        if fld == "capex":
            # one row per line of the statement; `parse` sums them (E23)
            for t, got in _capex_lines(annual, ifrs=ifrs, not_intangibles=set(bought) | twice):
                add(fld, t, got, negate_abs=True)
            continue
        top = {e: _top_line(annual, tags, e) for e in ends} if fld == "revenue" and not ifrs else {}
        for t in tags:
            got = annual(t, duration=dur)
            if fld == "revenue":
                # a nil top line beside a real one under the next tag is an
                # empty cell, not a year without sales (FLS 2025, CHDN 2015)
                got = {e: v for e, v in got.items() if v and top.get(e, t) == t}
            new = {e: v for e, v in got.items() if e in ends and e not in filled}
            if new:
                if fld == "shares" and any(
                        annual(t, duration=dur, splits=False)[e] != v
                        for e, v in new.items()):
                    t += " (split-adjusted: years filed before the split x its ratio)"
                # us-gaap states a payment positive; so does ifrs-full's
                # acquisition element, whose NEGATIVE is net cash acquired
                # (EVO 2020, NetEnt) and is kept as it stands, not abs'd
                add(fld, t, new, unit=("whole" if fld == "shares" else None),
                    negate_abs=fld == "capex" or (fld == "acquisitions_paid" and not ifrs))
                filled.update(new)
        if fld == "revenue":
            seams = _sales_restated(filled, label, lambda e: (top.get(e) or tags[0], *tags), reports or gaap,
                                    currency=currency, forms=forms)
            add("revenue_year_before", "derived: the year before's sales as the newest report that prints both "
                "years states them", seams)
        if fld == "acquisitions_paid":
            taken = {e: v for e, v in bought.items() if e in ends and not filled.get(e)}
            if taken:
                add(fld, f"{XBRL_INTANGIBLES}: the goodwill rose with it, a company bought", taken)
                filled.update(taken)
            zeros = {e: 0.0 for e in ends if e not in filled}
            if zeros:
                add(fld, "searched: no acquisition element tagged (zero)", zeros)
        if fld == "operating_profit" and len(filled) < len(ends):
            for tag, got in _profit_before_interest(annual, ends, filled, ifrs=ifrs).items():
                add(fld, tag, got)
                filled.update(got)
    # net debt = debt - cash; invested capital = equity + net debt
    # Year by year, the first cash tag that answers. The first tag with ANY
    # year used to stand for all of them: CPRT's cash ended in 2019 and
    # GDDY's in 2018, where each moved to the restricted-cash total, and with
    # it their net debt, invested capital, ROIIC and tangible return.
    cash = _values(_answers(annual, IFRS_CASH if ifrs else XBRL_CASH, duration=False))
    debt, how = _ifrs_debt(gaap, annual, ends) if ifrs else _us_debt(facts, annual, ends)
    nd = {e: debt[e] - cash[e] for e in ends if e in cash and e in debt}
    add("net_debt", how, nd)
    capex_all: dict[str, float] = {}
    for _, got in _capex_lines(annual, ifrs=ifrs, not_intangibles=set(bought) | twice):
        for e, v in got.items():
            capex_all[e] = capex_all.get(e, 0.0) + abs(v)
    pre_oe = {fiscal_year(e): ocf[e] - capex_all[e] for e in before_ends if e in capex_all}
    src = source or {"kind": "sec-xbrl",
                     "url": "https://data.sec.gov/api/xbrl/companyfacts/",
                     "fetched": fetched}
    return {"ticker": ticker, "currency": currency, "money_unit": "whole",
            **({"owner_earnings_before_window": pre_oe} if pre_oe else {}),
            "sources": {"xbrl": src},
            "rows": rows}


def _cik(ticker: str, watchlist: Path = Path("config/watchlist.yaml")) -> int | None:
    raw = yaml.safe_load(watchlist.read_text(encoding="utf-8")) or {}
    for e in raw.get("tickers") or ():
        if e.get("ticker") == ticker and e.get("cik"):
            return int(e["cik"])
    return None


def summary(h: History) -> str:
    """What the rulings derive from one history, as lines."""
    from .runrecord import tax_country
    from .valuation import STATUTORY_TAX_RATE
    country = tax_country(h.ticker)
    tax = STATUTORY_TAX_RATE.get(country) if country else None
    span = h.span
    out = [f"{h.ticker}: {len(h.years)} years" + (f" {span[0]}-{span[1]}" if span else "")]
    g = derived_growth(h)
    out.append("  growth: " + (f"bear {g.bear:.2%} base {g.base:.2%} bull {g.bull:.2%} -- {g.how}"
                               if g else "fewer than five organic years: the view stands (E144(4))"))
    if tax is not None:
        full, worst = roiic(h, tax, g.base if g else 0.0)
        out.append("  ROIIC base: " + (full.how if full else "not derivable"))
        out.append("  ROIIC bear: " + (worst.how if worst else "not derivable"))
    c = cycle(h)
    out.append("  cycle: " + c.how)
    return "\n".join(out)


def esef_raw(ticker: str, *, fetched: str = "") -> tuple[dict[str, Any], list[str]]:
    """The history's raw form from the issuer's ESEF packages (HANDOFF A5):
    the packages read by `vss/esef.py` (LEI checked), merged in companyfacts
    shape, through `IFRS_TAGS`. Returns the refusals too."""
    from . import esef
    packages, refused = esef.packages_for(ticker)
    if not packages:
        raise HistoryError(f"{ticker}: no readable ESEF package in sources/"
                           + ("".join(f"\n  refused {r}" for r in refused)))
    source = {"kind": "esef-ixbrl", "fetched": fetched,
              "packages": [{"file": f"sources/{p.path.name}", "sha256": p.sha256,
                            "filed": p.filed, "lei": p.lei}
                           for p in sorted(packages, key=lambda k: k.filed)]}
    raw = from_companyfacts(ticker, esef.merged_facts(packages), fetched=fetched,
                            taxonomy="ifrs-full", source=source)
    capex_own = sorted({c for p in packages for c in p.extensions
                        if re.search(r"invest|purchase|capex|capitalexpenditure", c, re.I)
                        and re.search(r"propert|equipment|leasehold|tangible|fixedasset|plant", c, re.I)})
    if capex_own:
        # the issuer states its capital spend in its own concepts: the
        # standard lines are not the whole, so no capex (and no owner
        # earnings before the window) is formed
        raw["rows"] = [r for r in raw["rows"] if r["field"] != "capex"]
        raw.pop("owner_earnings_before_window", None)
        source["capex_withheld"] = ("the issuer tags capital expenditure in its own "
                                    "extension concepts, which are not read: " + ", ".join(capex_own))
    own = sorted({c for p in packages for c in p.extensions if re.search(r"borrow|debt|loan", c, re.I)})
    if own:
        # the issuer states (some of) its borrowings in its own concepts:
        # the standard legs are not the whole, so no net debt is formed
        raw["rows"] = [r for r in raw["rows"] if r["field"] != "net_debt"]
        source["net_debt_withheld"] = ("the issuer tags borrowings in its own extension "
                                       "concepts, which are not read: " + ", ".join(own))
    return raw, refused


def run_history(*, ticker: str, xbrl: bool = False, write: bool = False,
                check_only: bool = False, directory: Path | None = None,
                cik: int | None = None, esef: bool = False) -> tuple[int, str]:
    directory = Path(directory or HISTORY_DIR)
    if xbrl or esef:
        from datetime import date as _date
        if esef:
            raw, refused = esef_raw(ticker, fetched=_date.today().isoformat())
        else:
            from .xbrl import fetch_company_facts
            cik = cik or _cik(ticker)
            if cik is None:
                return 2, f"{ticker}: no cik on the watchlist entry"
            raw = from_companyfacts(ticker, fetch_company_facts(cik),
                                    fetched=_date.today().isoformat())
        h = parse(raw, path=f"{ticker} ({'ESEF packages' if esef else 'companyfacts'})")
        text = dump(raw)
        if write:
            directory.mkdir(parents=True, exist_ok=True)
            target = directory / f"{ticker}.yaml"
            if target.exists():
                existing = yaml.safe_load(target.read_text(encoding="utf-8")) or {}
                # EVERY declaration the tags do not state is kept, not a
                # list of names: until 2026-12-21 the list missed
                # `declared_cyclical` (NVR: a refresh dropped B7's guard and
                # a bear of 4,551 appeared where it is DATA MISSING) and
                # `one_year_forgiven` (HRB, DECK).
                for k, v in existing.items():
                    if k not in raw and k != "owner_earnings_before_window":
                        raw[k] = v
                # the sources the kept business sentence cites stay, and
                # so do the hand-read rows (ALV's organic growth, NVR's
                # E147 lines): a rewrite refreshes the tags only
                for k, v in (existing.get("sources") or {}).items():
                    if k != "xbrl":
                        raw["sources"].setdefault(k, v)
                # a kept row with no unit of its own was read in the OLD
                # file's money unit; it keeps that unit, stated, so a merge
                # into a file of another unit cannot rescale it (ACAD.ST's
                # hand-read rows are millions; the tagged rows are whole)
                old_unit = existing.get("money_unit")
                kept = []
                for r in existing.get("rows") or []:
                    if r.get("source") == "xbrl":
                        continue
                    if (old_unit and old_unit != raw.get("money_unit") and not r.get("unit")
                            and r.get("field") not in ("shares", "organic_growth_pct")):
                        r = {**r, "unit": old_unit}
                    kept.append(r)
                raw["rows"] += kept
                text = dump(raw)
                h = parse(raw, path=str(target))     # the summary is of what was written
            atomic.write_text(target, text)
            return 0, f"wrote {target}\n{summary(h)}"
        return 0, text + "\n" + summary(h)
    h = load(ticker, directory=directory)
    if h is None:
        return 2, f"{ticker}: no {directory}/{ticker}.yaml"
    fails = check(h)
    if check_only:
        if fails:
            return 1, f"{ticker}: {len(fails)} row(s) FAIL\n" + "\n".join("  " + f for f in fails)
        return 0, f"{ticker}: every hand-read row PASSES against its PDF"
    head = (f"read-back: {len(fails)} FAIL" if fails else "read-back: PASS")
    return (1 if fails else 0), head + "\n" + summary(h)
