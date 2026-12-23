"""A value per share of its day and a price per share of today (vss/splits.py)."""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest
import yaml

from vss import newsdrop as N
from vss import queue as Q
from vss import splits as SP


def _frame(*splits, days=("2026-12-01", "2026-12-15", "2026-12-22")):
    ratio = {d: 0.0 for d in days} | dict(splits)
    index = pd.DatetimeIndex(sorted(ratio))
    return pd.DataFrame({"Close": [50.0] * len(index), "Stock Splits": [ratio[str(d.date())] for d in index]}, index=index)


def test_only_what_came_after_the_value_and_moves_a_line():
    f = _frame(("2026-12-01", 2.0), ("2026-12-15", 3.0), ("2026-12-22", 1.01))
    assert SP.in_frame(f, date(2026, 12, 1)) == ((date(2026, 12, 15), 3.0),)       # the day itself is the value's
    assert SP.in_frame(f, date(2026, 11, 1)) == ((date(2026, 12, 1), 2.0), (date(2026, 12, 15), 3.0))
    assert SP.in_frame(None, date.min) == () == SP.in_frame(f[["Close"]], date.min)
    assert SP.factor(SP.in_frame(f, date.min)) == 6.0
    assert SP.words([(date(2026, 9, 3), 2.0), (date(2026, 9, 25), 0.1)]) == "2:1 on 2026-09-03, 1:10 on 2026-09-25"
    assert "avknoppning" in SP.words([(date(2026, 10, 1), 1.061)], swedish=True)


def test_a_spin_off_is_written_as_a_split_and_is_not_one():
    """Every ratio Yahoo gave for 2,075 names from June to December 2026."""
    divided = (1.1, 2.0, 4.0, 1 / 3, 0.1, 10.0, 3.0, 8.0, 1.5, 1.25, 2.5, 1.75, 5 / 3, 0.4)
    left = (6.665, 1.241, 1.118, 1.243, 1.057, 1.061, 0.9535, 0.75, 0.96, 8 / 9, 2.443, 0.0, -1.0)
    assert all(SP.is_division(k) for k in divided) and not any(SP.is_division(k) for k in left)
    assert SP.words([(date(2026, 6, 8), 1.1), (date(2026, 6, 24), 1 / 3)]) == "11:10 on 2026-06-08, 1:3 on 2026-06-24"
    assert SP.words([(date(2026, 6, 8), k) for k in (2.5, 0.4)]) == "5:2 on 2026-06-08, 2:5 on 2026-06-08"


def _night(tmp_path, asof, price, split=(), **row):
    entry = {"ticker": "AAA", "kind": "strike", "ccy": "USD", "base": 100.0, "bear": 70.0, "status": "WATCH-PRICED",
             "tier": 2, "source": "reference/AAA-STRIKE-2026-11-17.md"} | row
    path = tmp_path / "queue.yaml"
    path.write_text(yaml.safe_dump({"names": [entry]}))
    asked, sent = [], []

    def splits(ticker, day):
        asked.append(day)
        return split
    seen, text, _ = Q.run_queue(asof=asof, queue_path=path, state_path=tmp_path / "s.json", report_dir=tmp_path,
                                price=lambda t: (asof.isoformat(), price), reports=lambda *a: [], headlines=None,
                                voids={}, splits=splits, poster=lambda lines, title=None: sent.extend(lines) or "sent")
    return seen[0], text, sent, asked


def test_a_divided_share_is_no_bargain_and_the_reader_is_told_so(tmp_path):
    """120 against a base of 100 is 60 the day after a 2:1 split. Before
    2026-12-23 the phone would have read UNDER MBP."""
    two = ((date(2026, 12, 22), 2.0),)
    s, _, sent, asked = _night(tmp_path, date(2026, 12, 21), 120.0)
    assert s.zone == "above" and sent == [] and asked == [date(2026, 11, 17)]
    s, text, sent, _ = _night(tmp_path, date(2026, 12, 22), 60.0, two)
    assert s.zone == "split" and len(sent) == 1
    assert sent[0].startswith("AKTIEN DELAD AAA: 2:1 den 2026-12-22, efter värdet av 2026-11-17. Base 100.00 är per "
                              "gammal aktie, 50.00 per ny")
    assert "UNDER MBP AAA" not in text and "TITTA AAA" not in text and "AKTIEN DELAD AAA" in text
    assert _night(tmp_path, date(2026, 12, 23), 40.0, two)[2] == []              # said, and said again in a week
    assert len(_night(tmp_path, date(2026, 12, 29), 40.0, two)[2]) == 1
    # valued again per share of today: the lines are back
    s, _, sent, asked = _night(tmp_path, date(2026, 12, 30), 30.0, base=50.0, bear=35.0,
                               source="reference/AAA-STRIKE-2026-12-29.md")
    assert asked == [date(2026, 12, 29)] and s.zone == "buy" and sent[0].startswith("UNDER MBP AAA")


DAY = date(2026, 12, 22)
HELD = {"status": "HELD", "bull": 150.0, "sell_at": [{"price": 120.0, "action": "sälj hälften"}]}


@pytest.mark.parametrize("ratio,price,zone,said", [
    (1.057, 140.0, "sell:120", "SÄLJ AAA 140.00 >= 120: sälj hälften"),          # over it, whatever left
    (1.05, 118.0, "sell:120", "SÄLJ AAA 118.00 (123.90 per gammal aktie) >= 120"),
    (2.0, 65.0, "sell:120", "SÄLJ AAA 65.00 (130.00 per gammal aktie) >= 120"),
    (2.0, 80.0, "sell:bull", "SÄLJ AAA 80.00 (160.00 per gammal aktie) >= bull"),
    (2.0, 55.0, "split", None), (1.057, 119.0, "split", None),
    (0.1, 900.0, "split", None), (0.1, 1250.0, "sell:120", "SÄLJ AAA 1,250.00 (125.00 per gammal aktie) >= 120"),
    (0.9535, 140.0, "split", None)])                                             # no ratio explains it: nothing is certain
def test_a_held_name_is_sold_on_its_level_in_the_share_the_level_is_of(tmp_path, ratio, price, zone, said):
    s, _, sent, _ = _night(tmp_path, DAY, price, ((DAY, ratio),), **HELD)
    assert s.zone == zone and any(x.startswith("AKTIEN DELAD AAA") for x in sent)
    sold = [x for x in sent if x.startswith("SÄLJ")]
    assert len(sold) == (said is not None) and (said is None or sold[0].startswith(said))


def test_a_division_and_a_spin_off_together_still_sell_on_the_division(tmp_path):
    """The spin-off's odd ratio threw the real 2:1 away with it, and a share
    worth at least 130 old ones' money at 65 said nothing of its level at 120."""
    s, _, sent, _ = _night(tmp_path, DAY, 65.0, ((DAY, 2.0), (DAY, 1.057)), **HELD)
    assert s.zone == "sell:120" and any(x.startswith("SÄLJ AAA 65.00 (130.00 per gammal aktie) >= 120") for x in sent)


def test_a_spin_off_gives_no_value_per_new_share(tmp_path):
    s, _, sent, _ = _night(tmp_path, DAY, 90.0, ((DAY, 1.061),))
    assert s.zone == "split" and "avknoppning" in sent[0] and "per ny" not in sent[0]


def test_the_day_of_a_value_is_the_newest_its_source_names_or_the_machines_own():
    row = Q.Row(ticker="A", kind="machine", ccy="USD", base=1.0, source="reports/NEWSDROP-2026-11-03.md (Q3, 2026-11-11)")
    assert Q.value_day(row) == date(2026, 11, 11)
    assert Q.value_day(row, {"on": "2026-12-21"}) == date(2026, 12, 21)
    row.source = "by hand"
    assert Q.value_day(row) is None
    assert all(Q.value_day(r) for r in Q.load_queue()), "a row whose source names no day cannot be held against a split"


FACTS = {"facts": {"dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": [
    {"filed": "2026-10-28", "val": 1}, {"filed": "2027-01-30", "val": 2}]}}},
    "us-gaap": {"WeightedAverageNumberOfDilutedSharesOutstanding": {"units": {"shares": [
        {"filed": "2026-10-28", "end": "2026-09-30", "val": 1}]}}}}}


def test_the_count_is_of_the_day_it_was_filed_not_of_the_quarters_end():
    """A split between the two is in the average already: a filer restates it."""
    assert N.counted_on(FACTS, "2026-09-30", date(2026, 12, 22)) == date(2026, 10, 28)
    assert N.counted_on({}, "2026-09-30", date(2026, 12, 22)) == date(2026, 9, 30)


@pytest.mark.parametrize("split,base,status,note", [
    ((), 100.0, "ok", None), (((date(2026, 10, 15), 2.0),), 100.0, "ok", None),
    (((date(2026, 11, 20), 2.0),), 50.0, "ok", "2:1 on 2026-11-20"),
    (((date(2026, 12, 30), 2.0),), 100.0, "ok", None),
    (((date(2026, 11, 20), 1.057),), 100.0, "ok", "about 5% by the price, left after the accounts of 2025-12-31"),
    (((date(2026, 2, 1), 1.241),), 100.0, "part of the company left after the accounts of 2025-12-31", None),
    (((date(2026, 2, 1), 0.9535),), 100.0, "part of the company left", None),
    (((date(2025, 11, 1), 1.241),), 100.0, "ok", None)])
def test_the_machines_value_is_put_per_share_of_today(monkeypatch, split, base, status, note):
    monkeypatch.setattr(SP, "recent", lambda t: split)
    m = {"status": "ok", "fv_base": 100.0, "fv_bear": 60.0, "fv_over_price": 2.0, "notes": ["x"]}
    N.per_share_of_today("AAA", m, date(2026, 10, 28), date(2025, 12, 31), date(2026, 12, 22))
    assert m["fv_base"] == base and m["fv_bear"] == base * 0.6 and m["fv_over_price"] == base / 50
    assert m["status"].startswith(status) and (note is None or note in m["notes"][-1])


def test_a_split_that_could_not_be_looked_for_is_said(monkeypatch):
    monkeypatch.setattr(SP, "recent", lambda t: (_ for _ in ()).throw(OSError("down")))
    m = {"status": "ok", "fv_base": 100.0, "fv_bear": 60.0, "notes": []}
    N.per_share_of_today("AAA", m, date(2026, 10, 28), date(2025, 12, 31), date(2026, 12, 22))
    assert m["fv_base"] == 100.0 and "could not be looked for" in m["notes"][0]
