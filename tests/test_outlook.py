"""vss/outlook.py: a report is news only when it changes the outcome."""
import json
from datetime import date

import pytest

from vss import outlook as O


def _reader(*readings):
    it = iter(readings)
    return lambda t: next(it)


def test_the_first_reading_is_the_baseline_and_sends_nothing():
    st = {}
    a, n = O.check("X", asof=date(2026, 11, 9), new_reports=[], headlines=[], state=st,
                   read=_reader({"period": "2026-09-30", "base": 50.0}))
    assert a == [] and "första avläsning" in n[0] and st["X"]["base"] == 50.0


def test_a_new_quarter_that_moves_the_value_10_pct_is_sent_and_a_smaller_one_is_not():
    st = {"X": {"base": 100.0, "period": "2026-06-30"}}
    a, _ = O.check("X", asof=date(2026, 11, 9), new_reports=["2026-11-08 10-Q"], headlines=[],
                   state=st, read=_reader({"period": "2026-09-30", "base": 112.0}))
    assert len(a) == 1 and "+12%" in a[0]
    st = {"X": {"base": 100.0, "period": "2026-06-30"}}
    a, n = O.check("X", asof=date(2026, 11, 9), new_reports=["2026-11-08 10-Q"], headlines=[],
                   state=st, read=_reader({"period": "2026-09-30", "base": 104.0}))
    assert a == [] and n[0].startswith("läst: inget ändrat")


def test_a_report_the_vendor_has_not_filed_yet_waits_and_is_read_again():
    st = {"X": {"base": 100.0, "period": "2026-06-30"}}
    O.check("X", asof=date(2026, 11, 9), new_reports=["2026-11-08 10-Q"], headlines=[],
            state=st, read=_reader({"period": "2026-06-30", "base": 100.0}))
    assert st["X"]["pending_since"] == "2026-11-09"
    a, _ = O.check("X", asof=date(2026, 11, 12), new_reports=[], headlines=[],
                   state=st, read=_reader({"period": "2026-09-30", "base": 70.0}))
    assert a and "-30%" in a[0] and "pending_since" not in st["X"]


def test_an_outlook_headline_is_sent_once_and_an_ordinary_one_never():
    st = {"X": {"base": 1.0, "period": "2026-09-30"}}
    hl = ["2026-11-09 Acme lowers its guidance for 2026", "2026-11-09 Acme opens a store in Oslo",
          "2026-11-09 Bolaget sänker sin prognos", "2026-11-09 Acme CEO steps down"]
    a, _ = O.check("X", asof=date(2026, 11, 9), new_reports=[], headlines=hl, state=st, read=_reader())
    # the second guidance cut is the same news (2026-12-21: four alerts for
    # one new CEO at Sinch)
    assert len(a) == 2 and not any("Oslo" in x for x in a)
    a2, _ = O.check("X", asof=date(2026, 11, 10), new_reports=[], headlines=hl, state=st, read=_reader())
    assert a2 == []


def test_a_machine_reading_with_a_failed_42_rule_is_an_outlook_change(tmp_path):
    (tmp_path / "2026-11-09-X-0001.md").write_text(
        "# vss earnings\n\n## 4.2 FAILS VALIDATION - VERIFY AGAINST SOURCE\n\n"
        "- **4.2.3** 2+ guidance cuts within trailing 4 quarters: FAILED\n\n## OTHER\n")
    (tmp_path / "2026-11-09-Y-0002.md").write_text(
        "## 4.2 FAILS VALIDATION\n\nNo 4.2 rule failed on the figures extracted.\n\n## X\n")
    assert O.autoread_flags("X", date(2026, 11, 8), tmp_path)
    assert O.autoread_flags("Y", date(2026, 11, 8), tmp_path) == []


def test_a_new_report_is_handed_to_the_reader_once_and_its_alert_is_read(tmp_path):
    calls = []

    def reader(t, name="", ccy=""):
        calls.append(t)
        (tmp_path / "2026-11-09-X-77.md").write_text(
            "## 4.2 FAILS VALIDATION\n\n- **4.2.1** revenue down four quarters: FAILED\n\n## END\n")
        return "läst"
    st = {"X": {"base": 1.0, "period": "2026-09-30"}}
    a, n = O.check("X", asof=date(2026, 11, 9), new_reports=["2026-11-09 Q3"], headlines=[], state=st,
                   read=_reader({"period": "2026-09-30", "base": 1.0}), autoread_root=tmp_path,
                   report_reader=reader)
    assert calls == ["X"] and "rapporten: läst" in n[0]
    assert any("4.2 slår till" in x for x in a)
    a2, _ = O.check("X", asof=date(2026, 11, 10), new_reports=[], headlines=[], state=st,
                    read=_reader({"period": "2026-09-30", "base": 1.0}), autoread_root=tmp_path,
                    report_reader=reader)
    assert calls == ["X"] and a2 == []


def test_a_headline_must_name_the_company_and_a_kind_is_said_once_in_two_weeks():
    """The twelve headline alerts to 2026-12-18 held one piece of news."""
    noise = {"Bouvet ASA": "Coris Bank Finances $78 Million Oryx Fuel Takeover - Wisevoter",
             "Pandora A/S": "Pandorakonkurrent sänker prognosen - DI",
             "SAP SE": "Zero Login Vulnerabilities in SAP Threaten Enterprise Systems with Remote Takeover"}
    for name, h in noise.items():
        assert O.headline_flags([h], name) == [], h
    st = {"X": {"base": 1.0, "period": "2026-09-30"}}
    say = lambda d, *h: O.check("X", asof=d, new_reports=[], headlines=list(h), state=st,
                                read=_reader(), name="Sinch AB (publ)")[0]
    assert len(say(date(2026, 11, 16), "Jonas Dahlberg blir ny vd för Sinch - DI")) == 1
    assert say(date(2026, 11, 17), "Han blir ny vd för Sinch - Breakit", "Ny vd på Sinch") == []
    assert len(say(date(2026, 11, 18), "Sinch sänker sin prognos")) == 1
    assert len(say(date(2026, 11, 19), "Sinch höjer sin prognos")) == 1      # the other way is news


def test_a_reading_written_after_the_nights_check_is_told_the_next_night(tmp_path):
    """`vss watch --read` writes at 23:30, the check runs at 22:50: a file
    dated the day of the last check was skipped for good."""
    st = {"X": {"base": 1.0, "period": "2026-09-30", "autoread_checked": "2026-11-09"}}
    cut = "    guidance_action: cut\n"
    (tmp_path / "2026-11-05-X-1.md").write_text(cut)              # seen before the change
    (tmp_path / "2026-11-09-X-2.md").write_text(cut)              # written at 23:30
    run = lambda d: O.check("X", asof=d, new_reports=[], headlines=[], state=st, read=_reader(),
                            autoread_root=tmp_path)[0]
    first = run(date(2026, 11, 10))
    assert len(first) == 1 and "X-2.md" in first[0]
    assert run(date(2026, 11, 11)) == []


def test_an_old_quarter_is_looked_up_again_once_a_week():
    """MMS stood at June 2026 in December: the pending mark was dropped after
    21 days, and the September quarter was never compared."""
    st = {"X": {"base": 100.0, "period": "2026-06-30", "read_on": "2026-08-10"}}
    run = lambda d, *r: O.check("X", asof=d, new_reports=[], headlines=[], state=st, read=_reader(*r))
    run(date(2026, 12, 21), {"period": "2026-06-30", "base": 100.0})
    run(date(2026, 12, 22))                                       # not asked again the next night
    a, _ = run(date(2026, 12, 28), {"period": "2026-09-30", "base": 80.0})
    assert len(a) == 1 and "-20%" in a[0]
    run(date(2026, 12, 29))


def test_a_report_that_could_not_be_read_is_tried_again_and_then_said(tmp_path):
    st = {"X": {"base": 1.0, "period": "2026-09-30"}}
    lines = iter(["kunde inte läsas: LookupError: no exhibit"] * 3)
    reader = lambda t, name="", ccy="": next(lines)
    run = lambda d, rep: O.check("X", asof=d, new_reports=rep, headlines=[], state=st,
                                 read=_reader({"period": "2026-12-31", "base": 1.0}),
                                 autoread_root=tmp_path, report_reader=reader)[0]
    assert run(date(2026, 11, 9), ["2026-11-09 10-Q"]) == []
    assert run(date(2026, 11, 10), []) == []
    a = run(date(2026, 11, 11), [])
    assert len(a) == 1 and "gick inte att maskinläsa" in a[0]
    assert run(date(2026, 11, 12), []) == []                      # said once; the reader is not called


def test_an_empty_answer_from_the_model_is_not_a_reading(tmp_path, monkeypatch):
    """CSCO 2026-11-18: the model answered nothing, and the reading crashed."""
    from vss import extract, reportread as RR
    e = extract.parse_response(None, "u", "m")
    assert any("did not return valid JSON" in i for i in e.issues)

    class Page:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b"<html></html>"
    monkeypatch.setattr(RR, "_us_latest", lambda *a: (1, [RR._Filing("0000000001-26-000001", "10-Q", "d.htm", "2026-11-18")]))
    monkeypatch.setattr(RR.urllib.request, "urlopen", lambda *a, **k: Page())
    monkeypatch.setattr(RR, "_watchlist_for", lambda *a: tmp_path / "w.yaml")
    monkeypatch.setattr("vss.xbrl.user_agent", lambda *a: "a b@c")
    line = RR.read_latest("CSCO", out_dir=tmp_path, today=date(2026, 11, 18),
                          runner=lambda **k: (0, "- " + e.issues[0]))
    assert line.startswith("kunde inte läsas") and not list(tmp_path.glob("*.md"))


def _papers(monkeypatch, tmp_path, *filings):
    from vss import reportread as RR
    got = []

    class Page:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, *a): return b"<html></html>"
    monkeypatch.setattr(RR, "_us_latest", lambda *a: (1, [RR._Filing(f"0000000001-26-{n:06d}", form, f"d{n}.htm", "2026-11-18")
                                                         for n, form in enumerate(filings)]))
    monkeypatch.setattr(RR.urllib.request, "urlopen", lambda *a, **k: Page())
    monkeypatch.setattr(RR, "_watchlist_for", lambda *a: tmp_path / "w.yaml")
    monkeypatch.setattr("vss.xbrl.user_agent", lambda *a: "a b@c")
    monkeypatch.setattr("vss.autoread.document_url", lambda cik, f, agent: got.append(f.form) or f"https://x/{f.document}")
    return RR, got


def test_the_release_and_the_report_of_one_day_are_both_read(tmp_path, monkeypatch):
    """The outlook stands in the 8-K, and on half of the report days the 10-Q
    is the newer paper: it was read and the release was not (INTU, NTAP, QLYS)."""
    RR, got = _papers(monkeypatch, tmp_path, "10-Q", "8-K")
    line = RR.read_latest("INTU", out_dir=tmp_path, today=date(2026, 11, 19), runner=lambda **k: (0, "ok"))
    assert got == ["10-Q", "8-K"] and line.count("läst (") == 2 and len(list(tmp_path.glob("*.md"))) == 2
    assert RR.read_latest("INTU", out_dir=tmp_path, today=date(2026, 11, 20), runner=None).startswith("redan läst (2026-11-19-INTU")
    # one of the two fails: the other is kept, and the line asks again for it
    RR, got = _papers(monkeypatch, tmp_path / "b", "10-Q", "8-K", "8-K", "10-Q/A")
    answers = iter([(0, "ok"), (0, "- NO READING: OpenRouter HTTP 402"), (0, "ok"), (1, "PRIMARY SOURCE: unavailable")])
    line = RR.read_latest("INTU", out_dir=tmp_path / "b", today=date(2026, 11, 19), runner=lambda **k: next(answers))
    assert line.startswith("kunde inte läsas") and line.count("läst (") == 2 and len(got) == 4
    assert "dokumentet har ingen text" in line          # an empty paper is not a read one
    got.clear()
    RR.read_latest("INTU", out_dir=tmp_path / "b", today=date(2026, 11, 20), runner=lambda **k: (0, "ok"))
    assert got == ["8-K", "10-Q/A"]                                # what is left, and nothing twice


def test_papers_that_fail_every_night_do_not_stand_before_the_rest(tmp_path, monkeypatch):
    RR, got = _papers(monkeypatch, tmp_path, "8-K", "8-K", "8-K", "20-F", *["10-Q"] * 4)
    night = lambda day: RR.read_latest("X", out_dir=tmp_path, today=date(2026, 11, day), runner=lambda **k: (
        (1, "empty") if k["text_file"].endswith(("-000000.htm", "-000001.htm", "-000002.htm")) else (0, "ok")))
    line = night(19)
    assert got == ["8-K", "8-K", "8-K", "20-F", "10-Q", "10-Q"] and line.count("läst (") == 3
    assert "2 rapport(er) till väntar" in line and line.startswith("kunde inte läsas")
    got.clear()
    line = night(20)
    assert got == ["8-K"] * 3 + ["10-Q"] * 2 and "väntar" not in line


def test_a_broken_memory_is_said_and_a_missing_one_is_the_first_night(tmp_path):
    from vss import trace
    trace.reset()
    assert O.load_state(tmp_path / "none.json") == {} and not trace.section()
    (tmp_path / "s.json").write_text("{half")
    assert O.load_state(tmp_path / "s.json") == {} and "outlook check's memory" in "\n".join(trace.section())
    trace.reset()


def test_the_model_is_asked_once_more_where_it_answered_nothing(monkeypatch):
    import io
    import urllib.error
    from types import SimpleNamespace as NS

    from vss import extract as X
    source = NS(text="a report", url="u")

    def ask(*answers):
        left, asked = list(answers), []

        def transport(request, timeout=None):
            asked.append(request)
            a = left.pop(0)
            if isinstance(a, Exception):
                raise a
            return io.BytesIO(json.dumps({"choices": [{"message": {"content": a}}]}).encode())
        return X.extract(source, api_key="k", transport=transport), len(asked)

    def http(code):
        return urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(b"no"))
    good = '{"period": {"value": "2026-Q3"}}'
    for first in (None, "  ", TimeoutError("slow"), http(503), http(429)):
        read, n = ask(first, good)
        assert n == 2 and read.period == "2026-Q3" and not any(X.NOT_READ in i for i in read.issues)
    assert ask(good)[1] == 1
    for answers, n in (((None, None), 2), ((http(402),), 1), ((http(401),), 1), ((http(503), http(503)), 2)):
        read, asked = ask(*answers)
        assert asked == n and sum(X.NOT_READ in i for i in read.issues) == 1 and set(read.figures.values()) == {None}


# --- the reading itself: the vendor's lines to a value per share --------------
# (planted faults, 2026-12-23: 33 of 60 went unseen, most of them here)

Q = ["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31", "2025-09-30"]


def _statements(monkeypatch, *, flow=None, balance=None, info=None, days=Q, yearly=False, rate=None):
    """A vendor with five quarters: operating cash flow 30m, of which 5m
    working capital, and capex -10m: 15m a quarter, 60m a year."""
    import pandas as pd
    import yfinance
    nan = float("nan")
    n = len(days)
    flow = {"Operating Cash Flow": [30e6] * n, "Change In Working Capital": [5e6] * n, "Capital Expenditure": [-10e6] * n} | (flow or {})
    balance = {"Total Debt": [300e6] * n, "Cash And Cash Equivalents": [90e6] * n, "Capital Lease Obligations": [40e6] * n,
               "Ordinary Shares Number": [10e6] * n} | (balance or {})
    qc, qb = (pd.DataFrame({k: [nan if v is None else v for v in vs] for k, vs in d.items() if vs},
                           index=pd.DatetimeIndex(days)).T for d in (flow, balance))
    empty = pd.DataFrame()

    class Ticker:
        def __init__(self, symbol):
            self.symbol, self.info = symbol, {"currency": "USD", "financialCurrency": "USD", **(info or {})}
            self.quarterly_cashflow, self.quarterly_balance_sheet = (empty, empty) if yearly else (qc, qb)
            self.cashflow, self.balance_sheet = (qc, qb) if yearly else (empty, empty)

        def history(self, period):
            assert self.symbol == rate[0]
            return pd.DataFrame({"Close": [0.0, rate[1]] if rate[1] else []})
    monkeypatch.setattr(yfinance, "Ticker", Ticker)


def _per_share(fcf, net_debt, shares):
    """The same value by hand: E106's two stages, 3 % growth throughout."""
    from vss import valuation as VA
    return round(VA.equity_value_per_share(fcf0=fcf * 1.03, growth=0.03, net_cash=-net_debt, shares=shares), 2)


def test_the_reading_is_four_quarters_of_cash_less_the_net_debt(monkeypatch):
    # the fifth quarter is another year's: ten times as large here, and never in the sum
    _statements(monkeypatch, flow={"Operating Cash Flow": [30e6] * 4 + [300e6]})
    r = O.reading("X")
    assert r == {"period": "2026-09-30", "base": _per_share(60e6, 210e6, 10e6), "fcf_ttm": 60.0, "net_debt": 210.0,
                 "shares": 10e6, "lease": 40.0}
    assert _per_share(60e6, 210e6, 10e6) < _per_share(60e6, 0.0, 10e6)       # debt lowers the value
    # the wider cash line goes first; no working capital line is no adjustment
    _statements(monkeypatch, flow={"Change In Working Capital": None},
                balance={"Cash Cash Equivalents And Short Term Investments": [100e6] * 5})
    assert (O.reading("X")["fcf_ttm"], O.reading("X")["net_debt"]) == (80.0, 200.0)
    _statements(monkeypatch, flow={"Change In Working Capital": [None, 5e6, 5e6, 5e6, 5e6]})
    assert O.reading("X")["fcf_ttm"] == 65.0


def test_a_half_year_reporter_is_read_on_its_newest_year(monkeypatch):
    _statements(monkeypatch, yearly=True)
    r = O.reading("X")
    assert r["period"] == "2026-09-30 FY" and r["fcf_ttm"] == 15.0
    _statements(monkeypatch, days=Q[:3])                                      # three quarters are no year
    assert O.reading("X") == {"error": "no statements at the vendor"}


@pytest.mark.parametrize("info,rate,times", [
    ({"currency": "SEK", "financialCurrency": "EUR"}, ("EURSEK=X", 11.0), 11.0),
    ({"currency": "GBp", "financialCurrency": "GBP"}, None, 100.0),            # quoted in pence
    ({"currency": "GBp", "financialCurrency": "USD"}, ("USDGBP=X", 0.75), 75.0),
    ({"currency": None, "financialCurrency": None}, None, 1.0),
])
def test_the_reading_is_in_the_unit_of_the_price(monkeypatch, info, rate, times):
    _statements(monkeypatch, info=info, rate=rate)
    r = O.reading("X")
    assert r["base"] == _per_share(60e6 * times, 210e6 * times, 10e6)
    assert r["fcf_ttm"] == 60.0                                                # said in the accounts' own currency


def test_what_is_missing_is_said_and_never_read_as_nothing(monkeypatch):
    for more, said in (
            ({"flow": {"Capital Expenditure": None}}, "no operating cash flow or capex line"),
            ({"flow": {"Operating Cash Flow": None}}, "no operating cash flow or capex line"),
            ({"flow": {"Capital Expenditure": [-1e6, None, -1e6, -1e6, -1e6]}}, "a quarter (2026-06-30) has no cash flow or capex"),
            ({"flow": {"Operating Cash Flow": [1e6, 1e6, 1e6, None, 1e6]}}, "a quarter (2025-12-31) has no cash flow or capex"),
            ({"balance": {"Total Debt": [None, 300e6, 300e6, 300e6, 300e6]}},
             "no debt given for 2026-09-30, and there was debt within the year before"),
            ({"balance": {"Total Debt": [None, None, None, 300e6, 300e6]}}, "no debt given for 2026-09-30, and there was debt within the year before"),
            ({"days": Q[:2] + ["2025-12-31", "2025-09-30"]}, "a quarter is missing between 2025-09-30 and 2026-09-30"),
            ({"balance": {"Ordinary Shares Number": None}}, "no share count"),
            ({"info": {"financialCurrency": "EUR"}, "rate": ("EURUSD=X", None)}, "no EUR rate")):
        _statements(monkeypatch, **more)
        assert O.reading("X") == {"error": said}, more
    # a company without debt has none given in any period (GNTX): that is nought
    for debt in ([None] * 5, [None, 0.0, 0.0, 0.0, 0.0]):
        _statements(monkeypatch, balance={"Total Debt": debt})
        assert O.reading("X")["net_debt"] == -90.0
    # no count on the balance sheet: the vendor's own figure for the share
    _statements(monkeypatch, balance={"Ordinary Shares Number": [None] * 5}, info={"sharesOutstanding": 20e6})
    assert O.reading("X")["shares"] == 20e6
    # cash that burns is a value below nought: said as it is
    _statements(monkeypatch, flow={"Operating Cash Flow": [1e6] * 5})
    assert O.reading("X")["base"] < 0 and O.reading("X")["fcf_ttm"] == -56.0


@pytest.mark.parametrize("before,after,sent,noted", [
    (-231.09, -205.0, None, "kollen ser inte om utsikten"),        # GM: its lender's debt is in it
    (40.0, -5.0, "40.00 -> -5.00 (nu under noll)", None),
    (-5.0, 40.0, "-5.00 -> 40.00 (nu över noll)", None),
    (40.0, 36.0, "40.00 -> 36.00 (-10%)", None),
    (40.0, 37.0, None, "inget ändrat (base 40.00 -> 37.00"),
])
def test_no_per_cent_is_said_of_a_value_below_nought(tmp_path, before, after, sent, noted):
    state = {"X": {"base": before, "period": "2026-06-30", "pending_since": "2026-11-01"}}
    alerts, notes = O.check("X", asof=date(2026, 11, 2), new_reports=[], headlines=[], state=state, autoread_root=tmp_path,
                            read=lambda t: {"base": after, "period": "2026-09-30"})
    assert (sent in alerts[0] if sent else not alerts) and (any(noted in n for n in notes) if noted else True)
    assert state["X"]["base"] == after and "pending_since" not in state["X"]
