"""Every test, in two halves at once: about a minute on the two-core machine.

    .venv/bin/python tools/run_tests.py            # all
    .venv/bin/python tools/run_tests.py xbrl gate  # the files whose name holds one of these words

The files are dealt out by size, the largest first. Prints the failures and
one line of counts; exit 1 if anything failed.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HALVES = 2      # the machine has two cores and 3.8 GB


def deal(files: list[Path], hands: int = HALVES) -> list[list[Path]]:
    out, load = [[] for _ in range(hands)], [0] * hands
    for f in sorted(files, key=lambda p: (-p.stat().st_size, p.name)):
        i = load.index(min(load))
        out[i].append(f)
        load[i] += f.stat().st_size
    return [h for h in out if h]


def counts(text: str) -> dict[str, int]:
    last = next((ln for ln in reversed(text.splitlines()) if re.search(r"\d+ (passed|failed|error)", ln)), "")
    return {w.rstrip("s") if w == "errors" else w: int(n)
            for n, w in re.findall(r"(\d+) (passed|failed|skipped|errors?)", last)}


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("words", nargs="*", help="only the test files whose name holds one of these words")
    return ap


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    files = [p for p in (ROOT / "tests").glob("test_*.py")
             if not a.words or any(w in p.name for w in a.words)]
    if not files:
        print("no test file by that name")
        return 1
    runs = [subprocess.Popen([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *map(str, h)],
                             cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for h in deal(files)]
    total: dict[str, int] = {}
    bad = 0
    for text, run in [(r.communicate()[0], r) for r in runs]:
        found = counts(text)
        for k, v in found.items():
            total[k] = total.get(k, 0) + v
        if run.returncode:
            bad += 1
            lines = [ln[:220] for ln in text.splitlines() if ln.startswith(("FAILED", "ERROR "))]
            print("\n".join(lines or text.splitlines()[-15:]))
    print(", ".join(f"{v} {k}" for k, v in total.items()) or "nothing ran")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
