"""Every run record gives the figures it gave (improvement round 30, 2026-12-23).

A record replays the rules of its own date (E87), so nothing that comes later
may move what it says. `fixtures/strikes/record_values.json` holds, for the
188 records on file that day, the value in each case, at the low end of the
deals, at both ends of the rate band, the growth a price of four fifths of it
implies, and how much a tenth on each leg moves it. A record written later is
not in the file and is not asked for.

A RULING THAT REACHES BACK is the only reason to write the file again:

    .venv/bin/python -m tests.test_record_values
"""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from tests._records import synthetic_record
from vss import runrecord as R
from vss import valuation as V

ROOT = Path(__file__).resolve().parents[1]
KEPT = ROOT / "tests/fixtures/strikes/record_values.json"


def figures(path: Path) -> dict:
    """What one record says, or the kind of its refusal."""
    record = R.RunRecord.from_dict(json.loads(path.read_text(encoding="utf-8")))
    try:
        base = record.strike()
    except R.RecordError:
        return {"refuses": True}
    band = record.band()
    out = {"base": base, "band": [band.low, band.high], "low_deals": record.at_deal_end("low"),
           "growth_at_four_fifths": record.implied_growth(0.8 * base) if base > 0 else None,
           "legs": record.sensitivity()}
    for case in ("bear", "bull"):
        growth = getattr(record.growth, case)
        if growth is not None:
            out[case] = record.strike(growth, case=case)
            out[f"{case}_by_rate"] = record.strike(growth)        # the case is read off the rate
    return out


def _flat(tree, where=""):
    if isinstance(tree, dict):
        return {k2: v2 for k, v in tree.items() for k2, v2 in _flat(v, f"{where}.{k}").items()}
    if isinstance(tree, list):
        return {k2: v2 for i, v in enumerate(tree) for k2, v2 in _flat(v, f"{where}[{i}]").items()}
    return {where: tree}


def test_every_record_says_what_it_said():
    kept = json.loads(KEPT.read_text(encoding="utf-8"))
    assert len(kept) >= 188
    moved = []
    for name, was in kept.items():
        now, was = _flat(figures(ROOT / "reference/run-records" / name)), _flat(was)
        moved += [f"{name}{k}: {was.get(k)} -> {now.get(k)}" for k in sorted({*now, *was})
                  if now.get(k) != was.get(k)
                  and not (isinstance(now.get(k), float) and isinstance(was.get(k), (int, float))
                           and now[k] == pytest.approx(was[k], rel=1e-9, abs=1e-9))]
    assert not moved, "\n".join(moved[:20])


# --- the parts no record on file walks --------------------------------------

def _bare(value=50.0, **changes):
    return replace(synthetic_record("X", "USD", value), **changes)


def test_an_adjustment_moves_the_value_its_own_way():
    """The synthetic record is 50 of cash, one share and no flow."""
    record = _bare()
    assert record._strike_unchecked(net_cash_adjustment=10.0) == pytest.approx(60.0)
    assert record._strike_unchecked(shares_adjustment=1.0) == pytest.approx(25.0)
    flow = V.equity_value_per_share(fcf0=3.0, growth=0.0, net_cash=50.0, shares=1.0,
                                    rate=record.rate.rate)
    assert record._strike_unchecked(fcf0_adjustment=3.0) == pytest.approx(flow) and flow > 50.0


def test_two_unknown_legs_are_summed_by_direction_and_the_larger_taken():
    legs = (R.Undetermined("a", 2.0, direction=R.BOUND_REDUCES), R.Undetermined("b", 1.0, direction=R.BOUND_REDUCES),
            R.Undetermined("c", 1.0, direction=R.BOUND_RAISES))
    record = _bare(undetermined=legs)
    down = V.equity_value_per_share(fcf0=-3.0, growth=0.0, net_cash=50.0, shares=1.0, rate=record.rate.rate)
    fraction, move, named = record.tolerance()
    assert move == pytest.approx(50.0 - down) and fraction == pytest.approx(move / 50.0)
    assert "a UNDETERMINED, bounded at 2, can only LOWER" in named and "c UNDETERMINED, bounded at 1, can only RAISE" in named
    raised = _bare(undetermined=(R.Undetermined("c", 4.0, direction=R.BOUND_RAISES),))
    up = V.equity_value_per_share(fcf0=4.0, growth=0.0, net_cash=50.0, shares=1.0, rate=record.rate.rate)
    assert raised.tolerance()[1] == pytest.approx(up - 50.0)


def test_the_case_a_growth_rate_strikes():
    record = _bare(growth=R.Growth(base=0.03, bear=0.01, bull=0.05, view_file="x"))
    assert [record.case_of(g) for g in (None, 0.03, 0.01, 0.05, 0.02)] == ["base", "base", "bear", "bull", "base"]
    flat = _bare(growth=R.Growth(base=0.03, bear=0.03, bull=0.03, view_file="x"))
    assert flat.case_of(0.03) == "base"


def test_a_gap_is_flagged_by_its_size_and_a_ratio_by_its_band():
    gap = R.Disagreement("d", 120.0, 100.0)
    assert gap.measurable and gap.gap == pytest.approx(0.20) and gap.flagged and gap.measure == "+20.0%"
    assert R.Disagreement("d", -120.0, -100.0).gap == pytest.approx(-0.20)       # ours is the smaller
    assert not R.Disagreement("d", 100.5, 100.0).flagged
    for ours, theirs in ((None, 100.0), (100.0, None), (100.0, 0.0)):
        blank = R.Disagreement("d", ours, theirs)
        assert not blank.measurable and blank.gap is None and blank.ratio is None and not blank.flagged
    ratio = R.Disagreement("d", 3.0, 2.0, kind="ratio", band=(0.5, 1.6))
    assert ratio.ratio == 1.5 and not ratio.flagged and ratio.measure == "1.50x"
    assert replace(ratio, ours=4.0).flagged and replace(ratio, ours=0.5).flagged
    assert not replace(ratio, ours=4.0, band=None).flagged


def test_a_disagreement_names_the_unverified_side():
    gap = R.Disagreement("d", 120.0, 100.0, comparator_field="net_debt_stated", comparator_page="p. 7")
    assert "`net_debt_stated` is an UNVERIFIED automatic figure (p. 7)" in gap.verify_line()
    assert "Yours to judge" in replace(gap, comparator_verified=True).verify_line()
    assert replace(gap, comparator_field="").verify_line() == ""
    assert replace(gap, ours=100.5).verify_line() == ""


if __name__ == "__main__":
    KEPT.write_text(json.dumps({p.name: figures(p) for p in sorted((ROOT / "reference/run-records").glob("*.json"))},
                               indent=0) + "\n", encoding="utf-8")
    print(KEPT, KEPT.stat().st_size)
