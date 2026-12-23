"""European listings valued off Yahoo's statements (`vss/yahoofacts.py`), and
the revenue line Yahoo stopped sending on 2026-12-21."""

from datetime import date

import pandas as pd
import pytest

from vss import fundamentals as F
from vss import screenvalue as SV
from vss import yahoofacts as Y

AS_OF = date(2026, 12, 21)
YEARS = [pd.Timestamp(f"{y}-12-31") for y in (2025, 2024, 2023, 2022)]


def frame(columns=YEARS, **lines):
    return pd.DataFrame({k.replace("_", " "): v for k, v in lines.items()},
                        index=columns).T


def company(**over):
    """A steady company: 1,000 of revenue growing 2 %, 200 of operating cash
    flow, 50 of capex, 300 of borrowings, 100 of cash, 100 shares."""
    rev = [1000 * 1.02 ** (3 - i) for i in range(4)]
    frames = {
        "income": frame(Total_Revenue=rev, Operating_Income=[150.0] * 4,
                        Pretax_Income=[140.0] * 4, Net_Income=[110.0] * 4,
                        Interest_Expense=[10.0] * 4),
        "cashflow": frame(Operating_Cash_Flow=[200.0] * 4, Capital_Expenditure=[-50.0] * 4,
                          Change_In_Working_Capital=[0.0] * 4),
        "balance": frame(Total_Assets=[2000.0] * 4, Stockholders_Equity=[1000.0] * 4,
                         Cash_And_Cash_Equivalents=[100.0] * 4, Total_Debt=[300.0] * 4,
                         Long_Term_Debt=[300.0] * 4, Ordinary_Shares_Number=[100.0] * 4),
        "balance_quarterly": None}
    frames.update(over)
    return frames


INFO = {"financialCurrency": "EUR", "currency": "EUR", "sector": "Industrials",
        "marketCap": 1500.0, "regularMarketPrice": 15.0}


def value(frames=None, ticker="TEST.PA", info=None, rate=lambda f, t: None):
    return Y.machine_value(ticker, frames or company(), {**INFO, **(info or {})},
                           as_of=AS_OF, price=15.0, rate=rate)


def test_a_company_is_valued_in_the_currency_it_is_quoted_in():
    euro = value()
    assert euro["status"] == "ok" and euro["net_debt"] == pytest.approx(200)
    # London: accounts in pounds, the quote in pence, one hundred to the pound
    pence = value(ticker="TEST.L", info={"financialCurrency": "GBP", "currency": "GBp",
                                         "regularMarketPrice": 1500.0})
    assert pence["fv_base"] == pytest.approx(100 * euro["fv_base"], rel=0.02)
    # accounts in dollars, quoted in pence: today's rate, asked for once
    asked = []
    dollars = value(ticker="TEST.L", info={"financialCurrency": "USD", "currency": "GBp",
                                           "regularMarketPrice": 1500.0},
                    rate=Y.Rates(lambda f, t: asked.append((f, t)) or 0.75))
    assert dollars["fv_base"] == pytest.approx(0.75 * pence["fv_base"], rel=1e-6)
    assert asked == [("USD", "GBP")]
    assert value(info={"financialCurrency": "TRY"})["status"] == "no TRY->EUR rate"


def test_the_pension_deficit_is_debt_and_the_larger_share_count_stands():
    plain = value()
    sheet = company()["balance"]
    sheet.loc["Non Current Pension And Other Postretirement Benefit Plans"] = [80.0] * 4
    sheet.loc["Defined Pension Benefit"] = [30.0] * 4
    assert value(company(balance=sheet))["net_debt"] == pytest.approx(plain["net_debt"] + 50)
    more = value(info={"marketCap": 1800.0})
    assert more["fv_base"] == pytest.approx(plain["fv_base"] / 1.2)
    assert any("the larger used" in n for n in more["notes"])


def test_interest_paid_in_financing_is_not_added_back():
    """It never left the operating cash flow (E34)."""
    flow = company()["cashflow"]
    flow.loc["Interest Paid Cff"] = [-10.0] * 4
    assert value(company(cashflow=flow))["fv_base"] < value()["fv_base"]


def test_a_homebuilders_land_stays_in_the_flow():
    """Taylor Wimpey: 177m of land bought in 2025 read as working capital."""
    flow = company()["cashflow"]
    flow.loc["Change In Working Capital"] = [-60.0] * 4
    flow.loc["Change In Inventory"] = [-50.0] * 4
    maker, builder = value(company(cashflow=flow)), value(
        company(cashflow=flow), info={"industry": Y.HOMEBUILDER})
    assert builder["fv_base"] < maker["fv_base"]


def test_a_balance_sheet_that_lost_its_borrowings_is_not_read():
    """Holmen 2026-09-30: `Total Debt` was the leases alone, and 5.9bn of
    debt was read as net cash."""
    later = [pd.Timestamp("2026-09-30")]
    sheet = frame(later, Total_Assets=[2000.0], Cash_And_Cash_Equivalents=[500.0],
                  Total_Debt=[20.0], Capital_Lease_Obligations=[20.0],
                  Ordinary_Shares_Number=[100.0])
    got = value(company(balance_quarterly=sheet))
    assert got["net_debt"] == pytest.approx(200)
    assert any(n.startswith("debt read at 2025-12-31") for n in got["notes"])
    # a company that never had borrowings has no line either, and is read
    free = company()["balance"].drop(["Long Term Debt", "Total Debt"])
    assert value(company(balance=free, balance_quarterly=sheet))["net_debt"] < 0


def test_what_cannot_be_valued_says_why():
    assert "Financial" in value(info={"sector": "Financial Services"})["status"]
    assert value({"income": None, "cashflow": None, "balance": None})["status"] == (
        "no statements from the vendor")
    rent = company()["balance"]
    rent.loc["Capital Lease Obligations"] = [400.0] * 4
    assert value(company(balance=rent))["status"].startswith("leases 20% of assets")


def test_the_engines_tax_table_is_left_as_it_was():
    from tools.backtest import method as ME
    before = ME.tax_for
    value(ticker="TEST.SW", info={"financialCurrency": "CHF", "currency": "CHF"})
    assert ME.tax_for is before


# --- the revenue Yahoo stopped sending ------------------------------------


def test_revenue_is_rebuilt_from_the_lines_defined_off_it():
    gone = float("nan")
    got = F.with_revenue(frame(
        Gross_Profit=[60.0, gone, gone, gone], Cost_Of_Revenue=[40.0, 40.0, gone, gone],
        Operating_Income=[9.0, 20.0, gone, gone], Total_Expenses=[9.0, 70.0, gone, gone],
        Operating_Revenue=[1.0, 1.0, 80.0, gone]))
    assert list(got.loc[F.REVENUE])[:3] == [100.0, 90.0, 80.0]
    assert pd.isna(got.loc[F.REVENUE].iloc[3])


def test_a_revenue_yahoo_sends_is_never_touched():
    sent = frame(Total_Revenue=[5.0] * 4, Gross_Profit=[60.0] * 4, Cost_Of_Revenue=[40.0] * 4)
    assert F.with_revenue(sent) is sent
    series = F.extract_series("X", {"income": frame(Gross_Profit=[6.0] * 4,
                                                    Cost_Of_Revenue=[4.0] * 4)})
    assert {p.value for p in series if p.line == "Total Revenue"} == {10.0}


def test_a_line_the_vendor_drops_is_named():
    def record(i, *lines):
        points = tuple(F.SeriesPoint(f"T{i}", line, AS_OF, 1.0) for line in lines)
        return F.TickerFundamentals(f"T{i}", "OK", 1, 6, (), points)
    earlier = {("income", "EBIT"): 300, ("income", "Gross Profit"): 290, ("income", "EBITDA"): 40}
    whole = [record(i, "EBIT", "Gross Profit") for i in range(300)]
    assert F.lost_lines(whole, earlier) == []           # EBITDA: too few had it
    assert F.lost_lines([record(i, "EBIT") for i in range(300)], earlier) == [
        "Yahoo sends `Gross Profit` (income) for 0 names, 290 last time"]
    assert F.lost_lines(whole[:50], earlier) == []      # a limited run says nothing


# --- in the weekly screen -------------------------------------------------


def test_the_screen_sends_each_listing_to_its_own_reader():
    def ask(ticker, currency, price=10.0):
        return SV.value_one(ticker, price, currency, as_of=AS_OF, ciks={"AAPL": 1},
                            valuer=lambda *a: {"status": "ok", "fv_base": 11.0},
                            europe=lambda *a: {"status": "ok", "fv_base": 12.0,
                                               "notes": ["Yahoo statements, 4 years"]})
    assert ask("AAPL", "USD").fv_base == 11.0
    assert ask("RKT.L", "GBp").fv_base == 12.0
    assert ask("VOLV-B.ST", "SEK").status.startswith("Nordic listing")
    assert ask("7203.T", "JPY").status == "quoted in JPY: no SEC machine value"
    text = "\n".join(SV.render_section([ask("RKT.L", "GBp")], previous_as_of=None, newly=None))
    assert "10.00 GBp | 12.00" in text and "Yahoo statements, 4 years" in text


def test_the_weekly_run_keeps_the_european_statements_it_fetched():
    from vss.screenwatch import FrameKeeper
    keeper = FrameKeeper(lambda t: ({"t": t}, {"income": None}, 6))
    for ticker in ("AAPL", "RKT.L", "VOLV-B.ST", "L"):
        assert keeper(ticker)[2] == 6
    assert set(keeper.held) == {"RKT.L"}


def test_the_share_count_off_the_market_value_is_in_the_quotes_own_unit():
    """London's market value is in pounds and its quote in pence. (Planted
    faults, 2026-12-23: 15 of 48 went unseen, most in these lines.)"""
    london = {"financialCurrency": "GBP", "currency": "GBp"}
    even = value(ticker="TEST.L", info={**london, "marketCap": 1500.0, "regularMarketPrice": 1500.0})         # 100 shares, as stated
    more = value(ticker="TEST.L", info={**london, "marketCap": 3000.0, "regularMarketPrice": 1500.0})         # 200
    assert more["fv_base"] == pytest.approx(even["fv_base"] / 2)
    assert "shares 100 on the balance sheet, 200 in the vendor's market value: the larger used" in more["notes"]
    assert not any("larger used" in n for n in even["notes"])
    # the sheet's own count where the market value is not given, and the other way
    assert value(info={"marketCap": None})["fv_base"] == pytest.approx(value()["fv_base"])
    sheet = company()["balance"].drop("Ordinary Shares Number")
    assert value(company(balance=sheet))["fv_base"] == pytest.approx(value()["fv_base"])
    assert value(company(balance=sheet), info={"regularMarketPrice": None})["status"] == "no share count from the vendor"


@pytest.mark.parametrize("day", ["2025-12-31", "2026-09-30"])
@pytest.mark.parametrize("stated,market_value", [(200.0, None), (100.0, 3000.0)])
def test_the_newest_count_is_the_one_divided_by(day, stated, market_value):
    """Every statement off Yahoo carries the day it was fetched, and between
    them the YEAR's count won on the alphabet: a quarter since, and the market
    value's own count, were read and then not used (found 2026-12-23)."""
    quarter = frame([pd.Timestamp(day)], Total_Assets=[2000.0], Stockholders_Equity=[1000.0], Cash_And_Cash_Equivalents=[100.0],
                    Total_Debt=[300.0], Long_Term_Debt=[300.0], Ordinary_Shares_Number=[stated])
    got = value(company(balance_quarterly=quarter), info={"marketCap": market_value})
    assert got["fv_base"] == pytest.approx(value()["fv_base"] / 2, rel=0.01)


@pytest.mark.parametrize("what,said", [
    ({"info": {"currency": None}}, "no tax rate or currency"), ({"info": {"financialCurrency": None}}, "no tax rate or currency"),
    ({"ticker": "TEST.XX"}, "no tax rate or currency"), ({"frames": company(cashflow=None)}, "no statements from the vendor"),
    ({"frames": company(balance=None)}, "no statements from the vendor")])
def test_each_thing_that_is_missing_is_enough_to_say_so(what, said):
    assert value(**what)["status"].startswith(said)


def test_the_rate_is_the_newest_close_that_is_there(monkeypatch):
    import yfinance

    class Ticker:
        def __init__(self, symbol): assert symbol == "USDGBP=X"
        def history(self, period): return pd.DataFrame({"Close": [0.70, 0.75, float("nan")]})
    monkeypatch.setattr(yfinance, "Ticker", Ticker)
    assert Y.Rates()("USD", "GBP") == 0.75
