"""The improvement loop's answer key: what it must never do is flatter."""
from __future__ import annotations

import ast
import json

import pytest

from tools import run_tests as RT
from tools import scoreboard as SB


def test_the_key_is_written_once():
    with pytest.raises(SystemExit, match="written once"):
        SB.freeze()


def test_the_key_holds_out_a_third_and_the_table_says_so():
    key = json.loads(SB.FACIT.read_text())
    held = [n for n in key["names"] if n["set"] == "held-out"]
    assert len(held) == 8 and len(key["names"]) == 24 and len(key["sample"]) == SB.SAMPLE


def test_a_worse_number_is_called_worse_whichever_way_it_counts():
    before = {"measures": {k: 10 for k, *_ in SB.MEASURES}}
    now = {"measures": {k: 11 for k, *_ in SB.MEASURES}}
    _, worse = SB.table(now, before)
    assert set(worse) == {k for k, _, _, sign in SB.MEASURES if sign < 0}
    _, worse = SB.table(before, now)
    assert set(worse) == {k for k, _, _, sign in SB.MEASURES if sign > 0}


@pytest.mark.parametrize("body, silent", [
    ("return None", True), ("pass", True), ("x = 1", True),
    ("log.warning('no')", False), ("raise", False), ("why = exc", False)])
def test_a_silent_handler_is_one_that_leaves_no_trace(tmp_path, monkeypatch, body, silent):
    p = tmp_path / "m.py"
    p.write_text(f"def f():\n    try:\n        g()\n    except Exception as exc:\n        {body}\n")
    monkeypatch.setattr(SB, "ROOT", tmp_path)
    monkeypatch.setattr(SB, "code_files", lambda: [p])
    assert SB.silence()[0]["silent_handlers"] == int(silent)


def test_a_named_error_is_not_a_catch_all():
    h = next(n for n in ast.walk(ast.parse("try:\n    f()\nexcept ValueError:\n    pass"))
             if isinstance(n, ast.ExceptHandler))
    assert not SB._broad(h)


def test_every_fault_is_planted_somewhere():
    _, rows = SB.gates()
    assert not [name for name, (_, _, planted) in rows.items() if not planted]


def test_the_halves_hold_every_file_once(tmp_path):
    files = []
    for i in range(9):
        f = tmp_path / f"test_{i}.py"
        f.write_text("x" * (i + 1) * 10)
        files.append(f)
    hands = RT.deal(files)
    assert sorted(p for h in hands for p in h) == sorted(files) and len(hands) == 2
    assert RT.counts("3 failed, 10 passed, 1 skipped in 2.0s") == {"failed": 3, "passed": 10, "skipped": 1}
