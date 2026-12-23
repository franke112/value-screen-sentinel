"""Round 2 of the improvement loop: what the section 5 gate let through on
2026-12-22 when faults were planted in our own stores. A negative cash
balance reached a finished value in seven names."""
from __future__ import annotations

import copy
from datetime import date
from pathlib import Path

import pytest

from vss import manual as M
from vss import yamlio

DAY = date(2026, 12, 22)
STORE = Path("config/manual/DECK.yaml")


def _doc(path: Path = STORE) -> dict:
    return yamlio.load(path.read_text())


def _gate(doc: dict, path: Path = STORE):
    return M.section5_gate(M.parse_manual(copy.deepcopy(doc), path=path), as_of=DAY)


def _kinds(g) -> set[str]:
    return {r.kind for r in g.refusals}


def _year(doc: dict) -> dict:
    return max(doc["annual"], key=lambda r: str(r["period_end"]))["figures"]


def _capex(figures: dict) -> dict:
    return figures.get("capex_combined") or figures["capex_ppe"]


def test_the_store_itself_passes():
    assert not _gate(_doc()).refusals


@pytest.mark.parametrize("field", ["cash_and_equivalents", "revenue", "diluted_weighted_average_shares"])
def test_a_figure_that_cannot_be_negative_stops_the_run(field):
    doc = _doc()
    _year(doc)[field]["value"] *= -1
    assert M.REFUSE_SIGN in _kinds(_gate(doc))


def test_a_negative_figure_on_the_latest_balance_sheet_stops_it_too():
    doc = _doc()
    doc["roll_forward"]["figures"]["cash_and_equivalents"]["value"] *= -1
    assert M.REFUSE_SIGN in _kinds(_gate(doc))


def test_capital_spend_entered_as_income_stops_the_run():
    """The schema states an outflow as a negative number; a positive one is
    ADDED to the cash flow."""
    doc = _doc()
    _capex(_year(doc))["value"] *= -1
    assert M.REFUSE_SIGN in _kinds(_gate(doc))


@pytest.mark.parametrize("by", [-1, 10, 0.1])
def test_a_cash_flow_the_history_does_not_know_stops_the_run(by):
    """The store and the history are read apart from each other; 540 of 558
    figures they share were the same on 2026-12-22."""
    doc = _doc()
    f = _year(doc)["operating_cash_flow"]
    f["value"] = int(f["value"] * by)
    g = _gate(doc)
    assert M.REFUSE_HISTORY in _kinds(g)
    assert "operating_cash_flow" in next(r for r in g.refusals if r.kind == M.REFUSE_HISTORY).subject


def test_a_small_difference_from_the_history_is_said_and_does_not_stop():
    doc = _doc()
    f = _year(doc)["operating_cash_flow"]
    f["value"] = int(f["value"] * 1.2)
    g = _gate(doc)
    assert not g.refusals and any(r.kind == M.FLAG_HISTORY for r in g.flags)


def test_another_currency_or_unit_than_the_history_stops_the_run():
    doc = _doc()
    doc["reporting_currency"] = "JPY"
    assert M.REFUSE_HISTORY in _kinds(_gate(doc))
    doc = _doc()
    doc["money_unit"] = "millions"
    assert M.REFUSE_HISTORY in _kinds(_gate(doc))


def test_a_name_without_a_history_says_it_was_not_checked(tmp_path):
    """Not checked is not the same as agreed."""
    folder = tmp_path / "config" / "manual"
    folder.mkdir(parents=True)
    p = folder / "DECK.yaml"
    p.write_text(STORE.read_text())
    g = _gate(_doc(), p)
    assert not g.refusals and any(r.kind == M.FLAG_NO_HISTORY for r in g.flags)


def test_a_debt_the_latest_balance_sheet_leaves_out_is_named_at_the_gate():
    """It said MAY RUN, and the valuation then died on `bad operand type for
    unary -: 'NoneType'`."""
    doc = _doc()
    del doc["roll_forward"]["figures"]["financial_liabilities_noncurrent"]
    g = _gate(doc)
    r = next(r for r in g.refusals if r.kind == M.REFUSE_ROLL_GAP)
    assert "financial_liabilities_noncurrent" in r.subject


# --- what the independent reviewer broke on 2026-12-22 -----------------------

def _beside(tmp_path, ticker: str, history: str | None) -> Path:
    for d in ("manual", "history"):
        (tmp_path / "config" / d).mkdir(parents=True)
    p = tmp_path / "config" / "manual" / f"{ticker}.yaml"
    p.write_text(Path(f"config/manual/{ticker}.yaml").read_text())
    if history is not None:
        (tmp_path / "config" / "history" / f"{ticker}.yaml").write_text(history)
    return p


@pytest.mark.parametrize("text", ["", "ticker: [", "ticker: DECK\ncurrency: USD\nmoney_unit: lots\n"])
def test_a_broken_history_refuses_this_name_and_does_not_crash(tmp_path, text):
    g = _gate(_doc(), _beside(tmp_path, "DECK", text))
    r = next(r for r in g.refusals if r.kind == M.REFUSE_HISTORY)
    assert "cannot be read" in r.detail


def test_a_field_the_history_does_not_state_is_named_as_unchecked(tmp_path):
    h = yamlio.load(Path("config/history/DECK.yaml").read_text())
    h["rows"] = [r for r in h["rows"] if r["field"] != "operating_cash_flow"]
    import yaml
    g = _gate(_doc(), _beside(tmp_path, "DECK", yaml.safe_dump(h)))
    f = next(f for f in g.flags if f.kind == M.FLAG_NO_HISTORY)
    assert "operating_cash_flow" in f.subject and "revenue" not in f.subject and not g.refusals


def test_a_figure_read_as_zero_is_a_figure_the_history_does_not_know():
    doc = _doc()
    _year(doc)["operating_cash_flow"].update(value=0, zero_basis="note")
    assert M.REFUSE_HISTORY in _kinds(_gate(doc))


def test_each_of_the_three_years_the_mean_stands_on_is_checked():
    for back in (0, 1, 2):
        doc = _doc()
        rows = sorted(doc["annual"], key=lambda r: str(r["period_end"]))
        rows[-1 - back]["figures"]["operating_cash_flow"]["value"] *= 10
        assert M.REFUSE_HISTORY in _kinds(_gate(doc)), back


TTM = Path("config/manual/PNDORA.CO.yaml")


def _quarter(doc: dict, name: str, label: str = "2026-Q1") -> dict:
    q = [r for r in doc["periods"] if str(r["period"]) == label][0]
    return q["figures"][name]


def test_a_quarter_ten_times_too_large_is_held_against_the_last_year():
    assert not _gate(_doc(TTM), TTM).refusals
    doc = _doc(TTM)
    # the margin is held against its two parts when the file is loaded: a unit
    # slip moves both
    _quarter(doc, "revenue")["value"] *= 20
    _quarter(doc, "operating_income")["value"] *= 20
    assert M.REFUSE_HISTORY in _kinds(_gate(doc, TTM))
    doc = _doc(TTM)
    _quarter(doc, "operating_cash_flow", "2025-Q4")["value"] *= 10
    g = _gate(doc, TTM)
    assert any(f.kind == M.FLAG_HISTORY and "TTM" in f.subject for f in g.flags)


def test_capital_spend_in_two_lines_is_added_before_it_is_compared():
    """PNDORA.CO states plant and software apart; the plant alone is not the
    figure the history holds."""
    doc = _doc(TTM)
    year = [r for r in doc["annual"] if r["fiscal_year"] == 2025][0]["figures"]
    assert "capex_combined" not in year
    year["capex_ppe"]["value"] *= 10
    assert any(r.kind == M.REFUSE_HISTORY and "capex" in r.subject for r in _gate(doc, TTM).refusals)


def test_cash_missing_from_the_latest_balance_sheet_is_a_gap_too():
    doc = _doc()
    del doc["roll_forward"]["figures"]["cash_and_equivalents"]
    assert any(r.kind == M.REFUSE_ROLL_GAP and "cash" in r.subject for r in _gate(doc).refusals)


def test_a_roll_from_another_year_end_is_refused_not_raised():
    doc = _doc()
    doc["roll_forward"]["from_year_end"] = "2025-03-31"
    assert M.REFUSE_ROLL_GAP in _kinds(_gate(doc))


def test_a_value_without_a_net_debt_says_which_leg_is_missing():
    from vss.runrecord import Bridge, RecordError
    with pytest.raises(RecordError, match="pension_deficit"):
        Bridge(net_debt=None, items={"cash": 1.0, "pension_deficit": None}).net_cash


def test_a_quarter_ten_times_too_large_is_said_for_cash_flow_and_capital_spend():
    for name in ("operating_cash_flow", "capex_ppe"):
        for quarter in ("2025-Q3", "2025-Q4", "2026-Q1", "2026-Q2"):
            doc = _doc(TTM)
            _quarter(doc, name, quarter)["value"] *= 10
            kinds = [f for f in _gate(doc, TTM).flags if f.kind == M.FLAG_HISTORY and "TTM" in f.subject]
            field = "capex" if name == "capex_ppe" else name
            share = abs(_quarter(doc, name, quarter)["value"]) / 10
            if share:
                assert any(field in f.subject for f in kinds) or _small(doc, name, quarter), (name, quarter)


def _small(doc: dict, name: str, quarter: str) -> bool:
    """The quarter is so small a part of its year that ten times it does not double the year."""
    q = {k: abs(_quarter(doc, name, k)["value"]) for k in ("2025-Q3", "2025-Q4", "2026-Q1", "2026-Q2")}
    q[quarter] /= 10
    return 9 * q[quarter] < sum(q.values())


def test_a_year_that_is_a_period_is_held_against_the_history_too():
    path = Path("config/manual/RMV.L.yaml")
    doc = _doc(path)
    [r for r in doc["periods"] if str(r["period"]) == "2025-FY"][0]["figures"]["operating_cash_flow"]["value"] *= 10
    assert any(r.kind == M.REFUSE_HISTORY and "FY2025" in r.subject for r in _gate(doc, path).refusals)


def test_a_current_debt_that_is_absent_by_declaration_is_no_gap(monkeypatch):
    """E124: a balance sheet that does not split its debt has no current line."""
    doc = _doc(Path("config/manual/AOS.yaml"))
    del doc["roll_forward"]["figures"]["financial_liabilities_current"]
    parsed = M.parse_manual(doc, path=Path("AOS.yaml"))
    basis = M.section5_basis(parsed)
    rolled = M.roll_forward_basis(parsed, basis)
    from vss import crosscheck as X
    before = [s for s, _ in X.roll_gaps(parsed, basis, rolled)]
    monkeypatch.setattr(M, "unsplit_current_leg", lambda *a: True)
    after = [s for s, _ in X.roll_gaps(parsed, basis, rolled)]
    assert any("liabilities_current" in s for s in before) and not any("liabilities_current" in s for s in after)


# --- scale and steps (improvement round 18, 2026-12-23) ----------------------

def _latest(doc: dict) -> dict:
    rows = [r for r in (doc.get("annual") or []) + (doc.get("periods") or [])
            if "cash_and_equivalents" in (r.get("figures") or {})]
    return (doc.get("roll_forward") or {}).get("figures") or max(
        rows, key=lambda r: str(r["period_end"]))["figures"]


@pytest.mark.parametrize("ticker, field", [
    ("DHI", "cash_and_equivalents"),              # one balance sheet: no neighbour year to differ from
    ("YELP", "cash_and_equivalents"),
    ("PHM", "financial_liabilities_noncurrent"),
])
def test_a_figure_many_times_the_sales_stops_the_run(ticker, field):
    path = Path(f"config/manual/{ticker}.yaml")
    doc = _doc(path)
    before = _gate(doc, path).refusals
    _latest(doc)[field]["value"] *= 1000
    new = [r for r in _gate(doc, path).refusals if r not in before]
    assert any("times the year's sales" in r.detail and field in r.subject for r in new)


def test_a_debt_that_multiplied_since_the_year_end_is_said_and_does_not_stop():
    path = Path("config/manual/PEP.yaml")
    said = lambda g: [r for r in g.flags if r.kind == M.FLAG_DEBT_STEP]  # noqa: E731
    doc = _doc(path)
    assert not said(_gate(doc, path)) and not _gate(doc, path).refusals
    doc["roll_forward"]["figures"]["financial_liabilities_noncurrent"]["value"] *= 10
    g = _gate(doc, path)
    assert "at the year-end" in said(g)[0].detail and not g.refusals


@pytest.mark.parametrize("field, times", [("financial_liabilities_noncurrent", 10),
                                          ("financial_liabilities_noncurrent", None),
                                          ("cash_and_equivalents", 10)])
def test_the_years_debt_is_held_against_the_history(field, times):
    """CENTA: the store and the filer's tags agree to the dollar."""
    path = Path("config/manual/CENTA.yaml")
    said = lambda g: [r for r in g.flags if "borrowings less cash" in r.subject]  # noqa: E731
    doc = _doc(path)
    assert not said(_gate(doc, path))
    figures = max(doc["annual"], key=lambda r: str(r["period_end"]))["figures"]
    if times is None:
        del figures[field]
    else:
        figures[field]["value"] *= times
    detail = said(_gate(doc, path))[0].detail
    assert "history" in detail and ("not stated in the store" in detail) == (times is None)


@pytest.mark.parametrize("ticker", ["PEP", "CMCSA", "BKNG", "ALV"])
def test_a_borrowing_line_left_out_of_the_year_is_said(ticker):
    path = Path(f"config/manual/{ticker}.yaml")
    doc = _doc(path)
    del max(doc["annual"], key=lambda r: str(r["period_end"]))["figures"]["financial_liabilities_current"]
    assert any("not stated in the store" in r.detail for r in _gate(doc, path).flags)


# --- the arithmetic of the checks themselves (round 30, 2026-12-23): in
# millions, a figure of its own on every line. The real files above are in
# whole units, and a division for a multiplication passed there ------------

class _Entry:
    def __init__(self, **figures):
        self.figures = figures

    def value(self, name):
        return self.figures.get(name)


def _against(monkeypatch, net_debt, **figures):
    from types import SimpleNamespace as NS

    from vss import crosscheck as C
    monkeypatch.setattr(C, "_years", lambda parsed, basis: [(2024, _Entry()), (2025, _Entry(**figures))])
    return C.debt_beside_history(NS(reporting_currency="USD"), None,
                                 NS(series=lambda field: {2025: net_debt} if field == "net_debt" else {}), 1e6)


def test_the_years_debt_less_cash_is_compared_in_whole_units(monkeypatch):
    stated = dict(financial_liabilities_current=30, financial_liabilities_noncurrent=270,
                  cash_and_equivalents=100, revenue=1000)
    assert _against(monkeypatch, 200e6, **stated) == []
    # a tenth of the debt (30m) is inside, a little more is said
    assert _against(monkeypatch, 229e6, **stated) == [] == _against(monkeypatch, 171e6, **stated)
    (where, words), = _against(monkeypatch, 235e6, **stated)
    assert where == "FY2025 borrowings less cash"
    assert "the store says 200,000,000 and the history 235,000,000" in words
    # one line not stated: three hundredths, and it is said which kind it is
    one = {k: v for k, v in stated.items() if k != "financial_liabilities_current"}
    (_, words), = _against(monkeypatch, 200e6, **one)
    assert "one of the two borrowing lines is not stated" in words
    # under a hundredth of the sales nothing is said, whatever the debt is
    small = dict(stated, financial_liabilities_current=0, financial_liabilities_noncurrent=50, cash_and_equivalents=0)
    assert _against(monkeypatch, 58e6, **small) == [] and len(_against(monkeypatch, 61e6, **small)) == 1
    assert _against(monkeypatch, 200e6, cash_and_equivalents=100) == []


def _step(monkeypatch, before, now, sales=1000.0):
    from datetime import date as day
    from types import SimpleNamespace as NS

    from vss import crosscheck as C
    legs = {"year": dict(zip(("financial_liabilities_current", "financial_liabilities_noncurrent"), before)),
            "now": dict(zip(("financial_liabilities_current", "financial_liabilities_noncurrent"), now))}
    monkeypatch.setattr(C, "_sales", lambda parsed, basis: sales)
    monkeypatch.setattr(M, "resolve_on_basis", lambda parsed, basis, name: NS(value=legs[basis.name][name]))
    return C.debt_steps(None, NS(name="year", end=day(2025, 12, 31)), NS(name="now", end=day(2026, 9, 30)))


def test_a_debt_is_said_where_it_trebled_and_the_step_is_a_twentieth_of_sales(monkeypatch):
    assert _step(monkeypatch, (10, 90), (20, 280)) == [
        ("debt at 2026-09-30", "300 against 100 at the year-end 2025-12-31")]
    assert _step(monkeypatch, (10, 90), (20, 270)) == []            # 2.9 times
    assert _step(monkeypatch, (0, 10), (0, 55)) == []               # five times, but 4.5 % of sales
    assert len(_step(monkeypatch, (0, 0), (0, 60))) == 1            # from nothing
    assert _step(monkeypatch, (0, 0), (0, 50)) == []
    assert _step(monkeypatch, (10, None), (20, 900)) == [] == _step(monkeypatch, (10, 90), (20, 280), sales=None)


def test_two_figures_are_apart_by_their_ratio_and_by_their_sign():
    from vss import crosscheck as C
    assert not C._apart(2.9, 1.0) and C._apart(3.1, 1.0) and C._apart(1.0, 3.1) and C._apart(-1.0, 1.0)
    assert C._apart(0.0, 5.0) and C._apart(5.0, 0.0) and not C._apart(0.0, 0.0)


def test_capital_spend_in_two_lines_is_their_sum_and_one_line_is_itself():
    from vss import crosscheck as C
    assert C._capex(_Entry(capex_ppe=-7.0, capex_intangibles=-2.0)) == -9.0
    assert C._capex(_Entry(capex_ppe=-7.0)) == -7.0
    assert C._capex(_Entry(capex_combined=-5.0, capex_ppe=-7.0)) == -5.0
    assert C._capex(_Entry(capex_intangibles=-2.0)) is None
