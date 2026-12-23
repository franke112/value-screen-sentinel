"""tools/master_list.py: the four groups and the short block."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import master_list as ML  # noqa: E402


def _r(status, ratio=None):
    return {"status": status, "ratio": ratio}


def test_every_status_lands_in_one_of_the_four_groups():
    assert ML.group(_r("HELD")) == "ÄGDA"
    assert ML.group(_r("CANDIDATE")) == "KANDIDATER"
    assert ML.group(_r("WATCH-GATED")) == "BEVAKAS"
    assert ML.group(_r("WATCH-PRICED")) == "BEVAKAS"
    for s in ("PIPELINE", "INTAKE", "CONDITIONAL"):
        assert ML.group(_r(s)) == "ATT GRANSKA"
    assert ML.group(_r("OFF-WATCHLIST", 1.30)) == "ATT GRANSKA"   # valued, cheap, not yet walked
    assert ML.group(_r("OFF-WATCHLIST", 1.05)) == "NEJ"
    assert ML.group(_r("DROPPED")) == "NEJ"
    assert ML.group(_r("OUT")) == "NEJ"


def test_the_list_builds_from_the_repository_files_without_writing():
    short = ML.build(write=False)
    assert short.startswith("HUVUDLISTAN ")
    assert "ÄGDA:" in short


def test_a_stopped_value_is_no_reason_to_review():
    """INGR 2026-12-21: second in ATT GRANSKA on a bear of -12.62 (S-B6)."""
    assert ML.group({**_r("OFF-WATCHLIST", 1.30), "stopped": "ABSURD: bear"}) == "NEJ"


def test_a_passed_event_with_no_reading_is_said():
    from datetime import date
    r = {**_r("WATCH-PRICED", 1.0), "next": ("2026-11-05", "Half-year results")}
    assert ML.gate_passed(r, date(2026, 12, 21)) and not ML.gate_passed(r, date(2026, 11, 5))
    assert not ML.gate_passed({**r, "status": "DROPPED"}, date(2026, 12, 21))
    assert not ML.gate_passed({**r, "next": None}, date(2026, 12, 21))


def _repo(tmp_path, monkeypatch, watchlist, queue, state=None):
    import json
    for d in ("config", "data", "reference/screens"):
        (tmp_path / d).mkdir(parents=True)
    (tmp_path / "config/watchlist.yaml").write_text(json.dumps({"tickers": watchlist}))
    (tmp_path / "config/queue.yaml").write_text(json.dumps({"names": queue}))
    (tmp_path / "data/queue_state.json").write_text(json.dumps(state or {}))
    monkeypatch.setattr(ML, "ROOT", tmp_path)


def test_a_value_we_have_voided_is_never_shown_as_one(tmp_path, monkeypatch):
    """SAP.DE stood in the list on 140.37, "full värdering", from 8 November
    to 23 December 2026 although the watchlist had voided it."""
    from datetime import date
    _repo(tmp_path, monkeypatch, [{"ticker": "SAP.DE", "status": "WATCH-GATED", "fv_base": 140.37, "fv_void": "old leases"}],
          [{"ticker": "SAP.DE", "status": "WATCH-GATED", "kind": "strike", "bear": 121.0, "base": 140.37, "bull": 175.4}],
          {"SAP.DE": {"close": 100.0, "close_date": date.today().isoformat()}})
    row = ML.load()["SAP.DE"]
    assert (row["bear"], row["base"], row["bull"], row["ratio"], row["kind"]) == (None,) * 5
    assert row["why"] == "VÄRDET UNDERKÄNT: old leases" and ML.group(row) == "BEVAKAS"
    assert "140" not in ML._row(row)


def test_an_old_price_carries_its_day_and_a_newer_one_is_taken_from_the_nightly_run(tmp_path, monkeypatch):
    """48 of the 130 prices were from November on 23 December 2026."""
    from datetime import date, datetime, timedelta

    import pandas as pd

    from vss.fetch import write_cache
    today = date.today()
    old, new = (today - timedelta(days=n) for n in (40, 1))
    _repo(tmp_path, monkeypatch, [], [{"ticker": t, "status": "OUT", "kind": "rough", "base": 100.0} for t in ("OLD", "READ", "NOW")],
          {t: {"close": 80.0, "close_date": d.isoformat()} for t, d in (("OLD", old), ("READ", old), ("NOW", new))})
    (tmp_path / "data/cache").mkdir()
    frame = pd.DataFrame({"Close": [50.0, float("nan")]}, index=pd.DatetimeIndex([new, today]))
    write_cache(tmp_path / "data/cache", "READ", frame, datetime.now())
    rows = ML.load()
    assert ML._price(rows["OLD"]) == f"80 ({old})" and ML._price(rows["NOW"]) == "80"
    assert ML._price(rows["READ"]) == "50" and rows["READ"]["ratio"] == 2.0
    assert ML._price({"close": 9.0, "close_date": None}) == "9 (okänd dag)" and ML._price({"close": None, "close_date": None}) == "–"


def test_a_ratio_in_the_short_version_says_when_its_price_is_old():
    from datetime import date
    row = {"ticker": "X", "stopped": None, "name": "X", "status": "WATCH-PRICED", "close": 50.0, "bear": 60.0, "base": 100.0, "bull": None,
           "kind": "strike", "ratio": 2.0, "why": "", "next": None, "shares": None, "tier": 2}
    rows = {"X": {**row, "close_date": "2026-11-17"}, "Y": {**row, "ticker": "Y", "status": "PIPELINE", "close_date": date.today().isoformat()}}
    _, short = ML.render(rows)
    assert "BEVAKAS under linjen: X 2.00 (kurs 2026-11-17)" in short and "ATT GRANSKA, billigast: Y 2.00 [full värdering]" in short


def test_the_start_hook_says_why_the_list_could_not_be_built(tmp_path):
    """The hook threw the error away: a clone without its .venv only said
    "kunde inte byggas" (an outside review, 2026-12-23)."""
    import json
    import os
    import subprocess
    root = Path(__file__).resolve().parents[1]
    if not (root / "tools/mirror_public.sh").exists():
        import pytest
        pytest.skip("the public copy carries no start hook")
    hook = json.loads((root / ".claude/settings.json").read_text())["hooks"]["SessionStart"][0]["hooks"][0]["command"]

    def said(python=None):
        if python:
            (tmp_path / ".venv/bin").mkdir(parents=True, exist_ok=True)
            fake = tmp_path / ".venv/bin/python"
            fake.write_text("#!/bin/sh\n" + python)
            fake.chmod(0o755)
        run = subprocess.run(["sh", "-c", hook], capture_output=True, text=True, timeout=30,
                             env={**os.environ, "CLAUDE_PROJECT_DIR": str(tmp_path)})
        assert run.returncode == 0
        return run.stdout

    assert "kunde inte byggas" in said() and "not found" in said()
    broken = said("echo 'Traceback ...' >&2; echo 'KeyError: base' >&2; exit 1")
    assert broken.strip().endswith("KeyError: base") and "Traceback" not in broken
    assert said("echo 'a warning' >&2; echo 'HUVUDLISTAN 2026-12-23: 130 bolag'") == "HUVUDLISTAN 2026-12-23: 130 bolag\n"
