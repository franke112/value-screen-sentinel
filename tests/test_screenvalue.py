"""The weekly screen's value pass (owner, 2026-11-15): every ranked SEC filer
valued by the machine, cheapest against its base first, and the names new
over the sift's bar since last week."""

from __future__ import annotations

from datetime import date

from vss import screenvalue as SV

AS_OF = date(2026, 11, 21)
CIKS = {"AAA": 1, "BBB": 2, "BRK.B": 3, "HUGE": 4, "ZERO": 5}


def ok(base, bear=None, **kw):
    return {"status": "ok", "fv_base": base, "fv_bear": bear if bear is not None else base / 2,
            "quality": {"Q1": True, "Q2": False, "Q3": True, "Q4": True},
            "kills": [], "cyclical": False, **kw}


def value(ticker, price=10.0, currency="USD", answer=None, raises=None):
    def valuer(t, cik, as_of, p):
        if raises:
            raise raises
        return answer
    return SV.value_one(ticker, price, currency, as_of=AS_OF, ciks=CIKS, valuer=valuer)


def test_the_bar_is_the_master_lists():
    from tools.master_list import BAR
    assert SV.BAR == BAR


def test_a_valued_name_carries_its_ratio_and_its_information():
    row = value("AAA", answer=ok(15.0, 9.0))
    assert row.valued and row.over_bar
    assert row.ratio == 1.5 and row.fv_bear == 9.0
    assert row.quality == "Q1✓ Q2✗ Q3✓ Q4✓"


def test_the_bar_is_inclusive_and_just_under_is_not_over():
    assert value("AAA", answer=ok(11.8)).over_bar
    under = value("AAA", answer=ok(11.79))
    assert under.valued and not under.over_bar


def test_a_name_outside_usd_or_sec_says_why():
    assert value("AYV.PA", currency="EUR").status.startswith("quoted in EUR")
    assert value("NOPE", answer=ok(20.0)).status == "not in SEC's ticker list"
    assert value("AAA", price=None).status == "no price"


def test_a_dashed_ticker_finds_its_dotted_cik():
    assert value("BRK-B", answer=ok(15.0)).valued


def test_a_machine_refusal_and_a_crash_are_reasons_not_raises():
    refused = value("AAA", answer={"status": "no FCF0: OCF and capex in []"})
    assert not refused.valued and refused.status.startswith("no FCF0")
    crashed = value("AAA", raises=ValueError("bad tag"))
    assert not crashed.valued and "ValueError: bad tag" in crashed.status


def test_a_base_far_over_the_price_goes_to_a_hand_reading():
    row = value("HUGE", answer=ok(50.0))
    assert row.ratio == 5.0 and not row.valued
    assert "read the series and the share count" in row.status


def test_a_negative_base_is_not_valued():
    row = value("ZERO", answer=ok(-3.0))
    assert not row.valued and "not above zero" in row.status


def test_kills_and_cyclicals_are_carried_into_the_line():
    row = value("AAA", answer=ok(15.0, kills=["4.2.3"], cyclical=True))
    line = SV._row_line(1, row, {})
    assert "4.2 kill: 4.2.3" in line and "E143" in line


def test_ordered_is_cheapest_first_and_only_the_valued():
    rows = [SV.Valued("B", 10, "USD", 12, 6, 1.2), SV.Valued("A", 10, "USD", 15, 7, 1.5),
            SV.Valued("C", status="not in SEC's ticker list")]
    assert [r.ticker for r in SV.ordered(rows)] == ["A", "B"]


def test_the_file_round_trips(tmp_path):
    rows = [value("AAA", answer=ok(15.0, cyclical=True)), value("AYV.PA", currency="EUR")]
    path = SV.write_values(tmp_path, AS_OF, rows)
    assert path == tmp_path / AS_OF.isoformat() / SV.VALUES_FILE
    assert SV.read_values(path) == rows


def test_last_week_is_strictly_earlier(tmp_path):
    SV.write_values(tmp_path, date(2026, 11, 14), [SV.Valued("OLD", 10, "USD", 13, 6, 1.3)])
    SV.write_values(tmp_path, AS_OF, [SV.Valued("NOW", 10, "USD", 13, 6, 1.3)])
    (tmp_path / "2026-11-07").mkdir()            # a run dir with no value pass
    when, rows = SV.previous_values(tmp_path, AS_OF)
    assert when == "2026-11-14" and [r.ticker for r in rows] == ["OLD"]
    assert SV.previous_values(tmp_path, date(2026, 11, 14)) == (None, [])


def test_new_over_the_bar_leaves_out_what_was_over_it_already():
    before = [SV.Valued("KEPT", 10, "USD", 13, 6, 1.3), SV.Valued("ROSE", 10, "USD", 11, 5, 1.1)]
    now = [SV.Valued("KEPT", 10, "USD", 13, 6, 1.3), SV.Valued("ROSE", 10, "USD", 14, 7, 1.4),
           SV.Valued("FRESH", 10, "USD", 12, 6, 1.2)]
    assert [r.ticker for r in SV.new_over_bar(before, now)] == ["ROSE", "FRESH"]


def test_the_section_says_first_run_withheld_or_nothing_new():
    rows = [SV.Valued("A", 10, "USD", 15, 7, 1.5)]
    first = "\n".join(SV.render_section(rows, previous_as_of=None, newly=None))
    assert "First valued run" in first and "`A`" in first
    held = "\n".join(SV.render_section(rows, previous_as_of="2026-11-14", newly=None,
                                       withheld="3 ticker(s) were THROTTLED"))
    assert "Nothing compared with last week" in held and "NEW OVER" not in held
    quiet = "\n".join(SV.render_section(rows, previous_as_of="2026-11-14", newly=[]))
    assert "Nothing new over 1.18 since 2026-11-14" in quiet


def test_the_section_names_the_watchlist_status():
    rows = [SV.Valued("GNTX", 19.2, "USD", 27.08, 15.49, 27.08 / 19.2)]
    text = "\n".join(SV.render_section(rows, previous_as_of="2026-11-14", newly=rows,
                                       watchlist={"GNTX": "WATCH-PRICED"}))
    assert "[WATCH-PRICED on the watchlist]" in text
    assert "| `GNTX` | WATCH-PRICED |" in text


def test_the_message_lines():
    rows = [SV.Valued("A", 10, "USD", 15, 7, 1.5), SV.Valued("B", 10, "USD", 11, 5, 1.1)]
    assert SV.message_lines(rows, newly=[rows[0]]) == ["Valued 2; 1 over 1.18.",
                                                      "New over 1.18: A 1.50x"]
    assert SV.message_lines(rows, newly=[]) == ["Valued 2; 1 over 1.18.",
                                               "Nothing new over 1.18."]
    assert SV.message_lines(rows, newly=None)[1] == "First valued run. Over the bar: A 1.50x"
    assert SV.message_lines(rows, newly=None, withheld="short") == ["Valued 2; 1 over 1.18."]


def test_our_own_base_stands_beside_the_machines():
    """AOS 2026-11-14: the machine said 114.09 (1.78x), our strike 64.30."""
    rows = [SV.Valued("AOS", 64.24, "USD", 114.09, 75.09, 114.09 / 64.24)]
    text = "\n".join(SV.render_section(rows, previous_as_of=None, newly=None,
                                       watchlist={"AOS": "INTAKE"},
                                       ours={"AOS": (64.30, "strike")}))
    assert "64.30 (strike) = 1.00x" in text


def test_not_valued_reasons_group_without_the_names_own_figure():
    rows = [SV.Valued("A", status="machine base -1.85 is not above zero"),
            SV.Valued("B", status="machine base -41.79 is not above zero"),
            SV.Valued("C", status="no FCF0: OCF and capex in [2023, 2025, 2026]")]
    text = "\n".join(SV.render_section(rows, previous_as_of=None, newly=None))
    assert "- 2 -- machine base not above zero" in text
    assert "- 1 -- no FCF0" in text


def test_a_name_whose_debt_came_from_an_earlier_balance_sheet_says_so():
    """TMUS 2026-11-15: the 10-Qs tag the debt in T-Mobile's own elements."""
    note = ("balance sheet at 2025-12-31, the newest end that tags long-term debt "
            "(the filings after it state the debt in the filer's own elements)")
    row = value("AAA", answer=ok(15.0, notes=[note]))
    assert "debt read at 2025-12-31" in SV._row_line(1, row, {})
    assert "debt read at" not in SV._row_line(1, value("AAA", answer=ok(15.0)), {})


def test_an_unread_debt_is_a_reason_not_a_value():
    row = value("AAA", answer={"status": "debt UNREAD: interest paid 3,882m cannot be carried"})
    assert not row.valued
    assert SV._reason(row.status) == "debt UNREAD"


def test_a_bank_or_an_insurer_is_a_reason_not_a_value(monkeypatch):
    """ELV 2026-11-16: an insurer's investments read as net cash gave 1.25x;
    against its claims reserves it is about 0.93-1.17x."""
    from vss import newsdrop as ND
    assert ND.unreadable_kind("6324") == "insurer"
    assert ND.unreadable_kind(6022) == "bank"
    assert ND.unreadable_kind("6411") is None          # a broker holds no reserves
    assert ND.unreadable_kind(None) is None
    monkeypatch.setattr(ND, "company_facts", lambda cik: ({}, "6324"))
    m = ND.machine_value("ELV", 1156039, AS_OF, 429.67)
    assert m["status"].startswith("insurer: SIC 6324") and "fv_base" not in m
    row = SV.value_one("AAA", 10.0, "USD", as_of=AS_OF, ciks=CIKS,
                       valuer=lambda t, c, a, p: m)
    assert not row.valued and SV._reason(row.status) == "insurer"


def test_a_bear_at_or_below_zero_is_flagged_beside_the_ratio():
    """INGR led the review list on a bear of -12.62: S-B6 stops such a strike."""
    row = SV.Valued(ticker="INGR", price=84.42, currency="USD", fv_base=102.48, fv_bear=-12.62, ratio=1.21)
    assert "S-B6" in SV._row_line(1, row, {})
    row.fv_bear = 20.0
    assert "S-B6" not in SV._row_line(1, row, {})


def test_what_the_machine_says_against_its_own_figure_is_in_the_table():
    """Every reservation the engine writes has its words here, so a rewording
    there cannot silence the table (HOG: five notes, 509 characters)."""
    from pathlib import Path
    engine = " ".join((Path("tools/backtest/method.py").read_text() + Path("vss/newsdrop.py").read_text()).split())
    engine = engine.replace('" "', "").replace('" f"', "")
    for words, english, swedish in SV.RESERVATIONS:
        assert words in engine
        note = "x" * 400 + f"; it says that {words} here"
        row = value("AAA", answer=ok(15.0, notes=[note]))
        assert english in SV._row_line(1, row, {}) and row.notes == note
        assert SV.reservations([note], swedish=True) == [swedish]
    assert SV.reservations([f"balance sheet at 2025-12-31, {SV.DEBT_EARLIER}"], swedish=True)
    assert SV.reservations([]) == SV.reservations(None) == SV.reservations("") == []


def test_a_test_nobody_could_make_is_a_question_mark_not_a_failure():
    """DHI, 2026-12-22: Q1 rested on one year of ten and was printed as failed."""
    assert SV.quality_words({"Q1": None, "Q2": True, "Q3": False}) == "Q1? Q2✓ Q3✗"
    assert SV.quality_words(None) == "" == SV.quality_words({})


def _ranked(ticker, settled, quoted, currency="USD"):
    from types import SimpleNamespace as NS
    return NS(ticker=ticker, scored=NS(inputs=NS(settled_close=settled, fetch_day_price=quoted, quote_currency=currency)))


def test_the_price_is_the_settled_close_and_the_quote_only_where_there_is_none():
    """(Planted faults, 2026-12-23: a list priced at the day's quote went unseen.)"""
    from types import SimpleNamespace as NS
    ranking = NS(main=[_ranked("AAA", 10.0, 12.0), _ranked("BBB", None, 20.0), _ranked("ZERO", None, None)])
    seen = []
    got = SV.value_ranked(ranking, as_of=AS_OF, ciks=CIKS, valuer=lambda t, cik, day, p: seen.append((t, cik, day, p)) or ok(30.0))
    assert [(r.ticker, r.price, r.ratio) for r in got] == [("AAA", 10.0, 3.0), ("BBB", 20.0, 1.5), ("ZERO", None, None)]
    assert seen == [("AAA", 1, AS_OF, 10.0), ("BBB", 2, AS_OF, 20.0)]


def test_the_rows_are_numbered_through_and_each_name_stands_once():
    rows = [value("AAA", 10.0, answer=ok(20.0)), value("BBB", 10.0, answer=ok(9.0)), value("BRK.B", 10.0, answer=ok(8.0)),
            value("HUGE", 1.0, answer=ok(500.0)), value("ZERO", 10.0, answer=ok(-1.0)), value("NONE", 10.0), value("NIL", 10.0)]
    out = "\n".join(SV.render_section(rows, previous_as_of=None, newly=None))
    assert "| 1 | `AAA` |" in out and "| 2 | `BBB` |" in out and "| 3 | `BRK.B` |" in out
    assert "**3 valued by the machine**" in out and "4 not valued." in out
    assert "### Read by hand -- base over" in out and "(1)" in out and out.count("`HUGE`") == 1
    reasons = [l for l in out.splitlines() if l.startswith("- ") and " -- " in l]
    assert [int(l[2:].split(" -- ")[0]) for l in reasons] == [2, 1]              # the commonest reason first


def test_the_week_after_a_short_one_calls_nobody_new_who_was_only_missing(tmp_path):
    """2026-12-23: the Saturday after an incomplete one was compared with it."""
    over, under = (lambda t: SV.Valued(t, 10, "USD", 13, 6, 1.3)), (lambda t: SV.Valued(t, 10, "USD", 11, 5, 1.1))
    lost = value("LOST", answer=None)
    assert not lost.valued
    SV.write_values(tmp_path, date(2026, 10, 31), [over("OLDEST")])
    SV.write_values(tmp_path, date(2026, 11, 7), [over("GONE"), over("FELL"), over("LOST"), under("ROSE")])
    SV.write_values(tmp_path, date(2026, 11, 14), [under("FELL"), lost])           # GONE and ROSE throttled away
    now = [over(t) for t in ("GONE", "FELL", "LOST", "ROSE", "OLDEST")]
    new = lambda short: {r.ticker for r in SV.new_over_bar(SV.filled_back(tmp_path, AS_OF, lambda d: d in short)[1], now)}
    assert new(()) == {"GONE", "FELL", "LOST", "ROSE", "OLDEST"}                   # what it said before
    assert new(("2026-11-14",)) == {"FELL", "ROSE", "OLDEST"}                      # FELL was read under the bar, ROSE never over
    assert new(("2026-11-14", "2026-11-07")) == {"FELL", "ROSE"}                   # two short weeks: one further back
    assert SV.filled_back(tmp_path, AS_OF, lambda d: True)[0] == "2026-11-14"      # and it ends where the weeks do
    assert SV.filled_back(tmp_path, date(2026, 10, 1), lambda d: True) == (None, [], None)
    assert [SV.filled_back(tmp_path, AS_OF, lambda d: d in s)[2] for s in ((), ("2026-11-14",), ("2026-11-14", "2026-11-07", "2026-10-31"))] == [
        "2026-11-14", "2026-11-07", "2026-10-31"]                                  # the change since the OLDEST week read is named
