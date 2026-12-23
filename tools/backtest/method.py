"""The method's core on one name and one date, without the engine's store
(backtest path 1, owner 2026-10-29).

The pilot (reference/backtest/PILOT-2018.md) found that the engine values 1
name of 50 off tags alone: live, a session completes the store by hand. This
module tests the IDEA, not that code path. It takes the facts cut at the
test date (`pit.clip`) and the history the engine would have built from them
(`pit.history_at`), and applies the rules below and nothing else. Every rule
the engine has and this lacks, or that is replaced, is named here; a figure
the rules cannot give is a refusal in `status`, never a silent default.

FROM THE ENGINE, UNCHANGED: E144's derived growth, E143's cycle levels,
E142's ROIIC and deal-programme value, E145's Q1-Q4, the ten-year DCF at
r 9.5% with 2.5% terminal growth (`valuation.equity_value_per_share`).

THE RULES THAT REPLACE A SESSION'S HAND (each a column on the row):

M1  FCF0 (E140(1)) = mean of the last three fiscal years of
    OCF - cash effect of operating working capital - capex - SBC
    + (interest paid - interest income) x (1 - t). OCF and capex must be
    tagged in all three years, the newest cash-flow year among them, or the
    name is refused. A year with no
    working-capital, SBC or interest tag takes zero for it, and the count of
    such zeros is on the row. The income side since 2026-12-21, as E34.1 has
    it in the engine: the cash that earns it is credited whole in M4, so
    leaving the income in the flow counted that cash twice (BKNG 921m a
    year, a tenth of its flow). Capex sums the property, intangible and
    software lines (`history.XBRL_CAPEX_BESIDE`).
M2  Working capital per year: `IncreaseDecreaseInOperatingCapital` where
    tagged; else one tag per group (receivables, inventories, prepaid and
    other, payables, accrued, deferred revenue), the first of each group's
    list; the combined payables-and-accrued tag only where neither part is
    tagged (E140's combined-tag rule). Homebuilders (SIC 1531) keep
    inventory in the flow (E123). A tag larger than 25% of the year's
    revenue is a gross presentation, not a movement (MSFT tags 52bn of
    unearned revenue deferred and the 48bn recognised on its own line),
    and is left out; the count of such drops is `wc_dropped`.
M3  t is 38% for a fiscal year ending before 2018 and 25% after (federal
    35% / 21% plus a typical state); Q1 uses the rate at the test date.
M4  Net debt at the newest balance sheet filed before the test date:
    debt (the larger of LongTermDebt and its parts, plus short-term
    borrowings and commercial paper) - cash and short-term investments (the combined tag
    where stated, else cash plus the investment tags) + minority
    interest. Lease liabilities are not debt (E117: rent is in FCF0).
    Pension deficits are NOT in (E146 is not applied).
M5  Shares: the cover-page count (dei) of the newest filing before the
    test date, all classes summed -- or, where the filer tags none or only a
    stale one, the newest quarter's diluted average; the price is the unadjusted close of
    the same day, so both are on the share basis of the time.
M6  Growth where E144 gives none (fewer than five organic years): the
    lower of revenue CAGR over the years there are (at least three) and
    owner earnings per share CAGR, capped at 4% and floored at -3%; bear
    two points lower, floored at -3%; `growth_source` says FALLBACK.
    Fewer than three years: refused.
M7  No events ledger: deals after the basis are not in the bridge. A
    repeat buyer (acquisitions paid in two of the last three years, mean
    above 1% of revenue) carries E142's deal-programme value at its ROIIC.
M8  §4.2.1, .2, .5, .7 from the tagged quarters (`value.kills`), without
    Gate 3's derived leverage. §4.2.3 and §4.2.6 are not evaluated.

COMPARATORS on the same row (literature review, 2026-10-29): EBIT/EV,
mean FCF / market cap, gross profit / assets (Novy-Marx), Greenblatt's
return on capital, Piotroski's F-score. They need the price, so
`with_price` fills them.
"""
from __future__ import annotations

import math
import statistics
from datetime import date, timedelta

from vss import history as HI
from vss import valuation as VA
from vss.usdebt import (
    DEBT_ALL_CURRENT, DEBT_CURRENT, DEBT_DRAWN_FLOOR, DEBT_LONG, DEBT_STALE_DAYS, DEBT_WHOLE,
    _ends_of_year, _gaap, _owed_at_least, _paid_down, _same,
    cannot_carry, debt_at, instants)

from . import pit as P
from . import value as V

# --- M2: working-capital groups -------------------------------------------
WC_WHOLE = "IncreaseDecreaseInOperatingCapital"
WC_ASSETS = (
    ("IncreaseDecreaseInAccountsReceivable", "IncreaseDecreaseInAccountsAndOtherReceivables",
     "IncreaseDecreaseInReceivables", "IncreaseDecreaseInAccountsAndNotesReceivable"),
    ("IncreaseDecreaseInInventories", "IncreaseDecreaseInRetailRelatedInventories"),
    ("IncreaseDecreaseInPrepaidDeferredExpenseAndOtherAssets", "IncreaseDecreaseInPrepaidExpense",
     "IncreaseDecreaseInOtherCurrentAssets", "IncreaseDecreaseInPrepaidExpensesOther"),
)
WC_PAYABLES = ("IncreaseDecreaseInAccountsPayable", "IncreaseDecreaseInAccountsPayableTrade")
WC_ACCRUED = ("IncreaseDecreaseInAccruedLiabilities", "IncreaseDecreaseInOtherAccruedLiabilities",
              "IncreaseDecreaseInOtherCurrentLiabilities")
WC_COMBINED = "IncreaseDecreaseInAccountsPayableAndAccruedLiabilities"
WC_DEFERRED = ("IncreaseDecreaseInContractWithCustomerLiability", "IncreaseDecreaseInDeferredRevenue")
INVENTORY_IS_THE_BUSINESS_SIC = (1531,)

#: the last one is the equity statement's credit for the same cost: IP, TDY
#: and CTVA tag it nowhere else
SBC_TAGS = ("ShareBasedCompensation", "AllocatedShareBasedCompensationExpense",
            "AdjustmentsToAdditionalPaidInCapitalSharebasedCompensationRequisiteServicePeriodRecognitionValue")
#: from `InterestAndDebtExpense` on only where none before it is tagged (NOC
#: 665m, DD 313m, AVNT 98m: until 2026-12-22 no interest at all). What was
#: incurred stands last: a homebuilder pays it through its inventory (DHI, as
#: its hand-read file has it).
INTEREST_EXPENSED = HI.XBRL_INTEREST + (
    "InterestAndDebtExpense", "InterestExpenseBorrowings", "InterestExpenseOperating")
INTEREST_TAGS = ("InterestPaidNet", "InterestPaid") + INTEREST_EXPENSED + ("InterestCostsIncurred",)
#: interest already less its income, an expense stated as a negative (HUBB)
INTEREST_NET_TAGS = ("InterestIncomeExpenseNonoperatingNet", "InterestIncomeExpenseNet")
#: the engine's own element first (xbrl's `finance_income_period`); never
#: `InterestIncomeOperating` or `InvestmentIncomeNet`, which carry client
#: funds (PAYX), a lending arm (HPE) or gains on securities (GE)
INTEREST_INCOME_TAGS = ("InvestmentIncomeInterest", "InvestmentIncomeInterestAndDividend",
                        "InterestIncomeOther")

#: Cash from operations since sold. It STAYS in the cash flow: over 236 cases of
#: 93 filers the cash flow without it was no nearer what the filer earned one to
#: three years later (nearer in 102, median miss 30 % against 28 %, 2026-12-23).
#: The row says what it is.
OCF_SOLD = "CashProvidedByUsedInOperatingActivitiesDiscontinuedOperations"
SOLD_IS_SAID = 0.05

# --- M4 -------------------------------------------------------------------
#: A balance sheet older than this at the as-of date is not today's.
BALANCE_SHEET_STALE_DAYS = 400
CASH_TAGS = ("CashAndCashEquivalentsAtCarryingValue",
             "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "Cash")
#: Read FIRST-PRESENT, not summed: AKAM tags the same 2.37bn as both
#: MarketableSecuritiesCurrent and AvailableForSaleSecuritiesDebtSecurities-
#: Current, and the sum read 2.4bn of cash that is not there (2026-11-15).
INVESTMENT_TAGS = ("ShortTermInvestments", "MarketableSecuritiesCurrent",
                   "AvailableForSaleSecuritiesDebtSecuritiesCurrent",
                   # the element that replaced it (DOCS 495m, HAS, TOST, DXCM: 2026-12-23)
                   "DebtSecuritiesAvailableForSaleExcludingAccruedInterestCurrent")
#: one tag for both, where the filer states it (MSFT: 7.7bn cash, 132bn with investments)
CASH_AND_INVESTMENTS = "CashCashEquivalentsAndShortTermInvestments"
MINORITY_TAGS = ("MinorityInterest", "NonredeemableNoncontrollingInterest")
#: Others' shares in the business that they can hand back stand outside equity
#: and outside `MinorityInterest`: DVA 1,484m (12 % of its market value), THC,
#: SPGI 5,348m, MCK; KDP's 4,418m is preferred stock. Until 2026-12-23 unread.
REDEEMABLE_TAGS = ("RedeemableNoncontrollingInterestEquityCarryingAmount",
                   "RedeemableNoncontrollingInterestEquityCommonCarryingAmount",
                   "RedeemableNoncontrollingInterestEquityFairValue",
                   "RedeemableNoncontrollingInterestEquityPreferredCarryingAmount",
                   "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests",
                   "TemporaryEquityCarryingAmountAttributableToParent")
#: at what must be paid before the common shares get anything, where that is tagged
PREFERRED_TAGS = ("PreferredStockLiquidationPreferenceValue", "PreferredStockIncludingAdditionalPaidInCapital",
                  "PreferredStockValue")

# --- M3, M6, M7 -----------------------------------------------------------
TAX_BEFORE_2018, TAX_FROM_2018 = 0.38, 0.25
FALLBACK_MIN_YEARS = 3
REPEAT_BUYER_SHARE = 0.01
RATE = VA.HURDLE_RATE


def tax_for(year_end: int | date) -> float:
    y = year_end if isinstance(year_end, int) else year_end.year
    return TAX_BEFORE_2018 if y < 2018 else TAX_FROM_2018


# --- reading the cut facts ------------------------------------------------
def annual(cut: dict, tag: str) -> dict[int, float]:
    """Fiscal-year label -> value, 10-K FY durations, as `history` labels."""
    return {HI.fiscal_year(e): v for e, v in
            sorted(HI._annual_facts(_gaap(cut), tag, duration=True, splits=False).items())}


def annual_instant(cut: dict, tag: str) -> dict[int, float]:
    return {HI.fiscal_year(e): v for e, v in
            sorted(HI._annual_facts(_gaap(cut), tag, duration=False, splits=False).items())}


def year_end_of(cut: dict, year: int) -> str | None:
    """The ISO end of fiscal year `year`, off the operating cash flow."""
    ends = [e for t in HI.XBRL_TAGS["operating_cash_flow"]
            for e in HI._annual_facts(_gaap(cut), t, duration=True, splits=False)
            if HI.fiscal_year(e) == year]
    return max(ends, default=None)


def _listed(years: list[int]) -> str:
    return ", ".join(str(y) for y in years)


def first_of(cut: dict, tags, year: int):
    for t in tags:
        v = annual(cut, t).get(year)
        if v is not None:
            return v, t
    return None, None


WC_GROSS_SHARE = 0.25


def wc_cash_effect(cut: dict, year: int, sic, revenue: float | None = None
                   ) -> tuple[float | None, int]:
    """M2. (cash effect, tags dropped as gross). Positive = working capital
    released cash. None = nothing tagged."""
    limit = None if not revenue else WC_GROSS_SHARE * abs(revenue)
    dropped = 0

    def ok(v):
        nonlocal dropped
        if v is not None and limit is not None and abs(v) > limit:
            dropped += 1
            return None
        return v

    whole = ok(annual(cut, WC_WHOLE).get(year))
    if whole is not None:
        return -whole, dropped
    total, found = 0.0, False
    groups = list(WC_ASSETS)
    if sic and int(sic) in INVENTORY_IS_THE_BUSINESS_SIC:
        groups = [g for g in groups if "IncreaseDecreaseInInventories" not in g]
    for g in groups:
        v = ok(first_of(cut, g, year)[0])
        if v is not None:
            total, found = total - v, True
    ap, _ = first_of(cut, WC_PAYABLES, year)
    ac, _ = first_of(cut, WC_ACCRUED, year)
    if ap is None and ac is None:
        ap, _ = first_of(cut, (WC_COMBINED,), year)
    for v in (ok(ap), ok(ac), ok(first_of(cut, WC_DEFERRED, year)[0])):
        if v is not None:
            total, found = total + v, True
    return (total if found else None), dropped


def balance_sheet(cut: dict, interest: float | None = None,
                  interest_end: str | None = None) -> dict | None:
    """M4: net debt at the newest end that tags cash -- or, where that end
    tags no long-term debt but an end within DEBT_STALE_DAYS does, at that
    end. `interest` (the latest year's interest paid) checks the debt read:
    `debt_read` is False where the debt cannot carry it. `interest_end` is
    that year's end: a debt that carried the interest at any balance sheet of
    that year (DD repaid 4.1bn in 2025), read off the same tags that still
    stand on the newest sheet and paid down in the cash flow statement since,
    is read. Of 13,239 balance sheets of 640 filers (2026-12-23, a second
    source) that proof returns 108 rightly read debts and lets 6 short ones by;
    the interest of the last half year alone returned 150 and let 31 by."""
    cash_by_end: dict[str, float] = {}
    for t in CASH_TAGS:
        for e, v in instants(cut, t).items():
            cash_by_end.setdefault(e, v)
    if not cash_by_end:
        return None
    newest = max(cash_by_end)

    def at(tags, end):
        for t in tags:
            v = instants(cut, t).get(end)
            if v is not None:
                return v
        return None

    def long_tagged(end):
        return any(at(tags, end) is not None
                   for tags in (DEBT_WHOLE, DEBT_LONG, DEBT_CURRENT, (DEBT_ALL_CURRENT,)))

    end, note = newest, ""
    if not long_tagged(newest):
        floor = (date.fromisoformat(newest) - timedelta(days=DEBT_STALE_DAYS)).isoformat()
        earlier = sorted((e for e in cash_by_end if floor <= e < newest and long_tagged(e)),
                         reverse=True)
        if earlier:
            end = earlier[0]
            note = (f"balance sheet at {end}, the newest end that tags long-term debt "
                    f"(the filings after it state the debt in the filer's own elements)")

    debt, debt_tags = debt_at(cut, end)
    together = instants(cut, CASH_AND_INVESTMENTS).get(end)
    investments = at(INVESTMENT_TAGS, end) or 0.0
    cash = together if together is not None else cash_by_end[end] + investments
    # a deficit that others share (WYNN -768m) is no asset of the owners; the
    # same claim on two of the three lists counts once
    claims: list[float] = []
    for tags in (MINORITY_TAGS, REDEEMABLE_TAGS, PREFERRED_TAGS):
        v = max((instants(cut, t).get(end) or 0.0 for t in tags), default=0.0)
        if v > 0 and not any(_same(v, w) for w in claims):
            claims.append(v)
    minority = sum(claims)
    tagged = bool(debt_tags)
    read = True
    # The vendor's statements (tools/backtest/nordic.py, EODHD) carry `interestExpense`
    # as gross finance costs (many times the net at one name)
    # and lease interest on a debt the screen states without leases:
    # the test cannot read them. Where the vendor states a debt line it
    # is read; the test stays for the vendor only where no debt line is stated at all.
    # 2026-11-30: 56 Nordic names refused since e1c1a64, Betsson, Evolution and Mowi
    # among them.
    vendor_stated = cut.get("vendor") == "eodhd" and tagged
    if not vendor_stated and cannot_carry(interest, debt):
        read = False
        for then, then_end in sorted(((d, e) for e in _ends_of_year(cash_by_end, interest_end)
                                      for d, tags in (debt_at(cut, e),) if tags and set(tags) <= set(debt_tags)),
                                     reverse=True):
            if cannot_carry(interest, then):
                break
            if then_end == end or _paid_down(cut, then, then_end, debt, end):
                read = True
                note = (f"debt {debt / 1e6:,.0f}m at {end}, paid down from {then / 1e6:,.0f}m at "
                        f"{then_end} on the same tags; the year's interest is the older debt's")
                break
    if read and not tagged and not debt and not cut.get("vendor"):
        borrowed, how = _owed_at_least(cut, end)
        if borrowed > DEBT_DRAWN_FLOOR:
            return {"end": end, "debt": debt, "cash": cash, "minority": minority,
                    "net_debt": debt - cash + minority, "debt_tagged": False, "debt_read": False,
                    "note": (f"debt UNREAD: no debt line at {end}, and yet {borrowed / 1e6:,.0f}m "
                             f"{how} -- the filer states its debt in its own elements")}
    if not read:
        note = (f"debt UNREAD: interest paid {abs(interest) / 1e6:,.0f}m cannot be carried by the "
                f"{debt / 1e6:,.0f}m of debt the tags show at {end} -- the filer states its debt "
                f"in its own elements")
    return {"end": end, "debt": debt, "cash": cash, "minority": minority,
            "net_debt": debt - cash + minority, "debt_tagged": tagged,
            "debt_read": read, "note": note}


def cover_shares(cut: dict) -> tuple[float, str] | None:
    """M5: dei EntityCommonStockSharesOutstanding of the newest filing, and
    where several carry one date, of the newest count. Yahoo's statements all
    do (`vss/yahoofacts.py`), and "yearly" stands after "quarterly" in the
    alphabet: every European name was divided by last New Year's shares until
    2026-12-23, whatever the quarter since had stated."""
    by_accn: dict[tuple[str, str], float] = {}
    counted: dict[tuple[str, str], str] = {}
    for unit, rows in (cut.get("facts", {}).get("dei", {})
                       .get("EntityCommonStockSharesOutstanding", {}).get("units", {}).items()):
        if unit != "shares":
            continue
        for r in rows:
            k = (r["filed"], r.get("accn", ""))
            by_accn[k] = by_accn.get(k, 0.0) + float(r["val"])
            counted[k] = max(counted.get(k, ""), r.get("end") or "")
    if not by_accn:
        return None
    k = max(by_accn, key=lambda k: (k[0], counted[k], k[1]))
    return by_accn[k], k[0]


def diluted_shares(cut: dict, as_of: date) -> tuple[float, str] | None:
    """The diluted weighted average of the newest quarter, for a filer whose
    cover count is stale. UPS, CMCSA, FOXA 2026-11-16: a filer with two
    classes tags each class's cover count in a dimension, companyfacts drops
    dimensioned facts, and the newest undimensioned count was UPS's of 2010
    (714m against 851m), Comcast's of 2010 (2.06bn against 3.56bn) and Fox's
    Form-10 placeholder of 1 share."""
    rows = [r for r in (cut.get("facts", {}).get("us-gaap", {})
                        .get("WeightedAverageNumberOfDilutedSharesOutstanding", {})
                        .get("units", {}).get("shares", []))
            if r.get("start") and date.fromisoformat(r["end"])
            >= as_of - timedelta(days=BALANCE_SHEET_STALE_DAYS)]
    if not rows:
        return None
    def key(r):
        span = (date.fromisoformat(r["end"]) - date.fromisoformat(r["start"])).days
        return (r["end"], -span, r["filed"])
    best = max(rows, key=key)
    return float(best["val"]), best["end"]


# --- the method -----------------------------------------------------------
def fallback_growth(h: HI.History) -> tuple[float, str] | None:
    """M6."""
    rev = h.series("revenue")
    ys = sorted(y for y in rev if rev[y] > 0)
    if len(ys) < FALLBACK_MIN_YEARS:
        return None
    n = ys[-1] - ys[0]
    grew, total = HI.yearly_growth(h), rev[ys[-1]] / rev[ys[0]]
    if all(y in grew for y in ys[1:]):         # year by year, across no seam
        total = math.prod(1 + grew[y] for y in ys[1:])
    cagr = total ** (1 / n) - 1 if n > 0 else 0.0
    oe = HI.oe_per_share_cagr(h)
    raw = cagr if oe is None else min(cagr, oe)
    g = max(HI.GROWTH_FLOOR, min(HI.GROWTH_CAP, raw))
    return g, (f"FALLBACK (M6): revenue {cagr:.2%}/yr {ys[0]}-{ys[-1]}"
               + ("" if oe is None else f", owner earnings/share {oe:.2%}/yr"))


#: A filer whose buildings are most of what it owns: what it spends on them and
#: on new ones stands in a dozen lines beside the capex read here, or in its own
#: elements (KRC 101 % of its cash flow, DLR 132 %, O 116 %), and the growth it
#: buys was charged nothing. Of 718 filers 40 hold 65 % or more, all others 7 % or
#: less (2026-12-23). The Nordic and Yahoo screens have always left them out.
OWNS_PROPERTY = ("RealEstateInvestmentPropertyNet", "RealEstateInvestmentPropertyAtCost")
LANDLORD_FROM = 0.4


def landlord_share(cut: dict) -> float | None:
    """Rental property over total assets on the newest balance sheet that
    states both; None where none of the last four does."""
    assets = instants(cut, "Assets")
    for end in sorted(assets, reverse=True)[:4]:
        held = next((v for t in OWNS_PROPERTY if (v := instants(cut, t).get(end))), None)
        if held and assets[end] > 0:
            return held / assets[end]
    return None


#: interest income over the cash that earned it: above this the "net" line is not
#: net income at all (MDT 1,157m on 1.9bn, FBIN, RPM and TNL state it unsigned)
INCOME_OF_CASH = 0.10
#: where neither is tagged the row says it, from this share of the cash flow up
INCOME_ON_CASH_ABOUT, INCOME_IS_SAID = 0.03, 0.05


def income_behind_net(cut: dict, year: int, net: float, paid: float) -> float | None:
    """The interest income of a filer that tags its interest net and not the
    income (GME 272m on 8.7bn, CSGP 110m, TTD 69m): until 2026-12-23 it stayed
    in the cash flow beside the cash that earned it, which counted once more.

    Below zero the line is the expense less the income, and the income is the
    expense (what was paid, where it tags none) less the net. Above zero the
    net itself is taken: it is the least the income can be, and at CIEN and
    LFUS the line IS the income, before an expense stated on its own."""
    end = year_end_of(cut, year)
    held = 0.0 if end is None else sum(
        next((v for t in tags if (v := instants(cut, t).get(end))), 0.0) for tags in (CASH_TAGS, INVESTMENT_TAGS))
    if net < 0:
        expense, _ = first_of(cut, INTEREST_EXPENSED, year)
        net += paid if expense is None else abs(expense)
    return net if 0 < net <= INCOME_OF_CASH * held else None


#: E171: an industrial company's lender is to be read apart from it, and here
#: it is not: the debt that funds the loans counts, the loans do not (GM lent
#: 36.7bn in 2025, CAT, DELL, HPE, SNA). The value stands and says which way it errs.
LENT = ("PaymentsToAcquireFinanceReceivables", "PaymentsToAcquireLoansReceivable",
        "PaymentsToAcquireNotesReceivable")
LOANS_HELD = ("NotesReceivableNet", "NetInvestmentInLease", "NotesAndLoansReceivableNetNoncurrent",
              "FinancingReceivableExcludingAccruedInterestAfterAllowanceForCreditLoss",
              "FinancingReceivableExcludingAccruedInterestAfterAllowanceForCreditLossNoncurrent")   # LAD, HOG
LENT_OF_CASH_FLOW, LOANS_OF_ASSETS = 0.25, 0.08


def lending_note(cut: dict, year: int, ocf: float) -> str | None:
    lent = max((abs(annual(cut, t).get(year) or 0.0) for t in LENT), default=0.0)
    assets, held = instants(cut, "Assets"), (0.0, 0.0)
    for end in sorted(assets, reverse=True)[:4]:
        if assets[end] > 0:
            held = max([held] + [(v / assets[end], v) for t in LOANS_HELD
                                 if (v := instants(cut, t).get(end))])
    said = ([f"{lent / 1e6:,.0f}m lent in {year}"] if lent > LENT_OF_CASH_FLOW * abs(ocf) else []) + (
        [f"loans of {held[1] / 1e6:,.0f}m, {held[0]:.0%} of its assets"] if held[0] >= LOANS_OF_ASSETS else [])
    return (f"it lends to its customers ({'; '.join(said)}): the debt that funds the loans is counted and the "
            "loans are not, so the value reads LOW (E171 reads the business without its lender)") if said else None


def evaluate(facts: dict, as_of: date, *, ticker: str, cik: int, sic=None,
             policy: str = "first") -> dict:
    row: dict = {"ticker": ticker, "cik": cik, "as_of": as_of.isoformat(), "sic": sic,
                 "status": "", "fcf0": None, "fcf_mean": None, "fcf_years": [],
                 "zeros": 0, "g_base": None, "g_bear": None, "growth_source": "",
                 "cyclical": None, "level_base": 1.0, "net_debt": None, "bs_end": None,
                 "shares": None, "shares_filed": None, "programme": 0.0,
                 "repeat_buyer": False, "roiic": None, "fv_base": None, "fv_bear": None,
                 "fv_ex_programme": None, "wc_dropped": 0,
                 "quality": {}, "quality_figures": {}, "kills": [], "ebit": None, "gross_profit": None,
                 "assets": None, "roc_capital": None, "fscore": None, "notes": []}
    cut = P.clip(facts, as_of, policy=policy)
    try:
        h = P.history_at(facts, as_of, ticker=ticker, policy=policy, cut=cut)
    except Exception as exc:  # noqa: BLE001
        row["status"] = f"no history: {type(exc).__name__}: {exc}"[:200]
        return row
    property_share = landlord_share(cut)
    if property_share is not None and property_share >= LANDLORD_FROM:
        row["status"] = (f"landlord: rental property is {property_share:.0%} of its assets -- what it builds "
                         "and buys stands outside the capex read here, so no value (M1)")
        return row
    ocf, capex = h.series("operating_cash_flow"), h.series("capex")
    years = sorted(y for y in ocf if y in capex)[-3:]
    if len(years) < 3 or years[-1] - years[0] != 2:
        row["status"] = f"no FCF0: OCF and capex in {years} (M1 needs three consecutive years)"
        return row
    # A filer that moves its capex to another element stops having one here,
    # and the last three years with both were then taken as the newest three:
    # until 2026-12-21 VZ was valued on 2016-2018, VEEV on 2018-2020 and ENSG
    # on 2017-2019, with status ok.
    if years[-1] < max(ocf):
        row["status"] = (f"no current FCF0: capex is tagged to {years[-1]}, the cash flow to "
                         f"{max(ocf)} -- the filer states its capital spend in another element (M1)")
        return row
    flows, zeros, dropped = [], 0, 0
    revenue = h.series("revenue")
    for y in years:
        wc, d = wc_cash_effect(cut, y, sic, revenue.get(y))
        dropped += d
        sbc, _ = first_of(cut, SBC_TAGS, y)
        intr, _ = first_of(cut, INTEREST_TAGS, y)
        income, _ = first_of(cut, INTEREST_INCOME_TAGS, y)
        net = first_of(cut, INTEREST_NET_TAGS, y)[0] if intr is None or income is None else None
        if intr is None and net is not None and net < 0:
            intr, income = -net, None            # its income is already taken off
        elif income is None and net is not None:
            income = income_behind_net(cut, y, net, intr or 0.0)
        zeros += sum(v is None for v in (wc, sbc, intr))
        f = (ocf[y] - (wc or 0.0) - abs(capex[y]) - abs(sbc or 0.0)
             + (abs(intr or 0.0) - max(income or 0.0, 0.0)) * (1 - tax_for(y)))
        flows.append(f)
        row["fcf_years"].append({"year": y, "ocf": ocf[y], "wc": wc, "capex": capex[y],
                                 "sbc": sbc, "interest": intr,
                                 "interest_income": income, "fcf": f})
    row["zeros"], row["wc_dropped"] = zeros, dropped
    mean = statistics.mean(flows)
    row["fcf_mean"] = mean

    derived = HI.derived_growth(h)
    if derived is not None:
        g_base, g_bear, how = derived.base, derived.bear, "E144"
    else:
        fb = fallback_growth(h)
        if fb is None:
            row["status"] = "no growth: fewer than three revenue years (M6)"
            return row
        g_base, how = fb
        g_bear = max(HI.GROWTH_FLOOR, g_base - 0.02)
    row["g_base"], row["g_bear"], row["growth_source"] = g_base, g_bear, how

    cyc = HI.cycle(h)
    row["cyclical"], row["level_base"] = cyc.cyclical, cyc.level_base
    level_bear = cyc.level_bear if cyc.level_bear is not None else (
        max(0.0, min(flows) / mean) if mean > 0 else 0.0)
    fcf0 = mean * cyc.level_base * (1 + g_base)
    row["fcf0"] = fcf0

    last_interest = row["fcf_years"][-1]["interest"] if row["fcf_years"] else None
    bs = balance_sheet(cut, interest=last_interest, interest_end=year_end_of(cut, years[-1]))
    if bs is None:
        row["status"] = "no balance sheet: no cash tagged (M4)"
        return row
    row["net_debt"], row["bs_end"] = bs["net_debt"], bs["end"]
    if date.fromisoformat(bs["end"]) < as_of - timedelta(days=BALANCE_SHEET_STALE_DAYS):
        # PCAR 2026-11-15: its cash has been tagged in its own elements since
        # 2019, and the 2019 balance sheet was read as today's.
        row["status"] = (f"no current balance sheet: the newest cash tag is at {bs['end']} "
                         f"(the filer states its cash in its own elements since)")
        return row
    if bs["note"]:
        row["notes"].append(bs["note"])
    sold = {y: first_of(cut, (OCF_SOLD,), y)[0] for y in years}
    sold = {y: v for y, v in sold.items() if v and abs(v) > SOLD_IS_SAID * abs(ocf[y])}
    if sold:
        row["notes"].append("of the operating cash flow, operations sold since brought in "
                            + ", ".join(f"{v / 1e6:,.0f}m of {ocf[y] / 1e6:,.0f}m in {y}" for y, v in sold.items())
                            + ": the value counts it as if they were still owned")
    sales, restated = h.series("revenue"), h.series("revenue_year_before")
    left = [y for y in years[1:] if y in restated and restated[y] < (1 - SOLD_IS_SAID) * sales.get(y - 1, 0.0)]
    if left and not sold:              # KMB: no line for what the sold part brought in
        row["notes"].append("operations sold since may still stand in the cash flow: "
                            + ", ".join(f"the sales of {y - 1} were restated from {sales[y - 1] / 1e6:,.0f}m to "
                                        f"{restated[y] / 1e6:,.0f}m" for y in left))
    lends = lending_note(cut, years[-1], ocf[years[-1]])
    if lends:
        row["notes"].append(lends)
    unstated = {k: [y["year"] for y in row["fcf_years"] if y[k] is None] for k in ("interest", "sbc")}
    if unstated["interest"] and bs["debt"] > 0:
        row["notes"].append(f"interest paid is not tagged for {_listed(unstated['interest'])} beside a debt of "
                            f"{bs['debt'] / 1e6:,.0f}m: none is added back, so the cash flow is read LOW")
    earned = INCOME_ON_CASH_ABOUT * bs["cash"] * (1 - tax_for(years[-1]))
    if row["fcf_years"][-1]["interest_income"] is None and mean > 0 and earned > INCOME_IS_SAID * mean:
        row["notes"].append(f"no interest income is tagged beside cash of {bs['cash'] / 1e6:,.0f}m: at "
                            f"{INCOME_ON_CASH_ABOUT:.0%} it is {earned / mean:.0%} of the cash flow, counted "
                            "with the cash itself, so the value may read HIGH")
    if unstated["sbc"]:
        row["notes"].append(f"stock compensation is not tagged for {_listed(unstated['sbc'])}: "
                            f"counted as none, so the cash flow may be read HIGH")
    if not bs["debt_read"]:
        row["status"] = bs["note"][:200]
        return row
    if not bs["debt_tagged"]:
        row["notes"].append("no long-term debt tag at the balance sheet: debt read as short-term only"
                            " (the interest paid agrees)")
    # A filer whose classes are tagged in dimensions has a STALE cover count
    # (UPS) or NONE AT ALL (GOOGL, META, EXPE, LEN: forty of the 2026-12-19
    # screen's names were refused before the fallback was reached).
    sh = cover_shares(cut)
    if (sh is None or sh[0] <= 0
            or date.fromisoformat(sh[1]) < as_of - timedelta(days=BALANCE_SHEET_STALE_DAYS)):
        cover = ("no undimensioned cover count is tagged" if sh is None or sh[0] <= 0 else
                 f"the newest undimensioned cover count was filed {sh[1]}")
        dil = diluted_shares(cut, as_of)
        if dil is None or dil[0] <= 0:
            row["status"] = (f"no current share count: {cover} "
                             "(the filer tags its classes in dimensions), and no diluted average")
            return row
        row["notes"].append(f"shares: the diluted weighted average of the quarter to {dil[1]}; "
                            f"{cover}")
        sh = dil
    row["shares"], row["shares_filed"] = sh

    rev = h.series("revenue")
    acq = h.series("acquisitions_paid")
    recent_acq = [abs(acq.get(y, 0.0)) for y in years]
    rev_mean = statistics.mean(rev[y] for y in years if y in rev) if any(y in rev for y in years) else None
    tax = tax_for(as_of)
    full, _ = HI.roiic(h, tax, g_base)
    row["roiic"] = None if full is None else full.value
    acq_mean = statistics.mean(recent_acq)
    repeat = (sum(a > 0 for a in recent_acq) >= 2 and rev_mean is not None
              and acq_mean > REPEAT_BUYER_SHARE * rev_mean)
    row["repeat_buyer"] = repeat
    if repeat:
        row["programme"] = VA.deal_programme_value(
            acquisitions_mean=acq_mean, roiic=row["roiic"], growth=g_base)

    net_cash = -bs["net_debt"] + row["programme"]
    if mean <= 0:
        row["status"] = "FCF0 not positive"
    else:
        try:
            row["fv_base"] = VA.equity_value_per_share(
                fcf0=fcf0, growth=g_base, net_cash=net_cash, shares=sh[0])
            row["fv_bear"] = VA.equity_value_per_share(
                fcf0=mean * level_bear * (1 + g_bear), growth=g_bear,
                net_cash=net_cash, shares=sh[0]) if level_bear > 0 else net_cash / sh[0]
            # E142's deal-programme charge left out: the test of that rule
            row["fv_ex_programme"] = VA.equity_value_per_share(
                fcf0=fcf0, growth=g_base, net_cash=-bs["net_debt"], shares=sh[0])
        except VA.ValuationError as exc:
            row["status"] = f"no value: {exc}"[:200]
            return row
        row["status"] = "ok"

    tests = HI.quality(h, tax=tax, fcf0=fcf0, net_debt=bs["net_debt"],
                       roiic_base=row["roiic"], repeat_buyer=repeat, rate=RATE,
                       q1_years=HI.MIN_ORGANIC_YEARS)
    row["quality"] = {t.name.split()[0]: t.passed for t in tests if not t.name.startswith("Q5")}
    row["quality_figures"] = {t.name.split()[0]: t.figure for t in tests if not t.name.startswith("Q5")}
    try:
        row["kills"] = V.kills(cut, None, as_of)
    except Exception as exc:  # noqa: BLE001
        row["notes"].append(f"kills not evaluated: {type(exc).__name__}")
    _comparators(row, cut, h)
    return row


def _comparators(row: dict, cut: dict, h: HI.History) -> None:
    profit, _ = HI._profit_series(h)
    if not profit:
        return
    y = max(profit)
    row["ebit"] = profit[y]
    gp, _ = first_of(cut, ("GrossProfit",), y)
    if gp is None:
        rev, _ = first_of(cut, HI.XBRL_TAGS["revenue"], y)
        cogs, _ = first_of(cut, ("CostOfRevenue", "CostOfGoodsAndServicesSold",
                                 "CostOfGoodsSold"), y)
        gp = None if rev is None or cogs is None else rev - cogs
    row["gross_profit"] = gp
    inst = {t: annual_instant(cut, t) for t in
            ("Assets", "AssetsCurrent", "LiabilitiesCurrent", "PropertyPlantAndEquipmentNet",
             "LongTermDebtNoncurrent", "LongTermDebt")}
    row["assets"] = inst["Assets"].get(y)
    ca, cl, ppe = (inst[t].get(y) for t in ("AssetsCurrent", "LiabilitiesCurrent",
                                            "PropertyPlantAndEquipmentNet"))
    cash = next((annual_instant(cut, t).get(y) for t in CASH_TAGS
                 if annual_instant(cut, t).get(y) is not None), 0.0)
    if None not in (ca, cl, ppe):
        row["roc_capital"] = max(0.0, ca - cash - cl) + ppe
    row["fscore"] = fscore(cut, h, y, inst)


def fscore(cut: dict, h: HI.History, y: int, inst: dict) -> int | None:
    """Piotroski's nine signals on fiscal year y against y-1; None where a
    signal cannot be read (no partial scores)."""
    a = inst["Assets"]
    ni = annual(cut, "NetIncomeLoss")
    ocf = h.series("operating_cash_flow")
    rev = h.series("revenue")
    sh = h.series("shares")
    gp = {}
    for z in (y, y - 1):
        g, _ = first_of(cut, ("GrossProfit",), z)
        if g is None:
            cogs, _ = first_of(cut, ("CostOfRevenue", "CostOfGoodsAndServicesSold",
                                     "CostOfGoodsSold"), z)
            g = None if cogs is None or z not in rev else rev[z] - cogs
        gp[z] = g
    ltd = inst["LongTermDebtNoncurrent"] or inst["LongTermDebt"]
    ca, cl = inst["AssetsCurrent"], inst["LiabilitiesCurrent"]
    need = [a.get(y), a.get(y - 1), a.get(y - 2), ni.get(y), ni.get(y - 1), ocf.get(y),
            rev.get(y), rev.get(y - 1), sh.get(y), sh.get(y - 1), gp[y], gp[y - 1],
            ca.get(y), ca.get(y - 1), cl.get(y), cl.get(y - 1)]
    if any(v is None for v in need) or not cl.get(y) or not cl.get(y - 1) or not rev[y] or not rev[y - 1]:
        return None
    roa, roa0 = ni[y] / a[y - 1], ni[y - 1] / a[y - 2]
    lev = ltd.get(y, 0.0) / ((a[y] + a[y - 1]) / 2)
    lev0 = ltd.get(y - 1, 0.0) / ((a[y - 1] + a[y - 2]) / 2)
    return sum((
        roa > 0, ocf[y] > 0, roa > roa0, ocf[y] / a[y - 1] > roa,
        gp[y] / rev[y] > gp[y - 1] / rev[y - 1],
        rev[y] / a[y - 1] > rev[y - 1] / a[y - 2],
        lev < lev0 or (lev == 0 and lev0 == 0),
        ca[y] / cl[y] > ca[y - 1] / cl[y - 1],
        sh[y] <= sh[y - 1],
    ))


def with_price(row: dict, price: float, public_float: float | None) -> dict:
    """The price-dependent columns. `cap_check` compares the market cap
    (cover shares x unadjusted close) with the filer's own public float: a
    float far above the cap is a mis-tagged float or a ticker that now
    belongs to another security (pilot: AMEDICA, SPB for HRG, MTCH for IAC)."""
    row["price"] = price
    if row["shares"]:
        cap = row["shares"] * price
        row["market_cap"] = cap
        if public_float:
            ratio = public_float / cap
            row["float_over_cap"] = ratio
            row["cap_check"] = 0.15 <= ratio <= 1.6
        if row["fv_base"] is not None and price > 0:
            row["fv_over_price"] = row["fv_base"] / price
        ev = cap + (row["net_debt"] or 0.0)
        row["ev"] = ev
        if row["ebit"] is not None and ev > 0:
            row["ebit_ev"] = row["ebit"] / ev
        if row["fcf_mean"] is not None and cap > 0:
            row["fcf_yield"] = row["fcf_mean"] / cap
        if row["roc_capital"] and row["ebit"] is not None:
            row["roc"] = row["ebit"] / row["roc_capital"]
    if row["gross_profit"] is not None and row["assets"]:
        row["gp_assets"] = row["gross_profit"] / row["assets"]
    return row
