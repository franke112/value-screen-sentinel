"""E151: a machine-read figure is VERIFIED only when a second, independent
machine reading prints the same digits. No model, no real report."""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import cross_verify as CV  # noqa: E402

STORE = """ticker: EXM.ST
name: Exempel
reporting_currency: EUR
money_unit: whole
share_unit: whole
origin: esef-ixbrl

annual:
  - fiscal_year: 2025
    period_end: 2025-12-31
    document: "ESEF"
    url: "sources/EXM.ST_x.zip"
    figures:
      net_income:
        value: 1062096000
        source: "esef-ixbrl: sources/EXM.ST_x.zip"
        page: "ESEF abcd1234 ifrs-full:ProfitLoss ctx c-1 2025-01-01..2025-12-31, displayed '1 062 096', decimals -3"
        status: UNVERIFIED
      operating_cash_flow:
        value: 1255217000
        source: "esef-ixbrl: sources/EXM.ST_x.zip"
        page: "ESEF abcd1234 ifrs-full:CashFlows ctx c-1 2025-01-01..2025-12-31, displayed '1 255 217', decimals -3"
        status: UNVERIFIED
      capex_ppe:
        value: -64599000
        source: "esef-ixbrl: sources/EXM.ST_x.zip"
        page: "ESEF abcd1234 ifrs-full:PPE ctx c-1 2025-01-01..2025-12-31, displayed '64 599', decimals -3"
        status: UNVERIFIED
"""


def test_agreeing_digits_verify_and_a_disagreement_does_not(tmp_path, monkeypatch):
    path = tmp_path / "EXM.ST.yaml"
    path.write_text(STORE)
    monkeypatch.setattr(CV, "annual_pdfs", lambda t, y: [Path(f"sources/EXM.ST_{y}-FY_ar.pdf")])
    monkeypatch.setattr(CV, "CACHE", tmp_path / "cache")
    kept = {"net_income": {"value": "1,062,096", "row": "Profit for the year 1,062,096 1,244,015",
                           "column": "2025", "page": 85},
            "operating_cash_flow": {"value": 1255218, "row": "Cash flow 1,255,218", "column": "2025", "page": 88},
            "capex_ppe": {"value": -64599, "row": "Acquisition of PPE –64,599", "column": "2025", "page": 88}}

    class R:
        record = {"model": "m", "responses_sha256": ["a", "b"]}

        class gated:
            figures = kept
            dropped = {}

    results = CV.check_store(path, runner=lambda *a, **k: R)
    got = {r["field"]: r for r in results}
    assert got["net_income"]["ok"] and got["capex_ppe"]["ok"]
    assert not got["operating_cash_flow"]["ok"] and "DISAGREE" in got["operating_cash_flow"]["why"]
    assert CV.apply(path, results) == 2
    doc = yaml.safe_load(path.read_text())
    figs = doc["annual"][0]["figures"]
    assert figs["net_income"]["status"] == "VERIFIED" and figs["net_income"]["verified_kind"] == "two_source"
    assert "E151 second reading" in figs["net_income"]["page"]
    assert figs["net_income"]["value"] == 1062096000                     # the value is never changed
    assert figs["operating_cash_flow"]["status"] == "UNVERIFIED"


def test_the_rules_of_comparison():
    d = CV.printed
    assert d("1 062 096") == d("1,062,096") == d("–1,062,096")
    assert d("5,23") == d("5.23")
    ok, why = CV.compare("capex_ppe", -1.0, d("64 599"), {"value": 64599, "row": "x", "page": 1})
    assert not ok and "positive" in why
    assert not CV.compare("net_income", 0, d("0"), {"value": 0, "row": "x", "page": 1})[0]
    assert not CV.compare("net_income", 5.0, d("5"), None)[0]
    # the digits carry no sign: a loss in the PDF must not confirm a profit in the store
    for value, read, agrees in ((5.0, -5, False), (-5.0, 5, False), (-5.0, -5, True), (-5.0, "(5)", True), (5.0, "\u22125", False)):
        ok, why = CV.compare("net_income", value, d("5"), {"value": read, "row": "x", "page": 1})
        assert ok == agrees and (ok or "DISAGREE: the sign" in why), (value, read)


def test_a_pdf_without_statements_is_skipped_reported_and_never_fails_the_run(tmp_path, monkeypatch, capsys):
    """BETS-B.ST 2026-12-07: MFN filed the two-page "publishes its annual
    report" press release as the FY2023 annual report (a0). The locator finds
    no statement page; that PDF is skipped, the next attachment is read, and
    the nightly run does not fail on a fact about a document."""
    from vss import pdfdraft as PD
    manual = tmp_path / "manual"
    manual.mkdir()
    (manual / "EXM.ST.yaml").write_text(STORE)
    monkeypatch.setattr(CV, "MANUAL", manual)
    monkeypatch.setattr(CV, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(CV, "annual_pdfs", lambda t, y: [Path(f"sources/EXM.ST_{y}-FY_release_a0.pdf"),
                                                         Path(f"sources/EXM.ST_{y}-FY_ar_a1.pdf")])
    read = []

    class R:
        record = {"model": "m", "responses_sha256": ["a"]}

        class gated:
            figures = {"net_income": {"value": "1,062,096", "row": "Profit 1,062,096", "column": "2025", "page": 85}}
            dropped = {}

    def runner(pdf, **k):
        read.append(pdf.name)
        if "release" in pdf.name:
            raise PD.NoStatementPage(f"{pdf.name}: no statement page found by the locator")
        return R

    monkeypatch.setattr(CV.P, "run", runner)
    assert CV.main(["--all"]) == 0
    out = capsys.readouterr().out
    assert "EXM.ST_2025-FY_release_a0.pdf holds no statement page" in out
    assert "EXM.ST_2025-FY_ar_a1.pdf" in read                       # the next attachment was read
    assert "1 of 3 confirmed" in out


def test_a_fault_still_fails_the_run(tmp_path, monkeypatch):
    """No key, the model failing: a fault, not a document fact -- exit 1."""
    manual = tmp_path / "manual"
    manual.mkdir()
    (manual / "EXM.ST.yaml").write_text(STORE)
    monkeypatch.setattr(CV, "MANUAL", manual)
    monkeypatch.setattr(CV, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(CV, "annual_pdfs", lambda t, y: [Path(f"sources/EXM.ST_{y}-FY_ar_a0.pdf")])

    def runner(pdf, **k):
        raise CV.P.X.ExtractionError("no API key")

    monkeypatch.setattr(CV.P, "run", runner)
    assert CV.main(["--all"]) == 1


INLINE = """ticker: EXM.ST
annual:
  - fiscal_year: 2025
    figures:
      net_income: {value: 10, page: "p.1", status: UNVERIFIED}
  - fiscal_year: 2024
    figures:
      net_income:
        value: 9
        page: "p.2"
        status: UNVERIFIED
"""


def test_a_mark_never_lands_on_another_year(tmp_path, monkeypatch):
    """The markers find a figure by its indentation. One written on a single
    line sent the search on into the year below it."""
    from types import SimpleNamespace as NS

    import pytest

    import quotecheck as QC
    from vss.quotecheck import only_marked
    path = tmp_path / "config" / "manual" / "EXM.ST.yaml"
    path.parent.mkdir(parents=True)
    path.write_text(INLINE)
    hit = [{"ticker": "EXM.ST", "block": "annual", "label": 2025, "field": "net_income", "ok": True, "why": "p.85"}]
    with pytest.raises(ValueError, match="2025 net_income was to be marked and is not"):
        CV.apply(path, hit)
    assert path.read_text() == INLINE
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(QC.Q, "check_store", lambda p, **k: [NS(
        where="annual 2025", name="net_income", status="UNVERIFIED", verdict="PASS", machine_chosen=False)])
    with pytest.raises(ValueError, match="nothing written"):
        QC.apply("EXM.ST")
    assert path.read_text() == INLINE
    marked = INLINE.replace("status: UNVERIFIED\n", "status: VERIFIED\n        verified_kind: two_source\n")
    assert only_marked(INLINE, marked, [("annual", 2024, "net_income")], "two_source") == marked
    with pytest.raises(ValueError, match="another figure"):
        only_marked(INLINE, marked.replace("value: 10", "value: 11"), [("annual", 2024, "net_income")], "two_source")
