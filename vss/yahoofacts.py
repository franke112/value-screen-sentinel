"""The machine's value for a European listing, off Yahoo's own statements.

WHY THIS EXISTS. The weekly screen values a name off SEC tags, so every name
quoted outside the US came back "no SEC machine value": 243 of the 487 on
2026-12-19 beside the Nordic ones, which have a screen of their own. The
owner, 2026-12-21, asked for them.

HOW. The statements the screen has already fetched (`fundamentals.keep_frames`)
are laid out as the Nordic screen's vendor file is, and go through the same
translation and the same engine: `tools/backtest/nordic.facts_from_eodhd`,
`tools/nordic_screen.charge_leases` (rent under IFRS 16) and
`tools/backtest/method.evaluate`. No second method.

WHAT IS THINNER THAN THE SEC PATH, and stands on every row it prints: four or
five years and no longer, no filing dates (today's figures, today only: never
a backtest), a vendor's reading of the report. It points at a name to read. It
is not a value to buy on.
"""

from __future__ import annotations

import logging
import math
from datetime import date, timedelta
from typing import Mapping

from .fundamentals import with_revenue

log = logging.getLogger(__name__)

#: listing suffix -> home country, for the tax rate. The strike engine's own
#: table (`valuation.STATUTORY_TAX_RATE`) wins where it has the country.
COUNTRY = {"PA": "FR", "DE": "DE", "L": "GB", "SW": "CH", "AS": "NL", "MI": "IT",
           "MC": "ES", "WA": "PL", "BR": "BE", "LS": "PT", "IR": "IE", "VI": "AT"}
#: Combined corporate rates of the countries the strike table does not hold.
#: Used by this screen alone.
TAX = {"CH": 0.15, "IT": 0.279, "ES": 0.25, "PL": 0.19, "BE": 0.25, "PT": 0.21,
       "IE": 0.15, "AT": 0.23}

#: The Nordic lists have their own weekly screen (`tools/nordic_screen.py`).
NORDIC = ("ST", "OL", "CO", "HE")

EXCLUDED_SECTORS = ("Financial Services", "Real Estate")

#: A share count this far from the vendor's own market value over its quote is
#: said on the row; the LARGER of the two is used, which can only lower fv.
SHARE_GAP = 0.05

INCOME = {"totalRevenue": ("Total Revenue",),
          "operatingIncome": ("Total Operating Income As Reported", "Operating Income"),
          "netIncome": ("Net Income",), "grossProfit": ("Gross Profit",),
          "incomeBeforeTax": ("Pretax Income",),
          "interestExpense": ("Interest Expense", "Interest Expense Non Operating")}
CASH = {"totalCashFromOperatingActivities": ("Operating Cash Flow",),
        "capitalExpenditures": ("Capital Expenditure",),
        "stockBasedCompensation": ("Stock Based Compensation",),
        "changeInWorkingCapital": ("Change In Working Capital",),
        "totalCashflowsFromInvestingActivities": ("Investing Cash Flow",)}
BALANCE = {"totalAssets": ("Total Assets",), "totalStockholderEquity": ("Stockholders Equity",),
           "cash": ("Cash And Cash Equivalents",),
           "cashAndShortTermInvestments": ("Cash Cash Equivalents And Short Term Investments",),
           "shortLongTermDebtTotal": ("Total Debt",), "goodWill": ("Goodwill",),
           "intangibleAssets": ("Other Intangible Assets",),
           "longTermDebt": ("Long Term Debt",), "shortTermDebt": ("Current Debt",),
           "propertyPlantAndEquipmentNet": ("Net PPE",),
           "noncontrollingInterestInConsolidatedEntity": ("Minority Interest",),
           "capitalLeaseObligations": ("Capital Lease Obligations",),
           "commonStockSharesOutstanding": ("Ordinary Shares Number",)}
#: The land bank IS the business (E123): its inventory stays in the flow, as
#: the SEC path keeps it for SIC 1531.
HOMEBUILDER = "Residential Construction"
BORROWINGS = ("Long Term Debt", "Current Debt")
PENSION = ("Non Current Pension And Other Postretirement Benefit Plans",
           "Pensionand Other Post Retirement Benefit Plans Current")
PENSION_ASSET = "Defined Pension Benefit"


def _cell(frame, lines, column) -> float | None:
    for line in (lines if isinstance(lines, tuple) else (lines,)):
        if line in frame.index:
            value = frame.loc[line, column]
            try:
                value = float(value)
            except (TypeError, ValueError):
                continue
            if math.isfinite(value):
                return value
    return None


def _columns(frame) -> list:
    return [] if frame is None or getattr(frame, "empty", True) else list(frame.columns)


def _table(frame, mapping) -> dict[str, dict]:
    out = {}
    for column in _columns(frame):
        row = {k: v for k, lines in mapping.items()
               if (v := _cell(frame, lines, column)) is not None}
        if row:
            out[column.date().isoformat()] = row
    return out


def vendor_file(frames: Mapping, info: Mapping, as_of: date) -> dict:
    """Yahoo's frames in the shape of the Nordic vendor's file.

    FIVE THINGS ARE DONE ON THE WAY, each a rule we already keep:
      * the PENSION deficit is debt (E35.1): the obligation less the asset;
      * interest PAID IN FINANCING never left the operating cash flow, so it
        is not added back to it (E34);
      * a homebuilder's land is not working capital to be taken out (E123);
      * a balance sheet that has LOST ITS BORROWINGS is not read: for some
        interim reports Yahoo sends the leases alone as `Total Debt` (Holmen,
        Arjo, Sanoma 2026-09-30) or no debt line at all (Olvi). The newest
        sheet that states them stands, as where a filer's tags stop.
      * no filing date is claimed: today's figures, for today only.
    """
    income = _table(with_revenue(frames.get("income")), INCOME)
    cash = _table(frames.get("cashflow"), CASH)
    for column in _columns(frames.get("cashflow")):
        outside = _cell(frames["cashflow"], "Interest Paid Cff", column)
        row = income.get(column.date().isoformat())
        if outside and row and row.get("interestExpense"):
            row["interestExpense"] = max(0.0, abs(row["interestExpense"]) - abs(outside))
        land = _cell(frames["cashflow"], "Change In Inventory", column)
        flow = cash.get(column.date().isoformat())
        if info.get("industry") == HOMEBUILDER and land and flow and "changeInWorkingCapital" in flow:
            flow["changeInWorkingCapital"] -= land
    sheets = {}
    for name, freq in (("balance", "yearly"), ("balance_quarterly", "quarterly")):
        frame = frames.get(name)
        sheets[freq] = _table(frame, BALANCE)
        for column in _columns(frame):
            row = sheets[freq].get(column.date().isoformat())
            owed = sum(_cell(frame, line, column) or 0.0 for line in PENSION)
            deficit = max(0.0, owed - (_cell(frame, PENSION_ASSET, column) or 0.0))
            if row and deficit and "shortLongTermDebtTotal" in row:
                row["shortLongTermDebtTotal"] += deficit
                if "longTermDebt" in row:
                    row["longTermDebt"] += deficit
    lost = _without_borrowings(frames)
    for tables in sheets.values():
        for end in [e for e in tables if e in lost]:
            del tables[end]
    currency = str(info.get("financialCurrency") or "").upper()
    #: no filing dates here: a figure Yahoo serves today was known yesterday
    known = (as_of - timedelta(days=1)).isoformat()
    fin = {"Income_Statement": {"yearly": income, "quarterly": {}},
           "Cash_Flow": {"yearly": cash, "quarterly": {}},
           "Balance_Sheet": sheets}
    for tables in fin.values():
        for freq in list(tables):
            tables[freq] = {end: {**row, "filing_date": known, "currency_symbol": currency}
                            for end, row in tables[freq].items() if end < known}
    return {"General": {"CurrencyCode": currency}, "Financials": fin}


def _without_borrowings(frames: Mapping) -> set[str]:
    """The period ends after the last sheet that states borrowings, where the
    company had any. One that never had is not touched: Yahoo leaves the line
    out of a debt-free company's accounts too."""
    stated: dict[str, float | None] = {}
    for name in ("balance", "balance_quarterly"):
        frame = frames.get(name)
        for column in _columns(frame):
            got = [v for line in BORROWINGS if (v := _cell(frame, line, column)) is not None]
            end = column.date().isoformat()
            if got or stated.get(end) is None:
                stated[end] = sum(got) if got else None
    with_line = [end for end, v in stated.items() if v is not None]
    if not with_line or not stated[max(with_line)]:
        return set()                    # none ever, or stated at zero the last time
    return {end for end in stated if end > max(with_line)}


def _newest_sheets(d: dict) -> list[dict]:
    """The balance sheet of the last day there is one for, the quarter's first
    where the year's ends on the same day."""
    tables = d["Financials"]["Balance_Sheet"]
    last = max((end for t in tables.values() for end in t), default=None)
    return [tables[freq][last] for freq in ("quarterly", "yearly") if last in tables[freq]]


def _deals(frames: Mapping) -> dict[str, float]:
    """{year end: paid for companies}, the vendor's own line where it has one."""
    frame, out = frames.get("cashflow"), {}
    for column in _columns(frame):
        paid = _cell(frame, "Purchase Of Business", column)
        if paid is not None:
            out[column.date().isoformat()] = abs(paid)
    return out


def machine_value(ticker: str, frames: Mapping, info: Mapping, *, as_of: date,
                  price: float, rate) -> dict:
    """`newsdrop.machine_value`'s answer for a European listing, in the
    currency it is QUOTED in. ``rate(frm, to)`` is today's exchange rate."""
    from tools import nordic_screen as NS
    from tools.backtest import method as ME
    from tools.backtest import nordic as N

    from . import valuation as VA

    if info.get("sector") in EXCLUDED_SECTORS:
        return {"status": f"{info['sector']}: net debt is not free cash there"}
    country = COUNTRY.get(ticker.rsplit(".", 1)[-1].upper())
    tax = VA.STATUTORY_TAX_RATE.get(country, TAX.get(country))
    quoted = str(info.get("currency") or "")
    reported = str(info.get("financialCurrency") or "").upper()
    if tax is None or not reported or not quoted:
        return {"status": f"no tax rate or currency for {ticker}"}
    # London quotes in pence. "GBp" is a hundredth of the currency "GBP".
    unit = 100.0 if quoted == "GBp" else 1.0
    fx = 1.0 if quoted.upper() == reported else rate(reported, quoted.upper())
    if not fx:
        return {"status": f"no {reported}->{quoted.upper()} rate"}

    d = vendor_file(frames, info, as_of)
    sheets = _newest_sheets(d)
    if not sheets or not d["Financials"]["Cash_Flow"]["yearly"]:
        return {"status": "no statements from the vendor"}
    notes = [f"Yahoo statements, {len(d['Financials']['Cash_Flow']['yearly'])} years"]
    lost = _without_borrowings(frames)
    if lost:
        kept = max(e for t in d["Financials"]["Balance_Sheet"].values() for e in t)
        notes.append(f"debt read at {kept}: Yahoo's later balance sheets leave the borrowings out")
    stated = next((n for s in sheets if (n := s.get("commonStockSharesOutstanding"))), None)
    cap, quote = info.get("marketCap"), info.get("regularMarketPrice")
    today = cap / (quote / unit) if cap and quote else None
    if stated and today and abs(today / stated - 1) > SHARE_GAP:
        notes.append(f"shares {stated:,.0f} on the balance sheet, {today:,.0f} in the "
                     "vendor's market value: the larger used")
    if not (stated or today):
        return {"status": "no share count from the vendor"}
    for sheet in sheets:
        sheet["commonStockSharesOutstanding"] = max(stated or 0.0, today or 0.0)

    gap = NS.capex_gap(d)               # before the lease charge, which would hide it
    if gap:
        return {"status": gap}
    heavy = N.lease_heavy(d, as_of)
    if heavy is not None:
        return {"status": f"leases {heavy:.0%} of assets: rent not in the data"}
    NS.charge_leases(d)
    facts = N.facts_from_eodhd(ticker, d, fx=lambda *_: 1.0, deals=True)
    bought = _deals(frames)
    if bought:
        gaap = facts["facts"]["us-gaap"]
        gaap.pop(N.DEALS_TAG, None)
        for entry in gaap.get("NetCashProvidedByUsedInOperatingActivities", {}).get(
                "units", {}).get("USD", []):
            if bought.get(entry["end"]):
                gaap.setdefault(N.DEALS_TAG, {"units": {"USD": []}})["units"]["USD"].append(
                    dict(entry, val=bought[entry["end"]]))
    before = ME.tax_for
    ME.tax_for = lambda _year: tax
    try:
        row = ME.evaluate(facts, as_of, ticker=ticker, cik=ticker, sic=None, policy="latest")
    finally:
        ME.tax_for = before
    out = {k: row.get(k) for k in ("status", "fv_base", "fv_bear", "g_base", "growth_source",
                                   "cyclical", "net_debt", "quality")}
    for key in ("fv_base", "fv_bear"):
        if out[key] is not None:
            out[key] *= fx * unit
    out["notes"] = notes + list(row.get("notes") or [])
    out["kills"] = []                   # no quarterly flows here: the 4.2 kills are not read
    return out


class Rates:
    """Today's exchange rates, each asked for once."""

    def __init__(self, reader=None):
        self._read, self._held = reader or self._yahoo, {}

    @staticmethod
    def _yahoo(frm: str, to: str) -> float | None:
        import yfinance as yf
        closes = yf.Ticker(f"{frm}{to}=X").history(period="10d")["Close"].dropna()
        return float(closes.iloc[-1]) if len(closes) else None

    def __call__(self, frm: str, to: str) -> float | None:
        if frm == to:
            return 1.0
        if (frm, to) not in self._held:
            try:
                self._held[frm, to] = self._read(frm, to)
            except Exception as exc:  # noqa: BLE001 -- the row says "no rate"
                log.warning("no %s->%s rate (%s)", frm, to, exc)
                self._held[frm, to] = None
        return self._held[frm, to]
