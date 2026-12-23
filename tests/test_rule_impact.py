"""tools/rule_impact.py (review 2026-11-08 H1, E155): every name, both directions."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import rule_impact as RI  # noqa: E402


def test_the_diff_counts_both_directions_and_names_every_mover():
    before = {"A": {"base": 100.0, "tests": {"Q2": False}},
              "B": {"base": 50.0, "tests": {"Q2": True}},
              "C": {"base": 10.0, "tests": {"Q2": True}}}
    after = {"A": {"base": 100.0, "tests": {"Q2": True}},
             "B": {"base": 45.0, "tests": {"Q2": False}},
             "C": {"base": 10.000001, "tests": {"Q2": True}}}
    head, *lines = RI.diff(before, after)
    assert head == ("3 names: base 0 up, 1 down, 2 unchanged; "
                    "tests 1 newly passing, 1 newly failing")
    assert lines == ["- A: Q2 False -> True", "- B: base 50.00 -> 45.00 (-10.0%); Q2 True -> False"]


def test_a_new_strike_flag_is_switched_on_in_the_replay():
    import json
    from vss.runrecord import RunRecord
    raw = json.loads((Path(__file__).resolve().parents[1]
                      / "reference/run-records/CTSH-2026-10-28-organic.json").read_text())
    rec = RI.as_new_strike(RunRecord.from_dict(raw))
    assert rec.e140.e154 and rec.e140.e154_1
    assert abs(rec.strike() - 58.03) < 0.01


def test_a_value_that_would_be_struck_otherwise_today_is_said():
    """A replay reads the growth and the cycle off the record; a strike reads
    them off the history (2026-12-23: "41 unchanged" beside a bear 15 % lower)."""
    snap = {"A": {"bear": 40.0, "base": 100.0, "bull": 120.0,
                  "restruck": {"bear": 34.0, "base": 100.0, "bull": 120.0}},
            "B": {"bear": 1.0, "base": 2.0, "bull": 3.0, "restruck": {"bear": 1.0, "base": 2.0, "bull": 3.0}},
            "C": {"bear": 5.0, "base": 9.0, "bull": 9.0, "restruck": {"stops": "bear is not above zero"}}}
    assert RI.restrike_lines(snap) == [
        "3 recorded values: 1 would be struck the same today, 1 otherwise, 1 would stop",
        "- A: bear 40.00 -> 34.00", "- C: stops: bear is not above zero"]


def test_the_diff_sees_a_change_only_a_new_strike_sees():
    row = {"base": 100.0, "tests": {}}
    before = {"A": {**row, "restruck": {"base": 100.0}}, "B": {**row, "restruck": {"base": 1.0}}}
    after = {"A": {**row, "restruck": {"base": 90.0}}, "B": {**row, "restruck": {"stops": "no bear"}}}
    assert RI.diff(before, after)[1:] == ["- A: struck again: base 100.00 -> 90.00",
                                          "- B: struck again: stops: no bear"]
    assert RI.diff({"A": row}, {"A": {**row, "restruck": {"base": 90.0}}})[1:] == []     # an old snapshot


def test_a_strike_without_a_price_asks_nobody(monkeypatch):
    def asked(*a, **k):
        raise AssertionError("the close was asked for")
    monkeypatch.setattr(RI.ST, "settled_close", asked)
    again = RI.struck_again("GNTX")
    assert set(again) == {"bear", "base", "bull"} and again["base"] > 0
    assert "stops" in RI.struck_again("NOSUCH")


def test_the_newest_record_is_measured_not_the_one_the_document_names():
    """ACN's document of 27 October says 275.51; the record in force 240.32."""
    records = RI.latest_records()
    assert len(records) >= 40
    assert all(path == RI.ST.latest_record(ticker)[0] for ticker, path in records.items())
    assert "2026-10-27" not in records["ACN"].name
