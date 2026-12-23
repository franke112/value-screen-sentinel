"""What a rule change does to EVERY name, not only the one that asked for it.

    .venv/bin/python tools/rule_impact.py --save /tmp/before.json   # on the old code
    (change the code)
    .venv/bin/python tools/rule_impact.py --diff /tmp/before.json   # on the new code
    .venv/bin/python tools/rule_impact.py --restrike                # the recorded values against today's rules

Review 2026-11-08 H1 and E155: the rulebook was adjusted name by name -- E148
for BKNG, E148.1 for PHM -- and a ruling's effect was measured, when it was,
on the names the session chose. This tool takes the newest record of every
name the queue holds, replays it under
the code as it stands, and runs E145's quality tests on its history file:
fv base, bear, bull, and Q1-Q5 pass / fail / not tested. `--diff` prints
every name whose value or test result moved, with the counts E152(2) asks a
ruling to state: up, down, newly passing, newly failing.

A replay reads the growth, the level of the cycle and the return on deals off
the record, where the strike of its day wrote them. A change to how THOSE are
read from the history moved nothing here ("41 unchanged", 2026-12-23) while a
new strike would have said something else. Each name is therefore also STRUCK
AGAIN from its store, its history and its events ledger, on the ledger's own
date and without a price; `--diff` compares those too, and `--restrike` sets
them beside the recorded values.

It writes nothing in the repository and judges nothing: a list of what moved.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import yaml  # noqa: E402

from vss import atomic, events as EV, history as HI, strike as ST  # noqa: E402
from vss.runrecord import RunRecord  # noqa: E402

def as_new_strike(rec: RunRecord) -> RunRecord:
    """The record as a strike TODAY would carry it, every other input the
    same: a record replays the rules of its date (E87), so a ruling that a
    new strike switches on with a flag is switched on here. A NEW RULING
    BEHIND A FLAG ADDS ITS FLAG HERE, or this tool cannot see it."""
    e = rec.e140
    if e is None:
        return rec
    return replace(rec, e140=replace(e, e154=True, e154_1=True))


MOVE = 0.0005          # a relative change below this is rounding, not a move
CASES = ("bear", "base", "bull")


def latest_records() -> dict[str, Path]:
    """The newest record of every struck name in the queue, the one every list
    shows. Not the one its strike document names: a ruling that re-values from
    the records (E154.1, E166) writes a record and no document, and 17 names
    were measured on the value before it (2026-12-23)."""
    q = yaml.safe_load((ROOT / "config/queue.yaml").read_text())
    rows = q["names"] if isinstance(q, dict) and "names" in q else q
    if isinstance(rows, dict):
        rows = next(v for v in rows.values() if isinstance(v, list))
    found = {r["ticker"]: ST.latest_record(r["ticker"])[0] for r in rows if r.get("kind") == "strike"}
    return {ticker: path for ticker, path in found.items() if path is not None}


def struck_again(ticker: str) -> dict:
    """The three values of a strike under the code as it stands, or `stops`
    with its reason. Nothing is written and no price is asked for."""
    try:
        ledger = EV.load_ledger(ticker)
        rec = ST.strike_one(ticker, as_of=ledger.dated, run_ts=datetime.now(timezone.utc),
                            stamp="rule-impact", ignore_gate=True, with_price=False).record
        return {c: rec.strike(getattr(rec.growth, c), case=c) for c in CASES}
    except Exception as exc:  # noqa: BLE001 -- a name that no longer strikes is itself a result
        said = " ".join(str(exc).split())
        return {"stops": said if len(said) <= 160 else said[:157] + "..."}


def _moves(a: dict, b: dict) -> list[str]:
    """What differs between two strikes of one name, in words."""
    if "stops" in a or "stops" in b:
        return [] if a.get("stops") == b.get("stops") else [
            f"stops: {b['stops']}" if "stops" in b else "no longer stops: " + ", ".join(
                f"{c} {b[c]:,.2f}" for c in CASES if c in b)]
    return [f"{c} {a[c]:,.2f} -> {b[c]:,.2f}" for c in CASES
            if a.get(c) is not None and b.get(c) is not None
            and abs(b[c] - a[c]) > MOVE * max(abs(a[c]), 1e-9)]


def restrike_lines(snap: dict) -> list[str]:
    """The recorded value of each name beside a strike of today."""
    lines, stops = [], 0
    for ticker, row in sorted(snap.items()):
        moved = _moves({c: row[c] for c in CASES if c in row}, row.get("restruck", {}))
        if moved:
            stops += "stops" in row["restruck"]
            lines.append(f"- {ticker}: " + "; ".join(moved))
    return [f"{len(snap)} recorded values: {len(snap) - len(lines)} would be struck the same today, "
            f"{len(lines) - stops} otherwise, {stops} would stop", *lines]


def snapshot() -> dict[str, dict]:
    snap = {}
    for ticker, path in sorted(latest_records().items()):
        row: dict = {"record": str(path.relative_to(ROOT)), "restruck": struck_again(ticker)}
        try:
            rec = as_new_strike(RunRecord.from_dict(json.loads(path.read_text())))
            row.update({c: rec.strike(getattr(rec.growth, c), case=c) for c in CASES})
        except Exception as exc:  # noqa: BLE001 -- a record that no longer values is itself a result
            row["error"] = f"{type(exc).__name__}: {exc}"[:160]
            snap[ticker] = row
            continue
        h, e = HI.load(ticker), rec.e140
        if h is not None and e is not None and e.e142 is not None and e.tax_rate is not None:
            try:
                parts, legs = rec.e142_parts(), rec.legs()
                tests = HI.quality(h, tax=e.tax_rate, fcf0=parts["fcf0"], net_debt=-legs.net_cash,
                                   roiic_base=e.e142.roiic_base, repeat_buyer=e.e142.repeat_buyer,
                                   rate=rec.rate.rate)
                row["tests"] = {t.name: t.passed for t in tests}
            except Exception as exc:  # noqa: BLE001
                row["tests_error"] = f"{type(exc).__name__}: {exc}"[:160]
        snap[ticker] = row
    return snap


def diff(before: dict, after: dict) -> list[str]:
    lines, up, down, newly_pass, newly_fail = [], 0, 0, 0, 0
    for t in sorted(set(before) | set(after)):
        a, b = before.get(t, {}), after.get(t, {})
        notes = []
        if a.get("error") != b.get("error"):
            notes.append(f"error {a.get('error')!r} -> {b.get('error')!r}")
        x, y = a.get("base"), b.get("base")
        if x is not None and y is not None and abs(y - x) > MOVE * max(abs(x), 1e-9):
            notes.append(f"base {x:,.2f} -> {y:,.2f} ({(y / x - 1) if x else float('nan'):+.1%})")
            up += y > x
            down += y < x
        for name in sorted(set(a.get("tests", {})) | set(b.get("tests", {}))):
            p, q = a.get("tests", {}).get(name), b.get("tests", {}).get(name)
            if p != q:
                notes.append(f"{name} {p} -> {q}")
                newly_pass += q is True and p is not True
                newly_fail += q is False and p is not False
        if "restruck" in a and "restruck" in b:
            notes += [f"struck again: {m}" for m in _moves(a["restruck"], b["restruck"])]
        if notes:
            lines.append(f"- {t}: " + "; ".join(notes))
    head = (f"{len(after)} names: base {up} up, {down} down, "
            f"{len(after) - up - down} unchanged; tests {newly_pass} newly passing, "
            f"{newly_fail} newly failing")
    return [head, *lines]


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--save", type=Path, help="write the snapshot of the code as it stands")
    g.add_argument("--diff", type=Path, help="compare the code as it stands with a saved snapshot")
    g.add_argument("--restrike", action="store_true",
                   help="set each recorded value beside a strike under today's rules")
    return ap


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    # the stores are named from the repository's root: from another folder every
    # name "would stop" (the reviewer of round 28, 2026-12-23)
    with contextlib.chdir(ROOT):
        now = snapshot()
    if a.restrike:
        print("\n".join(restrike_lines(now)))
    elif a.save:
        atomic.write_text(a.save, json.dumps(now, indent=1))
        print(f"{len(now)} names saved to {a.save}")
    else:
        print("\n".join(diff(json.loads(a.diff.read_text()), now)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
