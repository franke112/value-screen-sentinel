"""The checks a single file cannot make on itself (improvement round 2).

Planted in our own stores on 2026-12-22, a cash balance with the wrong sign
reached a finished value in seven names, a cash flow ten times too large
passed in every one, and a debt missing from the latest balance sheet passed
the gate and killed the valuation with a `TypeError`. Three questions, each
asked of the figures the basis READS:

  1. `wrong_signs`: a figure that cannot be negative, or an outflow that must be.
  2. `against_history`: the store against `config/history/<TICKER>.yaml`. The
     two are read apart from each other and share revenue, operating profit,
     operating cash flow and capital spend: 540 of the 558 figures they share
     were the same to half a percent. No basis year on file was further off
     than 1.5 times (GM, whose store is the automotive business alone, E171).
  3. `roll_gaps`: a net-debt leg the year-end states and the latest balance
     sheet does not.

  4. `out_of_scale`: a figure many times the sales of its own year. The unit
     test compares a figure with its neighbour year and is silent where the
     store holds one year (DHI, YELP, RKT.L: a cash balance of a thousand
     times the true one passed).
  5. `debt_steps`: a debt several times what it was at the year-end. A company
     can borrow that much; the page says it.

Each returns (subject, detail) pairs; `manual.section5_gate` decides what
stops and what is only said. Nothing here is a decision rule: it asks whether
a figure was READ right.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from . import yamlio

if TYPE_CHECKING:
    from .history import History
    from .manual import Basis, ManualFile

#: a stock or a sale that cannot be below zero
NEVER_NEGATIVE = frozenset((
    "cash_and_equivalents", "revenue", "total_assets", "gross_debt",
    "financial_liabilities_current", "financial_liabilities_noncurrent",
    "lease_liabilities", "operating_lease_liabilities", "asset_retirement_obligation",
    "prepaid_delivery_obligation", "other_current_financial_assets",
    "diluted_weighted_average_shares", "shares_point_in_time",
    "shares_outstanding_period_end"))
#: an outflow this schema states as a negative number: section 5 SUMS it
NEVER_POSITIVE = frozenset(("capex_combined", "capex_ppe", "capex_intangibles"))

#: Two readings of one year further apart than this are not two definitions of
#: the same figure (a restated year, leases in or out) but a slip.
FACTOR_STOPS = 3.0
#: ... and further apart than this is said on the page.
SHARE_SAID = 0.10
#: Four quarters against the last full year: one quarter ten times too large
#: makes the window about 3.25 times the year, and a real one seldom doubles.
FACTOR_WINDOW = 2.0

#: The largest of these over a year's sales in our stores is 0.96 (ZTS's debt,
#: 2026-12-23); a slip of a thousand is hundreds, or tens for a small line.
SCALE_STOPS = 10.0
SCALED = ("cash_and_equivalents", "short_term_investments", "financial_liabilities_current",
          "financial_liabilities_noncurrent", "gross_debt", "operating_cash_flow", "operating_income",
          "capex_combined", "capex_ppe", "capex_intangibles", "interest_paid")
#: a debt this many times the year-end's, and by at least this share of sales
DEBT_STEP, DEBT_STEP_OF_SALES = 3.0, 0.05
#: the year-end's debt less cash this far from the history's, as a share of the larger of the two, is
#: said: a tenth and a hundredth of sales (SFM's leases), or less where one borrowing line is not stated
NET_DEBT_SAID, NET_DEBT_SAID_ONE_LEG, NET_DEBT_OF_SALES = 0.10, 0.03, 0.01

#: store field -> history field
SHARED = (("revenue", "revenue"), ("operating_income", "operating_profit"),
          ("operating_cash_flow", "operating_cash_flow"), ("capex", "capex"))


def wrong_signs(figures) -> list[tuple[str, str]]:
    out = []
    for f in figures:
        if not f.present or not f.value:
            continue
        if f.name in NEVER_NEGATIVE and f.value < 0:
            why = "cannot be below zero"
        elif f.name in NEVER_POSITIVE and f.value > 0:
            why = "is an outflow, stated as a negative number here, and would be ADDED to the cash flow"
        else:
            continue
        out.append((f"{f.period or 'latest balance sheet'} {f.name}", f"{f.value:,.4g} {why}"))
    return out


@lru_cache(maxsize=256)
def _history(path: str, stamp: int) -> "History":
    from .history import parse
    return parse(yamlio.load(Path(path).read_text(encoding="utf-8")) or {}, path=path)


def history_path(parsed: "ManualFile") -> Path | None:
    """Where this store's history belongs: `config/history/` next to
    `config/manual/`. A draft or a file read from elsewhere has no such place."""
    p = Path(parsed.path)
    return p.parent.parent / "history" / p.name if p.parent.name == "manual" else None


def history_of(parsed: "ManualFile") -> "History | None":
    h = history_path(parsed)
    return _history(str(h), h.stat().st_mtime_ns) if h is not None and h.exists() else None


def _capex(entry) -> float | None:
    whole = entry.value("capex_combined")
    if whole is not None:
        return whole
    ppe = entry.value("capex_ppe")
    return None if ppe is None else ppe + (entry.value("capex_intangibles") or 0.0)


class _Window:
    """The four quarters a TTM basis stands on, as one entry."""

    def __init__(self, periods):
        self.periods, self.period_end = periods, periods[-1].period_end

    def value(self, name: str) -> float | None:
        got = [p.value(name) for p in self.periods]
        return None if any(v is None for v in got) else sum(got)


def _years(parsed: "ManualFile", basis: "Basis") -> list[tuple[int, object]]:
    """The basis's year and the two before it: what the normalised cash flow
    is the mean of (E140)."""
    from .manual import ANNUAL_MONTHS, period_months
    rows = [(e.fiscal_year, e) for e in parsed.annual]
    held = {y for y, _ in rows}
    rows += [(int(str(e.period)[:4]), e) for e in parsed.periods
             if period_months(e.period) == ANNUAL_MONTHS and str(e.period)[:4].isdigit()
             and int(str(e.period)[:4]) not in held]
    return sorted((r for r in rows if r[1].period_end <= basis.end),
                  key=lambda r: r[1].period_end)[-3:]


def _pair(entry, theirs: dict, name: str, unit: float) -> tuple[float | None, float | None]:
    a, b = (_capex(entry) if name == "capex" else entry.value(name)), theirs
    if a is None or b is None:
        return None, None
    # the history states capital spend as a positive number
    return (abs(a * unit), abs(b)) if name == "capex" else (a * unit, b)


def _apart(a: float, b: float, factor: float = FACTOR_STOPS) -> bool:
    if not a or not b:
        return a != b
    return not 1 / factor < a / b < factor     # another sign is below the floor


def against_history(parsed: "ManualFile", basis: "Basis", history: "History"
                    ) -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[str]]:
    """(what stops, what is only said, what the history could not answer).

    A YEAR is held against the same year. The four quarters of a TTM basis are
    held against the newest year of the history, which is another window: a
    sale that is three times last year's stops, a cash flow is only said,
    since one quarter's working capital can move it that far.
    """
    from .manual import UNIT_SCALE
    if history.currency != parsed.reporting_currency:
        return [("reporting_currency", f"the store is in {parsed.reporting_currency}, "
                                       f"the history in {history.currency}")], [], []
    unit = UNIT_SCALE[parsed.money_unit]
    stops, said, unanswered = [], [], []

    def words(a: float, b: float) -> str:
        return (f"the store says {a:,.0f} and the history {b:,.0f} "
                f"({parsed.reporting_currency}, whole units)")

    for year, entry in _years(parsed, basis):
        for name, field in SHARED:
            stated = _capex(entry) if name == "capex" else entry.value(name)
            a, b = _pair(entry, history.series(field).get(year), name, unit)
            if a is None:
                if stated is not None:
                    unanswered.append(f"FY{year} {name}")
            elif _apart(a, b):
                stops.append((f"FY{year} {name}", words(a, b)))
            elif b and abs(a / b - 1) > SHARE_SAID:
                said.append((f"FY{year} {name}", words(a, b)))
    if basis.kind == "ttm":
        window = _Window(basis.periods)
        for name, field in SHARED:
            years = history.series(field)
            a, b = _pair(window, years[max(years)] if years else None, name, unit)
            if a is None:
                if years and any((_capex(q) if name == "capex" else q.value(name)) is not None
                                 for q in basis.periods):
                    unanswered.append(f"{basis.label} {name} (a quarter does not state it)")
                continue
            row = (f"{basis.label} {name}", f"{words(a, b)} for FY{max(years)}")
            if name == "revenue" and _apart(a, b):
                stops.append(row)
            elif _apart(a, b, FACTOR_WINDOW):
                said.append(row)
    return stops, said + debt_beside_history(parsed, basis, history, unit), unanswered


def debt_beside_history(parsed: "ManualFile", basis: "Basis", history: "History", unit: float
                        ) -> list[tuple[str, str]]:
    """The newest year's debt less cash against the history's, which reads it
    off the filer's tags. Over 24 names and 110 years (2026-12-23) the two
    agree within 3 %, except where they mean to differ: GM's finance arm is
    left out of the store (E171)."""
    years = _years(parsed, basis)
    if not years:
        return []
    year, entry = years[-1]
    theirs, cash = history.series("net_debt").get(year), entry.value("cash_and_equivalents")
    legs = [entry.value(n) for n in ("financial_liabilities_current", "financial_liabilities_noncurrent")]
    if theirs is None or cash is None or legs == [None, None]:
        return []
    debt, cash = sum(v or 0.0 for v in legs) * unit, cash * unit
    gap, sales = abs(debt - cash - theirs), abs(entry.value("revenue") or 0.0) * unit
    limit = NET_DEBT_SAID if None not in legs else NET_DEBT_SAID_ONE_LEG
    if gap <= max(limit * max(debt, cash), NET_DEBT_OF_SALES * sales):
        return []
    return [(f"FY{year} borrowings less cash", f"the store says {debt - cash:,.0f} and the history "
             f"{theirs:,.0f} ({parsed.reporting_currency}, whole units)"
             + ("" if None not in legs else "; one of the two borrowing lines is not stated in the store"))]


def roll_gaps(parsed: "ManualFile", basis: "Basis", rolled: "Basis") -> list[tuple[str, str]]:
    """Net-debt legs the year-end states and the balance sheet the bridge
    stands on does not, after everything that is carried has been carried."""
    from .manual import NET_DEBT_LEGS, resolve_on_basis, unsplit_current_leg
    out = []
    for name in NET_DEBT_LEGS:            # cash is one of them
        if resolve_on_basis(parsed, rolled, name).value is not None:
            continue
        before = resolve_on_basis(parsed, basis, name).value
        if before is None or (name == "financial_liabilities_current"
                              and unsplit_current_leg(parsed, rolled)):
            continue
        twin = {"financial_liabilities_noncurrent": "financial_liabilities_current",
                "financial_liabilities_current": "financial_liabilities_noncurrent"}.get(name)
        now = resolve_on_basis(parsed, rolled, twin).value if twin else None
        out.append((f"{name} at {rolled.end.isoformat()}",
                    f"{before:,.4g} at the year-end {basis.end.isoformat()} and not stated since"
                    + (f" (`{twin}` stands at {now:,.4g} there: if the debt moved to that line, "
                       f"this one is a zero, and has to say so)" if now else "")))
    return out


def _sales(parsed: "ManualFile", basis: "Basis") -> float | None:
    from .manual import resolve_on_basis
    v = resolve_on_basis(parsed, basis, "revenue").value
    if v:
        return abs(v)
    return next((abs(v) for _, e in reversed(_years(parsed, basis)) if (v := e.value("revenue"))), None)


def out_of_scale(parsed: "ManualFile", basis: "Basis", rolled: "Basis | None") -> list[tuple[str, str]]:
    """Figures of the basis, and of the balance sheet it is rolled to, more
    than `SCALE_STOPS` times the year's sales."""
    from .manual import resolve_on_basis
    sales = _sales(parsed, basis)
    if not sales:
        return []
    out = []
    for where in (basis, rolled):
        for name in SCALED if where is not None else ():
            v = resolve_on_basis(parsed, where, name).value
            if v is not None and abs(v) > SCALE_STOPS * sales:
                out.append((f"{name} at {where.end.isoformat()}",
                            f"{v:,.4g} is {abs(v) / sales:,.0f} times the year's sales of {sales:,.4g}"))
    return out


def debt_steps(parsed: "ManualFile", basis: "Basis", rolled: "Basis | None") -> list[tuple[str, str]]:
    from .manual import resolve_on_basis
    sales = _sales(parsed, basis)
    if rolled is None or not sales:
        return []
    legs = ("financial_liabilities_current", "financial_liabilities_noncurrent")
    before, now = ([resolve_on_basis(parsed, b, leg).value for leg in legs] for b in (basis, rolled))
    if None in before or None in now:
        return []
    a, b = sum(before), sum(now)
    if b - a <= DEBT_STEP_OF_SALES * sales or (a > 0 and b / a < DEBT_STEP):
        return []
    return [(f"debt at {rolled.end.isoformat()}",
             f"{b:,.4g} against {a:,.4g} at the year-end {basis.end.isoformat()}")]
