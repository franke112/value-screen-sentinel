"""HANDOFF C1: vss/sec_pit.py -- the clip (moved from the backtest) and the
screener's SEC shadow. Synthetic companyfacts only."""
from __future__ import annotations

import json
from datetime import date

import pytest

from vss import ranking as R
from vss import sec_pit as SP
from vss.fundamentals import STATUS_OK, SeriesPoint, TickerFundamentals


def _d(start, end, val, filed, form="10-K", fp="FY"):
    return {"start": start, "end": end, "val": val, "filed": filed, "form": form, "fp": fp,
            "accn": f"acc-{filed}", "frame": "CY2025"}


def _i(end, val, filed, form="10-K"):
    return {"end": end, "val": val, "filed": filed, "form": form, "fp": "FY", "accn": f"acc-{filed}"}


FACTS = {"facts": {"us-gaap": {
    "OperatingIncomeLoss": {"units": {"USD": [
        _d("2024-01-01", "2024-12-31", 90.0, "2025-02-10"),
        _d("2025-01-01", "2025-12-31", 100.0, "2026-02-10"),
        # restated in a filing AFTER the replay date
        _d("2025-01-01", "2025-12-31", 80.0, "2026-09-01")]}},
    "Revenues": {"units": {"USD": [_d("2025-01-01", "2025-12-31", 1000.0, "2026-02-10")]}},
    "Assets": {"units": {"USD": [_i("2025-12-31", 2000.0, "2026-02-10")]}},
}}}


def test_the_backtest_reads_the_same_clip():
    from tools.backtest import pit
    assert pit.clip is SP.clip and pit.visible is SP.visible


def test_a_restatement_filed_after_asof_is_not_seen():
    cut = SP.clip(FACTS, date(2026, 3, 1), policy="latest")
    vals = [e["val"] for e in cut["facts"]["us-gaap"]["OperatingIncomeLoss"]["units"]["USD"]]
    assert 80.0 not in vals and "frame" not in cut["facts"]["us-gaap"]["Revenues"]["units"]["USD"][0]
    rec = SP.sec_record(FACTS, ticker="EXM", as_of=date(2026, 3, 1))
    ebit = [p for p in rec.series if p.line == SP.EBIT_LINE and p.period_end == date(2025, 12, 31)]
    assert [p.value for p in ebit] == [100.0] and ebit[0].period_months == 12
    later = SP.sec_record(FACTS, ticker="EXM", as_of=date(2026, 10, 1))
    assert [p.value for p in later.series if p.line == SP.EBIT_LINE
            and p.period_end == date(2025, 12, 31)] == [80.0]


def _vendor(ebit, assets=2000.0):
    return TickerFundamentals(
        ticker="EXM", status=STATUS_OK, attempts=1, requests=1,
        series=(SeriesPoint("EXM", SP.EBIT_LINE, date(2025, 12, 31), ebit, "income", 12),
                SeriesPoint("EXM", SP.REVENUE_LINE, date(2025, 12, 31), 1000.0, "income", 12),
                SeriesPoint("EXM", SP.ASSETS_LINE, date(2025, 12, 31), assets, "balance", None)))


def test_the_check_cell():
    sec = R.extract_inputs("EXM", SP.sec_record(FACTS, ticker="EXM", as_of=date(2026, 3, 1),
                                                like=_vendor(100.0)))
    same = R.extract_inputs("EXM", _vendor(100.0))
    assert SP.check(same, sec, _vendor(100.0)) == "ebit: agree; assets: agree"
    off = R.extract_inputs("EXM", _vendor(120.0))
    assert "ebit: vendor 120 vs SEC 100 (20.0%)" in SP.check(off, sec, _vendor(120.0))


def test_the_cache_is_used_within_the_day(tmp_path):
    calls = []

    def fetch(cik):
        calls.append(cik)
        return FACTS
    SP.cached_facts(123, cache=tmp_path, fetch=fetch)
    SP.cached_facts(123, cache=tmp_path, fetch=fetch)
    assert calls == [123] and (tmp_path / "123.json.gz").exists()


def test_the_cache_is_packed_and_an_old_unpacked_file_gives_way(tmp_path):
    """716 filers at 4 MB each stood unpacked at 2.8 GB on a disk that was
    98 % full on 2026-12-22; packed they are a sixteenth."""
    import gzip
    import os
    facts = {"facts": {"us-gaap": {"Assets": {"units": {"USD": [{"val": i} for i in range(400)]}}}}}
    old = tmp_path / "123.json"
    old.write_text('{"facts": {}}')
    os.utime(old, (0, 0))
    calls = []
    assert SP.cached_facts(123, cache=tmp_path, fetch=lambda c: calls.append(c) or facts) == facts
    assert not old.exists() and [f.name for f in tmp_path.iterdir()] == ["123.json.gz"]
    assert json.loads(gzip.decompress((tmp_path / "123.json.gz").read_bytes())) == facts
    assert SP.cached_facts(123, cache=tmp_path, fetch=lambda c: calls.append(c) or {}) == facts
    assert calls == [123]


def test_todays_unpacked_file_is_read_not_fetched_again(tmp_path):
    (tmp_path / "123.json").write_text('{"facts": {"a": 1}}')
    assert SP.cached_facts(123, cache=tmp_path, fetch=lambda c: pytest.fail("fetched")) == {"facts": {"a": 1}}


def test_a_cut_off_cache_file_is_fetched_again_not_read(tmp_path):
    whole = {"facts": {"a": 1}}
    SP.cached_facts(123, cache=tmp_path, fetch=lambda c: whole)
    p = tmp_path / "123.json.gz"
    p.write_bytes(p.read_bytes()[:-9])
    assert SP.cached_facts(123, cache=tmp_path, fetch=lambda c: whole) == whole
    assert SP.cached_facts(123, cache=tmp_path, fetch=lambda c: pytest.fail("not kept")) == whole


def test_a_write_that_dies_leaves_no_file_behind(tmp_path, monkeypatch):
    def full(*a, **k):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr("os.replace", full)
    with pytest.raises(OSError):
        SP.cached_facts(123, cache=tmp_path, fetch=lambda c: {"facts": {}})
    assert list(tmp_path.iterdir()) == []


def test_the_clip_leaves_the_filings_as_they_were_and_drops_the_hindsight_mark():
    """Only what is kept is copied (2026-12-23): the source must not be touched,
    and a change in the cut must not reach it."""
    import copy
    before = copy.deepcopy(FACTS)
    cut = SP.clip(FACTS, date(2026, 3, 1))
    rows = [e for tags in cut["facts"].values() for n in tags.values() for es in n["units"].values() for e in es]
    assert rows and not any("frame" in e for e in rows)
    for e in rows:
        e["val"] = -1
    assert FACTS == before


def test_the_growth_is_read_inside_one_report_when_the_first_filing_is_kept():
    """`clip` keeps the first filing of each year, so 2023 stands with the
    business that was sold and 2024 without it."""
    from tools.backtest import pit as P
    from vss import history as H
    row = lambda y, v, f: {"start": f"{y - 1}-12-31", "end": f"{y}-12-31", "val": v, "form": "10-K",  # noqa: E731
                           "fp": "FY", "filed": f"{f + 1}-02-20", "accn": str(f)}
    facts = {"facts": {"us-gaap": {
        "NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": [row(y, 2e9, y) for y in (2022, 2023, 2024)]}},
        "Revenues": {"units": {"USD": [row(2022, 28e9, 2022), row(2023, 30e9, 2023), row(2022, 28e9, 2023),
                                       row(2024, 17.6e9, 2024), row(2023, 16.8e9, 2024)]}}}}}
    h = P.history_at(facts, date(2025, 6, 1), ticker="DLTR")
    assert h.series("revenue") == {2022: 28e9, 2023: 30e9, 2024: 17.6e9}
    assert {y: round(g, 3) for y, g in H.yearly_growth(h).items()} == {2023: 0.071, 2024: 0.048}
    # the day before the last report the seam does not exist
    assert not P.history_at(facts, date(2025, 2, 20), ticker="DLTR").series("revenue_year_before")
