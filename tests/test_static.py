"""What can be seen without running the code (improvement round 6, 2026-12-22).

`tools/fetch_mfn.py` used a name of another function in its error path and
would have crashed there; nothing had ever run that line. A name that does
not exist, a key given twice and a value nobody reads are now a failed test.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from pyflakes import api, messages, reporter

ROOT = Path(__file__).resolve().parents[1]

#: every one of these is a fault or hides one
FAULTS = (messages.UndefinedName, messages.UndefinedLocal, messages.UndefinedExport,
          messages.MultiValueRepeatedKeyLiteral, messages.MultiValueRepeatedKeyVariable,
          messages.UnusedVariable, messages.ReturnOutsideFunction, messages.IfTuple,
          messages.AssertTuple, messages.IsLiteral, messages.RaiseNotImplemented,
          messages.PercentFormatMissingArgument, messages.StringDotFormatMissingArgument,
          messages.DuplicateArgument, messages.DefaultExceptNotLast,
          # an f with nothing to fill in is a forgotten figure until someone looks
          messages.FStringMissingPlaceholders)


class _Found(reporter.Reporter):
    def __init__(self):
        self.lines: list[str] = []

    def unexpectedError(self, filename, msg):
        self.lines.append(f"{filename}: {msg}")

    def syntaxError(self, filename, msg, lineno, offset, text):
        self.lines.append(f"{filename}:{lineno}: {msg}")

    def flake(self, message):
        if isinstance(message, FAULTS):
            self.lines.append(str(message))


@pytest.mark.parametrize("folder", ["vss", "tools"])
def test_no_name_that_does_not_exist_and_no_value_nobody_reads(folder):
    found = _Found()
    for path in sorted((ROOT / folder).rglob("*.py")):
        api.check(path.read_text(encoding="utf-8"), str(path.relative_to(ROOT)), found)
    assert not found.lines, "\n".join(found.lines)


@pytest.mark.parametrize("folder", ["vss", "tools"])
def test_no_import_that_nothing_uses(folder):
    """62 of them on 2026-12-23. One that is there for its callers says so
    with `noqa` on its first line."""
    left = []
    for path in sorted((ROOT / folder).rglob("*.py")):
        lines = path.read_text(encoding="utf-8").splitlines()

        class Imports(_Found):
            def flake(self, message):
                if isinstance(message, messages.UnusedImport) and "noqa" not in lines[message.lineno - 1]:
                    self.lines.append(str(message))
        found = Imports()
        api.check("\n".join(lines) + "\n", str(path.relative_to(ROOT)), found)
        left += found.lines
    assert not left, "\n".join(left)


def test_no_test_is_replaced_by_a_later_one_of_the_same_name():
    """The second `def` wins and the first is never run."""
    import ast
    twice = []
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        seen: set[str] = set()
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test"):
                if node.name in seen:
                    twice.append(f"{path.name}:{node.lineno} {node.name}")
                seen.add(node.name)
    assert not twice, twice


def test_no_function_or_constant_that_nothing_uses():
    """27 of them on 2026-12-23; one was a label that would have said 3.2 % a
    year for a share at 0.73 of its value. A name counts as used where the
    program or a tool writes it a second time; one kept for the tests alone is
    in KEPT."""
    import ast
    import re
    from collections import Counter
    #: read by tests only, as a second way to the same figure or as a helper of theirs
    kept = {"fields_known_at", "PROVENANCE_BACKFILL", "country_of", "TIED_PREFIX", "BUY_SIDE_KINDS",
            "held_on", "SOURCE_DOCUMENT", "reverses_around", "NO_FIELD", "render_readiness_table",
            "has_band", "price_missing", "median_turnover", "read_fetch_status", "conclusive",
            "net_shares", "GATE3_LEVERAGE_MAX"}
    text = {p: p.read_text(encoding="utf-8") for d in ("vss", "tools") for p in (ROOT / d).rglob("*.py")}
    uses = Counter(w for t in text.values() for w in re.findall(r"\w+", t))
    dead = []
    for path, t in text.items():
        tree = ast.parse(t)
        names = [(n.name, n.lineno) for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
        for n in tree.body:
            for target in (n.targets if isinstance(n, ast.Assign) else
                           [n.target] if isinstance(n, ast.AnnAssign) else []):
                if isinstance(target, ast.Name):
                    names.append((target.id, n.lineno))
        # a method the standard library calls by its name
        dead += [f"{path.relative_to(ROOT)}:{line} {name}" for name, line in names
                 if uses[name] == 1 and name not in kept
                 and not name.startswith(("__", "visit_", "do_", "handle_", "log_message"))]
    assert not dead, "\n".join(dead)
