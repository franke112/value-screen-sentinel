"""E142-E145: the history file, its read-back, and what is derived from it."""

from __future__ import annotations

import pytest

from vss import history as H
from vss import valuation as V


def _hist(rows, **extra):
    raw = {"ticker": "T.TEST", "currency": "SEK", "money_unit": "millions",
           "sources": {"a": {"file": "x.htm"}, "b": {"file": "y.htm"}},
           "rows": rows}
    raw.update(extra)
    return H.parse(raw, path="test")


def _row(field, source, years, values, quote="q", **kw):
    return {"field": field, "source": source, "years": years,
            "values": values, "quote": quote, **kw}


# --- the file -------------------------------------------------------------

def test_the_newer_report_wins_a_restated_year():
    h = _hist([_row("revenue", "a", [2020, 2019], [100, 90]),
               _row("revenue", "b", [2021, 2020], [120, 101])])
    assert h.series("revenue") == {2019: 90e6, 2020: 101e6, 2021: 120e6}


def test_capex_printed_as_two_lines_of_one_statement_is_summed():
    h = _hist([_row("capex", "a", [2020], [-10]),
               _row("capex", "a", [2020], [-5])])
    assert h.series("capex") == {2020: -15e6}


def test_a_row_marked_add_sums_into_the_same_source_figure():
    h = _hist([_row("operating_profit", "a", [2025], [1761]),
               _row("operating_profit", "a", [2025], [27], add=True),
               _row("operating_profit", "a", [2025], [1], add=True)])
    assert h.series("operating_profit") == {2025: 1789e6}
    h = _hist([_row("operating_profit", "a", [2025], [1761]),
               _row("operating_profit", "a", [2025], [27])])
    assert h.series("operating_profit") == {2025: 27e6}     # unmarked replaces


def test_a_row_marked_subtract_takes_its_printed_figure_out_of_the_same_source():
    # net debt with no borrowings: leases (two captions) less cash, each row
    # as printed, so the read-back checks positive figures
    h = _hist([_row("net_debt", "a", [2025], [20], add=True),
               _row("net_debt", "a", [2025], [22], add=True),
               _row("net_debt", "a", [2025], [771], subtract=True)])
    assert h.series("net_debt") == {2025: -729e6}
    h = _hist([_row("net_debt", "a", [2018], [45], subtract=True)])
    assert h.series("net_debt") == {2018: -45e6}           # a lone cash row


def test_a_tag_rewrite_keeps_the_hand_read_rows(tmp_path, monkeypatch):
    import yaml
    (tmp_path / "T.TEST.yaml").write_text(yaml.safe_dump(
        {"ticker": "T.TEST", "money_unit": "whole", "declared_cyclical": "homebuilder",
         "one_year_forgiven": {2021: "covid"}, "notes": ["n"],
         "sources": {"xbrl": {"kind": "sec-xbrl"}, "a": {"file": "x.htm"}},
         "rows": [_row("revenue", "xbrl", [2020], [1], quote=""),
                  _row("organic_growth_pct", "a", [2020], [3])]}))
    monkeypatch.setattr(H, "from_companyfacts", lambda *a, **k: {
        "ticker": "T.TEST", "currency": "USD", "money_unit": "whole",
        "sources": {"xbrl": {"kind": "sec-xbrl"}},
        "rows": [_row("revenue", "xbrl", [2020], [2], quote="")]})
    monkeypatch.setattr("vss.xbrl.fetch_company_facts", lambda cik: {})
    rc, _ = H.run_history(ticker="T.TEST", xbrl=True, write=True, directory=tmp_path, cik=1)
    kept = yaml.safe_load((tmp_path / "T.TEST.yaml").read_text())
    assert rc == 0 and [r["source"] for r in kept["rows"]] == ["xbrl", "a"]
    assert "a" in kept["sources"]
    # NVR 2026-12-21: a refresh must not drop B7's declaration, or any other
    assert kept["declared_cyclical"] == "homebuilder" and kept["notes"] == ["n"]
    assert kept["one_year_forgiven"] == {2021: "covid"}


def test_organic_growth_is_a_fraction_and_shares_take_their_own_unit():
    h = _hist([_row("organic_growth_pct", "a", [2020], [-4]),
               _row("shares", "a", [2020], [77036], unit="thousands")])
    assert h.series("organic_growth") == {2020: pytest.approx(-0.04)}
    assert h.series("shares") == {2020: 77_036_000}


def test_a_hand_read_row_without_its_quote_refuses():
    with pytest.raises(H.HistoryError, match="quote"):
        _hist([_row("revenue", "a", [2020], [1], quote="")])


def test_the_read_back_passes_a_true_row_and_fails_a_wrong_one(tmp_path, monkeypatch):
    doc = tmp_path / "r.htm"
    doc.write_text("<p>Net sales 12,854 13,323</p><p>Acquisitions &ndash; (5)</p>")
    monkeypatch.setattr(H, "PDF_TEXT_CACHE", tmp_path / "cache")
    raw = {"ticker": "T.TEST", "money_unit": "millions",
           "sources": {"a": {"file": str(doc)}},
           "rows": [_row("revenue", "a", [2025, 2024], [12854, 13323],
                         quote="Net sales 12,854 13,323")]}
    assert H.check(H.parse(raw)) == []
    raw["rows"][0]["values"] = [12854, 13324]
    fails = H.check(H.parse(raw))
    assert len(fails) == 1 and "13324" in fails[0]


def test_a_dash_reads_as_a_nil():
    assert H._find_values("Acquisitions - (5)", (0.0, -5.0)) is None


# --- E144 -----------------------------------------------------------------

def test_the_proxy_takes_only_deal_free_years():
    h = _hist([_row("revenue", "a", [2018, 2019, 2020, 2021], [100, 110, 121, 140]),
               _row("acquisitions_paid", "a", [2018, 2019, 2020, 2021], [0, 0, 5, 0])])
    years = {o.year: o.growth for o in H.organic_years(h)}
    assert years == {2019: pytest.approx(0.10)}      # 2020 and 2021 carry a deal


def test_the_derived_base_is_the_lowest_of_ten_years_five_years_and_capped():
    rates = [10, 10, 10, 10, 10, 2, 2, 2, 2, 2]
    h = _hist([_row("organic_growth_pct", "a", list(range(2016, 2026)), rates)])
    g = H.derived_growth(h)
    assert g.base == pytest.approx(0.02)             # the last five
    assert g.bull == pytest.approx(0.04)             # capped: only 5 years > 4%
    assert g.bear <= g.base


def test_the_high_cap_needs_seven_years_above_four_percent():
    h = _hist([_row("organic_growth_pct", "a", list(range(2016, 2026)), [9] * 10)])
    assert H.derived_growth(h).base == pytest.approx(H.GROWTH_CAP_HIGH)


def test_fewer_than_five_organic_years_leaves_the_view():
    h = _hist([_row("organic_growth_pct", "a", [2021, 2022, 2023, 2024], [3, 3, 3, 3])])
    assert H.derived_growth(h) is None


# --- E142 -----------------------------------------------------------------

def test_roiic_takes_the_organic_part_out_and_divides_by_the_capital_added():
    years = list(range(2016, 2026))
    h = _hist([_row("operating_profit", "a", years, [100] * 3 + [150] * 4 + [200] * 3),
               _row("invested_capital", "a", years, [1000] * 3 + [1500] * 4 + [2000] * 3),
               _row("organic_growth_pct", "a", years, [0] * 10)])
    full, _ = H.roiic(h, 0.2, 0.0)
    assert full.value == pytest.approx(100 * 0.8 / 1000)


def test_the_programme_is_never_positive_and_a_negative_roiic_counts_as_zero():
    up = V.deal_programme_value(acquisitions_mean=100, roiic=0.30, growth=0.02)
    down = V.deal_programme_value(acquisitions_mean=100, roiic=-0.5, growth=0.02)
    zero = V.deal_programme_value(acquisitions_mean=100, roiic=0.0, growth=0.02)
    assert up == 0.0 and down == zero < 0
    assert zero == pytest.approx(-100 * V.growth_annuity(0.02))


def test_no_record_is_no_credit():
    assert V.roiic_fraction(None) == 0.0
    assert V.roiic_fraction(V.HURDLE_RATE * 2) == 1.0


# --- E143 -----------------------------------------------------------------

def test_a_margin_that_only_rose_is_not_a_cycle():
    years = list(range(2016, 2026))
    h = _hist([_row("revenue", "a", years, [100 + 5 * i for i in range(10)]),
               _row("operating_profit", "a", years, [2 + 2 * i for i in range(10)])])
    assert not H.cycle(h).cyclical


def test_a_margin_that_fell_below_half_its_peak_is_a_cycle():
    years = list(range(2016, 2026))
    h = _hist([_row("revenue", "a", years, [100] * 10),
               _row("operating_profit", "a", years, [20, 20, 20, 5, 20, 20, 4, 20, 20, 20])])
    assert H.cycle(h).cyclical
    # B7: ONE trough repaired the next year is forgiven (E148's reading)
    once = _hist([_row("revenue", "a", years, [100] * 10),
                  _row("operating_profit", "a", years, [20, 20, 20, 5, 20, 20, 20, 20, 20, 20])])
    # B7(2) as amended 2026-11-09: forgiven ONLY where the history declares
    # the year with a non-economic cause; a repaired year alone stays a cycle
    assert H.cycle(once).cyclical
    once = _hist([_row("revenue", "a", years, [100] * 10),
                  _row("operating_profit", "a", years, [20, 20, 20, 5, 20, 20, 20, 20, 20, 20])],
                 one_year_forgiven={2019: "a stated non-economic cause"})
    assert not H.cycle(once).cyclical and "FY2019 forgiven" in H.cycle(once).how


def _cyclical_with_a_wc_trough():
    years = list(range(2018, 2027))
    return _hist([_row("revenue", "a", years, [100] * 9),
                  _row("operating_profit", "a", years, [12, 12, 5, 11, 5, 5, 8, 7, 7]),
                  _row("operating_cash_flow", "a", years, [12, 12, 8, 11, 7, 6, 9, 8, 2]),
                  _row("capex", "a", years, [1] * 9)])


def test_e172_the_level_reads_the_margin_ex_the_working_capital_fcf0_strips():
    # MMS FY2026: a receivable build of 6 takes the year's owner earnings to 1;
    # FCF0 strips it, so the bear level must not be cut to it
    h = _cyclical_with_a_wc_trough()
    before = H.cycle(h)
    assert before.cyclical and before.level_bear == pytest.approx(0.01 / (0.08 + 0.07 + 0.01) * 3)
    after = H.cycle(h, wc_out={2026: (2e6, -6e6)})
    assert after.level_bear == pytest.approx(0.05 / ((0.08 + 0.07 + 0.07) / 3))
    assert "E172" in after.how and after.level_bear > before.level_bear


def test_e172_a_store_on_another_basis_is_not_netted_against_the_history():
    # GM under E171: the store's operating cash flow is the automotive business
    # alone, the history's is the group's -- the year is left as it reads
    h = _cyclical_with_a_wc_trough()
    assert H.cycle(h, wc_out={2026: (5e6, -6e6)}) == H.cycle(h)


def test_a_pass_through_revenue_runs_neither_the_proxy_nor_the_margin_test():
    years = list(range(2016, 2026))
    h = _hist([_row("revenue", "a", years, [100, 80, 120, 70, 130, 90, 140, 100, 150, 110]),
               _row("acquisitions_paid", "a", years, [0] * 10),
               _row("operating_profit", "a", years, [10] * 10)],
              revenue_pass_through="fuel at the pump price")
    assert H.organic_years(h) == []
    assert not H.cycle(h).cyclical


# --- E145 -----------------------------------------------------------------

def test_the_quality_tests_read_their_figures():
    years = list(range(2016, 2026))
    h = _hist([_row("operating_profit", "a", years, [100] * 10),
               _row("invested_capital", "a", years, [400] * 10),
               _row("operating_cash_flow", "a", years, [90] * 10),
               _row("capex", "a", years, [-20] * 10)],
              business={"text": "sells x to y"})
    tests = {t.name[:2]: t for t in H.quality(
        h, tax=0.2, fcf0=70e6, net_debt=400e6, roiic_base=0.05,
        repeat_buyer=True, rate=0.095)}
    assert tests["Q1"].passed                      # 80 / 400 = 20%
    assert tests["Q2"].passed
    assert tests["Q3"].passed is False
    assert tests["Q4"].passed is False
    assert tests["Q5"].passed


def test_q1_takes_goodwill_out_and_reads_only_the_years_it_covers():
    years = list(range(2016, 2026))
    h = _hist([_row("operating_profit", "a", years, [100] * 10),
               _row("invested_capital", "a", years, [1000] * 10),
               _row("goodwill", "a", [2024, 2025], [800, 800])])
    q1 = H.quality(h, tax=0.2, fcf0=1, net_debt=0, roiic_base=None,
                   repeat_buyer=False, rate=0.095)[0]
    assert q1.passed and "over 2 years (goodwill taken out)" in q1.figure  # 80 / 200
    few = H.quality(h, tax=0.2, fcf0=1, net_debt=0, roiic_base=None, repeat_buyer=False, rate=0.095, q1_years=5)[0]
    assert few.passed is None
    assert few.figure == "2 year(s) with a profit, a capital and a goodwill stated: under 5, not judged"


# --- the pilot's facit (method review section 6) ---------------------------

@pytest.mark.parametrize("ticker", ["LIAB.ST", "RBREW.CO"])
def test_the_two_names_struck_below_zero_are_positive_under_E142(ticker):
    from datetime import date, datetime, timezone

    from vss import strike as S
    if ticker == "LIAB.ST":
        # B6 (2026-11-08): its base is positive under E142 (66.68) but its
        # bear is -5.29, and a bear at or under zero stops the name.
        with pytest.raises(S.StrikeError, match="ABSURD: bear -5.29"):
            S.strike_one(ticker, as_of=date(2026, 10, 27),
                         run_ts=datetime(2026, 10, 27, 15, tzinfo=timezone.utc), stamp="test")
        return
    struck = S.strike_one(ticker, as_of=date(2026, 10, 27),
                          run_ts=datetime(2026, 10, 27, 15, tzinfo=timezone.utc),
                          stamp="test")
    assert struck.fv > 0
    assert struck.record.e140.e142 is not None


def test_a_share_split_scales_the_years_filed_before_it():
    def fy(end, filed, val):
        return {"end": end, "start": end[:4] + "-01-01", "filed": filed,
                "val": val, "form": "10-K", "fp": "FY"}
    tag = {"units": {"shares": [
        fy("2022-12-31", "2023-02-01", 30.0),
        fy("2023-12-31", "2024-02-01", 29.0),
        fy("2023-12-31", "2025-02-01", 174.0),   # restated after 6-for-1
        fy("2024-12-31", "2025-02-01", 170.0)]}}
    got = H._annual_facts({"S": tag}, "S", duration=True)
    assert got == {"2022-12-31": 180.0, "2023-12-31": 174.0, "2024-12-31": 170.0}
    raw = H._annual_facts({"S": tag}, "S", duration=True, splits=False)
    assert raw["2022-12-31"] == 30.0


def test_two_splits_of_the_same_ratio_both_apply():
    # NKE: 2-for-1 in Dec 2012 and again in Dec 2015; the first was once
    # merged into the second and only one ratio reached the oldest years
    def fy(end, filed, val):
        return {"end": end, "start": f"{int(end[:4]) - 1}-06-01", "filed": filed,
                "val": val, "form": "10-K", "fp": "FY"}
    tag = {"units": {"shares": [
        fy("2011-05-31", "2011-07-20", 100.0),
        fy("2012-05-31", "2012-07-20", 98.0),
        fy("2012-05-31", "2013-07-20", 196.0),   # restated after the 2012 split
        fy("2013-05-31", "2013-07-20", 194.0),
        fy("2014-05-31", "2014-07-20", 190.0),
        fy("2014-05-31", "2016-07-20", 380.0),   # restated after the 2015 split
        fy("2016-05-31", "2016-07-20", 370.0)]}}
    got = H._annual_facts({"S": tag}, "S", duration=True)
    assert got["2011-05-31"] == 400.0
    assert got["2012-05-31"] == 392.0
    assert got["2013-05-31"] == 388.0
    assert got["2014-05-31"] == 380.0
    assert got["2016-05-31"] == 370.0


def _q2(oe):
    years = list(range(2016, 2016 + len(oe)))
    h = _hist([_row("operating_profit", "a", years, [100] * len(oe)),
               _row("operating_cash_flow", "a", years, oe),
               _row("capex", "a", years, [0] * len(oe))])
    return {t.name[:2]: t for t in H.quality(
        h, tax=0.2, fcf0=70e6, net_debt=0, roiic_base=None,
        repeat_buyer=False, rate=0.095)}["Q2"]


def test_e148_one_repaired_negative_year_is_forgiven():
    assert _q2([50, 60, -10, 40, 65, 70]).passed            # regained 60 by year 3
    assert not _q2([50, 60, -10, 40, 50, 55]).passed        # never regained
    assert not _q2([-5, 60, 70, 80, 90, 95]).passed         # a first year: nothing to regain
    assert not _q2([50, -1, 60, -2, 70, 80]).passed         # two: not a shut-down year


def _q2_pre(oe, before):
    import dataclasses
    years = list(range(2016, 2016 + len(oe)))
    h = _hist([_row("operating_profit", "a", years, [100] * len(oe)),
               _row("operating_cash_flow", "a", years, oe),
               _row("capex", "a", years, [0] * len(oe))])
    h = dataclasses.replace(h, owner_earnings_before_window=before)
    return {t.name[:2]: t for t in H.quality(
        h, tax=0.2, fcf0=70e6, net_debt=0, roiic_base=None,
        repeat_buyer=False, rate=0.095)}["Q2"]


def test_e148_1_the_earlier_best_may_lie_before_the_window():
    # PHM: the window opens on 2015, the one negative year; 2013 is the best before it
    assert _q2_pre([-5, 60, 70, 80, 90, 95], {2013: 50e6, 2014: 40e6}).passed
    assert not _q2_pre([-5, 30, 40, 45, 48, 49], {2013: 50e6, 2014: 40e6}).passed  # never regained
    # LOPE and CROX: the year before the window was negative too -- two years, a pattern
    q = _q2_pre([-5, 60, 70, 80, 90, 95], {2013: 50e6, 2014: -1e6})
    assert not q.passed and "before the window" in q.figure
    # no earlier record at all: E148's first-year rule stands
    assert not _q2_pre([-5, 60, 70, 80, 90, 95], {}).passed


def test_from_companyfacts_carries_three_years_before_the_window():
    def fy(end, val):
        return {"start": f"{int(end[:4])}-01-01", "end": end, "val": val, "fy": int(end[:4]),
                "fp": "FY", "form": "10-K", "filed": f"{int(end[:4]) + 1}-02-20"}
    years = range(2010, 2026)
    gaap = {"NetCashProvidedByUsedInOperatingActivities":
                {"units": {"USD": [fy(f"{y}-12-31", 100.0 + y) for y in years]}},
            "PaymentsToAcquirePropertyPlantAndEquipment":
                {"units": {"USD": [fy(f"{y}-12-31", 10.0) for y in years]}}}
    raw = H.from_companyfacts("XX", {"facts": {"us-gaap": gaap}})
    assert sorted(raw["owner_earnings_before_window"]) == [2012, 2013, 2014]
    assert raw["owner_earnings_before_window"][2014] == 100.0 + 2014 - 10.0
    h = H.parse(raw)
    assert min(h.years) == 2015 and 2014 not in h.years   # the window itself is unchanged


def test_organic_growth_printed_as_its_parts_is_checked_on_the_parts():
    with pytest.raises(H.HistoryError):
        _hist([_row("organic_growth_pct", "a", [2021], [6.8], quote="10.0% ... 320 basis points",
                    organic_from={"constant_currency_pct": 10.0, "acquisitions_bps": 300})])
    h = _hist([_row("organic_growth_pct", "a", [2022], [7.1], quote="7.5% ... 100 basis points ... 60 basis points",
                    organic_from={"constant_currency_pct": 7.5, "acquisitions_bps": 100, "disposals_bps": 60})])
    assert h.rows[0].stated == (7.5, 100.0, 60.0)
    assert H._find_values(h.rows[0].quote, h.rows[0].stated) is None


def test_one_repaired_year_is_not_a_cycle_hrb():
    """B7 / E148's reading: HRB's FY2020 (the filing deadline moved into
    FY2021) fell and was repaired the next year -- not a cycle."""
    c = H.cycle(H.load("HRB"))
    assert not c.cyclical and "FY2020 forgiven" in c.how


def test_a_declared_cyclical_without_a_downturn_has_no_bear_nvr():
    c = H.cycle(H.load("NVR"))
    assert c.cyclical and c.bear_missing and c.level_bear is None
    assert "bear DATA MISSING" in c.how


def test_a_repaired_covid_year_without_a_declared_cause_stays_a_cycle():
    """Granskning 2026-11-09 (2.3): the five names B7 would have declassified
    automatically stay cyclical; only HRB declares its year. DECK declared
    FY2017 on 2026-12-10 (a Sanuk goodwill impairment and restructuring, not
    a downturn), so it is held by the test below instead."""
    for t in ("AUTO.L", "MC.PA", "RMV.L", "ULTA"):
        assert H.cycle(H.load(t)).cyclical, t


def test_deck_fy2017_is_forgiven_only_because_its_cause_is_declared():
    h = H.load("DECK")
    assert 2017 in h.one_year_forgiven
    c = H.cycle(h)
    assert not c.cyclical and "FY2017 forgiven" in c.how
    h.one_year_forgiven.clear()
    assert H.cycle(h).cyclical


def test_two_bad_years_are_still_a_cycle():
    rev = {2018: 100.0, 2019: 80.0, 2020: 105.0, 2021: 70.0, 2022: 110.0}
    margins = {y: 0.2 for y in rev}
    assert H._one_repaired_year(rev, margins) is None


def test_nvr_does_not_strike_without_a_bear():
    from datetime import date, datetime, timezone
    from vss import strike as S
    with pytest.raises(S.StrikeError, match="bear DATA MISSING"):
        S.strike_one("NVR", as_of=date(2026, 11, 1),
                     run_ts=datetime(2026, 11, 1, tzinfo=timezone.utc), stamp="t")


def test_a_us_gaap_filers_capex_sums_property_and_intangibles():
    """E23 for us-gaap, 2026-11-15: TMUS's spectrum (PaymentsToAcquire-
    IntangibleAssets) is capex, summed with PP&E in a year PP&E is tagged;
    the combined line only where it is not."""
    from vss import history as HI

    def fy(end, val):
        return {"end": end, "start": f"{int(end[:4]) - 1}{end[4:]}", "val": val,
                "form": "10-K", "fp": "FY", "filed": f"{int(end[:4]) + 1}-02-15"}
    facts = {"facts": {"us-gaap": {
        "NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": [
            fy("2024-12-31", 100.0), fy("2025-12-31", 110.0)]}},
        "PaymentsToAcquirePropertyPlantAndEquipment": {"units": {"USD": [fy("2025-12-31", 30.0)]}},
        "PaymentsToAcquireIntangibleAssets": {"units": {"USD": [
            fy("2024-12-31", 99.0), fy("2025-12-31", 5.0)]}},
        "PaymentsToAcquireProductiveAssets": {"units": {"USD": [fy("2024-12-31", 20.0)]}}}}}
    h = HI.parse(HI.from_companyfacts("X", facts), path="x")
    capex = h.series("capex")
    assert capex[2025] == 35.0          # PP&E + intangibles
    assert capex[2024] == 20.0          # no PP&E line: the combined one, intangibles alone not capex


STOCKS = {"CashAndCashEquivalentsAtCarryingValue", "LongTermDebt", "DebtAndCapitalLeaseObligations",
          "NotesPayable", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
          "LongTermDebtMaturitiesRepaymentsOfPrincipalInNextTwelveMonths"}


def _facts(tags):
    def row(end, val):
        return {"start": f"{int(end[:4]) - 1}{end[4:]}", "end": end, "val": val, "form": "10-K",
                "fp": "FY", "filed": f"{int(end[:4]) + 1}-02-20"}
    return {"facts": {"us-gaap": {t: {"units": {"USD": [
        row(e, v) if t not in STOCKS
        else {k: x for k, x in row(e, v).items() if k != "start"} for e, v in d.items()]}}
        for t, d in tags.items()}}}


OCF = "NetCashProvidedByUsedInOperatingActivities"
PPE = "PaymentsToAcquirePropertyPlantAndEquipment"


def test_a_year_closing_in_the_first_week_of_january_is_the_year_before_it():
    """SFM: fiscal 2022 ended 2023-01-01 and fiscal 2023 ended 2023-12-31.
    Labelled by calendar year both were 2023, the first was dropped, and two
    years' growth was read as one (12.1 %)."""
    ends = {"2022-01-02": 6100.0, "2023-01-01": 6404.0, "2023-12-31": 6837.0, "2024-12-29": 7719.0}
    raw = H.from_companyfacts("SFM", _facts({OCF: ends, "Revenues": ends}))
    assert H.parse(raw).series("revenue") == {2021: 6100.0, 2022: 6404.0, 2023: 6837.0, 2024: 7719.0}
    assert H.fiscal_year("2026-01-31") == 2026      # a January retailer keeps its label


def _capex(tags):
    e = "2025-12-31"
    raw = H.from_companyfacts("X", _facts({OCF: {e: 1000.0}, **{t: {e: v} for t, v in tags.items()}}))
    return H.parse(raw).series("capex").get(2025)


def test_the_capex_is_the_statements_lines_together():
    # M FY2025: property 373m, capitalised software 367m, two lines of one statement
    assert _capex({PPE: 373.0, "PaymentsToDevelopSoftware": 367.0}) == 740.0
    # intangibles without a property line are not the capex (ACAD.ST)
    assert _capex({"PaymentsToAcquireIntangibleAssets": 13.0}) is None
    # SNA states it as capital improvements; CHDN splits it in two
    assert _capex({"PaymentsForCapitalImprovements": 90.0}) == 90.0
    assert _capex({"PaymentsForCapitalImprovements": 78.0,
                   "PaymentsToAcquireOtherPropertyPlantAndEquipment": 599.0}) == 677.0
    # THO tags the same spend twice: the combined line stands alone
    assert _capex({"PaymentsToAcquireProductiveAssets": 122.0,
                   "PaymentsToAcquireOtherPropertyPlantAndEquipment": 123.0}) == 122.0
    # FIS: the combined line never adds to a tagged property line
    assert _capex({PPE: 142.0, "PaymentsForSoftware": 980.0,
                   "PaymentsToAcquireProductiveAssets": 833.0}) == 1122.0


def _series(tags, field="capex"):
    raw = H.from_companyfacts("X", _facts(tags), fetched="x")
    return H.parse(raw).series(field)


def test_equipment_bought_to_be_leased_out_is_capex_less_what_its_sale_brought():
    """CAT 2025: 2,821m of its own plant beside 1,465m of equipment it rents
    out, 708m back; FOUR 10m beside 125m; until 2026-12-23 the first figure alone."""
    a, b = "2024-12-31", "2025-12-31"
    ppe, lease = {a: 1988.0, b: 2821.0}, {a: 1227.0, b: 1465.0}
    base = {OCF: {a: 9000.0, b: 9000.0}, PPE: ppe, "PaymentsToAcquireEquipmentOnLease": lease}
    assert _series(base) == {2024: 3215.0, 2025: 4286.0}
    assert _series({**base, "ProceedsFromSaleOfPropertyPlantAndEquipment": {a: 722.0, b: 708.0}}) == {
        2024: 2493.0, 2025: 3578.0}
    # PCAR 2025: more came back than was bought; its own plant is not lowered by it
    assert _series({**base, "ProceedsFromSaleOfProductiveAssets": {b: 1500.0}})[2025] == 2821.0
    # GD states 490m once, in a note beside a statement that adds up without it
    assert _series({**base, "PaymentsToAcquireEquipmentOnLease": {b: 490.0}})[2025] == 2821.0


def test_a_company_bought_on_the_intangibles_line_is_not_capex():
    """SNPS 2025: 16,681m for Ansys tagged as intangible assets."""
    a, b, X = "2024-10-31", "2025-10-31", "PaymentsToAcquireIntangibleAssets"
    base = {OCF: {a: 1400e6, b: 1500e6}, PPE: {a: 140e6, b: 169e6}, X: {b: 16_681e6},
            "Revenues": {a: 6127e6, b: 7054e6}}
    row = lambda e, v: {"end": e, "val": v, "form": "10-K", "fp": "FY",  # noqa: E731
                        "filed": f"{int(e[:4]) + 1}-02-20"}
    def read(goodwill, **more):
        f = _facts({**base, **more})
        f["facts"]["us-gaap"]["Goodwill"] = {"units": {"USD": [row(a, 3449e6), row(b, goodwill)]}}
        h = H.parse(H.from_companyfacts("X", f, fetched="x"))
        return h.series("capex")[2025] / 1e6, h.series("acquisitions_paid")[2025] / 1e6
    assert read(26_899e6) == (169, 16_681)
    assert read(3449e6) == (16_850, 0)                       # no company came with it: spectrum, a catalogue
    # the purchase is stated on its own line already: both lines stand as they are
    assert read(26_899e6, PaymentsToAcquireBusinessesNetOfCashAcquired={b: 9000e6}) == (16_850, 9000)
    # RVTY 2023: 1,222m of securities, tagged as that and as intangibles
    assert read(3449e6, PaymentsToAcquireMarketableSecurities={b: 16_681e6}) == (169, 0)


def test_a_nil_revenue_gives_way_to_the_next_tag():
    e = "2025-12-31"
    raw = H.from_companyfacts("FLS", _facts({OCF: {e: 500.0}, "Revenues": {e: 0.0},
        "RevenueFromContractWithCustomerExcludingAssessedTax": {e: 4700.0}}))
    assert H.parse(raw).series("revenue") == {2025: 4700.0}
    raw = H.from_companyfacts("VLO", _facts({OCF: {e: 500.0},
        "RevenueFromContractWithCustomerIncludingAssessedTax": {e: 122.0}}))
    assert H.parse(raw).series("revenue") == {2025: 122.0}


def test_the_cash_is_read_year_by_year_across_the_tags():
    """CPRT moved its cash to the restricted-cash total in 2020 and its net
    debt ended in 2019."""
    a, b = "2019-12-31", "2020-12-31"
    raw = H.from_companyfacts("CPRT", _facts({OCF: {a: 9.0, b: 9.0}, "LongTermDebt": {a: 400.0, b: 400.0},
        "CashAndCashEquivalentsAtCarryingValue": {a: 100.0},
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents": {a: 110.0, b: 150.0}}))
    assert H.parse(raw).series("net_debt") == {2019: 300.0, 2020: 250.0}


def test_the_net_debt_reads_every_debt_line_the_machine_reads():
    """CMCSA 2025: 94bn on one line for all its debt, and the history said
    net CASH of 3.5bn; DHI's notes payable, GM's and MUSA's alike."""
    e = "2025-12-31"
    read = lambda **tags: H.parse(H.from_companyfacts("X", _facts({  # noqa: E731
        OCF: {e: 9e9}, "CashAndCashEquivalentsAtCarryingValue": {e: 3e9},
        **{t: {e: v} for t, v in tags.items()}}))).series("net_debt").get(2025)
    assert read(DebtAndCapitalLeaseObligations=92e9) == 89e9
    assert read(NotesPayable=6e9) == 3e9
    assert read() == -3e9                                       # nothing says it owes
    # no debt line, and yet it borrowed or pays interest: missing, not debt-free (SFM 2019, NVR)
    assert read(ProceedsFromLinesOfCredit=540e6) is None
    assert read(InterestPaidNet=29e6) is None
    assert read(InterestPaidNet=2e6) == -3e9
    # the vendor's statements (Nordic) state their total: none there is none
    vendor = _facts({OCF: {e: 9e9}, "CashAndCashEquivalentsAtCarryingValue": {e: 3e9}, "InterestExpense": {e: 29e6}})
    assert H.parse(H.from_companyfacts("X", {**vendor, "vendor": "eodhd"})).series("net_debt") == {2025: -3e9}


def test_a_maturity_table_of_last_year_is_less_what_was_repaid_since():
    """SFM owed 125m at the end of 2023 and repaid it in 2024."""
    a, b = "2023-12-31", "2024-12-31"
    tags = {OCF: {a: 9e8, b: 9e8}, "CashAndCashEquivalentsAtCarryingValue": {a: 2e8, b: 2e8},
            "LongTermDebt": {a: 125e6}, "LongTermDebtMaturitiesRepaymentsOfPrincipalInNextTwelveMonths": {a: 125e6}}
    read = lambda **more: H.parse(H.from_companyfacts("SFM", _facts({**tags, **more}))).series("net_debt")  # noqa: E731
    assert read(RepaymentsOfLinesOfCredit={b: 125e6}) == {2023: -75e6, 2024: -200e6}
    assert read() == {2023: -75e6}


def _reports(tag, reports, ocf):
    """One 10-K per entry: the year it is for -> the sales it prints by year."""
    rows = [{"start": f"{y - 1}-12-31", "end": f"{y}-12-31", "val": v, "form": "10-K", "fp": "FY",
             "filed": f"{f + 1}-02-20", "accn": str(f)} for f, years in reports.items() for y, v in years.items()]
    facts = _facts({OCF: {f"{y}-12-31": ocf for years in reports.values() for y in years}})
    facts["facts"]["us-gaap"][tag] = {"units": {"USD": rows}}
    return H.parse(H.from_companyfacts("X", facts))


def test_a_business_sold_is_not_sales_that_fell():
    """DLTR 2023: without Family Dollar 16.8bn, the year before 15.6bn on that
    basis and 28.3bn in the series. Read across the seam sales fell 41 %."""
    old = {y: 20e9 * 1.05 ** (y - 2016) for y in range(2016, 2023)}
    new = {2022: 15.6e9, 2023: 16.8e9, 2024: 17.6e9}
    h = _reports("Revenues", {2018: {y: old[y] for y in (2016, 2017, 2018)},
                              2020: {y: old[y] for y in (2018, 2019, 2020)},
                              2022: {y: old[y] for y in (2020, 2021, 2022)}, 2023: {2023: 16.8e9, 2022: 15.6e9},
                              2024: {2024: 17.6e9, 2023: 16.8e9}}, 2e9)
    grew = H.yearly_growth(h)
    assert round(grew[2023], 3) == round(16.8 / 15.6 - 1, 3) and round(grew[2021], 3) == 0.05
    # the seam stands at 2022, which the next report restated: its growth is the older report's
    assert h.series("revenue")[2022] == new[2022] and round(grew[2022], 3) == 0.05
    assert list(h.series("revenue_year_before")) == [2022]
    assert not H.cycle(h).cyclical and H.derived_growth(h).bear > 0.04


def test_the_year_before_is_the_one_that_ended_a_year_earlier():
    """TKR tags 20.6m for a year to September 2015 beside its 2,872m to December."""
    row = lambda end, v: {"start": f"{int(end[:4]) - 1}{end[4:]}", "end": end, "val": v, "form": "10-K",  # noqa: E731
                          "fp": "FY", "filed": "2017-02-20", "accn": "a"}
    rows = [row("2015-09-30", 20.6e6), row("2015-12-31", 2872e6), row("2016-12-31", 2670e6)]
    pair = H._in_one_filing({"Revenues": {"units": {"USD": rows}}}, ("Revenues",), "2016-12-31",
                            currency="USD", forms=("10-K",))
    assert pair == (2670e6, 2872e6)
    # ENS: a newer report's note line does not outvote the year's own line
    later = {**row("2016-12-31", 186e6), "filed": "2019-02-20", "accn": "b"}
    before = {**row("2015-12-31", 142e6), "filed": "2019-02-20", "accn": "b"}
    both = {"SalesRevenueNet": {"units": {"USD": rows}}, "Revenues": {"units": {"USD": [later, before]}}}
    read = lambda *tags: H._in_one_filing(both, tags, "2016-12-31", currency="USD", forms=("10-K",))  # noqa: E731
    assert read("SalesRevenueNet", "Revenues") == (2670e6, 2872e6) and read("Revenues") == (186e6, 142e6)


def test_where_two_sales_lines_disagree_the_income_statement_settles_it():
    e = "2025-12-31"
    RFC = "RevenueFromContractWithCustomerExcludingAssessedTax"
    read = lambda **tags: H.parse(H.from_companyfacts("X", _facts({  # noqa: E731
        OCF: {e: 9e8}, **{t: {e: v} for t, v in tags.items()}}))).series("revenue")[2025]
    # TAP: 13,040m with the excise duties, 11,141m net
    assert read(Revenues=13_040e6, **{RFC: 11_141e6}) == 13_040e6
    assert read(Revenues=13_040e6, **{RFC: 11_141e6}, GrossProfit=4_141e6, CostOfGoodsAndServicesSold=7_000e6) == 11_141e6
    assert read(Revenues=13_040e6, **{RFC: 11_141e6}, OperatingIncomeLoss=1_141e6, CostsAndExpenses=10_000e6) == 11_141e6
    # the first line proven stands, and so does one two sums disagree on
    assert read(Revenues=13_040e6, **{RFC: 11_141e6}, OperatingIncomeLoss=1_040e6, CostsAndExpenses=12_000e6) == 13_040e6
    # GIS: its joint ventures' sales out of a note, under the tag for all sales
    assert read(Revenues=2_038e6, **{RFC: 19_857e6}) == 19_857e6


# --- what no test noticed when it was turned round (round 30, 2026-12-23) ---

def test_an_adjusted_profit_is_read_from_the_first_year_the_issuer_states_it():
    reported = _row("operating_profit", "a", [2019, 2020, 2021, 2022], [10, 11, 12, 13])
    whole = _hist([reported, _row("operating_profit_adjusted", "a", [2019, 2020, 2021, 2022], [20, 21, 22, 23])])
    assert H._profit_series(whole) == ({2019: 20e6, 2020: 21e6, 2021: 22e6, 2022: 23e6}, "adjusted operating profit")
    since = _hist([reported, _row("operating_profit_adjusted", "a", [2021, 2022], [22, 23])])
    assert H._profit_series(since)[0] == {2019: 10e6, 2020: 11e6, 2021: 22e6, 2022: 23e6}
    gap = _hist([reported, _row("operating_profit_adjusted", "a", [2020, 2022], [21, 23])])
    assert H._profit_series(gap)[0] == {2019: 10e6, 2020: 11e6, 2021: 12e6, 2022: 13e6}


def test_a_return_needs_both_the_profit_and_the_capital_of_every_end():
    h = _hist([_row("operating_profit", "a", [2019, 2024], [10, 20]),
               _row("equity", "a", [2019], [100]), _row("net_debt", "a", [2019], [0])])
    assert H.roiic_window(h, [2019], [2024], 0.25, 0.0) is None


def test_a_profit_before_tax_takes_its_interest_back():
    """E147: no operating line, so the pre-tax profit and the interest it bore."""
    years = [f"{y}-12-31" for y in range(2018, 2026)]
    pretax = "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest"
    facts = {"facts": {"us-gaap": {t: {"units": {"USD": [
        {"end": e, "start": f"{int(e[:4]) - 1}{e[4:]}", "val": v, "form": "10-K", "fp": "FY",
         "filed": f"{int(e[:4]) + 1}-02-15"} for e in years]}} for t, v in (
        ("NetCashProvidedByUsedInOperatingActivities", 90.0), (pretax, 70.0), ("InterestExpense", 8.0))}}}
    def profit(facts):
        return set(H.parse(H.from_companyfacts("X", facts), path="x").series("operating_profit").values())
    assert profit(facts) == {78.0}
    # no expense stated (DHI, HON to 2021): the net interest, else what was paid
    gaap = facts["facts"]["us-gaap"]
    gaap["InterestPaidNet"] = gaap.pop("InterestExpense")
    assert profit(facts) == {78.0}
    gaap["RealEstateInventoryCapitalizedInterestCostsCostOfSales1"] = {"units": {"USD": [
        {**r, "val": 6.0} for r in gaap["InterestPaidNet"]["units"]["USD"]]}}
    assert profit(facts) == {76.0}                         # what went through the cost of sales
    gaap["InterestIncomeExpenseNet"] = {"units": {"USD": [
        {**r, "val": -5.0} for r in gaap["InterestPaidNet"]["units"]["USD"]]}}
    assert profit(facts) == {75.0}
    gaap["OperatingIncomeLoss"] = {"units": {"USD": [{**r, "val": 77.0} for r in gaap["InterestPaidNet"]["units"]["USD"]]}}
    assert profit(facts) == {77.0}                         # the filer's own line stands first


def test_only_the_years_own_annual_figure_is_an_annual_figure():
    row = {"end": "2025-12-31", "start": "2024-12-31", "val": 5.0, "filed": "2026-02-15"}
    def read(**kw):
        return H._annual_facts({"T": {"units": {"USD": [{**row, **kw}]}}}, "T", duration=True, forms=("10-K", "ESEF"))
    assert read(form="10-K", fp="FY") == {"2025-12-31": 5.0} == read(form="ESEF")
    assert read(form="10-K", fp="Q4") == {} == read(form="10-K") == read(form="8-K", fp="FY")
    assert read(form="10-K", fp="FY", start="2025-09-30") == {}


def test_a_share_count_filed_before_a_split_takes_its_ratio():
    def at(end, *filed):
        return [{"end": end, "start": f"{int(end[:4]) - 1}{end[4:]}", "val": v, "form": "10-K", "fp": "FY",
                 "filed": day} for day, v in filed]
    def read(*rows):
        return H._annual_facts({"T": {"units": {"shares": [r for x in rows for r in x]}}}, "T", duration=True)
    split = read(at("2022-12-31", ("2023-02-15", 30.0)),
                 at("2023-12-31", ("2024-02-15", 29.0), ("2025-02-15", 174.0)), at("2024-12-31", ("2025-02-15", 170.0)))
    assert split == {"2022-12-31": 180.0, "2023-12-31": 174.0, "2024-12-31": 170.0}
    bought_back = read(at("2022-12-31", ("2023-02-15", 30.0)), at("2023-12-31", ("2024-02-15", 29.0), ("2025-02-15", 28.0)))
    assert bought_back == {"2022-12-31": 30.0, "2023-12-31": 28.0}
    nil = read(at("2022-12-31", ("2023-02-15", 30.0)), at("2023-12-31", ("2024-02-15", 0.0), ("2025-02-15", 28.0)))
    assert nil == {"2022-12-31": 30.0, "2023-12-31": 28.0}


def test_the_year_after_a_forgiven_one_is_not_a_fall_either():
    """A forgiven year is out of the sales, the margins and the two growth
    rates it stands in; the fall in another year is still a fall."""
    rows = [_row("revenue", "a", [2017, 2018, 2019, 2020, 2021, 2022], [100, 60, 110, 112, 114, 116]),
            _row("operating_profit", "a", [2017, 2018, 2019, 2020, 2021, 2022], [10, 5, 11, 11, 11, 12]),
            _row("operating_cash_flow", "a", [2017, 2018, 2019, 2020, 2021, 2022], [10, 5, 11, 11, 11, 12])]
    assert not H.cycle(_hist(rows, one_year_forgiven={2018: "filing moved"})).cyclical
    assert H.cycle(_hist(rows)).cyclical


def test_a_lenders_interest_is_its_business_and_is_not_added_back():
    borne = H._interest_borne
    assert borne(1000.0, -80.0, 90.0, 5000.0) == 80.0 and borne(1000.0, None, 90.0, 5000.0) == 90.0
    assert borne(1000.0, 30.0, None, 9000.0) == -30.0              # NWSA 2026: it earned more than it bore
    assert borne(581.0, 51.0, 47.0, 7286.0) == 51.0                # BURL, fiscal 2019: the cost as a positive
    assert borne(72595.0, 95443.0, 96436.0, 182447.0) is None      # JPM 2025
    assert borne(836.0, None, 7300.0, 8180.0) is None              # ALLY 2024
    assert borne(1000.0, None, None, 5000.0) is None
    assert borne(1000.0, None, 90.0, None) == 90.0 and borne(-500.0, 260.0, None, None) is None
