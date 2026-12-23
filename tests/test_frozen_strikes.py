"""Nine real names, struck from files that never change (improvement round 27,
2026-12-23).

`fixtures/strikes/` holds the store, the history, the events ledger and the
last record of nine names as they stood on 2026-12-23, chosen so that they
walk 99 of every 100 lines a strike walks in any of our names. Each is struck
from scratch, and the record and the document it prints must be the ones in
`expected/`, to the last digit.

Of the faults planted one at a time in `runrecord.py`, the tests before this
one let about a third through: a minus for a plus in the net debt among them.

A RULING THAT MOVES A VALUE MOVES THESE, and that is the point: run

    .venv/bin/python -m tests.test_frozen_strikes

read the difference in git name by name, and commit it with the ruling. A
change that was not meant to move a value has no business here.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from unittest import mock

import pytest

from vss import events as EV, strike as S

HERE = Path(__file__).resolve().parent / "fixtures" / "strikes"
NAMES = sorted(p.stem for p in (HERE / "manual").glob("*.yaml"))


def struck(ticker: str) -> tuple[str, str]:
    """(the record, the document) of a strike on the ledger's own date."""
    ledger = EV.load_ledger(ticker, directory=HERE / "events")
    with mock.patch.object(S, "settled_close", lambda *a, **k: (100.0, date(2026, 12, 22))), \
            mock.patch.object(S, "_tier_in_force", lambda *a, **k: 2), \
            mock.patch.object(S, "tool_commit", lambda stamp: "frozen"), \
            mock.patch.object(S.HI, "check", lambda history: []):      # it asks for the reports in sources/
        s = S.strike_one(ticker, as_of=ledger.dated, stamp="frozen", ignore_gate=True,
                         run_ts=datetime(2026, 12, 23, tzinfo=timezone.utc),
                         manual_dir=HERE / "manual", records_dir=HERE / "records",
                         events_dir=HERE / "events", history_dir=HERE / "history")
        record = s.record.to_dict()
        record["values"] = {case: s.record.strike(getattr(s.record.growth, case), case=case)
                            for case in ("bear", "base", "bull")}
        document = S.document(s)
    return (json.dumps(record, indent=1, ensure_ascii=False, sort_keys=True) + "\n").replace(
        str(HERE.parents[2]), "."), document.replace(str(HERE.parents[2]), ".").rstrip() + "\n"


def _near(a, b, where=""):
    """The first place two records differ; a figure to twelve digits, for
    another machine's last bit."""
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return f"{where}: {sorted(set(a) ^ set(b))}"
        return next((w for k in a if (w := _near(a[k], b[k], f"{where}.{k}"))), None)
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return next((w for i, (x, y) in enumerate(zip(a, b)) if (w := _near(x, y, f"{where}[{i}]"))), None)
    if isinstance(a, float) and isinstance(b, (int, float)):
        return None if a == pytest.approx(b, rel=1e-12, abs=1e-12) else f"{where}: {b} -> {a}"
    return None if a == b else f"{where}: {b!r} -> {a!r}"


@pytest.mark.parametrize("ticker", NAMES)
def test_a_strike_from_unchanged_files_gives_the_same_record_and_document(ticker):
    record, document = struck(ticker)
    kept = json.loads((HERE / "expected" / f"{ticker}.json").read_text(encoding="utf-8"))
    assert _near(json.loads(record), kept) is None
    assert document == (HERE / "expected" / f"{ticker}.md").read_text(encoding="utf-8")


def test_the_nine_names_are_there():
    assert len(NAMES) == 9


if __name__ == "__main__":
    for name in NAMES:
        rec, doc = struck(name)
        (HERE / "expected" / f"{name}.json").write_text(rec, encoding="utf-8")
        (HERE / "expected" / f"{name}.md").write_text(doc, encoding="utf-8")
        print(name, json.loads(rec)["values"])
