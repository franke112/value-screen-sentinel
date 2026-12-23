"""E93: the weekly screen's guard, its silences and its value pass.

The most important test in this file is the one that says a short run
compares NOTHING. A phantom "eight names new over the bar" from a throttled
fetch would cost the whole chain its credibility, and credibility is the only
thing a weekly pointer has. The value pass itself is tested in
tests/test_screenvalue.py.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pytest

from vss.refresh import RefreshError, assert_no_watchlist_write
from vss import screenvalue as SV
from vss.screenwatch import (COVERAGE_TOLERANCE, KEEP_SNAPSHOTS,
                             PROVENANCE_BACKFILL, PROVENANCE_SCHEDULED,
                             SECTION_RANKED, Coverage, assess_coverage,
                             baseline_is_genuine, positions, prune_snapshots,
                             ranked_count, ranking_rows, render_screen_report,
                             weekly_message)
from vss.store import persist_ranking, previous_ranking, read_ranking

RUN_TS = datetime(2026, 9, 5, 8, 0).astimezone()
AS_OF = date(2026, 9, 5)


def rows(order, *, section=SECTION_RANKED, unrankable=()):
    """A stored ranking: `order` is the tickers in position order."""
    out = [{"ticker": t, "position": i, "section": section,
            "combined": 30 + i, "quality_rank": i, "ey_rank": 30,
            "operating_profitability": 0.2, "earnings_yield": 0.09,
            "quality_state": "ok", "ranked_count": len(order)}
           for i, t in enumerate(order, start=1)]
    out += [{"ticker": t, "position": None, "section": "unrankable",
             "combined": None, "quality_rank": None, "ey_rank": None,
             "operating_profitability": None, "earnings_yield": None,
             "quality_state": "no data", "ranked_count": len(order)}
            for t in unrankable]
    return out


TOP12 = [f"T{i:02d}" for i in range(1, 13)]      # T01..T12
WIDE = [f"T{i:02d}" for i in range(1, 26)]       # T01..T25


# --- THE ONE THAT MATTERS: a short run reports and sends nothing -----------


def test_a_throttled_fetch_makes_the_run_incomplete():
    """The DIRECT signal: the endpoint told us outright we did not get it all."""
    coverage = assess_coverage(rows(WIDE), rows(WIDE), throttled=3)
    assert coverage.short
    assert "THROTTLED" in coverage.reason
    assert "nothing to do with the market" in coverage.reason


def test_a_coverage_shortfall_makes_the_run_incomplete():
    before = rows([f"T{i:03d}" for i in range(200)])
    after = rows([f"T{i:03d}" for i in range(150)])      # 50 names vanished
    coverage = assess_coverage(before, after)
    assert coverage.short
    assert "150" in coverage.reason and "200" in coverage.reason


def test_ordinary_attrition_does_not_silence_a_real_move():
    """Two names out of 200 is a delisting, not a broken fetch."""
    before = rows([f"T{i:03d}" for i in range(200)])
    after = rows([f"T{i:03d}" for i in range(198)])
    assert not assess_coverage(before, after).short


def test_an_incomplete_run_compares_nothing_and_sends_no_name(tmp_path):
    """E93: a throttled run names no name as new. A name missing last week
    and back this week would read as new -- a phantom."""
    before = rows([f"T{i:03d}" for i in range(200)])
    after = rows([f"X{i:03d}" for i in range(100)])
    coverage = assess_coverage(before, after, throttled=12)
    assert coverage.short

    report = render_screen_report(
        as_of=AS_OF, run_ts=RUN_TS, coverage=coverage,
        current=after, previous_as_of="2026-08-29")
    assert "RUN INCOMPLETE — NOTHING COMPARED" in report
    assert "credibility" in report
    assert "said only that the run was incomplete" in report

    title, lines = weekly_message(
        as_of=AS_OF, coverage=coverage, value_lines=["Valued 3; 1 over 1.18.",
                                                     "New over 1.18: BRO 1.40x"],
        basis_reasons=[], first_run=False, report=Path("r.md"))
    assert title.endswith(": INCOMPLETE")
    assert not any("BRO" in line for line in lines)


def test_the_first_run_is_not_short_it_simply_has_nothing_to_compare():
    coverage = assess_coverage([], rows(WIDE))
    assert not coverage.short


# --- the guard -------------------------------------------------------------


def test_the_watchlist_guard_stops_a_run_that_touched_it():
    with pytest.raises(RefreshError) as exc:
        assert_no_watchlist_write(b"tickers: []\n", b"tickers: [X]\n")
    assert "E92 VIOLATED" in str(exc.value)


def test_the_scheduled_unit_never_passes_write_pipeline():
    """E12: entering a name freezes Gate 1, and a clock may not do that."""
    unit = Path("deploy/vss-screen.service").read_text()
    exec_lines = [ln for ln in unit.splitlines() if ln.startswith("ExecStart=")]
    assert len(exec_lines) == 1
    assert "--weekly" in exec_lines[0]
    assert "--write-pipeline" not in exec_lines[0]
    # And config/ is not writable by the unit at all.
    rw = next(ln for ln in unit.splitlines() if ln.startswith("ReadWritePaths="))
    assert "/config" not in rw
    assert rw.endswith("/data %h/vss/reports")


def test_the_timer_fires_saturday_morning():
    timer = Path("deploy/vss-screen.timer").read_text()
    assert "OnCalendar=Sat *-*-* 08:00:00" in timer
    assert "Persistent=true" in timer


# --- storage and retention -------------------------------------------------


def test_a_ranking_round_trips_through_the_table(tmp_path):
    db = tmp_path / "vss.sqlite"
    persist_ranking(db, [dict(r, run_ts="t", as_of="2026-08-29",
                              snapshot_date="2026-08-28")
                         for r in rows(TOP12)])
    stored = read_ranking(db)
    assert [r["ticker"] for r in stored][:3] == ["T01", "T02", "T03"]
    assert ranked_count(stored) == 12


def test_previous_ranking_is_strictly_earlier(tmp_path):
    """So re-running a date never diffs a run against itself."""
    db = tmp_path / "vss.sqlite"
    persist_ranking(db, [dict(r, run_ts="a", as_of="2026-08-29") for r in rows(TOP12)])
    persist_ranking(db, [dict(r, run_ts="b", as_of="2026-09-05") for r in rows(TOP12)])
    assert previous_ranking(db, "2026-09-05")[0]["as_of"] == "2026-08-29"
    assert previous_ranking(db, "2026-08-29") == []


def test_pruning_keeps_the_last_four_and_touches_nothing_else(tmp_path):
    root = tmp_path / "screener_snapshots"
    for day in ("2026-08-01", "2026-08-08", "2026-08-15", "2026-08-22",
                "2026-08-29", "2026-09-05"):
        (root / day).mkdir(parents=True)
        (root / day / "snapshot.sqlite").write_text("x")
    (root / "notes.txt").write_text("not a snapshot")
    (root / "keep-me").mkdir()

    pruned = prune_snapshots(root, keep=KEEP_SNAPSHOTS)

    assert {p.name for p in pruned} == {"2026-08-01", "2026-08-08"}
    survivors = {p.name for p in root.iterdir()}
    assert "2026-09-05" in survivors and "2026-08-15" in survivors
    # Anything that is not a dated snapshot directory is left alone.
    assert "notes.txt" in survivors and "keep-me" in survivors


def test_a_dry_run_prune_deletes_nothing(tmp_path):
    root = tmp_path / "s"
    for day in ("2026-08-01", "2026-08-08", "2026-08-15", "2026-08-22",
                "2026-08-29"):
        (root / day).mkdir(parents=True)
    doomed = prune_snapshots(root, keep=4, dry_run=True)
    assert [p.name for p in doomed] == ["2026-08-01"]
    assert (root / "2026-08-01").exists()


# --- the report and the pointer -------------------------------------------


def test_the_report_states_the_ruling_in_its_own_words():
    report = render_screen_report(
        as_of=AS_OF, run_ts=RUN_TS, coverage=Coverage(False, "", 1, 1),
        current=rows(TOP12), previous_as_of="2026-08-29",
        value_section=["## CHEAPEST AGAINST THE MACHINE'S BASE -- 0 at or over 1.18"])
    assert "does not write `config/watchlist.yaml`" in report
    assert "freezes Gate 1" in report
    assert "no name was entered as PIPELINE" in report
    assert "CHEAPEST AGAINST THE MACHINE'S BASE" in report


def test_ranking_rows_number_positions_from_one():
    class S:
        def __init__(self, t):
            self.ticker, self.operating_profitability = t, 0.2
            self.earnings_yield, self.quality_state = 0.09, "ok"

    class R:
        def __init__(self, t, i):
            self.scored, self.quality_rank = S(t), i
            self.ey_rank, self.combined = 30, 30 + i

        @property
        def ticker(self):
            return self.scored.ticker

    class Result:
        main = [R("A", 1), R("B", 2)]
        yield_only: list = []
        unrankable: list = []
        stale: list = []

    out = ranking_rows(Result(), run_ts=RUN_TS, as_of=AS_OF,
                       snapshot_date=date(2026, 9, 4))
    assert [r["position"] for r in out] == [1, 2]
    assert out[0]["snapshot_date"] == "2026-09-04"
    assert all(r["section"] == SECTION_RANKED for r in out)


def test_the_weekly_run_isolates_runs_root(monkeypatch, tmp_path):
    """A caller that isolates the snapshot root must isolate the ranking
    output too.

    `rank()` writes `ranking.csv` under `runs_root`, which defaults to the
    real `data/screener_runs`. A smoke run on 2026-08-31 pointed at a scratch
    snapshot root but left runs_root alone and overwrote the real 2026-08-29
    ranking with its own six-ticker result. This pins the fix.
    """
    import vss.screen as screen_mod
    from vss import screenwatch

    seen = {}

    class Result:
        main = yield_only = unrankable = stale = []

    class Upstream:
        class upstream:
            snapshot_date = date(2026, 9, 4)

    class Ranked:
        result, report, upstream = Result(), "", Upstream()

    monkeypatch.setattr(screen_mod, "snapshot_only", lambda **kw: None)
    monkeypatch.setattr(screen_mod, "fetch_fundamentals",
                        lambda **kw: type("F", (), {"outcome": type(
                            "O", (), {"records": []})()})())

    def fake_rank(**kw):
        seen.update(kw)
        return Ranked()

    monkeypatch.setattr(screen_mod, "rank", fake_rank)

    screenwatch.run_weekly(
        as_of=AS_OF, now=RUN_TS, db_path=tmp_path / "db.sqlite",
        reports_dir=tmp_path / "reports", snapshot_root=tmp_path / "snaps",
        runs_root=tmp_path / "runs", notify=False,
        valuer=lambda *a: {}, ciks={})

    assert seen["runs_root"] == tmp_path / "runs"
    # the value pass writes beside the ranking, under the same root
    assert (tmp_path / "runs" / AS_OF.isoformat() / SV.VALUES_FILE).exists()
    assert "write_pipeline" not in seen        # E93: never passed
    assert seen["sec_shadow"] is True           # HANDOFF C1: the shadow runs weekly


def test_an_unrankable_name_stores_with_a_null_position(tmp_path):
    """The first cut of the schema had `position INTEGER NOT NULL` and the
    backfill died on it. A name without a position is the whole mechanism of
    E93's data event, so the column must accept one."""
    db = tmp_path / "vss.sqlite"
    persist_ranking(db, [dict(r, run_ts="t", as_of="2026-08-29")
                         for r in rows(["A", "B"], unrankable=["C"])])
    stored = read_ranking(db, "2026-08-29")
    assert len(stored) == 3
    null_row = next(r for r in stored if r["ticker"] == "C")
    assert null_row["position"] is None
    assert null_row["section"] == "unrankable"
    # And it sorts last, after the positioned rows.
    assert [r["ticker"] for r in stored] == ["A", "B", "C"]


def test_the_migration_makes_an_existing_not_null_column_nullable(tmp_path):
    """A database created by the first cut must survive the fix."""
    import sqlite3

    from vss.store import connect

    db = tmp_path / "old.sqlite"
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db)
    conn.executescript("""
        CREATE TABLE screen_rankings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_ts TEXT NOT NULL, as_of TEXT NOT NULL, snapshot_date TEXT,
            ticker TEXT NOT NULL, position INTEGER NOT NULL,
            section TEXT NOT NULL, combined INTEGER, quality_rank INTEGER,
            ey_rank INTEGER, operating_profitability REAL,
            earnings_yield REAL, quality_state TEXT, coverage_short INTEGER,
            ranked_count INTEGER, fx_source TEXT);
        INSERT INTO screen_rankings (run_ts, as_of, ticker, position, section)
        VALUES ('t', '2026-08-22', 'KEEP', 1, 'ranked');
    """)
    conn.commit()
    conn.close()

    connect(db).close()                      # runs the migration

    persist_ranking(db, [dict(r, run_ts="t", as_of="2026-08-29")
                         for r in rows(["A"], unrankable=["C"])])
    stored = read_ranking(db, "2026-08-29")
    assert any(r["position"] is None for r in stored)
    # The pre-existing row survived the rebuild.
    assert read_ranking(db, "2026-08-22")[0]["ticker"] == "KEEP"


# --- a diff is only notified when BOTH sides are genuine runs -------------


def scheduled(order, **kw):
    kw.setdefault("tiers", "A")
    return [dict(r, provenance=PROVENANCE_SCHEDULED, **kw) for r in rows(order)]


def backfilled(order, **kw):
    return [dict(r, provenance=PROVENANCE_BACKFILL, **kw) for r in rows(order)]


def test_a_scheduled_baseline_is_genuine():
    assert baseline_is_genuine(scheduled(TOP12))


def test_a_backfilled_baseline_is_not_genuine():
    assert not baseline_is_genuine(backfilled(TOP12))


def test_a_baseline_with_no_recorded_provenance_is_not_genuine():
    """NULL is read as 'cannot be vouched for', which is the safe direction:
    a baseline nobody can vouch for does not license a notification."""
    assert not baseline_is_genuine(rows(TOP12))          # no provenance key


def test_an_empty_baseline_is_not_genuine():
    assert not baseline_is_genuine([])


def fake_chain(monkeypatch, order, snapshot_date):
    """The weekly chain with every network leg replaced: each name priced at
    10 USD in the ranking's inputs, ranked in `order`."""
    import vss.screen as screen_mod

    class Inputs:
        settled_close, fetch_day_price, quote_currency = 10.0, 10.0, "USD"

    class S:
        def __init__(self, t):
            self.ticker, self.operating_profitability = t, 0.2
            self.earnings_yield, self.quality_state = 0.09, "ok"
            self.inputs = Inputs()

    class R:
        def __init__(self, t, i):
            self.scored, self.quality_rank, self.ey_rank = S(t), i, 30
            self.combined = 30 + i

        @property
        def ticker(self):
            return self.scored.ticker

    class Result:
        main = [R(t, i) for i, t in enumerate(order, start=1)]
        yield_only = unrankable = stale = []

    class Upstream:
        class upstream:
            pass
    Upstream.upstream.snapshot_date = snapshot_date

    class Ranked:
        result, report, upstream = Result(), "", Upstream()

    monkeypatch.setattr(screen_mod, "snapshot_only", lambda **kw: None)
    monkeypatch.setattr(screen_mod, "fetch_fundamentals",
                        lambda **kw: type("F", (), {"outcome": type(
                            "O", (), {"records": []})()})())
    monkeypatch.setattr(screen_mod, "rank", lambda **kw: Ranked())


def machine(bases):
    """A valuer: ticker -> machine base; every other name has none."""
    def valuer(ticker, cik, as_of, price):
        if ticker not in bases:
            return {"status": "no FCF0"}
        return {"status": "ok", "fv_base": bases[ticker], "fv_bear": bases[ticker] / 2,
                "quality": {"Q1": True, "Q2": True, "Q3": True, "Q4": False},
                "kills": [], "cyclical": False}
    return valuer


CIKS = {t: i for i, t in enumerate(WIDE, start=1)}


def test_the_first_run_against_a_regenerated_baseline_sends_no_pointer(
        monkeypatch, tmp_path):
    """The 2026-09-05 case, end to end: it reports and stores, and names no
    name, because its baseline was regenerated under later code."""
    from vss import screenwatch

    posted = []
    # run_weekly imports post_needs_owner from .refresh INSIDE the function,
    # so the name that actually gets called is vss.refresh's. Patching it on
    # screenwatch would never bind and the assertion below would be vacuous.
    monkeypatch.setattr("vss.refresh.post_needs_owner",
                        lambda *a, **k: posted.append(a) or "sent")

    db = tmp_path / "vss.sqlite"
    # A BACKFILLED baseline, exactly as 2026-08-29 sits on disk, and a value
    # pass beside it with T11 under the bar.
    persist_ranking(db, [dict(r, run_ts="t", as_of="2026-08-29")
                         for r in backfilled(TOP12)])
    SV.write_values(tmp_path / "runs", date(2026, 8, 29),
                    [SV.Valued("T11", 10.0, "USD", 11.0, 5.5, 1.1)])
    fake_chain(monkeypatch, TOP12, date(2026, 9, 4))

    run = screenwatch.run_weekly(
        as_of=date(2026, 9, 5), now=RUN_TS, db_path=db,
        reports_dir=tmp_path / "reports", snapshot_root=tmp_path / "snaps",
        runs_root=tmp_path / "runs", notify=True,
        valuer=machine({"T11": 15.0}), ciks=CIKS)

    # T11 IS over the bar and IS listed...
    assert "`T11`" in run.report
    # ...but it is not called new, and the pointer names no name. E116: the
    # status line still goes out.
    assert run.new_over_bar is None
    assert not run.genuine_baseline
    assert len(posted) == 1
    assert not any("T11" in line for line in posted[0][0])
    assert any("Comparison withheld" in line for line in posted[0][0])
    assert "SUPPRESSED" in run.notified
    assert "not produced by a scheduled run" in run.notified
    assert "NOT STRUCK THE SAME WAY" in run.report
    assert "carried only the run's status" in run.report
    assert "d171724" in run.report

    # And this run stores itself as SCHEDULED, so the NEXT one compares.
    stored = read_ranking(db, "2026-09-05")
    assert stored and all(r["provenance"] == PROVENANCE_SCHEDULED
                          for r in stored)
    assert baseline_is_genuine(stored)


# --- the comparison basis, generalised (owner, 2026-09-01) ---------------
#
# "Mark the ranking's provenance on a tier change so the next diff refuses to
# compare across it, rather than me remembering to treat one Saturday as a
# baseline. Same rule as the seeded-baseline case; make it general."


from vss import screenwatch  # noqa: E402  -- the module handle, beside the names


def test_two_runs_struck_the_same_way_are_comparable():
    assert screenwatch.basis_mismatches(scheduled(TOP12), scheduled(TOP12)) == []


def test_a_tier_change_refuses_the_comparison():
    """The 2026-09-05 widening. Nothing about GDDY changed when it went from
    #14 to #21 on 2026-08-31; the field it was placed in did."""
    before = scheduled(TOP12, tiers="A")
    after = scheduled(TOP12, tiers="A,B")
    reasons = screenwatch.basis_mismatches(before, after)
    assert len(reasons) == 1
    assert "the universe changed" in reasons[0]
    assert "`A`" in reasons[0] and "`A,B`" in reasons[0]
    assert "TIER CHANGE" in reasons[0]


def test_a_tier_set_the_baseline_never_recorded_refuses_too():
    """NULL is UNKNOWN, never 'the same as ours'. The safe direction."""
    before = [dict(r, tiers=None) for r in scheduled(TOP12)]
    reasons = screenwatch.basis_mismatches(before, scheduled(TOP12, tiers="A"))
    assert reasons and "unrecorded" in reasons[0]


def _tiny_result():
    class S:
        def __init__(self, t):
            self.ticker, self.operating_profitability = t, 0.2
            self.earnings_yield, self.quality_state = 0.09, "ok"

    class R:
        def __init__(self, t, i):
            self.scored, self.quality_rank = S(t), i
            self.ey_rank, self.combined = 30, 30 + i

        @property
        def ticker(self):
            return self.scored.ticker

    class Result:
        main = [R("A", 1), R("B", 2)]
        yield_only: list = []
        unrankable: list = []
        stale: list = []

    return Result()


def test_the_tier_order_is_not_a_tier_change():
    """`--tier B --tier A` and `--tier A --tier B` are the same run."""
    rows_ab = ranking_rows(_tiny_result(), run_ts=RUN_TS, as_of=AS_OF,
                           snapshot_date=None, tiers=("b", "A"))
    rows_ba = ranking_rows(_tiny_result(), run_ts=RUN_TS, as_of=AS_OF,
                           snapshot_date=None, tiers=("A", "B"))
    assert rows_ab[0]["tiers"] == "A,B" == rows_ba[0]["tiers"]
    assert screenwatch.basis_mismatches(rows_ab, rows_ba) == []


def test_a_run_that_records_no_tiers_writes_null_not_an_empty_string():
    out = ranking_rows(_tiny_result(), run_ts=RUN_TS, as_of=AS_OF,
                       snapshot_date=None)
    assert out[0]["tiers"] is None


def test_both_grounds_are_reported_together_not_one_at_a_time():
    before = backfilled(TOP12, tiers="A")
    after = scheduled(TOP12, tiers="A,B")
    reasons = screenwatch.basis_mismatches(before, after)
    assert len(reasons) == 2
    assert any("scheduled run" in r for r in reasons)
    assert any("universe changed" in r for r in reasons)


def test_the_rule_stops_applying_by_itself():
    """Two consecutive runs struck the same way, and it is silent again --
    with nobody having remembered to do anything."""
    week1 = scheduled(TOP12, tiers="A")            # the last tier-A Saturday
    week2 = scheduled(TOP12, tiers="A,B")          # the widening
    week3 = scheduled(TOP12, tiers="A,B")          # the one after it
    assert screenwatch.basis_mismatches(week1, week2)      # refused
    assert screenwatch.basis_mismatches(week2, week3) == []  # and done


def test_a_refused_comparison_still_reports_the_list():
    """The comparison is withheld; the reading is not. A number nobody may act
    on is still a number worth the owner's eye -- E93's own distinction."""
    report = screenwatch.render_screen_report(
        as_of=date(2026, 9, 5), run_ts=RUN_TS,
        coverage=Coverage(False, previous_ranked=12, current_ranked=12),
        current=scheduled(TOP12, tiers="A,B"),
        previous_as_of="2026-08-29", genuine_baseline=True,
        value_section=["| 1 | `T11` |"],
        basis_reasons=["the universe changed: the baseline was struck on "
                       "tiers `A` and this run on `A,B`"])
    assert "NOT STRUCK THE SAME WAY" in report
    assert "carried only the run's status" in report
    assert "nobody has to remember anything" in report
    assert "`T11`" in report
    # The regeneration paragraph belongs to the PROVENANCE clause and must
    # not print when a tier change is what fired.
    assert "d171724" not in report


def test_nothing_expires_on_a_date():
    """The rule is about the baseline, not the calendar: a run in 2027 with a
    backfilled baseline is still suppressed, and 2026-09-12 is not special."""
    assert not baseline_is_genuine(backfilled(TOP12))
    assert baseline_is_genuine(scheduled(TOP12))


def test_a_genuine_baseline_reports_no_suppression_banner():
    report = render_screen_report(
        as_of=AS_OF, run_ts=RUN_TS, coverage=Coverage(False, "", 12, 12),
        current=rows(TOP12), previous_as_of="2026-09-05",
        value_section=["### NEW OVER 1.18 SINCE 2026-09-05 -- 1"],
        genuine_baseline=True, baseline_provenance=PROVENANCE_SCHEDULED)
    assert "NOT STRUCK THE SAME WAY" not in report
    assert "NEW OVER 1.18 SINCE 2026-09-05" in report


def test_ranking_rows_stamp_scheduled_by_default():
    class Result:
        main = yield_only = unrankable = stale = []

    out = ranking_rows(Result(), run_ts=RUN_TS, as_of=AS_OF,
                       snapshot_date=None)
    assert out == []
    # and with one row:
    class S:
        ticker, operating_profitability = "A", 0.2
        earnings_yield, quality_state = 0.09, "ok"

    class R:
        scored, quality_rank, ey_rank, combined = S(), 1, 2, 3
        ticker = "A"

    class Result2:
        main = [R()]
        yield_only = unrankable = stale = []

    out = ranking_rows(Result2(), run_ts=RUN_TS, as_of=AS_OF, snapshot_date=None)
    assert out[0]["provenance"] == PROVENANCE_SCHEDULED


def test_a_genuine_baseline_DOES_send_the_pointer(monkeypatch, tmp_path):
    """The control for the test above: with the patch bound correctly and a
    scheduled baseline, a name new over the bar DOES go out. Without this,
    that test could pass because nothing was ever wired up."""
    from vss import screenwatch

    posted = []
    monkeypatch.setattr("vss.refresh.post_needs_owner",
                        lambda lines, **k: posted.append(list(lines)) or "sent")

    db = tmp_path / "vss.sqlite"
    persist_ranking(db, [dict(r, run_ts="t", as_of="2026-09-05")
                         for r in scheduled(TOP12)])
    # Last week: T11 under the bar, T02 over it.
    SV.write_values(tmp_path / "runs", date(2026, 9, 5),
                    [SV.Valued("T11", 10.0, "USD", 11.0, 5.5, 1.1),
                     SV.Valued("T02", 10.0, "USD", 13.0, 6.5, 1.3)])
    fake_chain(monkeypatch, TOP12, date(2026, 9, 11))

    run = screenwatch.run_weekly(
        as_of=date(2026, 9, 12), now=RUN_TS, db_path=db,
        reports_dir=tmp_path / "reports", snapshot_root=tmp_path / "snaps",
        runs_root=tmp_path / "runs", notify=True,
        valuer=machine({"T11": 15.0, "T02": 13.0, "T05": 11.0}), ciks=CIKS)

    assert run.genuine_baseline
    assert run.notified == "sent"
    assert [r.ticker for r in run.new_over_bar] == ["T11"]   # T02 was over already
    assert len(posted) == 1
    assert any("New over 1.18: T11 1.50x" in line for line in posted[0])
    assert not any("T02" in line for line in posted[0])
    assert "NOT STRUCK THE SAME WAY" not in run.report
    # The list is cheapest first, and T05 (1.10x) sits under the bar.
    over = run.report.index("### At or over 1.18 -- 2")
    assert run.report.index("`T11`", over) < run.report.index("`T02`", over)
    assert "### The next 1 under 1.18" in run.report


def test_the_saturday_message_carries_the_value_lines():
    title, lines = weekly_message(
        as_of=AS_OF, coverage=Coverage(False, current_ranked=1022),
        value_lines=["Valued 640; 3 over 1.18.", "New over 1.18: BRO 1.40x"],
        basis_reasons=[], first_run=False,
        report=Path("reports/SCREEN-2026-09-05.md"))
    assert title == "vss weekly screen 2026-09-05: OK"
    assert lines == ["Ranked 1022.", "Valued 640; 3 over 1.18.",
                     "New over 1.18: BRO 1.40x", "reports/SCREEN-2026-09-05.md"]


def test_a_withheld_comparison_sends_only_the_count():
    title, lines = weekly_message(
        as_of=AS_OF, coverage=Coverage(False, current_ranked=1022),
        value_lines=["Valued 640; 3 over 1.18.", "New over 1.18: BRO 1.40x"],
        basis_reasons=["the universe changed"], first_run=False, report=Path("r.md"))
    assert title.endswith(": OK")
    assert "Valued 640; 3 over 1.18." in lines
    assert not any("BRO" in line for line in lines)


# --- E161: the report names a method change between the two runs --------


def test_a_run_across_e161_says_new_top_10_names_may_be_the_ruling():
    """Owner 2026-11-08: the report itself names E161 and 276 -> 389."""
    from datetime import date
    from vss import screenwatch as SW
    hits = SW.method_changes_between("2026-11-07", date(2026, 11, 14))
    assert [h[1] for h in hits] == ["E161"]
    assert "276" in hits[0][2] and "389" in hits[0][2]
    assert SW.method_changes_between("2026-11-14", date(2026, 11, 21)) == []
    assert SW.method_changes_between(None, date(2026, 11, 14)) == []


def test_a_corrected_machine_is_named_in_the_message_that_lists_new_names():
    """2026-12-21: nine names came over the bar on the same prices because
    the machine read them right for the first time."""
    from vss import screenwatch as SW
    hits = SW.method_changes_between("2026-12-19", date(2026, 12, 26))
    assert {h[0] for h in hits} == {date(2026, 12, 21), date(2026, 12, 23)}      # the 23rd: the loop's readings and new lists
    cov = SW.assess_coverage([], [{"section": "ranked", "position": 1, "ticker": "A"}])
    _, lines = SW.weekly_message(as_of=date(2026, 12, 26), coverage=cov, value_lines=["New over 1.18: LEN"],
                                 basis_reasons=[], first_run=False, report=Path("r.md"), method=hits)
    assert any("METHOD CHANGED 2026-12-21" in x for x in lines)


def test_the_report_says_how_old_its_lists_of_names_are(tmp_path):
    """Nothing fetches membership at run time: 22 names had left or joined the
    two US indexes from August to December 2026 and no report said so."""
    from vss.universe import list_dates
    for name, length in (("sp500-2026-08-22", 2), ("sp500-2026-12-23", 2), ("stoxx600-2026-08-22", 2),
                       ("tier-c-2026-12-23", 1), ("notes", 5)):
        (tmp_path / f"{name}.csv").write_text("ticker_yahoo,namn\n" * length)
    dates = list_dates(tmp_path)
    assert dates == {"sp500": "2026-12-23", "stoxx600": "2026-08-22"}      # an empty list is no list

    def line(as_of):
        report = render_screen_report(as_of=as_of, run_ts=datetime(2026, 12, 26, 8), previous_as_of=None, current=[],
                                      coverage=assess_coverage([], rows(WIDE)), lists=dates)
        return next(ln for ln in report.splitlines() if "Lists of names" in ln)
    assert "sp500 2026-12-23, stoxx600 2026-08-22" in line(date(2026, 12, 26)) and "OLD" not in line(date(2026, 12, 26))
    assert "**OLD: stoxx600 --" in line(date(2027, 3, 6))
