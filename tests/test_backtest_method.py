"""Backtest path 1: the method's own rules (tools/backtest/method.py)."""
import pytest

from tools.backtest import method as M
from vss import usdebt as U


def _fy(end, val, filed=None):
    return {"end": end, "start": f"{int(end[:4]) - 1}{end[4:]}", "val": val,
            "form": "10-K", "fp": "FY", "filed": filed or f"{int(end[:4]) + 1}-02-15"}


def _inst(end, val, form="10-Q", filed=None):
    return {"end": end, "val": val, "form": form, "fp": "Q1",
            "filed": filed or end[:8] + "28"}


def _cut(tags, dei=None):
    facts = {"us-gaap": {t: {"units": {"USD": rows}} for t, rows in tags.items()}}
    if dei:
        facts["dei"] = dei
    return {"facts": facts}


def test_combined_payables_tag_only_where_neither_part_is_tagged():
    both = _cut({"IncreaseDecreaseInAccountsPayable": [_fy("2017-12-31", 10.0)],
                 "IncreaseDecreaseInAccountsPayableAndAccruedLiabilities": [_fy("2017-12-31", 25.0)],
                 "IncreaseDecreaseInAccountsReceivable": [_fy("2017-12-31", 4.0)]})
    assert M.wc_cash_effect(both, 2017, None) == (6.0, 0)
    alone = _cut({"IncreaseDecreaseInAccountsPayableAndAccruedLiabilities": [_fy("2017-12-31", 25.0)]})
    assert M.wc_cash_effect(alone, 2017, None) == (25.0, 0)
    # SEC states no industry for the old Yahoo Inc: an empty code is no code
    assert M.wc_cash_effect(alone, 2017, "") == (25.0, 0)


def test_a_gross_presented_tag_is_dropped_not_counted():
    # MSFT: unearned revenue deferred, gross, larger than a quarter of revenue
    cut = _cut({"IncreaseDecreaseInDeferredRevenue": [_fy("2017-06-30", 52_876.0)],
                "IncreaseDecreaseInAccountsReceivable": [_fy("2017-06-30", 925.0)]})
    assert M.wc_cash_effect(cut, 2017, None, revenue=89_950.0) == (-925.0, 1)
    assert M.wc_cash_effect(cut, 2017, None) == (51_951.0, 0)


def test_a_homebuilder_keeps_inventory_in_the_flow():
    cut = _cut({"IncreaseDecreaseInInventories": [_fy("2017-12-31", 300.0)],
                "IncreaseDecreaseInAccountsPayable": [_fy("2017-12-31", 20.0)]})
    assert M.wc_cash_effect(cut, 2017, 1531) == (20.0, 0)
    assert M.wc_cash_effect(cut, 2017, 2000) == (-280.0, 0)


def test_nothing_tagged_is_none_not_zero():
    assert M.wc_cash_effect(_cut({}), 2017, None) == (None, 0)


def test_net_debt_at_the_newest_balance_sheet_with_the_combined_cash_tag():
    cut = _cut({"CashAndCashEquivalentsAtCarryingValue": [_inst("2017-12-31", 5.0, "10-K"),
                                                         _inst("2018-03-31", 7.0)],
                "CashCashEquivalentsAndShortTermInvestments": [_inst("2018-03-31", 130.0)],
                "LongTermDebt": [_inst("2018-03-31", 80.0)],
                "CommercialPaper": [_inst("2018-03-31", 4.0)],
                "MinorityInterest": [_inst("2018-03-31", 1.0)]})
    bs = M.balance_sheet(cut)
    assert bs["end"] == "2018-03-31"
    assert bs["net_debt"] == 80.0 + 4.0 - 130.0 + 1.0


def test_cover_shares_sum_the_classes_of_the_newest_filing():
    dei = {"EntityCommonStockSharesOutstanding": {"units": {"shares": [
        {"end": "2018-04-20", "val": 80.0, "filed": "2018-04-25", "accn": "b"},
        {"end": "2018-04-20", "val": 10.0, "filed": "2018-04-25", "accn": "b"},
        {"end": "2018-01-20", "val": 95.0, "filed": "2018-02-01", "accn": "a"}]}}}
    assert M.cover_shares(_cut({}, dei)) == (90.0, "2018-04-25")


def test_tax_rate_follows_the_2018_reform():
    assert M.tax_for(2017) == M.TAX_BEFORE_2018
    assert M.tax_for(2018) == M.TAX_FROM_2018


def test_the_hard_kills_are_evaluated_not_swallowed():
    """E168 dropped `derived_leverage` from `evaluate_hard_kills`; the backtest's
    call kept passing it and every name read "kills not evaluated: TypeError"
    while tools/warren.py printed "none fired" (found on NVDA, 2026-11-10)."""
    from datetime import date
    from tools.backtest import value as V
    out = V.kills({"facts": {"us-gaap": {}, "dei": {}}}, None, date(2026, 11, 10))
    assert out and all({"rule", "state", "detail"} <= set(k) for k in out)
    assert not [k for k in out if k["state"] == "FAIL"]      # no quarters: nothing can fire


# --- M4's debt, 2026-11-15: AKAM, TMUS, DHI, OMC, GM, NVR, PCAR ----------


def test_overlapping_investment_tags_are_read_once_not_summed():
    """AKAM: the same 2.37bn tagged twice read as 2.4bn of cash not there."""
    cut = _cut({"CashAndCashEquivalentsAtCarryingValue": [_inst("2026-09-30", 1149.0)],
                "MarketableSecuritiesCurrent": [_inst("2026-09-30", 2370.0)],
                "AvailableForSaleSecuritiesDebtSecuritiesCurrent": [_inst("2026-09-30", 2367.0)],
                "ConvertibleLongTermNotesPayable": [_inst("2026-09-30", 6419.0)],
                "ConvertibleNotesPayableCurrent": [_inst("2026-09-30", 1148.0)]})
    bs = M.balance_sheet(cut)
    assert bs["cash"] == 1149.0 + 2370.0
    assert bs["debt"] == 6419.0 + 1148.0          # the convertibles are debt
    assert bs["debt_tagged"] and bs["debt_read"]


def test_notes_payable_is_a_whole_debt_line():
    """DHI and OMC tag their debt as NotesPayable."""
    cut = _cut({"CashAndCashEquivalentsAtCarryingValue": [_inst("2026-06-30", 2000.0)],
                "NotesPayable": [_inst("2026-06-30", 7113.0)]})
    assert M.balance_sheet(cut)["net_debt"] == 7113.0 - 2000.0


def test_debt_tagged_only_in_the_10k_is_read_at_the_10k_with_its_own_cash():
    """TMUS: LongTermDebt at 2025-12-31, the 10-Qs after it in its own elements."""
    cut = _cut({"CashAndCashEquivalentsAtCarryingValue": [_inst("2025-12-31", 5000.0, "10-K"),
                                                         _inst("2026-09-30", 5620.0)],
                "LongTermDebt": [_inst("2025-12-31", 86282.0, "10-K")],
                "ShortTermBorrowings": [_inst("2026-09-30", 6343.0)]})
    bs = M.balance_sheet(cut, interest=3882.0)
    assert bs["end"] == "2025-12-31"
    assert bs["net_debt"] == 86282.0 - 5000.0
    assert bs["debt_read"] and "newest end that tags long-term debt" in bs["note"]


def test_a_debt_older_than_the_stale_limit_is_not_borrowed_forward():
    cut = _cut({"CashAndCashEquivalentsAtCarryingValue": [_inst("2023-12-31", 50.0, "10-K"),
                                                         _inst("2026-09-30", 60.0)],
                "LongTermDebt": [_inst("2023-12-31", 900.0, "10-K")]})
    bs = M.balance_sheet(cut)
    assert bs["end"] == "2026-09-30" and bs["debt"] == 0.0


def test_interest_the_debt_cannot_carry_makes_the_debt_unread():
    """GM, NVR, PCAR: debt in the filer's own elements, interest paid in us-gaap."""
    cut = _cut({"CashAndCashEquivalentsAtCarryingValue": [_inst("2026-09-30", 1170.0e6)]})
    bs = M.balance_sheet(cut, interest=30e6)
    assert not bs["debt_read"] and "debt UNREAD" in bs["note"]
    # A debt-free filer with a little interest is read as debt-free (GNTX).
    assert M.balance_sheet(cut, interest=2e6)["debt_read"]
    # A tagged debt that carries its interest is read (AKAM: 23m on 7.6bn).
    cut2 = _cut({"CashAndCashEquivalentsAtCarryingValue": [_inst("2026-09-30", 1.0e9)],
                 "ConvertibleLongTermNotesPayable": [_inst("2026-09-30", 7.6e9)]})
    assert M.balance_sheet(cut2, interest=23e6)["debt_read"]


def test_a_vendor_debt_line_is_read_whatever_the_vendors_interest():
    """2026-11-30: EODHD's interestExpense is gross finance costs and lease
    interest, many times what the debt ex leases can carry, so the interest test refused 56 Nordic names. A
    vendor debt line is read; no line at all is still unread."""
    cash = {"CashAndCashEquivalentsAtCarryingValue": [_inst("2026-09-30", 660e6)]}
    stated = {**_cut({**cash, "LongTermDebt": [_inst("2026-09-30", 0.6e6)]}), "vendor": "eodhd"}
    assert M.balance_sheet(stated, interest=11e6)["debt_read"]
    unstated = {**_cut(cash), "vendor": "eodhd"}
    assert not M.balance_sheet(unstated, interest=118e6)["debt_read"]
    # An SEC filer with the same figures is still unread.
    assert not M.balance_sheet(_cut({**cash, "LongTermDebt": [_inst("2026-09-30", 0.6e6)]}),
                               interest=118e6)["debt_read"]


def test_a_stale_cover_count_gives_way_to_the_quarters_diluted_average():
    """UPS 2026-11-16: the newest undimensioned cover count was filed in
    2010 (714m); the quarter's diluted average is 852m."""
    from datetime import date
    q = lambda start, end, val: {"start": start, "end": end, "val": val,
                                 "form": "10-Q", "filed": end[:8] + "28"}
    facts = {"us-gaap": {"WeightedAverageNumberOfDilutedSharesOutstanding": {"units": {"shares": [
        q("2026-01-01", "2026-09-30", 851.0), q("2026-07-01", "2026-09-30", 852.0),
        q("2026-04-01", "2026-06-30", 850.0), q("2009-10-01", "2009-12-31", 990.0)]}}}}
    assert M.diluted_shares({"facts": facts}, date(2026, 11, 14)) == (852.0, "2026-09-30")
    old = {"us-gaap": {"WeightedAverageNumberOfDilutedSharesOutstanding": {"units": {"shares": [
        q("2009-10-01", "2009-12-31", 990.0)]}}}}
    assert M.diluted_shares({"facts": old}, date(2012, 1, 1)) is None


def _row(tags, *, ends=tuple(f"{y}-12-31" for y in range(2015, 2026)), dei=None, shares=None, **kw):
    from datetime import date
    flows = {t: [_fy(e, v) for e in ends] for t, v in tags.items() if not isinstance(v, list)}
    cut = _cut({**flows, **{t: v for t, v in tags.items() if isinstance(v, list)}}, dei)
    if shares:
        cut["facts"]["us-gaap"]["WeightedAverageNumberOfDilutedSharesOutstanding"] = {
            "units": {"shares": [{"start": "2026-07-01", "end": "2026-09-30", "val": shares,
                                  "form": "10-Q", "filed": "2026-10-28"}]}}
    return M.evaluate(cut, date(2026, 12, 19), ticker="X", cik=1, sic=None, **kw)


BASE = {"NetCashProvidedByUsedInOperatingActivities": 1000.0e6,
        "PaymentsToAcquirePropertyPlantAndEquipment": 100.0e6,
        "InterestPaidNet": 50.0e6, "Revenues": 5000.0e6, "OperatingIncomeLoss": 900.0e6,
        "CashAndCashEquivalentsAtCarryingValue": [_inst("2026-09-30", 200e6)],
        "LongTermDebt": [_inst("2026-09-30", 1000e6)]}


def test_no_cover_count_at_all_takes_the_diluted_average_too():
    """GOOGL, META, EXPE, LEN: classes tagged in dimensions, no undimensioned
    cover count, forty names of the 2026-12-19 screen refused."""
    r = _row(BASE, shares=100e6)
    assert r["shares"] == 100e6 and "no undimensioned cover count" in " ".join(r["notes"])
    assert _row(BASE)["status"].startswith("no current share count")


def test_interest_income_is_netted_as_in_the_engine():
    """E34.1: the cash is credited whole in net debt, so its income leaves
    the flow (BKNG 921m a year)."""
    plain = _row(BASE, shares=100e6)["fcf_years"][-1]["fcf"]
    with_income = _row({**BASE, "InvestmentIncomeInterest": 40e6}, shares=100e6)["fcf_years"][-1]["fcf"]
    assert abs((plain - with_income) - 40e6 * (1 - M.tax_for(2025))) < 1


def test_the_debt_is_the_larger_of_the_whole_line_and_its_parts():
    e = "2026-09-30"
    stray = _cut({"LongTermDebt": [_inst(e, 23.0)], "LongTermDebtNoncurrent": [_inst(e, 16_400.0)],
                  "LongTermDebtCurrent": [_inst(e, 400.0)]})
    assert M.debt_at(stray, e)[0] == 16_800.0
    # DebtCurrent already holds the commercial paper; a combined tag holds both
    held = _cut({"LongTermDebtNoncurrent": [_inst(e, 100.0)], "DebtCurrent": [_inst(e, 30.0)],
                 "CommercialPaper": [_inst(e, 25.0)]})
    assert M.debt_at(held, e)[0] == 130.0
    # a vendor's total stands over its parts
    vendor = {**_cut({"LongTermDebt": [_inst(e, 50.0)], "LongTermDebtNoncurrent": [_inst(e, 80.0)]}),
              "vendor": "eodhd"}
    assert M.debt_at(vendor, e)[0] == 50.0


def test_a_debt_paid_down_since_the_year_end_is_read():
    """STX: 3,603m at the year end carried the interest; 2,383m stands now."""
    y, e = "2025-12-31", "2026-09-30"
    cash = "CashAndCashEquivalentsAtCarryingValue"
    lines = {cash: [_inst(y, 1e9, "10-K"), _inst(e, 1e9)],
             "LongTermDebt": [_inst(y, 3000e6, "10-K"), _inst(e, 500e6)]}
    cut = _cut({**lines, "RepaymentsOfLongTermDebt": [_flow("2026-01-01", e, 2480e6, "10-Q")]})
    # ADI, SUI, ESS, PLD: a debt that shrinks with no repayment has lost its tags
    assert not M.balance_sheet(_cut(lines), interest=200e6, interest_end=y)["debt_read"]
    assert not M.balance_sheet(cut, interest=200e6)["debt_read"]
    bs = M.balance_sheet(cut, interest=200e6, interest_end=y)
    assert bs["debt_read"] and "paid down" in bs["note"] and bs["debt"] == 500e6
    # the older debt sat on ANOTHER tag: the newest sheet may have lost it
    moved = _cut({cash: [_inst(y, 1e9, "10-K"), _inst(e, 1e9)],
                  "SeniorNotes": [_inst(y, 3000e6, "10-K")], "LongTermDebt": [_inst(e, 500e6)]})
    assert not M.balance_sheet(moved, interest=200e6, interest_end=y)["debt_read"]


def test_old_years_are_never_the_newest_three():
    """VZ was valued on 2016-2018 in 2026: its capex moved to an element not
    read, and the last three years with both lines were taken as current."""
    old = {**BASE, "PaymentsToAcquirePropertyPlantAndEquipment": [
        _fy(f"{y}-12-31", 100.0e6) for y in range(2015, 2020)]}
    r = _row(old, shares=100e6)
    assert r["fv_base"] is None and r["status"].startswith("no current FCF0: capex is tagged to 2019")
    moved = {**old, "PaymentsToAcquireOtherProductiveAssets": [
        _fy(f"{y}-12-31", 120.0e6) for y in range(2018, 2026)]}
    r = _row(moved, shares=100e6)
    assert [(y["year"], y["capex"]) for y in r["fcf_years"]] == [(2023, 120e6), (2024, 120e6), (2025, 120e6)]


# --- the short-term debt is counted once (improvement round 4, 2026-12-22) ---
# Held against a second source over 449 filers: 19 of them carried 0.2-7bn of
# debt twice. The figures are the filers' own, in millions, autumn 2026.
L, LC, W, C, D, S, P = ("LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations", "LongTermDebt",
                        "LongTermDebtCurrent", "DebtCurrent", "ShortTermBorrowings", "CommercialPaper")


@pytest.mark.parametrize("who, tags, debt", [
    # commercial paper is a part of the short-term borrowings
    ("PEP", {LC: 42_658, S: 9_223, P: 4_800}, 51_881),
    ("LIN", {L: 20_593, W: 22_057, C: 1_464, S: 4_645, P: 4_321}, 26_702),
    ("GPC", {L: 4_472, C: 250, S: 388, P: 389}, 5_111),
    # the short line IS the current part, on one more tag
    ("DOV", {L: 2_581, W: 3_265, C: 683, S: 683}, 3_265),
    ("YUM", {LC: 9_459, C: 2_146, S: 2_141}, 11_605),
    ("GWW", {L: 2_458, W: 2_685, C: 227, P: 225}, 2_685),
    ("UBER", {W: 12_723, L: 10_726, S: 1_997}, 12_723),
    # ... or the current part and the paper together
    ("ADI", {L: 9_744, C: 1_343, S: 1_681, P: 340}, 11_427),
    # DebtCurrent is all of the current debt, also beside a current part
    ("HPE", {LC: 15_000, W: 18_136, C: 2_938, D: 3_645, S: 3_645}, 18_645),
    ("MRSH", {L: 18_889, W: 18_910, C: 21, D: 1_644, S: 1_623, P: 1_600}, 20_533),
    ("NXPI", {LC: 9_979, C: 999, D: 999, P: 2_000}, 10_978),
    # a current part that already carries the paper: whole less noncurrent says so
    ("PH", {LC: 12_734, W: 14_640, C: 4_744, D: 1_906, P: 2_800}, 17_478),
    # a whole line that equals every part is every part
    ("BCO", {L: 3_798, "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities": 4_155,
             C: 105, D: 357, S: 252}, 4_155),
])
def test_no_debt_is_counted_twice(who, tags, debt):
    e = "2026-09-30"
    got = M.debt_at(_cut({t: [_inst(e, float(v))] for t, v in tags.items()}), e)[0]
    assert abs(got - debt) <= 0.005 * debt, (who, got)


@pytest.mark.parametrize("who, tags, debt", [
    ("HON", {LC: 10_386, W: 14_169, C: 3_783, S: 2_424}, 16_593),
    ("AAPL", {L: 68_208, W: 78_114, C: 9_906, P: 1_997}, 80_111),
    ("GIS", {LC: 11_225, C: 984, S: 861}, 13_070),
    ("WMT", {L: 41_962, "DebtLongtermAndShorttermCombinedAmount": 45_183, C: 3_221, S: 12_277}, 57_460),
    ("CRH", {L: 14_804, W: 19_503, C: 4_699, D: 4_820, S: 121}, 19_624),
    ("EMR", {L: 7_508, W: 8_274, C: 766, D: 4_667, P: 3_901}, 12_175),
    ("no noncurrent line", {W: 5_000, S: 400}, 5_400),
    ("a stray part", {W: 5_000, L: 500, C: 300, S: 400}, 5_400),
    ("short only", {S: 700}, 700),
])
def test_short_debt_beside_the_long_is_still_added(who, tags, debt):
    e = "2026-09-30"
    got = M.debt_at(_cut({t: [_inst(e, float(v))] for t, v in tags.items()}), e)[0]
    assert abs(got - debt) <= 0.005 * debt, (who, got)


def _quarters(now: dict, before: list[dict]) -> dict:
    ends = ["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31", "2025-09-30"]
    rows: dict[str, list] = {}
    for e, tags in zip(ends, [now, *before]):
        for t, v in tags.items():
            rows.setdefault(t, []).append(_inst(e, float(v)))
    return _cut(rows)


def test_equal_once_is_two_debts_and_equal_as_a_habit_is_one():
    """ELV 2017: borrowings of 1,275m beside a current part of 1,275m, and
    never the same before. ICE: the same line on two tags every quarter."""
    now = {L: 17_382, C: 1_275, S: 1_275}
    never = [{L: 17_000, C: c, S: s} for c, s in ((900, 400), (850, 1_100), (928, 440))]
    assert M.debt_at(_quarters(now, never), "2026-09-30")[0] == 17_382 + 1_275 + 1_275
    habit = [{L: 17_000, C: 900, S: 900}, *never[1:]]
    assert M.debt_at(_quarters(now, habit), "2026-09-30")[0] == 17_382 + 1_275
    # two others are too few to call it a coincidence
    assert M.debt_at(_quarters(now, never[:2]), "2026-09-30")[0] == 17_382 + 1_275


def test_the_filers_own_sum_settles_whether_it_is_one_debt_or_two():
    """HOG 2026: 499m of borrowings beside a current part of 498m, and a
    combined line that holds both. The combined line is a witness, not the
    answer: AVGO's is the principal, 1.7bn above what it carries."""
    e, both = "2026-09-30", "DebtLongtermAndShorttermCombinedAmount"
    at = lambda **t: M.debt_at(_cut({k: [_inst(e, float(v))] for k, v in t.items()}), e)[0]  # noqa: E731
    assert at(**{L: 1_135, W: 1_633, C: 498, S: 499, both: 2_132}) == 2_132
    assert at(**{L: 1_135, W: 1_633, C: 498, S: 499, both: 1_634}) == 1_634
    assert at(**{L: 57_000, W: 59_419, C: 2_419, both: 61_079}) == 59_419
    assert at(**{both: 61_079}) == 61_079
    # CUBE: the combined line stands before a stray instrument
    assert at(**{both: 1_800, "UnsecuredDebt": 100}) == 1_800


@pytest.mark.parametrize("who, tags, debt", [
    # the borrowings on the balance sheet stand over a smaller DebtCurrent
    ("borrowings above", {L: 1_000, D: 30, S: 400}, 1_400),
    # a DebtCurrent above all current liabilities is not on the balance sheet
    ("RBC", {L: 1_400, D: 493, C: 2, "LiabilitiesCurrent": 283}, 1_402),
    # the parts equal the whole although no current part fills it (HPQ 2018)
    ("HPQ", {L: 4_524, W: 6_035, C: 565, D: 1_463}, 6_035),
])
def test_the_edges_of_the_current_debt(who, tags, debt):
    e = "2026-09-30"
    assert M.debt_at(_cut({t: [_inst(e, float(v))] for t, v in tags.items()}), e)[0] == debt


def test_a_vendor_total_is_never_added_to():
    """A total of 90,000 with leases became 110,000 on the first
    version of this round; the total less the noncurrent part is no current
    part there."""
    e = "2026-09-30"
    told = {**_cut({W: [_inst(e, 90_000.0)], L: [_inst(e, 60_000.0)], D: [_inst(e, 15_000.0)]}), "vendor": "eodhd"}
    assert M.debt_at(told, e) == (90_000.0, (W,))
    parts = {**_cut({L: [_inst(e, 60_000.0)], D: [_inst(e, 15_000.0)], "LiabilitiesCurrent": [_inst(e, 9.0)]}),
             "vendor": "eodhd"}
    assert M.debt_at(parts, e)[0] == 75_000.0


def test_a_filer_that_borrows_and_states_no_debt_line_is_unread_not_debt_free():
    """TXT carried 3.8bn on its own elements and was read as net cash; no
    interest was tagged either, so the interest check had nothing to hold."""
    y, e = "2025-12-31", "2026-09-30"
    cash = {"CashAndCashEquivalentsAtCarryingValue": [_inst(y, 1.6e9, "10-K"), _inst(e, 1.7e9)]}
    owes = _cut({**cash, "LongTermDebtMaturitiesRepaymentsOfPrincipalInYearTwo": [_inst(y, 405e6, "10-K")],
                 "LongTermDebtMaturitiesRepaymentsOfPrincipalInYearFive": [_inst(y, 651e6, "10-K")]})
    bs = M.balance_sheet(owes)
    assert not bs["debt_read"] and "UNREAD" in bs["note"] and "1,056m" in bs["note"]
    drew = M.balance_sheet(_cut({**cash, "ProceedsFromLinesOfCredit": [_fy(y, 881e6)]}))
    assert not drew["debt_read"] and "881m" in drew["note"]
    # nothing borrowed, a trifle, or a named zero: debt-free is read as before
    assert M.balance_sheet(_cut(cash))["debt_read"]
    assert M.balance_sheet(_cut({**cash, "ProceedsFromLinesOfCredit": [_fy(y, 6e6)]}))["debt_read"]
    zero = M.balance_sheet(_cut({**cash, "ProceedsFromLinesOfCredit": [_fy(y, 881e6)],
                                 "LongTermDebt": [_inst(e, 0.0)]}))
    assert zero["debt_read"] and zero["debt"] == 0.0
    # a loan taken years ago says nothing about today, nor does an old table
    assert M.balance_sheet(_cut({**cash, "ProceedsFromLinesOfCredit": [_fy("2021-12-31", 881e6)]}))["debt_read"]
    assert M.balance_sheet(_cut({**cash, "LongTermDebtMaturitiesRepaymentsOfPrincipalInYearTwo": [
        _inst("2024-12-31", 405e6, "10-K")]}))["debt_read"]
    # a vendor's statements have no such lines and are read as they stand
    assert M.balance_sheet({**owes, "vendor": "eodhd"})["debt_read"]
    # DebtCurrent alone is a debt line
    assert M.balance_sheet(_cut({**cash, "DebtCurrent": [_inst(e, 5e6)],
                                 "ProceedsFromLinesOfCredit": [_fy(y, 881e6)]}))["debt"] == 5e6


def _flow(start, end, val, form="10-K"):
    return {"start": start, "end": end, "val": val, "form": form, "fp": "FY", "filed": end[:8] + "28"}


def test_what_was_repaid_is_not_owed():
    y, e, D1, R1 = "2025-12-31", "2026-09-30", "ProceedsFromLinesOfCredit", "RepaymentsOfLinesOfCredit"
    cash = {"CashAndCashEquivalentsAtCarryingValue": [_inst(y, 1.6e9, "10-K"), _inst(e, 1.7e9)]}
    read = lambda **t: M.balance_sheet(_cut({**cash, **t}))["debt_read"]  # noqa: E731
    # EME drew and repaid 525m in one year
    assert read(**{D1: [_fy(y, 525e6)], R1: [_fy(y, 525e6)]})
    # TREX: 881m drawn and 950m repaid in 2025, on a line it owed 200m on from the year before
    owed_before = {D1: [_fy(y, 881e6), _fy("2024-12-31", 700e6)], R1: [_fy(y, 950e6), _fy("2024-12-31", 500e6)]}
    assert not read(**owed_before)
    # TER: 200m owed at the year end and repaid by the quarter
    ter = {D1: [_fy(y, 250e6)], R1: [_fy(y, 50e6), _flow("2026-01-01", e, 200e6, "10-Q")]}
    assert read(**ter) and not read(**{D1: ter[D1], R1: ter[R1][:1]})
    # a quarter's draw is not a year's, and a prospectus is no report
    assert read(**{D1: [_flow("2025-10-01", y, 881e6)]})
    assert read(**{D1: [{**_fy(y, 881e6), "form": "S-4"}]})


# --- a line that is missing is found, or said to be missing (round 5, 2026-12-22) ---

def _without(name: str, **more) -> dict:
    return _row({**{k: v for k, v in BASE.items() if k != name}, **more}, shares=100e6)


def test_interest_on_a_less_common_line_is_added_back():
    """NOC 665m, DD 313m, AVNT 98m, DHI 258m: read as no interest, and the
    debt that carries it taken off all the same."""
    paid = _row(BASE, shares=100e6)["fcf_years"][-1]["fcf"]
    for tag in ("InterestAndDebtExpense", "InterestExpenseBorrowings", "InterestCostsIncurred"):
        assert _without("InterestPaidNet", **{tag: 50.0e6})["fcf_years"][-1]["fcf"] == paid, tag
    # what was paid stands over what was incurred
    both = _row({**BASE, "InterestCostsIncurred": 90.0e6}, shares=100e6)["fcf_years"][-1]
    assert both["interest"] == 50.0e6


def test_a_net_interest_line_is_not_netted_twice():
    """HUBB states -64m net: the income has left it already."""
    r = _without("InterestPaidNet", InterestIncomeExpenseNonoperatingNet=-50.0e6,
                 InvestmentIncomeInterest=40.0e6)["fcf_years"][-1]
    assert r["interest"] == 50.0e6 and r["interest_income"] is None
    assert r["fcf"] == _row(BASE, shares=100e6)["fcf_years"][-1]["fcf"]
    # net INCOME is no interest paid
    assert _without("InterestPaidNet", InterestIncomeExpenseNonoperatingNet=50.0e6)["fcf_years"][-1]["interest"] is None


def test_what_no_line_states_is_said_on_the_row():
    r = _without("InterestPaidNet", ShareBasedCompensation=20.0e6)
    assert any("interest paid is not tagged for 2023, 2024, 2025" in n and "LOW" in n for n in r["notes"])
    assert not any("stock compensation" in n for n in r["notes"])
    r = _row(BASE, shares=100e6)
    assert any("stock compensation is not tagged" in n and "HIGH" in n for n in r["notes"])
    assert not any("interest paid" in n for n in r["notes"])
    assert not any("interest paid" in n for n in _without("InterestPaidNet", LongTermDebt=[_inst("2026-09-30", 0.0)])["notes"])


def test_the_equity_statements_credit_is_the_stock_compensation_where_nothing_else_is():
    """IP 124m, TDY 30m, CTVA 55m."""
    apic = "AdjustmentsToAdditionalPaidInCapitalSharebasedCompensationRequisiteServicePeriodRecognitionValue"
    assert _row({**BASE, apic: 20.0e6}, shares=100e6)["fcf_years"][-1]["sbc"] == 20.0e6
    assert _row({**BASE, apic: 20.0e6, "ShareBasedCompensation": 30.0e6},
                shares=100e6)["fcf_years"][-1]["sbc"] == 30.0e6


# --- what the reviewer broke in rounds 4 and 5 (2026-12-23) ---

def test_a_long_line_that_holds_its_current_part_is_not_given_it_again():
    """CVX: 40,758m by its own count; DebtCurrent is before the reclassification."""
    e, line = "2025-12-31", "LongTermDebtAndCapitalLeaseObligations"
    cvx = {line: 39_781e6, line + "IncludingCurrentMaturities": 39_781e6, "LongTermDebtCurrent": 2_345e6,
           "DebtCurrent": 10_918e6, "CommercialPaper": 4_642e6, "ShortTermBorrowings": 977e6}
    debt = lambda **t: M.debt_at(_cut({k: [_inst(e, v, "10-K")] for k, v in t.items()}), e)[0]  # noqa: E731
    assert debt(**cvx) == 40_758e6
    # ITT states its own total, BALL no borrowings: nothing is taken off
    assert debt(**cvx, DebtAndCapitalLeaseObligations=50_699e6) == 50_699e6
    assert debt(**{k: v for k, v in cvx.items() if k != "ShortTermBorrowings"}) == 50_699e6


def test_interest_on_the_debt_the_year_opened_with_does_not_unread_todays():
    """DD: 313m paid in 2025 on 7.2bn, 4.1bn of it repaid when it split."""
    line, y0, y1, e = "LongTermDebtAndCapitalLeaseObligations", "2024-12-31", "2025-12-31", "2026-09-30"
    cash = {"CashAndCashEquivalentsAtCarryingValue": [_inst(y0, 1e9, "10-K"), _inst(y1, 1e9, "10-K"), _inst(e, 1e9)]}
    sheet = lambda opened, repaid: M.balance_sheet(_cut({**cash, line: [  # noqa: E731
        _inst(y0, opened, "10-K"), _inst(y1, 3_134e6, "10-K"), _inst(e, 3_094e6)],
        "RepaymentsOfLongTermDebt": [_fy(y1, repaid)],
        "ProceedsFromRepaymentsOfShortTermDebt": [_flow("2026-01-01", e, -40e6, "10-Q")]}), 313e6, y1)
    assert sheet(7_171e6, 4_134e6)["debt_read"]
    assert "paid down from 7,171m at 2024-12-31" in sheet(7_171e6, 4_134e6)["note"]
    assert not sheet(7_171e6, 0.0)["debt_read"] and not sheet(3_200e6, 60e6)["debt_read"]


def test_borrowings_between_two_balance_sheets_are_read_off_the_running_totals():
    q1, h1, y, n1 = "2025-03-31", "2025-06-30", "2025-12-31", "2026-03-31"
    cut = _cut({"RepaymentsOfLongTermDebt": [_flow("2025-01-01", q1, 10e6, "10-Q"), _flow("2025-01-01", h1, 30e6, "10-Q"),
                                             _flow("2025-04-01", h1, 20e6, "10-Q"), _fy(y, 100e6),
                                             _flow("2026-01-01", n1, 7e6, "10-Q")],
                "ProceedsFromRepaymentsOfCommercialPaper": [_fy(y, 5e6)]})
    between = lambda a, b: U._borrowed_between(cut, a, b)  # noqa: E731
    assert between("2024-12-31", y) == -95e6 and between(q1, y) == -85e6 and between(h1, y) == -65e6
    assert between(y, n1) == -7e6 and between(q1, n1) == -92e6 and between(q1, h1) == -20e6
    assert between(y, y) == 0.0
    assert between("2023-12-31", y) is None and between(y, "2026-06-30") is None     # nothing covers the way


def test_a_debt_repaid_on_another_line_and_one_drawn_long_ago_are_not_owed():
    y, D1 = "2025-12-31", "ProceedsFromLinesOfCredit"
    cash = {"CashAndCashEquivalentsAtCarryingValue": [_inst(y, 1.6e9, "10-K")]}
    read = lambda **t: M.balance_sheet(_cut({**cash, **t}))["debt_read"]  # noqa: E731
    assert not read(**{D1: [_fy(y, 525e6)]})
    assert read(**{D1: [_fy(y, 525e6)], "RepaymentsOfSecuredDebt": [_fy(y, 525e6)]})
    assert read(**{D1: [_fy(y, 0.0), _fy("2010-12-31", 500e6)]})


def test_cash_from_operations_since_sold_is_said_and_not_taken_off():
    tag = "CashProvidedByUsedInOperatingActivitiesDiscontinuedOperations"
    plain, r = _row(BASE, shares=100e6), _row({**BASE, tag: 60.0e6}, shares=100e6)
    assert r["fv_base"] == plain["fv_base"]
    assert any("operations sold since brought in 60m of" in n for n in r["notes"])
    assert not any("sold since" in n for n in _row({**BASE, tag: 1.0e6}, shares=100e6)["notes"] + plain["notes"])


def test_sales_restated_for_a_sale_say_the_cash_flow_may_hold_it():
    """KMB: 20,058m of 2024 became 16,805m a year later, and it tags no cash
    from discontinued operations."""
    def row(year_before):
        sales = [_fy(f"{y}-12-31", 5000e6) for y in range(2015, 2025)]
        last = [{**r, "accn": "last"} for r in (_fy("2025-12-31", 4100e6),
                                                _fy("2024-12-31", year_before, filed="2026-02-15"))]
        return _row({**BASE, "Revenues": sales + last}, shares=100e6)
    said = [n for n in row(4000e6)["notes"] if "operations sold since may still stand" in n]
    assert said and "the sales of 2024 were restated from 5,000m to 4,000m" in said[0]
    assert round(row(4000e6)["g_base"], 4) == 0.0025       # 4,000m to 4,100m once in ten years, not -18 %
    assert not any("operations sold" in n for n in row(4900e6)["notes"])


# --- the filer's own total, and loans against repayments (round 12, 2026-12-23) ---

def test_the_filers_own_total_stands_where_the_lines_fall_short_of_it():
    e, own = "2024-12-31", "DebtLongtermAndShorttermCombinedAmount"
    debt = lambda **t: M.debt_at(_cut({k: [_inst(e, v * 1e6, "10-K")] for k, v in t.items()}), e)[0] / 1e6  # noqa: E731
    assert debt(LongTermDebt=1019, **{own: 1544}) == 1544                       # PTC
    assert debt(LongTermDebtNoncurrent=5880, **{own: 6631}) == 6631             # KLAC
    assert debt(LongTermDebtNoncurrent=57_000, LongTermDebtCurrent=2419, LongTermDebt=59_419,
                **{own: 61_079}) == 59_419                                      # AVGO: principal
    assert debt(LongTermDebtNoncurrent=2000, **{own: 1500}) == 2000             # a lower total says nothing


def test_what_was_borrowed_to_repay_is_not_a_debt_paid_down():
    """A refinancing on tags only the repayments were read from looked like one."""
    y0, y = "2024-12-31", "2025-12-31"
    swap = _cut({"RepaymentsOfSecuredDebt": [_fy(y, 500e6)], "ProceedsFromIssuanceOfSecuredDebt": [_fy(y, 500e6)],
                 "ProceedsFromIssuanceOfUnsecuredDebt": [_fy(y, 200e6)]})
    assert U._borrowed_between(swap, y0, y) == 200e6
    assert U._borrowed_between(_cut({"RepaymentsOfMediumTermNotes": [_fy(y, 811e6)]}), y0, y) == -811e6


# --- whom the machine does not value, and whom it reads low (round 15, 2026-12-23) ---

def test_a_landlord_gets_no_value_and_a_company_with_a_building_does():
    """KRC: buildings and purchases of 101 % of its cash flow stood outside the
    capex, and the sheet said 37.5."""
    owns = lambda v: _row({**BASE, "Assets": [_inst("2026-09-30", 1000e6)],  # noqa: E731
                           "RealEstateInvestmentPropertyNet": [_inst("2026-09-30", v)]}, shares=100e6)
    r = owns(650e6)
    assert r["fv_base"] is None and r["status"].startswith("landlord: rental property is 65% of its assets")
    assert owns(70e6)["fv_base"] is not None
    # the property is tagged at the year end alone: the newest sheet that states both is read
    older = _cut({"Assets": [_inst("2026-09-30", 1000e6), _inst("2025-12-31", 900e6)],
                  "RealEstateInvestmentPropertyAtCost": [_inst("2025-12-31", 990e6)]})
    assert M.landlord_share(older) == 1.1
    assert M.landlord_share(_cut({"Assets": [_inst("2026-09-30", 1000e6)]})) is None


def test_a_company_that_lends_to_its_customers_says_its_value_reads_low():
    said = lambda **t: [n for n in _row({**BASE, **t}, shares=100e6)["notes"] if "lends" in n]  # noqa: E731
    assert not said()
    assert "400m lent in 2025" in said(PaymentsToAcquireFinanceReceivables=400e6)[0]
    assert not said(PaymentsToAcquireFinanceReceivables=100e6)
    held = said(Assets=[_inst("2026-09-30", 5000e6)], NotesReceivableNet=[_inst("2026-09-30", 950e6)])
    assert "loans of 950m, 19% of its assets" in held[0] and "reads LOW" in held[0]


# --- interest stated net (round 16, 2026-12-23) ---

def test_the_interest_income_behind_a_net_line_is_taken_off():
    """GME 2026: 272m of net income on 8.7bn stayed in the cash flow beside
    the cash."""
    ends = tuple(f"{y}-12-31" for y in range(2015, 2026))
    cash = [_inst(e, 9000e6, "10-K") for e in ends] + [_inst("2026-09-30", 9000e6)]
    read = lambda **t: _row({**BASE, "CashAndCashEquivalentsAtCarryingValue": cash, **t},  # noqa: E731
                            shares=100e6)["fcf_years"][-1]
    assert read()["interest_income"] is None
    # net income: the least it can be. At CIEN 2026 (72m beside an expense of 54m) it is the whole
    assert read(InterestIncomeExpenseNet=270e6)["interest_income"] == 270e6
    assert read(InterestExpense=54e6, InterestIncomeExpenseNet=72e6)["interest_income"] == 72e6
    # net expense: the expense where it is tagged, not what was paid (CPAY: 448m paid, 349m expense and net)
    assert read(InterestExpense=544e6, InterestIncomeExpenseNet=-501e6)["interest_income"] == 43e6     # YUM
    assert read(InterestExpenseOperating=159e6, InterestIncomeExpenseNet=-93e6)["interest_income"] == 66e6    # AGCO
    assert read(InterestIncomeExpenseNet=-30e6)["interest_income"] == 20e6                             # DGX
    assert read(InterestExpense=50e6, InterestIncomeExpenseNet=-50e6)["interest_income"] is None
    # the income itself, where it is tagged
    assert read(InvestmentIncomeInterest=11e6, InterestIncomeExpenseNet=270e6)["interest_income"] == 11e6
    # more than a tenth of the cash is not income: the line is an expense stated unsigned (RPM, MDT)
    assert read(InterestIncomeExpenseNet=1500e6)["interest_income"] is None
    # paid nothing and tags nothing but its net income (TOST)
    none = {k: v for k, v in BASE.items() if k != "InterestPaidNet"}
    y = _row({**none, "CashAndCashEquivalentsAtCarryingValue": cash, "InterestIncomeExpenseNet": 51e6},
             shares=100e6)["fcf_years"][-1]
    assert (y["interest"], y["interest_income"]) == (None, 51e6) and y["fcf"] < y["ocf"] - y["capex"]


def test_cash_without_any_interest_income_says_so():
    said = lambda cash: [n for n in _row({**BASE, "CashAndCashEquivalentsAtCarryingValue": [  # noqa: E731
        _inst("2026-09-30", cash)]}, shares=100e6)["notes"] if "no interest income" in n]
    assert said(9000e6) and "may read HIGH" in said(9000e6)[0]
    assert not said(200e6)


# --- what others own of it (round 17, 2026-12-23) ---

def test_every_claim_before_the_common_shares_is_taken_off_once():
    e = "2026-09-30"
    base = {"CashAndCashEquivalentsAtCarryingValue": 0.0, "LongTermDebt": 1000}
    net = lambda **t: M.balance_sheet(_cut({k: [_inst(e, v * 1e6)] for k, v in  # noqa: E731
                                            {**base, **t}.items()}))["net_debt"] / 1e6
    assert net() == 1000
    dva = dict(MinorityInterest=233, RedeemableNoncontrollingInterestEquityCarryingAmount=1484)
    assert net(**dva) == 2717
    # the same 2,179m on two tags (THC); an element with the parent's share alone (KDP)
    assert net(RedeemableNoncontrollingInterestEquityCarryingAmount=2179,
               TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests=2179) == 3179
    assert net(MinorityInterest=4205, TemporaryEquityCarryingAmountAttributableToParent=4418) == 9623
    # preferred stock at what it is owed, not at its par value (MCHP)
    assert net(PreferredStockValue=0.001, PreferredStockLiquidationPreferenceValue=1485) == 2485
    assert net(MinorityInterest=600, RedeemableNoncontrollingInterestEquityCarryingAmount=600) == 1600
    assert net(MinorityInterest=-768) == 1000                       # WYNN: others' deficit is not ours to count


def test_the_newer_element_for_short_investments_is_cash():
    e = "2026-09-30"
    got = M.balance_sheet(_cut({"CashAndCashEquivalentsAtCarryingValue": [_inst(e, 219e6)],
                                "DebtSecuritiesAvailableForSaleExcludingAccruedInterestCurrent": [_inst(e, 495e6)]}))
    assert got["cash"] == 714e6                                     # DOCS


# --- what no test noticed when it was turned round (round 30, 2026-12-23) ---

def test_the_current_part_is_the_whole_line_less_the_noncurrent_one():
    e = "2026-09-30"
    lines = U._DebtLines(_cut({"LongTermDebt": [_inst(e, 1000.0)], "LongTermDebtNoncurrent": [_inst(e, 900.0)]}))
    assert lines.due(e) == (100.0, "LongTermDebt")
    odd = U._DebtLines(_cut({"LongTermDebt": [_inst(e, 23.0)], "LongTermDebtNoncurrent": [_inst(e, 900.0)]}))
    assert odd.due(e) == (None, None)                    # MAR's stray 23m has no current part


def test_the_filers_own_total_settles_whether_two_tags_are_one_line():
    e = "2026-09-30"
    def one(total):
        return U._DebtLines(_cut({"LongTermDebtNoncurrent": [_inst(e, 900.0)], "LongTermDebtCurrent": [_inst(e, 100.0)],
                                  "ShortTermBorrowings": [_inst(e, 100.0)],
                                  "DebtAndCapitalLeaseObligations": [_inst(e, total)]})).one_line(e)
    assert one(1000.0) and not one(1100.0)


def test_what_was_borrowed_between_two_year_ends():
    drawn, repaid = _fy("2025-12-31", 500.0), _fy("2025-12-31", 200.0)
    cut = _cut({"ProceedsFromIssuanceOfDebt": [drawn], "RepaymentsOfDebt": [repaid]})
    assert U._borrowed_between(cut, "2024-12-31", "2025-12-31") == 300.0
    assert U._borrowed_between(cut, "2025-12-31", "2025-12-31") == 0.0
    assert U._borrowed_between(cut, "2023-12-31", "2025-12-31") is None      # a year with no statement
    years = _cut({"ProceedsFromIssuanceOfDebt": [_fy(f"{y}-12-31", 100.0) for y in range(2021, 2026)]})
    assert U._borrowed_between(years, "2022-12-31", "2025-12-31") == 300.0
    assert U._borrowed_between(years, "2021-12-31", "2025-12-31") is None    # four steps: too far back


def test_a_balance_sheet_figure_is_read_from_the_periodic_reports_only():
    e = "2025-12-31"
    assert U.instants(_cut({"LongTermDebt": [_inst(e, 7.0)]}), "LongTermDebt") == {e: 7.0}
    assert U.instants(_cut({"LongTermDebt": [{**_inst(e, 7.0), "form": "8-K"}]}), "LongTermDebt") == {}
    assert U.instants(_cut({"LongTermDebt": [_fy(e, 7.0)]}), "LongTermDebt") == {}      # a flow of a year


def test_a_vendors_total_takes_the_short_debt_stated_beside_it():
    e = "2025-12-31"
    cut = {**_cut({"LongTermDebt": [_inst(e, 50.0)], "ShortTermBorrowings": [_inst(e, 30.0)]}), "vendor": True}
    assert U.debt_at(cut, e) == (80.0, ("LongTermDebt",))


def test_the_machines_value_follows_the_share_from_filing_to_price(monkeypatch):
    """The whole way: accounts to 2025-12-31, shares filed 2026-10-28, a price
    in December (Sandisk's 8:1 of 2026-11-20 between the last two)."""
    from datetime import date
    from vss import newsdrop as N, splits as SP
    ends = tuple(f"{y}-12-31" for y in range(2015, 2026))
    cut = _cut({t: v if isinstance(v, list) else [_fy(e, v) for e in ends] for t, v in BASE.items()})
    cut["facts"]["us-gaap"]["WeightedAverageNumberOfDilutedSharesOutstanding"] = {"units": {"shares": [
        {"start": "2026-07-01", "end": "2026-09-30", "val": 100e6, "form": "10-Q", "filed": "2026-10-28"}]}}
    monkeypatch.setattr(N, "company_facts", lambda cik: (cut, None))

    def value(*splits, price=10.0):
        asked = []
        monkeypatch.setattr(SP, "recent", lambda t: asked.append(t) or splits)
        return N.machine_value("X", 1, date(2026, 12, 19), price), asked
    whole, asked = value()
    assert whole["status"] == "ok" and whole["fv_base"] > 10 and asked == ["X"]
    eighth, _ = value((date(2026, 11, 20), 8.0))
    assert abs(eighth["fv_base"] * 8 - whole["fv_base"]) < 1e-9 and "2026-10-28" in eighth["notes"][-1]
    assert value((date(2026, 10, 20), 8.0))[0]["fv_base"] == whole["fv_base"]        # before the filing: in the count
    gone, _ = value((date(2026, 1, 15), 1.241))
    assert "the accounts of 2025-12-31" in gone["status"] and N.verdict(gone, 10.0) == "no-fv"
    dear, asked = value((date(2026, 11, 20), 8.0), price=1e6)
    assert dear["fv_base"] == whole["fv_base"] and asked == []                       # not asked where it costs nothing
