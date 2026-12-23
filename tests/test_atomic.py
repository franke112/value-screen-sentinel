"""A file is replaced whole or not at all (improvement round 9, 2026-12-23)."""
from __future__ import annotations

import csv
import os
import re
from pathlib import Path

import pytest

from vss import atomic

ROOT = Path(__file__).resolve().parents[1]


def test_the_text_is_there_and_nothing_beside_it(tmp_path):
    f = tmp_path / "a.yaml"
    atomic.write_text(f, "å: 1\n")
    atomic.write_text(f, "å: 2\n")
    assert f.read_bytes() == "å: 2\n".encode() and os.listdir(tmp_path) == ["a.yaml"]


@pytest.mark.parametrize("step", ["fsync", "replace"])
def test_a_write_that_fails_leaves_the_file_as_it_was(tmp_path, monkeypatch, step):
    f = tmp_path / "watchlist.yaml"
    f.write_text("before")

    def full(*a, **k):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(atomic.os, step, full)
    with pytest.raises(OSError):
        atomic.write_text(f, "after")
    assert f.read_text() == "before" and os.listdir(tmp_path) == ["watchlist.yaml"]


def test_the_mode_and_a_link_are_kept(tmp_path):
    f, link = tmp_path / "f", tmp_path / "link"
    f.write_text("x")
    os.chmod(f, 0o600)
    link.symlink_to(f)
    atomic.write_text(link, "y")
    assert link.is_symlink() and f.read_text() == "y" and f.stat().st_mode & 0o777 == 0o600
    new, plain = tmp_path / "new", tmp_path / "plain"
    atomic.write_text(new, "")
    plain.write_text("")
    assert new.stat().st_mode == plain.stat().st_mode


def test_a_table_that_breaks_half_way_is_not_written(tmp_path):
    f = tmp_path / "ranking.csv"
    with atomic.opened(f) as out:
        csv.writer(out, lineterminator="\n").writerows([["a", "å"], [1, 2]])
    assert f.read_bytes() == "a,å\n1,2\n".encode()
    with pytest.raises(RuntimeError):
        with atomic.opened(f) as out:
            out.write("half")
            raise RuntimeError
    assert f.read_bytes() == "a,å\n1,2\n".encode()


def test_no_module_fills_a_file_in_place():
    # ... nor a tool a timer runs
    timed = {ROOT / m for unit in (ROOT / "deploy").glob("*.service")
             for m in re.findall(r"tools/\w+\.py", unit.read_text())} | {
        ROOT / "tools" / f"{x}.py" for x in ("cross_verify", "build_queue", "master_list", "build_universe")}
    loose = [f"{p.name}:{i}" for p in sorted({*(ROOT / "vss").glob("*.py"), *timed}) if p.name != "atomic.py"
             for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
             if not line.startswith("#") and not re.search(r"ENTITIES\.write_text\(|\btmp\.write_bytes\(", line) and re.search(r"(?<!atomic)\.write_(text|bytes)\(|\bopen\([^)]*[\"']w|\.to_(csv|json|parquet|pickle)\([^)]", line)]
    assert not loose, loose


def test_every_file_a_timer_may_write_alone_is_written_in_place():
    """A sandbox that opens ONE file of a folder lets nothing be made beside
    it: `mfn_entities.yaml` is that file, and a swap would fail every night."""
    alone = set()
    for unit in (ROOT / "deploy").glob("*.service"):
        for line in unit.read_text().splitlines():
            if line.startswith("ReadWritePaths="):
                alone |= {Path(x).name for x in line.split("=", 1)[1].split() if Path(x).suffix}
    assert alone == {"mfn_entities.yaml"}
    assert "ENTITIES.write_text(" in (ROOT / "tools" / "fetch_mfn.py").read_text()


def test_a_price_file_cut_short_by_a_full_disk_is_as_it_was(tmp_path, monkeypatch):
    """Half a file was read as whole: the last close 1.00 for 100.40, or years
    of history gone, and nothing said so (measured 2026-12-23)."""
    from datetime import datetime

    import pandas as pd

    from vss import fetch as F
    held = pd.DataFrame({"Close": [100.0, 100.4]}, index=pd.DatetimeIndex(["2026-12-20", "2026-12-21"]))
    F.write_cache(tmp_path, "X", held, datetime(2026, 12, 21, 22, 30))
    before = F.cache_paths(tmp_path, "X")[0].read_bytes()

    def full(*a):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(atomic.os, "fsync", full)
    with pytest.raises(OSError):
        F.write_cache(tmp_path, "X", held * 2, datetime(2026, 12, 22, 22, 30))
    assert F.cache_paths(tmp_path, "X")[0].read_bytes() == before
    assert not list(tmp_path.glob("*.part"))
