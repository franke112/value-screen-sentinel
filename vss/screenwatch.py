"""E93: the weekly screen -- snapshot, rank, value, report, and a short pointer.

**NOT `vss/watch.py`.** That one watches DISCLOSURES for the handful of names
already on the watchlist. This one runs the whole screening chain over the
universe and reports which of its names the machine values cheapest.

**IT NEVER WRITES THE WATCHLIST AND NEVER ENTERS A NAME AS PIPELINE** (E93).
The scheduled unit does not pass `--write-pipeline`, and
`assert_no_watchlist_write` compares the file's bytes either side of the run.
The reason is E12: entering a name stamps `dd_at_entry` and `peak_date` and
**freezes Gate 1 at that moment**, so a timer would freeze a catalyst window
on an arbitrary Saturday at whatever the previous close happened to be.

**What is reported (owner, 2026-11-15):** every ranked SEC filer valued by
the machine, cheapest against its base first, with the names NEW over the
sift's bar of 1.18 since last week (`vss/screenvalue.py`). Until then this
reported names crossing the ranked list's top 10; since E167 that order is a
seeded draw, so a crossing was a lottery ("PLTR jumped into the top 10") and
it was removed. Still reported: **the run not completing**, and **two runs
not struck the same way** -- each withholds the comparison, never the list.
"""

from __future__ import annotations

import logging
import shutil
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Mapping, Sequence

from . import atomic
from .universe import LIST_IS_OLD_DAYS, list_dates

log = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WATCHLIST_PATH = PROJECT_ROOT / "config" / "watchlist.yaml"
DB_PATH = PROJECT_ROOT / "data" / "vss.sqlite"
REPORTS_DIR = PROJECT_ROOT / "reports"

#: E93: how many price snapshots to keep. The rankings are kept forever --
#: they are kilobytes and every future comparison stands on them -- while a
#: snapshot is ~235MB and only the recent ones are ever re-read.
KEEP_SNAPSHOTS = 4

SECTION_RANKED = "ranked"
SECTION_EY_ONLY = "earnings_yield_only"

#: What produced a stored ranking. A real weekly run stamps SCHEDULED;
#: anything seeded from an artifact stamps BACKFILL, and a row written
#: before the column existed reads NULL.
#:
#: **A CHANGE IS ONLY NOTIFIED WHEN BOTH SIDES ARE SCHEDULED RUNS.** This is
#: a rule and not a one-off: a baseline that was regenerated, backfilled, or
#: simply cannot be vouched for was not computed the way the run diffing
#: against it was, and the differences that fall out are as likely to be the
#: CODE having moved as the market. That is exactly the phantom E93's
#: incomplete-run clause exists to prevent, arriving through a second door.
#:
#: The concrete case it was written for: the 2026-08-29 baseline is a
#: REGENERATION. The original artifact was destroyed on 2026-08-31 and the
#: snapshot re-ranked under later code, which ranks 216 names where the
#: original ranked 202 (commit d171724 changed filter 2's leverage limb).
#: So the run of 2026-09-05 reports and stores, and notifies NOTHING; real
#: change detection begins 2026-09-12, when both sides are genuine runs.
#: **Nothing expires on a date — the rule simply stops applying once the
#: previous run is a scheduled one.**
PROVENANCE_SCHEDULED = "scheduled"
PROVENANCE_BACKFILL = "backfill"


def baseline_is_genuine(previous: "Sequence[dict]") -> bool:
    """Was the ranking we are diffing against produced by a real run?

    An empty baseline is not genuine either -- but that path never reaches a
    notification, because a first run computes no changes at all.
    """
    if not previous:
        return False
    return all(row.get("provenance") == PROVENANCE_SCHEDULED
               for row in previous)


# --- THE COMPARISON BASIS -------------------------------------------------
#
# **A DIFF IS ONLY WORTH NOTIFYING WHEN BOTH SIDES WERE STRUCK THE SAME WAY.**
#
# The provenance rule above was the first instance of this and was written as
# a one-off. It is not one. It says: *the differences between two rankings are
# only about the market when everything ELSE about the two runs agrees* -- and
# "everything else" is a list that grows.
#
# What is on the list today, and why each one earned its place:
#
#   provenance  a baseline that was regenerated, backfilled, or cannot be
#               vouched for was not computed the way the run diffing against
#               it was; the differences are as likely to be the CODE having
#               moved (2026-08-31: a re-rank under later code ranked 216
#               where the original ranked 202).
#   tiers       a run over tier A+B places its names against 306 ranked
#               competitors where a tier-A run places them against 215.
#               Nothing about GDDY changed when it went from #14 to #21 on
#               2026-08-31; the field it was placed in did.
#
# THE OWNER'S RULING, 2026-09-01, on widening the scheduled run to tier B:
# *"mark the ranking's provenance on a tier change so the next diff refuses
# to compare across it, rather than me remembering to treat one Saturday as a
# baseline. Same rule as the seeded-baseline case; make it general."* This
# function is that ruling: a mismatch on ANY basis field withholds the
# pointer, prints the reason, and stops applying by itself as soon as two
# consecutive runs agree. **Nothing expires on a date and nobody has to
# remember anything.**
#
# Adding a condition later means adding a clause here and a column beside
# `tiers`. It does NOT mean another special case in `run_weekly`.


def _one(rows: "Sequence[dict]", key: str):
    """The value of `key` across a run's rows, or None if they disagree.

    Every row of one run carries the same run-level value. Disagreement
    means the rows are not one run, which is itself a reason to refuse.
    """
    values = {row.get(key) for row in rows}
    return values.pop() if len(values) == 1 else None


def basis_mismatches(previous: "Sequence[dict]",
                     current: "Sequence[dict]") -> list[str]:
    """Why these two rankings may NOT be diffed. Empty means they may.

    Each string is one reason, written to be read on a phone or in a report
    without further explanation.
    """
    if not previous:
        return ["there is no previous ranking to compare against"]
    reasons: list[str] = []

    if not baseline_is_genuine(previous):
        reasons.append(
            f"the baseline was not produced by a scheduled run (provenance "
            f"`{_one(previous, 'provenance') or 'unrecorded'}`), so a "
            f"difference cannot be told from a code change")
    if current and not baseline_is_genuine(current):
        reasons.append(
            f"THIS run is not a scheduled run (provenance "
            f"`{_one(current, 'provenance') or 'unrecorded'}`)")

    before, now = _one(previous, "tiers"), _one(current, "tiers")
    if before != now:
        reasons.append(
            f"the universe changed: the baseline was struck on tiers "
            f"`{before or 'unrecorded'}` and this run on `{now or 'unrecorded'}`, "
            f"so every crossing between them is the TIER CHANGE and not the "
            f"market")
    return reasons

#: A run is INCOMPLETE when its ranked coverage falls short of the previous
#: run's by more than this fraction.
#:
#: **0.98, ACCEPTED BY THE OWNER 2026-08-31 AND RULED AS HIS** — not merely
#: a number this file chose. E93 said a short run sends no pointer without
#: putting a figure on "short"; the owner put one on it at the read-back,
#: in his own terms: **2% of ~216 ranked names is four names — tight enough
#: to catch a throttled fetch, loose enough not to go silent on ordinary
#: attrition** (a delisting, accounts going stale). Recorded beneath E93.
#:
#: It remains his to move, and every run PRINTS the comparison it was
#: applied to, so a wrong threshold shows up in the report rather than
#: silently swallowing a week.
COVERAGE_TOLERANCE = 0.98


# --- turning a ranking into rows ------------------------------------------


def ranking_rows(result, *, run_ts: datetime, as_of: date,
                 snapshot_date: date | None, fx_source: str = "",
                 coverage_short: bool = False,
                 provenance: str = PROVENANCE_SCHEDULED,
                 tiers: Sequence[str] = ()) -> list[dict]:
    """One row per ranked name, plus a row for each name that cannot rank.

    POSITION is the index in the ordered list, 1-based, and it is what E93's
    top-10 is defined on -- never `combined`, which is a sum of two placings
    and ties freely. `ranking.py` breaks those ties alphabetically and says
    it is an arbitrary rule; because it is stated and deterministic, the
    boundary is reproducible.

    The unrankable and stale names are stored with a NULL position, so next
    week can see that a name which HAD a position no longer has one -- E93's
    data event. A name absent from the table entirely was never a candidate.
    """
    common = {
        "run_ts": run_ts.isoformat(timespec="seconds"),
        "as_of": as_of.isoformat(),
        "snapshot_date": snapshot_date.isoformat() if snapshot_date else None,
        "coverage_short": 1 if coverage_short else 0,
        "ranked_count": len(result.main),
        "fx_source": fx_source,
        "provenance": provenance,
        # The universe this ranking was struck on, part of the COMPARISON
        # BASIS. Written as the run gave it -- sorted and upper-cased so
        # `--tier B --tier A` and `--tier A --tier B` are the same run.
        "tiers": ",".join(sorted(t.upper() for t in tiers)) or None,
    }
    rows: list[dict] = []
    for index, ranked in enumerate(result.main, start=1):
        scored = ranked.scored
        rows.append({**common,
                     "ticker": ranked.ticker,
                     "position": index,
                     "section": SECTION_RANKED,
                     "combined": ranked.combined,
                     "quality_rank": ranked.quality_rank,
                     "ey_rank": ranked.ey_rank,
                     "operating_profitability": scored.operating_profitability,
                     "earnings_yield": scored.earnings_yield,
                     "quality_state": scored.quality_state})
    for index, ranked in enumerate(result.yield_only, start=1):
        scored = ranked.scored
        rows.append({**common,
                     "ticker": ranked.ticker,
                     "position": index,
                     "section": SECTION_EY_ONLY,
                     "combined": None,
                     "quality_rank": None,
                     "ey_rank": ranked.ey_rank,
                     "operating_profitability": scored.operating_profitability,
                     "earnings_yield": scored.earnings_yield,
                     "quality_state": scored.quality_state})
    for scored in list(result.unrankable) + list(result.stale):
        rows.append({**common,
                     "ticker": scored.ticker,
                     "position": None,
                     "section": ("stale" if scored in result.stale
                                 else "unrankable"),
                     "combined": None, "quality_rank": None, "ey_rank": None,
                     "operating_profitability": scored.operating_profitability,
                     "earnings_yield": scored.earnings_yield,
                     "quality_state": scored.quality_state})
    return rows


def positions(rows: Sequence[dict], section: str = SECTION_RANKED) -> dict[str, int]:
    """ticker -> position, for one section's rows that have a position."""
    return {row["ticker"]: row["position"] for row in rows
            if row.get("section") == section and row.get("position")}


def ranked_count(rows: Sequence[dict]) -> int:
    return len(positions(rows))


# --- what counts as a change ----------------------------------------------


@dataclass
class Coverage:
    """Whether this run may report changes at all (E93)."""

    short: bool
    reason: str = ""
    previous_ranked: int = 0
    current_ranked: int = 0
    throttled: int = 0

    @property
    def line(self) -> str:
        return (f"ranked {self.current_ranked} against {self.previous_ranked} "
                f"last run ({self.current_ranked / self.previous_ranked:.1%} "
                f"of it); {self.throttled} ticker(s) throttled"
                if self.previous_ranked else
                f"ranked {self.current_ranked}; no previous run to compare")


def assess_coverage(previous: Sequence[dict], current: Sequence[dict],
                    *, throttled: int = 0,
                    tolerance: float = COVERAGE_TOLERANCE) -> Coverage:
    """Is this run complete enough for its changes to mean anything? (E93)

    TWO SIGNALS, and the direct one is trusted first. **Any throttling at all
    makes the run incomplete**: the fundamentals step fetches one ticker at a
    time with backoff, and a throttle is the endpoint telling us outright
    that we did not get everything. The count comparison is the indirect
    signal, for a shortfall that arrives some other way.

    A first run -- nothing stored before it -- is NOT short. It has nothing
    to diff and reports no changes for that reason, not this one.
    """
    before, now = ranked_count(previous), ranked_count(current)
    if throttled:
        return Coverage(True, (f"{throttled} ticker(s) were THROTTLED during "
                               f"the fundamentals fetch, so the ranking is "
                               f"missing names for a reason that has nothing "
                               f"to do with the market"),
                        before, now, throttled)
    if before and now < before * tolerance:
        return Coverage(True, (f"ranked {now} names against {before} last run "
                               f"-- {before - now} fewer, past the "
                               f"{1 - tolerance:.0%} tolerance"),
                        before, now, throttled)
    return Coverage(False, "", before, now, throttled)


def load_watchlist_statuses(path: Path = WATCHLIST_PATH) -> dict[str, str]:
    """ticker -> status, for annotating an entrant already on the list."""
    from .config import ConfigError, load_watchlist

    try:
        return {e.ticker.upper(): e.status for e in load_watchlist(path)}
    except (ConfigError, OSError) as exc:
        log.warning("watchlist statuses unavailable (%s); entrants will not "
                    "be annotated", exc)
        return {}


def load_known(watchlist_path: Path = WATCHLIST_PATH
               ) -> tuple[dict[str, str], dict[str, tuple]]:
    """Every name we have looked at: ticker -> status, and ticker -> (our
    base, its kind), from the master list's own loader (watchlist, queue,
    shadow book and sifts). The real watchlist only: a run on another file
    (a test) gets that file's statuses and no values."""
    if Path(watchlist_path).resolve() != WATCHLIST_PATH.resolve():
        return load_watchlist_statuses(watchlist_path), {}
    try:
        from tools.master_list import load
        rows = load()
    except Exception as exc:  # noqa: BLE001 -- the report goes on without it
        log.warning("master list unavailable (%s); statuses from the "
                    "watchlist only", exc)
        return load_watchlist_statuses(watchlist_path), {}
    status = {t.upper(): r.get("status") or "" for t, r in rows.items()}
    ours = {t.upper(): (r["base"], r.get("kind") or "?") for t, r in rows.items()
            if r.get("base")}
    return status, ours


# --- retention -------------------------------------------------------------


def prune_snapshots(root: Path, *, keep: int = KEEP_SNAPSHOTS,
                    dry_run: bool = False) -> list[Path]:
    """Delete all but the newest ``keep`` snapshot directories (E93).

    DELETES ONLY `<root>/<YYYY-MM-DD>/` directories. It never touches a
    ranking, a manifest, `config/` or `reports/` -- the rankings are what
    every future comparison stands on and are kept forever.
    """
    if not root.exists():
        return []
    dated = []
    for child in root.iterdir():
        if not child.is_dir():
            continue
        try:
            date.fromisoformat(child.name)
        except ValueError:
            continue                 # not a dated snapshot; leave it alone
        dated.append(child)
    dated.sort(key=lambda p: p.name, reverse=True)
    doomed = dated[keep:]
    for path in doomed:
        if dry_run:
            log.info("would prune %s", path)
            continue
        shutil.rmtree(path)
        log.info("pruned %s", path)
    return doomed


# --- the report ------------------------------------------------------------


#: Rulings that changed WHICH names the screen can rank, with the date
#: they took effect. A run compared against one struck before such a date
#: says so in its own report, so a reader a year on does not read a new
#: name in the top 10 as the market moving (owner, 2026-11-08).
METHOD_CHANGES: tuple[tuple[date, str, str], ...] = (
    (date(2026, 11, 8), "E161",
     "Gate 1's 15-50% band was removed from filter 1. Replayed on the "
     "2026-11-07 snapshot, filter 1 passed 276 names with the band and "
     "389 without it"),
    (date(2026, 12, 21), "the machine's reading, corrected",
     "The machine reads software and moved tags as capex, takes interest "
     "income out, takes the larger debt and refuses old years. On the 523 "
     "names of 2026-12-19 it values 432 (379 before); LEN, TAP, TOL, CNM, "
     "IT, YETI, DBX, SAM and EXPE came over the bar, M, KHC, WYNN, FOXA "
     "and BKNG fell under it, all on the same prices"),
    (date(2026, 12, 21), "European listings valued",
     "London, Paris, Frankfurt and nine more exchanges are valued off Yahoo's "
     "statements; until then they had no value, so every one over the bar is new"),
    (date(2026, 12, 23), "the lists of names taken anew; share counts and sales read better",
     "The S&P 400/500 and the Nordic lists are of 2026-12-23 (August before): about "
     "63 names were never screened until now. A European company's shares are counted "
     "at par where it has several classes (Lindt 4.91x -> 0.49x), and the machine takes "
     "the year's own sales and debt lines (70 of 718 US values moved)"),
)


def method_changes_between(previous_as_of: str | None, as_of: date
                           ) -> list[tuple[date, str, str]]:
    """The METHOD_CHANGES dated after the compared run and on or before
    this one. None for a first run: there is nothing to diff against."""
    if not previous_as_of:
        return []
    before = date.fromisoformat(str(previous_as_of)[:10])
    return [c for c in METHOD_CHANGES if before < c[0] <= as_of]


def render_screen_report(*, as_of: date, run_ts: datetime,
                         coverage: Coverage,
                         current: Sequence[dict],
                         previous_as_of: str | None,
                         value_section: Sequence[str] = (),
                         pruned: Sequence[Path] = (),
                         rank_report: str = "",
                         genuine_baseline: bool = True,
                         baseline_provenance: str | None = None,
                         basis_reasons: "Sequence[str]" = (),
                         lists: Mapping[str, str] | None = None) -> str:
    out: list[str] = [f"# SCREEN — {as_of.isoformat()}", ""]
    out.append(f"**Run:** {run_ts.astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')}")
    out.append("")
    out.append("*E93: this run snapshots, ranks, values and reports. It does not "
               "write `config/watchlist.yaml` and it enters no name as "
               "PIPELINE — that stamps `dd_at_entry` and freezes Gate 1 "
               "(E12), and a clock may not make an irreversible stamp.*")
    out.append("")
    out.append(f"- **Ranked:** {coverage.current_ranked}")
    out.append(f"- **Compared against:** "
               f"{previous_as_of or 'nothing — this is the first stored run'}")
    out.append(f"- **Coverage:** {coverage.line}")
    if lists:
        old = [k for k, day in lists.items() if (as_of - date.fromisoformat(day)).days > LIST_IS_OLD_DAYS]
        out.append("- **Lists of names, as taken:** " + ", ".join(f"{k} {day}" for k, day in sorted(lists.items()))
                   + ". A company listed or admitted later is not screened"
                   + (f"; **OLD: {', '.join(sorted(old))} -- run tools/build_universe.py**." if old else "."))
    for when, ruling, what in method_changes_between(previous_as_of, as_of):
        out.append(f"- **METHOD CHANGED ({ruling}, {when.isoformat()}):** {what}. "
                   f"A name new over the bar against `{previous_as_of}` may be "
                   f"there because of {ruling}, not because the market moved.")
    if pruned:
        out.append(f"- **Pruned:** {', '.join(p.name for p in pruned)} "
                   f"(keeping the last {KEEP_SNAPSHOTS} snapshots; every "
                   f"ranking is kept)")
    out.append("")

    if previous_as_of and basis_reasons and not coverage.short:
        out.append("## THE TWO RUNS WERE NOT STRUCK THE SAME WAY "
                   "— NOTHING COMPARED")
        out.append("")
        out.append(f"**This run may not be compared with `{previous_as_of}`, "
                   f"for {'this reason' if len(basis_reasons) == 1 else 'these reasons'}:**")
        out.append("")
        for reason in basis_reasons:
            out.append(f"- {reason}")
        out.append("")
        if not genuine_baseline:
            # The concrete case the provenance clause was written for. It
            # prints only while that clause is the one firing.
            out.append(
                f"On the baseline's provenance in particular: "
                f"`{previous_as_of}` (provenance "
                f"`{baseline_provenance or 'unrecorded'}`) was regenerated on "
                f"2026-08-31 from that date's stored snapshot after the "
                f"original artifact was destroyed, and re-ranked under LATER "
                f"CODE than the original ever used — commit `d171724` changed "
                f"filter 2's leverage limb, which is why it ranks 216 names "
                f"where the original ranked 202.")
            out.append("")
        out.append("**So no name is called new over the bar this week, and the "
                   "notification carried only the run's status and why nothing "
                   "was compared (E116).** The list below is still the week's "
                   "reading; what is withheld is the claim that a name is NEW, "
                   "because that asserts *this is a market move*.")
        out.append("")
        out.append("**Real comparison resumes with the next run**, once two "
                   "consecutive runs were struck the same way. Nothing expires "
                   "on a date and nobody has to remember anything — the rule "
                   "stops applying by itself.")
        out.append("")

    if coverage.short:
        out.append("## RUN INCOMPLETE — NOTHING COMPARED")
        out.append("")
        out.append(f"**{coverage.reason}.**")
        out.append("")
        out.append("E93: a run whose ranked coverage falls short of the "
                   "previous run's reports the shortfall and compares nothing. "
                   "A name missing last week and back this week would read as "
                   "new — an artefact of the names that are missing, not a fact "
                   "about the market, and a phantom would cost the whole chain "
                   "its credibility.")
        out.append("")
        out.append("**No name was called new, and the notification said only "
                   "that the run was incomplete (E116).** The values below and "
                   "the ranking ARE stored, so next week compares against them, "
                   "and for a name missing here against the week before.")
        out.append("")
    elif not previous_as_of:
        out.append("## FIRST STORED RUN — nothing to compare")
        out.append("")
        out.append("The ranking is stored. From the next run on, it is compared "
                   "against.")
        out.append("")

    out.extend(value_section)

    if rank_report:
        out.append("<details><summary>the ranking run's own report</summary>")
        out.append("")
        out.append(rank_report)
        out.append("")
        out.append("</details>")
        out.append("")

    out.append("---")
    out.append("")
    out.append("*E93. Nothing was written to `config/watchlist.yaml`, no name "
               "was entered as PIPELINE, and no gate was scored.*")
    return "\n".join(out) + "\n"


def weekly_message(*, as_of: date, coverage: Coverage, value_lines: Sequence[str],
                   basis_reasons: Sequence[str], first_run: bool,
                   report: Path, method: Sequence[tuple] = ()) -> tuple[str, list[str]]:
    """E116: the Saturday message, sent on EVERY run that reaches its end.

    Its title says whether the run worked. An incomplete run and a run
    struck differently from its baseline name no name at all -- only why
    nothing was compared.
    """
    if coverage.short:
        return (f"vss weekly screen {as_of}: INCOMPLETE",
                [f"{coverage.reason}.", "Nothing was compared (E93).", str(report)])
    title = f"vss weekly screen {as_of}: OK"
    lines = [f"Ranked {coverage.current_ranked}."]
    if first_run:
        lines.append("First stored run: nothing to compare.")
    elif basis_reasons:
        lines.append("Comparison withheld: " + "; ".join(basis_reasons))
    lines.extend(value_lines[:1] if (first_run or basis_reasons) else value_lines)
    for when, ruling, _ in method:
        lines.append(f"METHOD CHANGED {when.isoformat()} ({ruling}): a name new over "
                     f"the bar may be there because of that, not the market.")
    lines.append(str(report))
    return title, lines


class FrameKeeper:
    """The fundamentals reader, holding on to the statements of the listings
    `vss/yahoofacts.py` values. Costs no request: the frames are thrown away
    after the stored lines are read out of them otherwise."""

    def __init__(self, reader=None):
        from .fundamentals import default_reader
        from .yahoofacts import COUNTRY
        self._reader, self._wanted = reader or default_reader, COUNTRY
        self.held: dict[str, tuple] = {}

    def __call__(self, ticker: str):
        info, statements, requests = self._reader(ticker)
        if ticker.rsplit(".", 1)[-1].upper() in self._wanted and "." in ticker:
            self.held[ticker] = (info, statements)
        return info, statements, requests


def vendor_losses(records, snapshot_root: Path, as_of: date) -> list[str]:
    """Statement lines Yahoo sent last time and does not send now. Each
    withholds the comparison: the names moved because the figures vanished."""
    import sqlite3

    from . import snapshot as snapshot_store
    from .fundamentals import lost_lines
    stores = snapshot_store.earlier_fundamentals_stores(snapshot_root, before=as_of)
    if not stores:
        return []
    path = max(stores, key=lambda p: Path(p).parent.name)
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as db:
        earlier = {(s, line): n for s, line, n in db.execute(
            "SELECT statement, line, COUNT(DISTINCT ticker) FROM fundamentals_series "
            "WHERE value IS NOT NULL AND substr(fetched_at, 1, 10) = "
            "(SELECT MAX(substr(fetched_at, 1, 10)) FROM fundamentals_series) "
            "GROUP BY statement, line")}
    return lost_lines(records, earlier)


# --- the weekly run --------------------------------------------------------


@dataclass
class WeeklyRun:
    as_of: date
    coverage: Coverage
    report_path: Path | None = None
    rows: list[dict] = field(default_factory=list)
    pruned: list[Path] = field(default_factory=list)
    notified: str = ""
    report: str = ""
    genuine_baseline: bool = True
    #: Why this run may not be compared with the baseline, or empty.
    #: Non-empty withholds the comparison and never the list.
    basis_reasons: list[str] = field(default_factory=list)
    #: The value pass (`vss/screenvalue.py`), one per ranked name.
    values: list = field(default_factory=list)
    #: Names over the bar now and not last week; None when not compared.
    new_over_bar: list | None = None


def run_weekly(*, as_of: date | None = None, now: datetime | None = None,
               db_path: Path = DB_PATH,
               reports_dir: Path | None = None,
               watchlist_path: Path = WATCHLIST_PATH,
               snapshot_root: Path | None = None,
               universe_dir: Path | None = None,
               runs_root: Path | None = None,
               tiers: Sequence[str] = ("A",),
               keep_snapshots: int = KEEP_SNAPSHOTS,
               dry_run: bool = False,
               notify: bool = True,
               limit: int | None = None,
               sec_shadow: bool = True,
               valuer=None,
               ciks=None) -> WeeklyRun:
    """The whole chain, then the value pass, the report and the pointer.

    snapshot -> fundamentals -> rank -> store -> value -> report -> prune
    -> notify. `--write-pipeline` IS NEVER PASSED and the watchlist's bytes
    are compared either side of the run. `valuer` and `ciks` replace the
    SEC calls of the value pass (tests).
    """
    from . import heartbeat as HB
    from . import screen as screen_mod
    from . import screenvalue as SV
    from .fundamentals import STATUS_THROTTLED, status_counts
    from .refresh import assert_no_watchlist_write, post_needs_owner
    from .store import persist_ranking, previous_ranking, ranking_run_dates, read_ranking

    run_ts = now or datetime.now().astimezone()
    as_of = as_of or run_ts.date()
    reports_dir = reports_dir or REPORTS_DIR
    snapshot_root = snapshot_root or screen_mod.snapshot_store.SNAPSHOT_ROOT
    universe_dir = universe_dir or screen_mod.UNIVERSE_DIR
    watchlist_before = Path(watchlist_path).read_bytes()

    # runs_root IS PASSED EXPLICITLY, and it is not decoration. `rank()`
    # defaults it to data/screener_runs and WRITES ranking.csv there; a run
    # pointed at a scratch snapshot root but left on the default runs_root
    # overwrites the real ranking file for that date with its own. That
    # happened once, on 2026-08-31, to the 2026-08-29 file. A caller that
    # isolates one path must be able to isolate both.
    runs_root = runs_root if runs_root is not None else screen_mod.RUNS_ROOT
    common = dict(as_of=as_of, universe_dir=universe_dir, tiers=tiers,
                  snapshot_root=snapshot_root)

    # The dead man's switch, leg 1. A weekly run is a four-hour chain over a
    # thousand names; the failure that matters most here is the one that
    # dies at hour three, and a row written NOW is the only thing that can
    # tell that apart from a Saturday nobody looked at.
    completion_id = None
    if not dry_run:
        completion_id = HB.begin(db_path, kind=HB.KIND_WEEKLY,
                                 started_at=run_ts, as_of=as_of,
                                 dry_run=False)

    log.info("weekly screen %s: snapshotting the universe", as_of.isoformat())
    screen_mod.snapshot_only(**common, limit=limit)

    log.info("weekly screen %s: fetching fundamentals", as_of.isoformat())
    # The European names are valued below off the statements fetched here.
    keeper = FrameKeeper()
    fundamentals = screen_mod.fetch_fundamentals(**common, limit=limit, reader=keeper)
    counts = status_counts(fundamentals.outcome.records)
    throttled = counts.get(STATUS_THROTTLED, 0)

    log.info("weekly screen %s: ranking", as_of.isoformat())
    # write_pipeline is NOT passed. E93: this run enters no name.
    # HANDOFF C1: the SEC shadow runs on the weekly screen so the owner has
    # weeks of sec_check to decide the switch on. It changes no rank.
    ranked = screen_mod.rank(**common, runs_root=runs_root, sec_shadow=sec_shadow)

    previous = previous_ranking(db_path, as_of.isoformat())
    previous_dates = [d for d in ranking_run_dates(db_path)
                      if d < as_of.isoformat()]
    rows = ranking_rows(ranked.result, run_ts=run_ts, as_of=as_of,
                        snapshot_date=ranked.upstream.upstream.snapshot_date,
                        fx_source="fetched at run time",
                        tiers=tiers)
    coverage = assess_coverage(previous, rows, throttled=throttled)
    for row in rows:
        row["coverage_short"] = 1 if coverage.short else 0

    genuine_baseline = baseline_is_genuine(previous)
    # A comparison is made only when the two runs were struck the same way.
    # Empty on the ordinary week, and it empties itself as soon as two
    # consecutive runs agree -- nothing expires on a date.
    basis_reasons = basis_mismatches(previous, rows) if previous else []
    basis_reasons += vendor_losses(fundamentals.outcome.records, snapshot_root, as_of)

    pruned: list[Path] = []
    report_path = None
    if not dry_run:
        persist_ranking(db_path, rows)
        pruned = prune_snapshots(snapshot_root, keep=keep_snapshots)

    # The value pass (owner, 2026-11-15): every ranked SEC filer valued by
    # the machine, cheapest against its base first. It reads SEC, one name
    # at a time; a name that fails says why and the run goes on.
    log.info("weekly screen %s: valuing %d ranked names", as_of.isoformat(),
             len(ranked.result.main))
    values = SV.value_ranked(ranked.result, as_of=as_of,
                             valuer=valuer or SV._default_valuer, ciks=ciks,
                             europe=SV.europe_valuer(keeper.held))
    prev_values_as_of, prev_values, oldest_read = SV.filled_back(
        runs_root, as_of, lambda day: any(r.get("coverage_short") for r in read_ranking(db_path, day)))
    if not dry_run:
        SV.write_values(runs_root, as_of, values)
    withheld = ""
    if coverage.short:
        withheld = coverage.reason
    elif basis_reasons:
        withheld = "; ".join(basis_reasons)
    newly = (None if withheld or not prev_values
             else SV.new_over_bar(prev_values, values))
    watchlist, ours = load_known(watchlist_path)
    section = SV.render_section(values, previous_as_of=prev_values_as_of,
                                newly=newly, withheld=withheld,
                                watchlist=watchlist, ours=ours)

    report = render_screen_report(
        lists=list_dates(universe_dir),
        as_of=as_of, run_ts=run_ts, coverage=coverage,
        current=rows, previous_as_of=(previous_dates[0] if previous_dates else None),
        value_section=section, pruned=pruned, rank_report=ranked.report,
        genuine_baseline=genuine_baseline,
        baseline_provenance=(previous[0].get("provenance") if previous else None),
        basis_reasons=basis_reasons)

    if not dry_run:
        reports_dir.mkdir(parents=True, exist_ok=True)
        report_path = reports_dir / f"SCREEN-{as_of.isoformat()}.md"
        atomic.write_text(report_path, report)
        log.info("wrote %s", report_path)

    # E116: a message on EVERY run that reaches its end, saying whether it
    # worked. The E93 suppressions withhold the NAMES, never the status line.
    title, lines = weekly_message(
        as_of=as_of, coverage=coverage,
        value_lines=SV.message_lines(values, newly=newly, withheld=withheld),
        basis_reasons=basis_reasons, first_run=not previous,
        report=report_path or Path("reports/"),
        method=(method_changes_between(oldest_read, as_of)
                if newly else ()))
    sent = "not sent (dry run or --no-notify)"
    if notify and not dry_run:
        sent = post_needs_owner(lines, title=title)
        log.info("ntfy: %s", sent)
    notified = sent
    if coverage.short:
        notified = f"SUPPRESSED: the run was incomplete (E93); status line {sent}"
    elif basis_reasons:
        notified = f"SUPPRESSED: {'; '.join(basis_reasons)}; status line {sent}"
    log.info("notification: %s", notified)

    # E93, enforced and not merely intended.
    assert_no_watchlist_write(watchlist_before, Path(watchlist_path).read_bytes())

    # The run reached its end. RANKED coverage is what is recorded, because
    # it is the number E93 already judges the run on -- a chain that
    # completed while ranking a third of the names is not a run that worked.
    HB.finish(db_path, completion_id, finished_at=datetime.now().astimezone(),
              expected=coverage.previous_ranked or coverage.current_ranked,
              covered=coverage.current_ranked, errors=coverage.throttled,
              detail=("coverage SHORT: " + coverage.reason) if coverage.short
                     else coverage.line)

    return WeeklyRun(as_of=as_of, coverage=coverage,
                     report_path=report_path, rows=rows, pruned=pruned,
                     notified=notified, report=report,
                     genuine_baseline=genuine_baseline,
                     basis_reasons=basis_reasons, values=values,
                     new_over_bar=newly)
