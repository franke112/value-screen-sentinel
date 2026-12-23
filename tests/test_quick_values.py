"""tools/warren.py and tools/rough_fv.py: what they say when something is
missing, and per whose share. No network."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import rough_fv as RF  # noqa: E402
import warren as W  # noqa: E402

ROW = {"status": "ok", "fv_base": 100.0, "fv_bear": 60.0, "fcf_years": [{"year": 2025}], "shares_filed": "2026-10-30",
       "quality": {}, "quality_figures": {}, "kills": [], "notes": []}


def _said(monkeypatch, capsys, *, price, splits=(), **row):
    monkeypatch.setattr(W.N, "company_facts", lambda cik: ({}, 3570))
    monkeypatch.setattr(W.ME, "evaluate", lambda *a, **k: {**ROW, **row})
    monkeypatch.setattr(W.ME, "year_end_of", lambda facts, year: None)
    monkeypatch.setattr(W, "price", lambda t: price)
    monkeypatch.setattr(W, "bull", lambda *a: 140.0)
    from vss import splits as SP
    monkeypatch.setattr(SP, "recent", lambda t: splits)
    W.one("X", {"X": 1}, date(2026, 12, 23))
    return capsys.readouterr().out


def test_nothing_is_said_of_a_price_that_was_not_read(monkeypatch, capsys):
    """With no price it said "passes and trades under base -- worth a hand read"."""
    out = _said(monkeypatch, capsys, price=None)
    assert "no price could be read" in out and "trades under base" not in out
    assert "trades under base" in _said(monkeypatch, capsys, price=80.0)
    assert "the price does not (1.20x base)" in _said(monkeypatch, capsys, price=120.0)


def test_a_share_divided_since_the_filing_is_valued_per_share_of_today(monkeypatch, capsys):
    out = _said(monkeypatch, capsys, price=80.0, splits=((date(2026, 12, 1), 2.0),))
    assert "bear 30.00  base 50.00  bull 70.00  |  price/base 1.60x" in out and "note: split 2:1" in out
    assert "the price does not" in out
    out = _said(monkeypatch, capsys, price=800.0, splits=((date(2026, 12, 1), 0.1),))      # ten made one: over the old base
    assert "base 1,000.00" in out.replace("base 1000.00", "base 1,000.00") and "price/base 0.80x" in out and "trades under base" in out
    out = _said(monkeypatch, capsys, price=80.0, splits=((date(2026, 12, 1), 1.4),))       # a spin-off
    assert "they are of another company than the price" in out and "fails the quality bar (or no value)" in out


def test_the_price_is_the_last_one_that_is_there(monkeypatch):
    import yfinance

    class Ticker:
        def __init__(self, t): ...
        def history(self, period): return pd.DataFrame({"Close": [79.0, 80.0, float("nan")]})
    monkeypatch.setattr(yfinance, "Ticker", Ticker)
    assert W.price("X") == 80.0


@pytest.mark.parametrize("debt,lacks", [
    ([300e6, 310e6], []), ([None, 310e6], ["debt is of 2024-12-31, the balance sheet of 2025-12-31"]), (None, ["debt"])])
def test_a_rough_value_says_what_the_vendor_did_not_give(monkeypatch, capsys, debt, lacks):
    import yfinance
    years = pd.DatetimeIndex(["2025-12-31", "2024-12-31"])

    def table(**rows):
        return pd.DataFrame({k: v for k, v in rows.items() if v}, index=years).astype(float).T

    class Ticker:
        def __init__(self, t):
            self.info = {"currency": "SEK", "financialCurrency": "SEK", "sharesOutstanding": 10e6}
            self.cashflow = table(**{"Free Cash Flow": [60e6, 50e6]})
            self.balance_sheet = table(**{"Total Debt": debt, "Cash And Cash Equivalents": [10e6, 9e6]})
            self.income_stmt = table(**{"EBIT": [80e6, 70e6]})

        def history(self, period): return pd.DataFrame({"Close": [50.0]})
    monkeypatch.setattr(yfinance, "Ticker", Ticker)
    assert RF.rough("X")["lacks"] == lacks
    RF.main(["X"])
    assert ("NOT GIVEN by the vendor, read as none: " + "; ".join(lacks) in capsys.readouterr().out) == bool(lacks)
