"""Run the mechanical read-back (vss/quotecheck.py) over every store and
print one line per figure that did NOT pass, plus the counts. SHADOW: it
writes nothing -- unless --apply names a store.

    .venv/bin/python tools/quotecheck.py            # UNVERIFIED figures
    .venv/bin/python tools/quotecheck.py --all      # verified hand reads too
    .venv/bin/python tools/quotecheck.py --apply X  # E131: mark X's PASSes

--apply X sets `status: VERIFIED` and `verified_kind: machine_read_back` on
every UNVERIFIED figure of config/manual/X.yaml whose verdict is PASS or
PASS (near), and on nothing else (E131). Every other line is kept.
E149: never on a figure whose line a machine chose (origin esef-ixbrl or
llm-pdf); those are printed for the owner, who alone verifies them.
"""
import argparse
import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vss import atomic  # noqa: E402
from vss import quotecheck as Q  # noqa: E402


def _entry_start(lines, where):
    """The line index where `where`'s entry opens, or None."""
    block, _, label = where.partition(" ")
    if block == "annual":
        key = f"  - fiscal_year: {label}"
    elif block == "periods":
        key = f"  - period: {label}"
    else:
        key = "roll_forward:"
    return next((i for i, line in enumerate(lines) if line == key), None)


def apply(ticker):
    """E131: mark the store's passing UNVERIFIED figures, nothing else."""
    path = Path("config/manual") / f"{ticker}.yaml"
    passed = [r for r in Q.check_store(path)
              if r.verdict.startswith("PASS") and r.status == "UNVERIFIED"]
    # E149: a figure whose line a machine chose (esef-ixbrl, llm-pdf) is
    # never verified here; only the owner flips it
    checks = [r for r in passed if not r.machine_chosen]
    for r in passed:
        if r.machine_chosen:
            print(f"E149: NOT marked, owner verifies -- {ticker} {r.where} {r.name} ({r.verdict})")
    before = path.read_text(encoding="utf-8")
    lines = before.split("\n")
    marked = []
    for r in checks:
        start = _entry_start(lines, r.where)
        if start is None:
            continue
        indent = "    " if r.where.startswith("roll_forward") else "      "
        name_at = next((i for i in range(start + 1, len(lines))
                        if lines[i] == f"{indent}{r.name}:"), None)
        if name_at is None:
            continue
        for i in range(name_at + 1, len(lines)):
            if not lines[i].startswith(indent + "  "):
                break
            if lines[i].strip() == "status: UNVERIFIED":
                lines[i] = f"{indent}  status: VERIFIED"
                lines.insert(i + 1, f"{indent}  verified_kind: machine_read_back")
                block, _, label = r.where.partition(" ")
                marked.append((block, label, r.name))
                break
    atomic.write_text(path, Q.only_marked(before, "\n".join(lines), marked, "machine_read_back"))
    for m in marked:
        print("VERIFIED (machine_read_back)", ticker, *m)
    print(f"{ticker}: {len(marked)} of {len(checks)} passing figure(s) marked")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="The mechanical read-back over every store in "
                    "config/manual: one line per figure that did NOT pass, "
                    "then the counts. Writes nothing unless --apply names a store.")
    ap.add_argument("--all", action="store_true",
                    help="check the VERIFIED hand reads too (default: "
                         "UNVERIFIED figures only)")
    ap.add_argument("--apply", metavar="TICKER", default=None,
                    help="E131: set `status: VERIFIED` and `verified_kind: "
                         "machine_read_back` on TICKER's UNVERIFIED figures "
                         "that PASS, and on nothing else. Never on a figure "
                         "whose line a machine chose (E149)")
    return ap


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    if a.apply:
        apply(a.apply)
        return 0
    rows = []
    for p in sorted(Path("config/manual").glob("*.yaml")):
        if p.stem != "TEMPLATE":
            rows += Q.check_store(p, include_verified=a.all)
    for r in rows:
        if not r.verdict.startswith("PASS"):
            missing = [q for q, v in r.quotes.items() if v == Q.MISSING]
            print(f"{r.verdict:20} {r.ticker:10} {r.where:22} {r.name}={r.value}"
                  + (f"  missing: {missing[0][:90]!r}" if missing else "")
                  + (f"  {r.searches[0]}" if r.searches else ""))
    print(len(rows), dict(collections.Counter(r.verdict for r in rows)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
