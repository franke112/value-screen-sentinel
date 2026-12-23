"""The news-drop screen (vss/newsdrop.py): the mechanical class and the move."""
import json
from datetime import date

import pandas as pd
import pytest

from vss import newsdrop as N


@pytest.mark.parametrize("own,cls", [
    ([("2026-10-29", "8-K", "2.02,9.01")], "B-report"),
    ([("2026-10-29", "10-Q", "")], "B-report"),
    ([("2026-10-28", "8-K", "5.02,9.01")], "B-other"),
    ([("2026-10-28", "8-K", "4.02")], "B-other"),
    ([("2026-10-28", "8-K", "1.01,9.01")], "own-other"),
    ([("2026-10-28", "8-K", "1.01,2.02,7.01,9.01")], "B-report"),     # CSGP: a report wins
    ([], "no-news"),
])
def test_the_mechanical_class(own, cls):
    assert N.sec_class(own) == cls


def _frame(closes, volume=1e7):
    idx = pd.bdate_range("2026-08-01", periods=len(closes))
    return pd.DataFrame({"Close": closes, "Volume": [volume] * len(closes)}, index=idx)


def test_the_move_is_against_the_index_and_the_turnover_is_before_the_day():
    stock = _frame([100.0] * 70 + [80.0])                 # -20% on the last day
    index = _frame([100.0] * 70 + [95.0])["Close"]        # index -5%
    day, r5, r1, turnover = N.moves(stock, index, date(2027, 1, 1))
    assert r5 == pytest.approx(-0.15) and r1 == pytest.approx(-0.15)
    assert turnover == pytest.approx(100.0 * 1e7)         # the drop day not in it


def test_a_short_series_is_none():
    assert N.moves(_frame([100.0] * 4), _frame([100.0] * 4)["Close"], date(2027, 1, 1)) is None


def test_the_universe_reads_both_lists():
    names = N.universe()
    markets = {m for _, _, m, _ in names}
    assert markets == {"US", "Stockholm"} and len(names) > 700


def test_a_disposition_8k_is_a_series_question_not_news():
    assert N.sec_class([("2026-10-01", "8-K", "2.01,9.01")]) == "series"


def test_a_spin_off_sized_day_and_a_split_are_named():
    f = _frame([100.0] * 10 + [16.0])                     # CTVA's -84%
    f["Stock Splits"] = 0.0
    f.iloc[-3, f.columns.get_loc("Stock Splits")] = 2.0
    note = N.series_note(f, f.index[-1].date())
    assert "split 2" in note and "-84%" in note


def test_a_plain_drop_has_no_series_note():
    f = _frame([100.0] * 10 + [85.0])
    assert N.series_note(f, f.index[-1].date()) == ""


@pytest.mark.parametrize("a,b", [("Intrum AB (publ)", "Intrum AB"),
                                 ("Volvo Car AB (publ.)", "Volvo Car AB"),
                                 ("AAK AB (publ.)", "AAK AB")])
def test_publ_and_punctuation_do_not_separate_one_company(a, b):
    assert N._norm(a) == N._norm(b)


def test_the_legal_form_is_not_part_of_the_name():
    assert N._norm("Intrum AB (publ)") == N._norm("Intrum")


def _flag(kind, mclass, ticker="X", verdict=""):
    return N.Flag(ticker, "Name", "US", kind, "2026-10-29", -0.12, -0.02, 1e9, mclass=mclass,
                  close=40.0, verdict=verdict)


def test_only_what_survives_the_sorting_is_worth_a_look():
    flags = [_flag("drop", "B-report"), _flag("drop", "B-pre-report"),
             _flag("drop", "no-news", "CTVA"), _flag("early", "unread", "PSKY"),
             _flag("rise", "no-news")]
    assert [f.ticker for f in N.worth_a_look(flags)] == ["CTVA", "PSKY"]


def test_a_day_of_report_drops_sends_nothing():
    assert N.notify_lines(date(2026, 10, 29), [_flag("drop", "B-report")]) == []


def test_the_message_names_the_file():
    lines = N.notify_lines(date(2026, 10, 29), [_flag("drop", "no-news", "CTVA", "under-fv")])
    assert lines[0].startswith("CTVA") and "reports/NEWSDROP-2026-10-29.md" in lines[-1]


def test_a_fall_over_its_fv_reaches_the_paper_but_not_the_phone():
    flags = [_flag("drop", "no-news", "MRVL", "over-fv"), _flag("drop", "no-news", "ZZ", "quality-fails")]
    assert N.notify_lines(date(2026, 10, 29), flags) == []
    assert "MRVL" in "\n".join(N.today(flags))


def _m(fv, q=True, kills=()):
    return {"status": "ok", "fv_base": fv, "quality": {"Q1": q, "Q2": True}, "kills": list(kills)}


def test_the_verdict_reads_the_buy_line_quality_and_kills():
    assert N.verdict(_m(100), 79) == "under-buy-line"
    assert N.verdict(_m(100), 90) == "under-fv"
    assert N.verdict(_m(100), 110) == "over-fv"
    assert N.verdict(_m(100, q=False), 50) == "quality-fails"
    assert N.verdict(_m(100, q=None), 90) == "under-fv"                  # not tested is not failed
    assert N.verdict(_m(100, kills=["4.2.1"]), 50) == "hard-kill"
    assert N.verdict({"status": "no FCF0"}, 50) == "no-fv"


def test_an_fv_many_times_the_price_is_read_by_a_person_not_bought():
    m = _m(50.72)
    assert N.verdict(m, 11.47) == "no-fv" and "series" in m["status"]


def test_8k_items_are_put_in_words():
    assert N.items_in_words(["2026-10-28 8-K 5.02,9.01"]) == ["2026-10-28 8-K: VD/CFO/styrelse"]


def test_the_morning_summary_says_what_to_read_and_what_was_sorted_away():
    text = "\n".join(N.today([_flag("drop", "B-report", "NOW"),
                              _flag("drop", "no-news", "CTVA", "under-fv")]))
    assert "1 av 1 under maskin-fv" in text and "CTVA" in text and "rapport i fönstret: NOW" in text


def test_a_quiet_day_says_so():
    assert any("Inget att titta på" in l for l in N.today([_flag("drop", "B-report")]))


def test_the_run_writes_the_morning_paper_into_reports(tmp_path, monkeypatch):
    monkeypatch.setattr(N, "scan", lambda asof, limit=None: ([_flag("drop", "no-news", "CTVA")],
                        {"names": 1, "no_prices": 0, "short": 0, "too_small": 0}))
    N.run_newsdrop(asof=date(2026, 10, 29), notify=False, out_dir=tmp_path / "d",
                   reports_dir=tmp_path / "r")
    assert "CTVA" in (tmp_path / "r" / "NEWSDROP-2026-10-29.md").read_text()


def test_our_own_value_stands_beside_the_machines_and_decides_the_notice(monkeypatch):
    """PHM 2026-12-21: machine 178.09, our own 77.00, close 112.00, and the
    phone said UNDER KÖPGRÄNS."""
    ours = {"PHM": (77.0, "rough", "DROPPED"), "DHI": (153.65, "strike", "PIPELINE")}
    monkeypatch.setattr(N, "our_value", ours.get)
    phm, dhi, new = (_flag("drop", "no-news", t, "under-buy-line") for t in ("PHM", "DHI", "NEW"))
    for f, close, fv in ((phm, 112.0, 178.09), (dhi, 128.23, 144.11), (new, 10.0, 20.0)):
        f.close, f.machine = close, {"fv_base": fv}
    lines = N.notify_lines(date(2026, 12, 21), [phm, dhi, new])
    assert [x.split()[0] for x in lines[:-1]] == ["DHI", "NEW"]
    assert "maskin-fv 144.11, VÅR base 153.65, full, PIPELINE" in lines[0]
    assert "(kurs 10.00, fv 20.00)" in lines[1]
    assert "VÅR base 77.00, grov, DROPPED" in "\n".join(N.today([phm]))


def test_our_value_is_a_strike_or_a_rough_never_the_machine():
    from vss.queue import load_queue
    kinds = {r.ticker: r.kind for r in load_queue()}
    machine = next(t for t, k in kinds.items() if k == "machine")
    assert N.our_value(machine) is None
    assert N.our_value("NOT-A-NAME") is None


def test_the_page_says_what_the_machine_says_against_its_own_value():
    f = _flag("drop", "no-news", verdict="under-fv")
    f.machine = {"status": "ok", "fv_base": 50.0, "fv_bear": 30.0, "g_base": 0.03, "growth_source": "E144",
                 "kills": [], "quality": {}, "notes": ["it lends to its customers (loans of 950m)"]}
    assert "Maskinens förbehåll: lånar ut till sina kunder: värdet läses LÅGT." in N.deep_lines(f)
    f.machine["notes"] = []
    assert not any("förbehåll" in x for x in N.deep_lines(f))


def test_a_company_that_no_longer_trades_is_named_and_never_flagged(monkeypatch):
    """Eight of the 819 in December 2026; one was flagged on 13 November on a
    price of 16 October."""
    days = pd.bdate_range(end="2026-12-22", periods=70)

    def frame(closes, idx):
        return pd.DataFrame({"Close": closes, "Volume": [1e8] * len(closes)}, index=idx)
    prices = {"^SP500TR": frame([100.0] * 70, days), "FELL": frame([100.0] * 69 + [80.0], days),
              "BOUGHT": frame([100.0] * 39 + [80.0], days[:40]), "NEW": frame([10.0] * 3, days[-3:]), "LOST": None}
    prices |= {f"CALM{i}": frame([100.0] * 70, days) for i in range(30)}
    monkeypatch.setattr(N, "universe", lambda: [(t, t, "US", "^SP500TR") for t in prices if t[0] != "^"])
    monkeypatch.setattr(N, "_history", prices.get)
    monkeypatch.setattr(N, "_classify", lambda flags: [setattr(f, "mclass", "B-report") for f in flags])
    flags, counts = N.scan(date(2026, 12, 22))
    assert [f.ticker for f in flags] == ["FELL"] and flags[0].close == 80.0
    assert counts == {"names": 34, "no_prices": 1, "too_small": 0, "short": 1, "gone": ["BOUGHT"], "days": {"2026-12-22": 32},
                      "behind": 0}
    # the same closes read a night later are yesterday's, and the page says so;
    # over a weekend they are the last there are
    for asof, behind in ((date(2026, 12, 23), 32), (date(2026, 12, 20), 0)):
        monkeypatch.setattr(N, "_history", lambda t, d=min(asof, date(2026, 12, 22)): prices.get(t) if d.day == 22 else
                            None if prices.get(t) is None else prices[t].loc[:"2026-12-18"])
        late = N.scan(asof)[1]
        assert late["behind"] == behind, asof
        assert ("KURSERNA ÄR INTE DAGENS för 32 av 34 bolag: de slutar 2026-12-22" in (N.too_few_read(late) or "")) == bool(behind)
    text = N.render(date(2026, 12, 22), flags, counts)
    assert "avnoterade (1): BOUGHT." in text
    assert all(d in text for d in N.universe_dates()) and len(N.universe_dates()) == 1
    assert "avnoterade" not in N.render(date(2026, 12, 22), flags, {**counts, "gone": []})


def test_a_list_that_was_built_empty_is_passed_over_and_not_said_to_be_read(tmp_path):
    head = "ticker_yahoo,namn,instrumenttyp\n"
    for name, body in (("sp500-2026-08-22", "AAA,A,EQUITY\n"), ("sp500-2026-12-23", ""),
                       ("omxs-large-mid-2026-12-01", "BBB.ST,B,EQUITY\n")):
        (tmp_path / f"{name}.csv").write_text(head + body)
    assert [u[0] for u in N.universe(tmp_path)] == ["AAA", "BBB.ST"]
    assert N.universe_dates(tmp_path) == ["2026-08-22", "2026-12-01"]
    (tmp_path / "sp500-2026-08-22.csv").write_text(head)
    with pytest.raises(FileNotFoundError, match="sp500"):
        N.universe(tmp_path)


def test_a_night_without_prices_is_not_a_night_without_falls(monkeypatch, tmp_path):
    """The vendor's prices stood still in a run with the clock ahead: 829 names
    were "bought or delisted" and the page said there was nothing to look at."""
    names = [f"N{i}" for i in range(20)]
    bad = {"names": 20, "no_prices": 3, "too_small": 0, "short": 0, "gone": names[:15], "days": {"2026-12-22": 2}}
    good = bad | {"no_prices": 0, "gone": ["N1"], "days": {"2026-12-22": 18, "2026-12-21": 1}}
    page = N.render(date(2026, 12, 22), [], bad)
    assert "**KURSERNA SAKNAS: bara 2 av 20 bolag" in page and "Inget att titta" not in page and "avnoterade" not in page
    page = N.render(date(2026, 12, 22), [], good)
    assert "KURSERNA SAKNAS" not in page and "Inget bolag föll" in page and "avnoterade (1): N1" in page
    assert "Senaste kurs: 2026-12-22 (18), 2026-12-21 (1)." in page
    from vss import watch
    sent = []
    monkeypatch.setattr(watch, "post_ntfy", lambda lines, title=None: sent.append((title, lines)) or "sent")
    for counts in (bad, good):
        monkeypatch.setattr(N, "scan", lambda asof, limit=None, c=counts: ([], c))
        assert N.run_newsdrop(asof=date(2026, 12, 22), out_dir=tmp_path, reports_dir=None)[0] == 0
    assert sent[0][0] == "vss newsdrop" and sent[0][1][0].startswith("KURSERNA SAKNAS") and sent[1] == (None, [])


def test_a_fall_whose_releases_could_not_be_read_is_not_an_unexplained_one(monkeypatch):
    """With SEC down two report days stood as falls to judge (2026-12-23)."""
    def down(*a):
        raise OSError("name resolution")
    monkeypatch.setattr(N, "sec_ciks", lambda: {"XYZ": 1})
    monkeypatch.setattr(N, "sec_filings", down)
    f = _flag("drop", "", verdict="no-fv")
    f.ticker = "XYZ"
    N._classify([f])
    assert f.mclass == "unread" and "BESKEDEN GICK INTE ATT LÄSA för XYZ (OSError: name resolution)" in "\n".join(N.today([f]))
    f.headlines = ["2026-12-22 XYZ reports"]
    assert N.reason(f) == "2026-12-22 XYZ reports"              # not "read failed: ..." on the phone
    f.own = ["not in SEC's ticker list: read by hand"]
    assert N.unread_filings([f]) is None


def test_the_shadow_log_holds_a_fall_once_a_night(tmp_path):
    log, day = tmp_path / "log.jsonl", date(2026, 10, 29)

    def held():
        return [(r["logged"][-2:], r["ticker"], r["move_5d"]) for r in map(json.loads, log.read_text().splitlines())]
    first, again = _flag("drop", "no-news"), _flag("drop", "no-news")
    again.move_5d = -0.3
    N.log_night(log, day, [first])
    N.log_night(log, day, [again])
    assert held() == [("29", again.ticker, -0.3)]
    log.write_text(log.read_text() * 4)                       # what an earlier version left four times over
    N.log_night(log, date(2026, 10, 30), [first])
    # a run that found less takes nothing away, and one of an earlier night leaves the later
    N.log_night(log, day, [])
    assert held() == [("29", again.ticker, -0.3), ("30", first.ticker, first.move_5d)]
    with log.open("a") as f:
        f.write('{"logged": "2026-10-2\n')                    # half a line of a run that died
    N.log_night(log, date(2026, 10, 31), [])
    assert log.read_text().count("\n") == 3 and '{"logged": "2026-10-2\n' in log.read_text()


def test_a_trial_of_a_few_names_leaves_the_nights_files_alone(tmp_path, monkeypatch):
    monkeypatch.setattr(N, "scan", lambda asof, limit=None: ([], {"names": 9, "no_prices": 0, "too_small": 0, "short": 0,
                                                                "gone": [], "days": {"2026-12-22": 9}, "behind": 0}))
    code, page = N.run_newsdrop(asof=date(2026, 12, 22), limit=9, out_dir=tmp_path / "a", reports_dir=tmp_path / "b")
    assert code == 0 and "9 namn lästa" in page and not list(tmp_path.iterdir())


# --- the figures themselves (planted faults, 2026-12-23: 26 of 90 went unseen) ----

def test_the_five_day_move_is_from_the_close_five_sessions_before():
    stock = _frame([50.0] * 60 + [100, 90, 95, 97, 99, 88, 80.0])
    index = _frame([10.0] * 60 + [200, 210, 205, 208, 206, 202, 204.0])["Close"]
    day, r5, r1, _ = N.moves(stock, index, date(2027, 1, 1))
    assert day == stock.index[-1].date()
    assert r5 == pytest.approx((80 / 90 - 1) - (204 / 210 - 1)) and r1 == pytest.approx((80 / 88 - 1) - (204 / 202 - 1))
    # read for an earlier day, later closes are not known
    day, r5, _, _ = N.moves(stock, index, stock.index[-2].date())
    assert day == stock.index[-2].date() and r5 == pytest.approx((88 / 100 - 1) - (202 / 200 - 1))


def test_a_split_is_named_through_the_five_days_and_not_after():
    f = _frame([100.0] * 20)
    for back, named in ((1, True), (6, True), (7, False)):
        f["Stock Splits"] = 0.0
        f.iloc[-back, f.columns.get_loc("Stock Splits")] = 3.0
        assert bool(N.series_note(f, f.index[-1].date())) == named, back


def test_the_next_report_is_the_vendors_first_date_within_ten_days(monkeypatch):
    class Ticker:
        def __init__(self, t): self.calendar = CAL[t]
    CAL = {"A": {"Earnings Date": [date(2026, 12, 29)]}, "B": {"Earnings Date": [date(2027, 1, 20)]}, "C": {},
           "D": {"Earnings Date": [date(2026, 12, 21), date(2026, 12, 30)]}, "E": None}
    monkeypatch.setattr("yfinance.Ticker", Ticker)
    assert {t: N.next_report(t, date(2026, 12, 22)) for t in CAL} == {
        "A": "2026-12-29", "B": "", "C": "", "D": "2026-12-30", "E": ""}


def _answers(monkeypatch, pages):
    asked = []

    def get(url):
        asked.append(url)
        return next(v for k, v in pages.items() if k in url)
    monkeypatch.setattr(N, "_sec_get", get)
    return asked


def test_what_was_filed_after_four_in_new_york_is_the_next_days(monkeypatch):
    rows = [("8-K", "2026-12-21", "2026-12-21T21:05:00.000Z", "2.02,9.01"),      # 16:05: tomorrow's news
            ("8-K", "2026-12-21", "2026-12-21T20:55:00.000Z", None),              # 15:55
            ("4", "2026-12-21", "2026-12-21T15:00:00.000Z", ""),                  # an insider's, not the company's
            ("10-Q", "2026-12-18", "not a time", ""),
            ("8-K", "2026-12-17", "2026-12-17T15:00:00.000Z", "8.01"),            # the day before the window
            ("8-K", "2026-12-22", "2026-12-22T22:00:00.000Z", "7.01")]            # after it
    recent = dict(zip(("form", "filingDate", "acceptanceDateTime", "items"), map(list, zip(*rows))))
    recent["accessionNumber"] = [f"0-0-{i}" for i in range(len(rows))]
    _answers(monkeypatch, {"submissions": json.dumps({"filings": {"recent": recent}}).encode()})
    assert N.sec_filings(1, date(2026, 12, 17), date(2026, 12, 22)) == [
        ("2026-12-22", "8-K", "2.02,9.01"), ("2026-12-21", "8-K", ""), ("2026-12-18", "10-Q", "")]


def test_an_answer_is_unpacked_only_where_it_is_packed(monkeypatch):
    import gzip
    import io
    monkeypatch.setattr(N.time, "sleep", lambda s: None)
    monkeypatch.setenv("VSS_SEC_CONTACT", "someone@example.com")
    for packed in (True, False):
        class Answer(io.BytesIO):
            headers = {"Content-Encoding": "gzip"} if packed else {}
        monkeypatch.setattr(N.urllib.request, "urlopen", lambda req, timeout: Answer(gzip.compress(b"x") if packed else b"x"))
        assert N._sec_get("https://www.sec.gov/x") == b"x"


def test_the_companys_figures_are_fetched_once_a_day(monkeypatch, tmp_path):
    import os
    monkeypatch.setattr(N, "FACTS_DIR", tmp_path)
    asked = _answers(monkeypatch, {"companyfacts": b'{"facts": {}}', "submissions": b'{"sic": "3570"}'})
    count = lambda: sum("companyfacts" in u for u in asked)
    assert N.company_facts(7) == ({"facts": {}}, 3570) and count() == 1
    N.company_facts(7)
    assert count() == 1
    kept = next(tmp_path.iterdir())
    os.utime(kept, (kept.stat().st_mtime - 86400,) * 2)
    N.company_facts(7)
    assert count() == 2
    _answers(monkeypatch, {"submissions": b'{"sic": ""}'})
    assert N.company_facts(7)[1] is None


def test_the_machines_value_carries_its_failures_and_asks_for_splits_only_over_the_price(monkeypatch):
    from tools.backtest import method as ME
    row = {"status": "ok", "fv_base": 50.0, "fv_bear": 30.0, "fcf_years": [{"year": 2025}], "shares_filed": "2026-10-30",
           "kills": [{"rule": "4.2.3", "state": "FAIL"}, {"rule": "4.2.7", "state": "PASS"}], "notes": None}
    monkeypatch.setattr(N, "company_facts", lambda cik: ({}, 3570))
    monkeypatch.setattr(ME, "evaluate", lambda *a, **k: dict(row))
    monkeypatch.setattr(ME, "with_price", lambda r, price, x: r)
    monkeypatch.setattr(ME, "year_end_of", lambda facts, year: None)
    asked = []
    monkeypatch.setattr(N, "per_share_of_today", lambda *a: asked.append(a[2:4]))
    assert N.machine_value("X", 1, date(2026, 12, 22), 40.0)["kills"] == ["4.2.3"]
    assert asked == [(date(2026, 10, 30), date(2025, 12, 31))]
    N.machine_value("X", 1, date(2026, 12, 22), 60.0)
    row["fv_base"] = None
    N.machine_value("X", 1, date(2026, 12, 22), 40.0)
    row |= {"fv_base": 50.0, "status": "no net debt"}
    N.machine_value("X", 1, date(2026, 12, 22), 40.0)
    assert len(asked) == 1


def test_a_fall_with_a_split_or_a_report_near_is_put_in_its_own_drawer(monkeypatch):
    days = pd.bdate_range(end="2026-12-22", periods=70)

    def frame(last, split=0.0):
        return pd.DataFrame({"Close": [100.0] * 69 + [last], "Volume": [1e8] * 70, "Stock Splits": [0.0] * 69 + [split]}, index=days)
    prices = {"^SP500TR": frame(100.0), "DIVIDED": frame(80.0, 1.2), "REPORTED": frame(80.0, 1.2), "SOON": frame(80.0),
              "QUIET": frame(80.0), "ROSE": frame(120.0)}
    monkeypatch.setattr(N, "universe", lambda: [(t, t, "US", "^SP500TR") for t in prices if t[0] != "^"])
    monkeypatch.setattr(N, "_history", prices.get)
    monkeypatch.setattr(N, "_classify", lambda flags: [setattr(f, "mclass", "B-report" if f.ticker == "REPORTED" else "no-news")
                                                       for f in flags])
    monkeypatch.setattr(N, "next_report", lambda t, d: "" if t == "QUIET" else "2026-12-30")
    monkeypatch.setattr(N, "deepen", lambda flags: None)
    flags, _ = N.scan(date(2026, 12, 22))
    assert {f.ticker: (f.kind, f.mclass) for f in flags} == {
        "DIVIDED": ("drop", "series"), "REPORTED": ("drop", "B-report"), "SOON": ("drop", "B-pre-report"),
        "QUIET": ("drop", "no-news"), "ROSE": ("rise", "no-news")}
    page = N.render(date(2026, 12, 22), flags, {"names": 5, "no_prices": 0, "short": 0, "too_small": 0, "behind": 0})
    fell, early = page.index("### Fall"), page.index("### Tidig flagga")
    rose = page.index("### Uppgång")
    assert fell < page.index("| SOON |") < early < rose < page.index("| ROSE |")


def test_the_machine_values_sec_filers_and_the_press_is_asked_in_the_markets_language(monkeypatch):
    from vss import headlines as H
    asked = []
    monkeypatch.setattr(H, "search", lambda q, nordic, until: asked.append(nordic) or [])
    monkeypatch.setattr(N, "sec_ciks", lambda: {"BRK.B": 7, "NOCIK": None})
    monkeypatch.setattr(N, "machine_value", lambda t, cik, day, price: {"status": "ok", "fv_base": 200.0, "cik": cik})
    flags = [_flag("drop", "no-news", ticker=t) for t in ("BRK-B", "NOCIK", "SKA-B.ST")]
    flags[2].market = "Stockholm"
    N.deepen(flags)
    assert asked == [False, False, True] and flags[0].machine["cik"] == 7
    assert flags[1].machine["status"] == "not in SEC's ticker list" and "strike by hand" in flags[2].machine["status"]


def test_our_value_is_not_one_we_have_voided(monkeypatch):
    from vss import queue as Q
    rows = [Q.Row(ticker=t, kind="strike", ccy="USD", base=10.0, void=void, status=status, source="")
            for t, void, status in (("OURS", None, "HELD"), ("VOID", "a wrong share count", "HELD"), ("LOOSE", None, None))]
    monkeypatch.setattr(Q, "load_queue", lambda: rows)
    assert N.our_value("OURS") == (10.0, "strike", "HELD") and N.our_value("VOID") is None
    assert N.our_value("LOOSE") == (10.0, "strike", "")


def test_the_warning_of_old_prices_says_the_day_those_prices_are_from():
    counts = {"names": 829, "no_prices": 0, "gone": [], "behind": 200, "behind_to": "2026-12-18",
              "days": {"2026-12-23": 629, "2026-12-18": 200}}
    assert "för 200 av 829 bolag: de slutar 2026-12-18 eller tidigare" in N.too_few_read(counts)


def test_the_page_does_not_shout_under_the_buy_line_over_our_own_value(monkeypatch):
    """PulteGroup 2026-12-22: machine 178.09, our own 77.00, at 112.00."""
    ours = {"OVER": (77.0, "rough", "DROPPED"), "UNDER": (153.65, "strike", "PIPELINE")}
    monkeypatch.setattr(N, "our_value", ours.get)
    flags = [_flag("drop", "no-news", t, v) for t, v in (
        ("OVER", "under-buy-line"), ("UNDER", "under-buy-line"), ("NONE", "under-buy-line"), ("OVER", "no-fv"), ("OVER", "over-fv"))]
    for f in flags:
        f.close, f.machine = 112.0, {"fv_base": 178.09, "fv_bear": 142.14, "g_base": 0.04, "growth_source": "E144", "kills": []}
    assert [N.verdict_words(f) for f in flags] == [
        "över VÅR base (bara maskinen: under köpgräns (0,80 × fv))", "UNDER KÖPGRÄNS (0,80 × fv)", "UNDER KÖPGRÄNS (0,80 × fv)",
        "över VÅR base", N.VERDICT_WORDS.get("over-fv", "over-fv")]
    page = "\n".join(N.today(flags[:1]) + N.deep_lines(flags[0]))
    assert "UNDER KÖPGRÄNS" not in page and page.count("över VÅR base") == 2 and "VÅR base 77.00" in page
