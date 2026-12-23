"""The debt of a US filer, read off its SEC tags.

One reader for the machine's bridge (`tools/backtest/method.py`, M4) and for
the invested capital of `vss/history.py` (E142, E145). Until 2026-12-23 the
history had its own, which knew LongTermDebt and four parts of it and wrote a
debt of ZERO for a filer that uses other lines: 912 company-years of 7,479,
against a second source.
"""
from __future__ import annotations

from datetime import date, timedelta

#: M4's debt, each tuple read FIRST-PRESENT (one tag of a tuple, never a sum
#: of two, which may be the same debt twice). 2026-11-15 the lists were
#: widened after AKAM (convertibles only: ConvertibleLongTermNotesPayable /
#: ConvertibleNotesPayableCurrent), DHI (NotesPayable) and OMC
#: (NotesPayable / LongTermNotesPayable) read as debt-free.
DEBT_WHOLE = ("LongTermDebt", "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities",
              "DebtLongtermAndShorttermCombinedAmount", "NotesPayable",
              "DebtAndCapitalLeaseObligations", "UnsecuredDebt")
DEBT_LONG = ("LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations",
             "LongTermNotesPayable", "SeniorNotes", "SeniorLongTermNotes",
             "ConvertibleLongTermNotesPayable", "ConvertibleDebtNoncurrent",
             "OtherLongTermDebtNoncurrent",
             # the only line of CDNS to 2022 and of ROL: 391 quarters, 347 nearer a second source
             "UnsecuredLongTermDebt", "LongTermLineOfCredit")
DEBT_CURRENT = ("LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent",
                "ConvertibleNotesPayableCurrent", "ConvertibleDebtCurrent")
#: every debt due within a year: the current part, the borrowings and the paper
DEBT_ALL_CURRENT = "DebtCurrent"
DEBT_SHORT = ("ShortTermBorrowings", "CommercialPaper")
#: whole tags that already hold the short-term borrowings: nothing is added to them
DEBT_INCLUDES_SHORT = ("DebtLongtermAndShorttermCombinedAmount", "DebtAndCapitalLeaseObligations")
DEBT_WHOLE_LONG = tuple(t for t in DEBT_WHOLE if t not in DEBT_INCLUDES_SHORT)
#: a long-term line equal to this one already holds what falls due within the year
DEBT_LONG_AND_DUE = "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities"
#: two figures this close can be one line on two tags (YUM 2,146m and 2,141m) ...
SAME_LINE = 0.01
#: ... and are, where another end within TWIN_DAYS shows it, or fewer than TWIN_ENDS can
TWIN_DAYS, TWIN_ENDS = 800, 3
#: a current part above the implied one by the paper, within this share of it, carries the paper (PH)
CARRIES_SHORT = 0.03
#: the filer's own total counts where it stands this far above what the lines
#: give (LAD 2,392m of 506m, WPC 4,493m of 1,476m, KLAC, PTC); nearer than that
#: it is the principal beside the carrying amount (AVGO 61,079m and 59,419m)
OWN_TOTAL_ABOVE = 0.05
#: noncurrent and current part make up the whole line: the parts are the debt
PARTS_ARE_WHOLE = 0.9
#: read only where a balance sheet has NO debt line at all: a filer that says
#: it owes or drew more than the floor is not debt-free, its debt is unread (TXT)
DEBT_MATURITIES = tuple(f"LongTermDebtMaturitiesRepaymentsOfPrincipal{x}" for x in (
    "InNextTwelveMonths", "RemainderOfFiscalYear", "InYearTwo", "InYearThree", "InYearFour",
    "InYearFive", "AfterYearFive"))
DEBT_DRAWN = ("ProceedsFromLinesOfCredit", "ProceedsFromLongTermLinesOfCredit", "ProceedsFromIssuanceOfDebt",
              "ProceedsFromIssuanceOfLongTermDebt", "ProceedsFromIssuanceOfSeniorLongTermDebt",
              "ProceedsFromIssuanceOfLongTermDebtAndCapitalSecuritiesNet", "ProceedsFromNotesPayable",
              "ProceedsFromBankDebt", "ProceedsFromConvertibleNotesPayable", "ProceedsFromIssuanceOfSecuredDebt",
              "ProceedsFromIssuanceOfUnsecuredDebt", "ProceedsFromRelatedPartyDebt",
              "ProceedsFromIssuanceOfOtherLongTermDebt", "ProceedsFromOtherDebt", "ProceedsFromShortTermDebt",
              "ProceedsFromIssuanceOfMediumTermNotes")
DEBT_REPAID = ("RepaymentsOfLinesOfCredit", "RepaymentsOfLongTermLinesOfCredit", "RepaymentsOfDebt",
               "RepaymentsOfLongTermDebt", "RepaymentsOfSeniorDebt",
               "RepaymentsOfLongTermDebtAndCapitalSecurities", "RepaymentsOfNotesPayable",
               "RepaymentsOfBankDebt", "RepaymentsOfConvertibleDebt", "RepaymentsOfSecuredDebt",
               "RepaymentsOfUnsecuredDebt", "RepaymentsOfRelatedPartyDebt", "RepaymentsOfOtherDebt",
               "RepaymentsOfOtherLongTermDebt", "RepaymentsOfShortTermDebt",
               "RepaymentsOfMediumTermNotes")
#: lines that are already borrowings less repayments
DEBT_NET_FLOW = ("ProceedsFromRepaymentsOfCommercialPaper", "ProceedsFromRepaymentsOfShortTermDebt",
                 "ProceedsFromRepaymentsOfShortTermDebtMaturingInThreeMonthsOrLess",
                 "ProceedsFromRepaymentsOfLinesOfCredit", "ProceedsFromRepaymentsOfDebt")
#: how near the cash flow must bring the older debt to the newer (currency, discounts)
PAID_DOWN_WITHIN = 0.15
DRAWN_YEARS = 5
DEBT_DRAWN_FLOOR = 50e6
#: How far back the debt may be read when the newest balance sheet tags it
#: only in the filer's own elements (TMUS: LongTermDebt in the 10-K of
#: 2025-12-31, none in the 10-Qs after it). Cash is then read at that same
#: end, so the balance sheet is one balance sheet.
DEBT_STALE_DAYS = 400
#: The interest check: a year's interest paid that the debt read cannot
#: carry at this rate, plus this floor, means debt the tags did not show
#: (GM, NVR, PCAR state theirs in their own elements). No value is struck
#: on it: the debt is UNREAD, never zero.
DEBT_RATE_CEILING = 0.08
DEBT_INTEREST_FLOOR = 10e6


def _gaap(cut: dict) -> dict:
    return cut.get("facts", {}).get("us-gaap", {})


def instants(cut: dict, tag: str) -> dict[str, float]:
    """Balance-sheet end -> value from 10-K and 10-Q, newest filing of an end."""
    best: dict[str, tuple[str, float]] = {}
    for unit, rows in _gaap(cut).get(tag, {}).get("units", {}).items():
        if unit != "USD":
            continue
        for r in rows:
            if "start" in r or r.get("form") not in ("10-K", "10-Q", "10-K/A", "10-Q/A"):
                continue
            prev = best.get(r["end"])
            if prev is None or r["filed"] > prev[0]:
                best[r["end"]] = (r["filed"], float(r["val"]))
    return {e: v for e, (_, v) in best.items()}


def _same(a: float, b: float) -> bool:
    return abs(a - b) <= SAME_LINE * max(abs(a), abs(b))


class _DebtLines:
    """The debt lines of one filer, each as {balance-sheet end: value}."""

    def __init__(self, cut: dict):
        self.whole = {t: instants(cut, t) for t in DEBT_WHOLE}
        self.long = {t: instants(cut, t) for t in DEBT_LONG}
        self.current = {t: instants(cut, t) for t in DEBT_CURRENT}
        self.all_current = instants(cut, DEBT_ALL_CURRENT)
        self.borrowings, self.paper = (instants(cut, t) for t in DEBT_SHORT)
        #: a ceiling: RBC tagged a DebtCurrent of 493m under current liabilities of 283m
        self.liabilities_current = {} if cut.get("vendor") else instants(cut, "LiabilitiesCurrent")

    @staticmethod
    def first(lines: dict, end: str, among=None) -> tuple[float | None, str | None]:
        for tag, by_end in lines.items():
            if end in by_end and (among is None or tag in among):
                return by_end[end], tag
        return None, None

    def due(self, end: str) -> tuple[float | None, str | None]:
        """The current part of the long-term debt: tagged, or the whole line
        less the noncurrent one."""
        c, tag = self.first(self.current, end)
        if c is None:
            w, wt = self.first(self.whole, end, DEBT_WHOLE_LONG)
            long_, _ = self.first(self.long, end)
            if w is not None and long_ is not None and w > long_:
                return w - long_, wt
        return c, tag

    def short(self, end: str) -> float:
        """The borrowings beside it. The paper is one of the borrowings, never
        added to them."""
        return max(self.borrowings.get(end, 0.0), self.paper.get(end, 0.0))

    def one_line(self, end: str) -> bool:
        """Whether the short borrowings and the current part are ONE line on
        two tags. Equal once is a coincidence (ELV 1,275m and 1,275m in 2017,
        HOG 499m and 498m), equal at another end too is a habit (ICE, DOV, IBM):
        337 of 491 such ends over 718 filers, against a second source. With
        fewer than TWIN_ENDS others to ask, equal is one line."""
        short, due = self.short(end), self.due(end)[0]
        if not short or not due or not _same(short, due):
            return False
        total, _ = self.first(self.whole, end, DEBT_INCLUDES_SHORT)
        base, _ = self.first(self.long, end)
        if total is not None and base is not None:       # the filer's own sum settles it
            return abs(total - (base + due)) < abs(total - (base + due + short))
        near = [e for e in {*self.borrowings, *self.paper}
                if e != end and abs((date.fromisoformat(e) - date.fromisoformat(end)).days) <= TWIN_DAYS
                and self.short(e) and self.due(e)[0]]
        return len(near) < TWIN_ENDS or any(_same(self.short(e), self.due(e)[0]) for e in near)

    def due_within_a_year(self, end: str) -> float:
        """All debt due within a year, each borrowing counted once."""
        c, short = self.due(end)[0], self.short(end)
        every = self.all_current.get(end)
        if every is not None and every >= (c or 0.0) and every <= self.liabilities_current.get(end, every):
            return max(every, self.borrowings.get(end, 0.0))      # it holds the others
        if c is None or not short:
            return (c or 0.0) + short
        borrowings, paper = self.borrowings.get(end), self.paper.get(end)
        if self.one_line(end) or (borrowings and paper and _same(borrowings, c + paper)):
            return max(short, c)
        w, _ = self.first(self.whole, end, DEBT_WHOLE_LONG)
        long_, _ = self.first(self.long, end)
        if (w is not None and long_ is not None and w > long_
                and abs(c - (w - long_) - short) <= CARRIES_SHORT * short):
            return c                                 # PH: 4,744m "current" of a 1,906m current part
        return c + short


def debt_at(cut: dict, end: str, lines: _DebtLines | None = None) -> tuple[float, tuple[str, ...]]:
    """(debt, the long-term tags it was read from) on the balance sheet at
    `end`. Both the whole line and the parts are formed. Where the parts
    account for the whole line, they are the debt; else the LARGER is: MAR
    tags a stray 23m as LongTermDebt beside 16.8bn in its parts, TPR 1,960m
    beside 2,597m. A vendor cut (Nordic) states one total and its parts are
    read only where that total is empty.

    The short-term debt is counted ONCE (2026-12-22): until then commercial
    paper was added to the short-term borrowings it is a part of (LIN 4.3bn,
    PEP 4.8bn), and a current part to its own twin (IBM 7.0bn, DOV 0.7bn)."""
    lines = lines or _DebtLines(cut)
    whole, wt = lines.first(lines.whole, end)
    long_, lt = lines.first(lines.long, end)
    due, ct = lines.due(end)
    every = lines.all_current.get(end)
    holds_all = wt in DEBT_INCLUDES_SHORT
    if cut.get("vendor") and whole is not None:
        return whole + (0.0 if holds_all else lines.short(end)), (wt,)
    both, borrowed = lines.whole[DEBT_LONG_AND_DUE].get(end), lines.borrowings.get(end)
    if (long_ is not None and both is not None and borrowed is not None
            and _same(long_, both) and lines.first(lines.current, end)[0]
            and lines.first(lines.whole, end, DEBT_INCLUDES_SHORT)[0] is None):
        # CVX: 39,781m on both, its own total is that and the 977m of borrowings
        # on the balance sheet. The 10,918m of DebtCurrent is before 9,941m of it
        # was moved to the long line. Where no borrowings are stated beside it
        # (BALL), or the filer states its own total (ITT), this says nothing.
        return both + (0.0 if lines.one_line(end) else borrowed), (lt,)
    current = lines.due_within_a_year(end)
    readings = []
    if long_ is not None or due is not None or every is not None:
        part_tags = tuple(x for x in (lt, ct if due is not None else DEBT_ALL_CURRENT) if x)
        readings.append(((long_ or 0.0) + current, part_tags))
    if whole is not None and holds_all:
        readings.append((whole, (wt,)))
    elif whole is not None:
        parts = (long_ or 0.0) + current
        complete = long_ is not None and (long_ + (due or 0.0) >= PARTS_ARE_WHOLE * whole
                                          or abs(whole - parts) <= SAME_LINE * whole)
        beside = 0.0 if complete else current - due if due is not None else lines.short(end)
        readings.append((whole + beside, (wt,)))
    total, tt = lines.first(lines.whole, end, DEBT_INCLUDES_SHORT)
    if (total is not None and not holds_all and not cut.get("vendor")
            and total > (1 + OWN_TOTAL_ABOVE) * max((v for v, _ in readings), default=current)):
        return total, (tt,)
    if not readings:
        return current, ()
    return max(readings, key=lambda r: r[0])


def _flows(cut: dict, tags: tuple[str, ...]) -> dict[tuple[str, str], list[float]]:
    out: dict[tuple[str, str], list[float]] = {}
    for tag in tags:
        for r in _gaap(cut).get(tag, {}).get("units", {}).get("USD", ()):
            if "start" in r and r.get("form") in ("10-K", "10-Q", "10-K/A", "10-Q/A"):
                out.setdefault((r["start"], r["end"]), []).append(float(r["val"]))
    return out


def _owed_at_least(cut: dict, end: str) -> tuple[float, str]:
    """The least a filer with no debt line can owe at `end`.

    Its maturity table within DEBT_STALE_DAYS says it outright. Else its cash
    flow does: a debt is never negative, so what it borrowed less what it
    repaid over the last one, two ... DRAWN_YEARS years is a floor under what
    it owes. EME drew 525m in 2025 and repaid it: nothing. Of several lines of
    borrowings the largest is taken, of repayments all: the floor errs low."""
    floor = (date.fromisoformat(end) - timedelta(days=DEBT_STALE_DAYS)).isoformat()
    owed: dict[str, float] = {}
    for tag in DEBT_MATURITIES:
        for e, v in instants(cut, tag).items():
            if floor <= e <= end:
                owed[e] = owed.get(e, 0.0) + v
    # less what was repaid since the table (SFM: 125m at the end of 2023, repaid in 2024)
    owed = {e: v + min(0.0, _borrowed_between(cut, e, end) or 0.0) for e, v in owed.items()}
    found = [(max(owed.values()), "of long-term debt falling due in its maturity table")] if owed else []
    drawn, repaid = _flows(cut, DEBT_DRAWN), _flows(cut, DEBT_REPAID)
    net = {k: max(v) - sum(set(repaid.get(k, ()))) for k, v in drawn.items()}
    net |= {k: -sum(set(v)) for k, v in repaid.items() if k not in net}
    days = {k: (date.fromisoformat(k[1]) - date.fromisoformat(k[0])).days for k in net}
    years = {k[1]: v for k, v in net.items() if 340 < days[k] < 385 and k[1] <= end}
    if years and max(years) >= floor:
        newest = max(years)
        since = [v for k, v in net.items() if k[1] == end and end > newest
                 and abs((date.fromisoformat(k[0]) - date.fromisoformat(newest)).days) <= 7]
        total = since[0] if since else 0.0
        oldest = date.fromisoformat(newest) - timedelta(days=366 * DRAWN_YEARS)
        for y in sorted((y for y in years if date.fromisoformat(y) > oldest), reverse=True):
            total += years[y]
            found.append((total, f"borrowed net of repayments since the start of the year to {y}"))
    return max(found, default=(0.0, ""))


def cannot_carry(interest: float | None, debt: float) -> bool:
    return interest is not None and abs(interest) > DEBT_RATE_CEILING * debt + DEBT_INTEREST_FLOOR


def debt_by_year(cut: dict, interest: dict[str, float]) -> dict[str, float]:
    """The debt at each year end of `interest` (end -> interest paid, or None).

    A year with no debt line at all is debt-free only where nothing says
    otherwise: where the filer drew more than DEBT_DRAWN_FLOOR or paid interest
    that the borrowings read cannot carry, the year is left out -- DATA MISSING,
    not zero. Of 138 such years that drew, 100 owed (a second source). The
    vendor's own statements (Nordic, EODHD) state a total: none there is none."""
    lines = _DebtLines(cut)
    out: dict[str, float] = {}
    for end, paid in interest.items():
        debt, tags = debt_at(cut, end, lines)
        if not tags and not cut.get("vendor") and (
                cannot_carry(paid, debt)
                or not debt and _owed_at_least(cut, end)[0] > DEBT_DRAWN_FLOOR):
            continue
        out[end] = debt
    return out


def _ends_of_year(ends, end: str | None) -> list[str]:
    """The balance sheets of the year to `end`, the one it opened with included."""
    if not end:
        return []
    opened = (date.fromisoformat(end) - timedelta(days=375)).isoformat()
    return sorted(e for e in ends if opened <= e <= end)


def _net_run(drawn: list[float], repaid: list[float], net: list[float]) -> float:
    return sum(set(drawn)) - sum(set(repaid)) + sum(set(net))


def _borrowed_between(cut: dict, a: str, b: str) -> float | None:
    """Borrowings less repayments from balance sheet `a` to `b`, off the cash
    flow statement's running totals; None where they do not cover the way."""
    drawn, repaid, net = _flows(cut, DEBT_DRAWN), _flows(cut, DEBT_REPAID), _flows(cut, DEBT_NET_FLOW)
    run: dict[tuple[str, str], float] = {}
    for k in {*drawn, *repaid, *net}:
        run[k] = _net_run(drawn.get(k, []), repaid.get(k, []), net.get(k, []))
    day = date.fromisoformat
    total, at = 0.0, a
    for _ in range(3):                                  # at most two year ends lie between
        if day(at) >= day(b):
            return total
        near = lambda s, d: abs((day(s) - day(d)).days) <= 7  # noqa: E731
        year = {k: v for k, v in run.items() if k[0] <= at < k[1] <= b and not near(k[0], at)}
        fresh = {k: v for k, v in run.items() if near(k[0], at)}
        # inside a year: its running total later on less the one up to here
        for (s, e), v in sorted(year.items(), key=lambda x: x[0][1], reverse=True):
            so_far = next((w for (s2, e2), w in run.items() if e2 == at and near(s2, s)), None)
            if so_far is not None:
                total, at = total + v - so_far, e
                break
        else:
            reach = [k for k in fresh if k[1] <= b and (k[1] == b or 340 < (day(k[1]) - day(k[0])).days < 385)]
            if not reach:
                return None
            k = max(reach, key=lambda k: k[1])
            total, at = total + fresh[k], k[1]
    return total if day(at) >= day(b) else None


def _paid_down(cut: dict, then: float, then_end: str, debt: float, end: str) -> bool:
    """Whether the cash flow statement shows the debt going from `then` to
    `debt`. A debt whose tags fell away shrinks without a repayment: ADI
    borrowed 7.6bn in 2017 and read 300m, SUI, ESS and PLD alike."""
    borrowed = _borrowed_between(cut, then_end, end)
    return borrowed is not None and abs(then + borrowed - debt) <= PAID_DOWN_WITHIN * then
