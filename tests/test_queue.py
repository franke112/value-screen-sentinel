"""`vss queue`: the lines, the zones, and the rule that a change is said once."""
from __future__ import annotations

from datetime import date

import yaml

from vss import queue as Q


def _queue(tmp_path, rows):
    p = tmp_path / "queue.yaml"
    p.write_text(yaml.safe_dump({"names": rows}))
    return p


def _run(tmp_path, rows, prices, *, asof=date(2026, 11, 5), reports=None):
    sent: list[list[str]] = []
    seen, text, _ = Q.run_queue(
        asof=asof, queue_path=_queue(tmp_path, rows),
        state_path=tmp_path / "state.json", report_dir=tmp_path,
        price=lambda t: ("2026-11-04", prices.get(t)),
        reports=lambda r, s, u: (reports or {}).get(r.ticker, []),
        headlines=None, poster=lambda lines, title=None: sent.append(list(lines)) or "ok")
    return seen, sent[-1], text


STRIKE_T3 = {"ticker": "AAA", "kind": "strike", "ccy": "USD", "base": 100.0, "tier": 3,
             "status": "WATCH-PRICED"}
NO_TIER = {"ticker": "BBB", "kind": "strike", "ccy": "USD", "base": 100.0, "status": "PIPELINE"}
ROUGH = {"ticker": "CCC", "kind": "rough", "ccy": "SEK", "base": 100.0, "status": "OFF-WATCHLIST"}


def test_buy_line_is_base_times_tier_cushion():
    r = Q.Row.from_dict(STRIKE_T3)
    assert Q.buy_line(r) == 65.0 and Q.look_line(r) is None


def test_look_line_without_tier_is_wider_for_a_rough_value():
    assert Q.look_line(Q.Row.from_dict(NO_TIER)) == 85.0
    assert Q.look_line(Q.Row.from_dict(ROUGH)) == 75.0
    assert Q.buy_line(Q.Row.from_dict(ROUGH)) is None


def test_a_zone_is_said_once_not_every_night(tmp_path):
    _, first, _ = _run(tmp_path, [STRIKE_T3], {"AAA": 60.0})
    assert len(first) == 1 and first[0].startswith("UNDER MBP AAA")
    _, second, _ = _run(tmp_path, [STRIKE_T3], {"AAA": 59.0}, asof=date(2026, 11, 6))
    assert second == []


def test_reentering_a_zone_is_said_again_after_two_weeks_or_five_percent_lower(tmp_path):
    """2026-12-21: LOPE and EVO.ST rested on their lines and were sent two and
    three times. Until then every re-entry was said."""
    _run(tmp_path, [NO_TIER], {"BBB": 84.0})
    _run(tmp_path, [NO_TIER], {"BBB": 90.0}, asof=date(2026, 11, 6))
    _, wobble, _ = _run(tmp_path, [NO_TIER], {"BBB": 83.0}, asof=date(2026, 11, 7))
    assert wobble == []
    _run(tmp_path, [NO_TIER], {"BBB": 90.0}, asof=date(2026, 11, 8))
    _, lower, _ = _run(tmp_path, [NO_TIER], {"BBB": 79.0}, asof=date(2026, 11, 9))
    assert len(lower) == 1 and lower[0].startswith("TITTA BBB")
    _run(tmp_path, [NO_TIER], {"BBB": 90.0}, asof=date(2026, 11, 10))
    _, later, _ = _run(tmp_path, [NO_TIER], {"BBB": 84.0}, asof=date(2026, 11, 23))
    assert len(later) == 1


def test_a_night_without_a_price_does_not_say_the_line_again(tmp_path):
    _run(tmp_path, [NO_TIER], {"BBB": 80.0})
    seen, _, _ = _run(tmp_path, [NO_TIER], {"BBB": None}, asof=date(2026, 11, 24))
    assert seen[0].zone == "no-price"
    _, back, _ = _run(tmp_path, [NO_TIER], {"BBB": 80.0}, asof=date(2026, 11, 25))
    assert back == []


def test_no_notify_marks_nothing_as_said(tmp_path):
    """`--no-notify` used to save the state: the alert was never sent."""
    qp = tmp_path / "q.yaml"
    qp.write_text(yaml.safe_dump({"names": [NO_TIER]}))
    sent = []
    kw = dict(queue_path=qp, state_path=tmp_path / "s.json", report_dir=tmp_path,
              price=lambda t: ("2026-11-06", 80.0), reports=lambda r, a, b: [], headlines=None,
              poster=lambda lines, title=None: sent.extend(lines) or "sent")
    Q.run_queue(asof=date(2026, 11, 6), notify=False, remember=False, **kw)
    assert (tmp_path / "QUEUE-2026-11-06.md").exists() and not (tmp_path / "s.json").exists()
    Q.run_queue(asof=date(2026, 11, 7), notify=True, **kw)
    assert len(sent) == 1 and sent[0].startswith("TITTA BBB")


def test_the_implied_growth_is_read_in_the_money_of_the_accounts():
    """2026-12-21: BETS-B.ST trades in kronor on a euro record, and the
    kronor price was put to the euro record: 22.3 % implied at 0.70x base.
    At the base price the implied growth is the record's own."""
    for t in ("BETS-B.ST", "EVO.ST", "AUTO.L", "GNTX"):
        r = next(x for x in Q.load_queue() if x.ticker == t)
        sv = Q.sensitivity_for(r, r.base_struck or r.base)
        assert abs(sv["implied"] - sv["g"]) < 0.003, (t, sv)
        assert abs(sv["fv_g"] / (r.base_struck or r.base) - 1) < 0.02, (t, sv)


def test_a_dropped_name_gets_no_price_line_and_its_report_is_in_the_report(tmp_path):
    row = dict(NO_TIER, ticker="DDD", status="DROPPED")
    seen, sent, text = _run(tmp_path, [row], {"DDD": 10.0},
                            reports={"DDD": ["2026-11-04 10-Q"]})
    assert seen[0].zone == "dropped"
    assert sent == []                                  # owner 2026-11-09: only what changes the outcome
    assert "RAPPORT 2026-11-04 10-Q" in text


def test_a_gated_name_in_its_zone_is_not_sent_until_the_gate_lifts(tmp_path):
    row = dict(NO_TIER, ticker="GGG", status="WATCH-GATED", gate_until="2026-11-10",
               gate_event="Q3 report")
    seen, sent, text = _run(tmp_path, [row], {"GGG": 70.0})
    assert seen[0].zone == "look" and sent == []
    assert "GGG" in text                     # shown in the report all the same
    _, lifted, _ = _run(tmp_path, [row], {"GGG": 70.0}, asof=date(2026, 11, 10))
    assert any(x.startswith("SPÄRR GGG") for x in lifted)
    _, after, _ = _run(tmp_path, [row], {"GGG": 70.0}, asof=date(2026, 11, 11))
    assert after == []                       # the gate is told once


def test_a_renewed_gate_is_told_again_when_its_new_date_passes(tmp_path):
    """The state held a bare flag that stayed set for good, so a name gated a
    second time (MEKKO.HE to 2027-02-11) would have passed its date in
    silence. The state holds the gate date that was told."""
    row = dict(NO_TIER, ticker="GGG", status="WATCH-GATED", gate_until="2026-11-10",
               gate_event="Q3 report")
    _, first, _ = _run(tmp_path, [row], {"GGG": 120.0}, asof=date(2026, 11, 10))
    assert any(x.startswith("SPÄRR GGG") for x in first)
    renewed = dict(row, gate_until="2027-02-11", gate_event="FY2026 results")
    _, waiting, _ = _run(tmp_path, [renewed], {"GGG": 120.0}, asof=date(2026, 11, 12))
    assert waiting == []
    _, second, _ = _run(tmp_path, [renewed], {"GGG": 120.0}, asof=date(2027, 2, 11))
    assert any(x.startswith("SPÄRR GGG: 2027-02-11") for x in second)
    _, after, _ = _run(tmp_path, [renewed], {"GGG": 120.0}, asof=date(2027, 2, 12))
    assert after == []


def test_the_old_gate_flag_in_the_state_is_read_as_told(tmp_path):
    """A state written before 2026-11-12 holds True: told, for the gate then
    due. It is not said again, and a gate not yet due starts clean."""
    import json
    row = dict(NO_TIER, ticker="GGG", status="WATCH-GATED", gate_until="2026-11-10",
               gate_event="Q3 report")
    (tmp_path / "state.json").write_text(json.dumps({"GGG": {"zone": "above", "gate_told": True}}))
    _, sent, _ = _run(tmp_path, [row], {"GGG": 120.0}, asof=date(2026, 11, 12))
    assert sent == []
    later = dict(row, ticker="HHH", gate_until="2027-02-11")
    (tmp_path / "state.json").write_text(json.dumps({"HHH": {"zone": "above", "gate_told": True}}))
    _run(tmp_path, [later], {"HHH": 120.0}, asof=date(2026, 11, 12))
    _, due, _ = _run(tmp_path, [later], {"HHH": 120.0}, asof=date(2027, 2, 11))
    assert any(x.startswith("SPÄRR HHH") for x in due)


def test_a_held_name_sells_at_its_hand_line_and_at_bull(tmp_path):
    row = {"ticker": "HHH", "kind": "strike", "ccy": "SEK", "base": 158.74, "bull": 181.95,
           "tier": 3, "status": "HELD",
           "sell_at": [{"price": 150, "action": "halve the position"}]}
    _, sent, _ = _run(tmp_path, [row], {"HHH": 151.0})
    assert sent == ["SÄLJ HHH 151.00 >= 150: halve the position"]
    _, bull, _ = _run(tmp_path, [row], {"HHH": 183.0}, asof=date(2026, 11, 6))
    assert bull and bull[0].startswith("SÄLJ HHH 183.00 >= bull")


def test_a_report_alone_is_not_sent_but_a_report_that_moves_the_value_is_once(tmp_path):
    rep = {"AAA": ["2026-11-04 8-K item 2.02 (results)"]}
    _, first, text = _run(tmp_path, [STRIKE_T3], {"AAA": 90.0}, reports=rep)
    assert first == [] and "RAPPORT 2026-11-04 8-K item 2.02 (results)" in text
    readings = iter([{"period": "2026-06-30", "base": 100.0}, {"period": "2026-09-30", "base": 80.0},
                     {"period": "2026-09-30", "base": 80.0}])
    sent: list[list[str]] = []
    qp = _queue(tmp_path, [STRIKE_T3])
    for d, rp in ((date(2026, 11, 3), []), (date(2026, 11, 5), rep["AAA"]), (date(2026, 11, 6), rep["AAA"])):
        Q.run_queue(asof=d, queue_path=qp, state_path=tmp_path / "s2.json", report_dir=tmp_path,
                    price=lambda t: ("2026-11-04", 90.0), reports=lambda r, s, u, rp=rp: rp,
                    headlines=None, poster=lambda lines, title=None: sent.append(list(lines)) or "ok",
                    outlook_read=lambda t: next(readings), outlook_path=tmp_path / "o.json")
    assert sent[0] == []                                           # the baseline
    assert len(sent[1]) == 1 and sent[1][0].startswith("UTSIKT AAA: värdet på fyra kvartal 100.00 -> 80.00 (-20%)")
    assert sent[2] == []                                           # said once


def test_no_price_is_no_zone_and_no_alert(tmp_path):
    seen, sent, _ = _run(tmp_path, [STRIKE_T3], {})
    assert seen[0].zone == "no-price" and sent == []


def test_the_queue_file_parses_and_every_row_has_a_base():
    rows = Q.load_queue()
    assert len(rows) >= 50
    for r in rows:
        assert r.base is not None and r.kind in ("strike", "machine", "rough"), r.ticker
    gbx = [r for r in rows if r.ccy == "GBX"]
    assert gbx and all(r.base > 100 for r in gbx)     # pence, never pounds


def test_a_hand_look_at_replaces_the_cushion_line(tmp_path):
    row = dict(NO_TIER, ticker="DDH", look_at=142.61, base=184.54)
    assert Q.look_line(Q.Row.from_dict(row)) == 142.61
    seen, sent, _ = _run(tmp_path, [row], {"DDH": 152.28})
    assert seen[0].zone == "above" and sent == []


def test_a_base_cap_lowers_every_line_and_keeps_the_struck_base():
    from vss import queue as Q
    r = Q.Row.from_dict({"ticker": "CTSH", "kind": "strike", "ccy": "USD", "base": 69.42,
                         "tier": 3, "base_cap": 55.92, "base_cap_why": "E154",
                         "bear": 47.21, "bear_cap": 36.97, "bull": 79.99, "bull_cap": 66.5})
    assert r.base == 55.92 and r.base_struck == 69.42
    assert r.bear == 36.97 and r.bull == 66.5
    assert Q.buy_line(r) == round(55.92 * 0.65, 2)
    higher = Q.Row.from_dict({"ticker": "X", "kind": "strike", "ccy": "USD", "base": 50.0,
                              "base_cap": 60.0})
    assert higher.base == 50.0 and higher.base_struck is None      # a cap never raises


def test_the_builder_drops_a_cap_once_the_name_is_struck_again():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import build_queue as B
    assert B._doc_date("reference/CTSH-STRIKE-2026-10-28-organic.md") == "2026-10-28"
    assert B._doc_date("reference/CTSH-STRIKE-2026-11-20.md") > "2026-11-07"


def test_a_held_position_over_the_section_7_ceiling_is_said_and_a_pending_sell_reminded(tmp_path):
    from vss import queue as Q
    qp = tmp_path / "queue.yaml"
    qp.write_text(yaml.safe_dump({"portfolio_sek": 200000, "names": [
        {"ticker": "ACAD.ST", "kind": "strike", "ccy": "SEK", "base": 158.74, "status": "HELD",
         "tier": 3, "stop": 108.1, "shares": 400, "entry": 117.5},
        {"ticker": "CTSH", "kind": "strike", "ccy": "USD", "base": 55.92, "status": "HELD",
         "exit_pending": {"since": "2026-10-29", "why": "tesstopp"}}]}))
    run = lambda d: Q.run_queue(asof=d, notify=False, queue_path=qp, state_path=tmp_path / "s.json",
                                report_dir=tmp_path, price=lambda t: ("2026-11-06", 124.8),
                                reports=lambda r, a, b: [], headlines=None)
    seen, _, _ = run(date(2026, 11, 7))
    lines = [x for s in seen for x in s.lines]
    assert any(x.startswith("STORLEK ACAD.ST") and "4.2x" in x and "12,000" in x
               and "~96 aktier" in x for x in lines)
    assert any(x.startswith("SÄLJ EJ UTFÖRD CTSH: beslutad 2026-10-29 (9 dagar)") for x in lines)
    seen, _, _ = run(date(2026, 11, 8))                       # said once a week, not nightly
    assert not [x for s in seen for x in s.lines if x.startswith(("STORLEK", "SÄLJ EJ"))]
    seen, _, _ = run(date(2026, 11, 14))
    assert len([x for s in seen for x in s.lines if x.startswith(("STORLEK", "SÄLJ EJ"))]) == 2


def test_a_negative_bear_prints_as_no_less_than_zero():
    """Review 2026-11-08 L1: BKNG's bear is a flow floored at zero less net debt."""
    from vss import queue as Q
    assert Q._bear(-3.86) == "≤0" and Q._bear(0.0) == "≤0"
    assert Q._bear(36.97) == "36.97" and Q._bear(None) == "--"


def test_an_owner_override_of_e157_prints_beside_the_size_line():
    """Owner 2026-11-08: ACAD.ST kept above E157 -- the line still prints,
    with the override written beside it and no sell order."""
    from vss import queue as Q
    r = Q.Row(ticker="X.ST", kind="strike", ccy="SEK", base=100.0, status="HELD",
              shares=300, override={"rule": "owner", "overrides": "E157",
                                    "reason": "ägarens val", "standing": "EXPIRY",
                                    "expires": "vid nästa rapport"})
    line = Q.ceiling_line(r, 124.80, 200_000)
    assert "~96 aktier" in line and "ÄGARENS UNDANTAG" in line and "ingen säljorder" in line
    plain = Q.ceiling_line(Q.Row(ticker="X.ST", kind="strike", ccy="SEK", base=100.0,
                                 status="HELD", shares=300), 124.80, 200_000)
    assert "UNDANTAG" not in plain


def test_a_data_error_correction_binds_both_ways():
    """E166 / E152(1): a corrected data error is fixed at once in either
    direction -- GDDY's value rose 79.99 -> 92.72."""
    up = Q.Row.from_dict({"ticker": "GDDY", "kind": "strike", "ccy": "USD", "base": 79.99,
                          "bear": 27.9, "bull": 132.86, "base_cap": 92.72, "bear_cap": 34.42,
                          "bull_cap": 151.9, "cap_binds_both_ways": True})
    assert up.base == 92.72 and up.base_struck == 79.99
    assert up.bear == 34.42 and up.bull == 151.9


def test_a_correction_is_said_once_in_the_message(tmp_path):
    row = dict(NO_TIER, ticker="NVR", base=7193.71,
               correction={"since": "2026-11-08", "text": "TITTA ÅTERKALLAD"})
    _, sent, text = _run(tmp_path, [row], {"NVR": 6298.29})
    assert "RÄTTELSE NVR: TITTA ÅTERKALLAD" in sent
    _, sent2, _ = _run(tmp_path, [row], {"NVR": 6298.29}, asof=date(2026, 11, 6))
    assert not any(l.startswith("RÄTTELSE") for l in sent2)


def test_a_value_the_watchlist_marks_void_is_never_read(tmp_path):
    """Review 3, L1: SAP.DE's fv_base 140.37 rests on nothing that stands;
    the queue prints no base, no buy line and no zone from it."""
    row = dict(STRIKE_T3, ticker="SAP.DE", base=140.37, bear=121.04, bull=175.42)
    sent: list = []
    seen, text, _ = Q.run_queue(
        asof=date(2026, 11, 5), queue_path=_queue(tmp_path, [row]),
        state_path=tmp_path / "s.json", report_dir=tmp_path,
        price=lambda t: ("2026-11-04", 100.0), reports=lambda r, s, u: [],
        headlines=None, poster=lambda lines, title=None: sent.append(list(lines)) or "ok",
        voids={"SAP.DE": "pre-E117 strike"})
    s = seen[0]
    assert s.zone == "void" and s.row.base is None
    assert Q.buy_line(s.row) is None and Q.look_line(s.row) is None
    assert "119.31" not in text and "ogiltigt värde: pre-E117 strike" in text
    assert not sent[-1]                                   # price under the old line: no UNDER MBP


def test_the_committed_watchlist_voids_sap():
    assert "SAP.DE" in Q._voids()


def test_hrb_bear_under_zero_stops_the_name(tmp_path):
    """B6 (2026-11-08): HRB's bear -4.65 is a broken value, not a valuation."""
    from vss.valuation import absurd_cases
    assert absurd_cases(-4.65, 68.38).startswith("ABSURD: bear -4.65")
    assert absurd_cases(70.0, 68.38).startswith("ABSURD: bear 70.00 is above base")
    assert absurd_cases(35.82, 72.74) is None
    row = dict(NO_TIER, ticker="HRB", base=68.38, bear=-4.65, bull=96.54, status="WATCH-PRICED")
    seen, sent, text = _run(tmp_path, [row], {"HRB": 52.69})
    assert seen[0].zone == "absurd" and not sent
    assert "stoppad: ABSURD" in text


def test_a_held_name_keeps_its_sell_line_whatever_its_bear():
    """The stop never takes an owned position's sell line away."""
    r = Q.Row.from_dict({"ticker": "X", "kind": "strike", "ccy": "USD", "base": 50.0,
                         "bear": -1.0, "bull": 60.0, "status": "HELD"})
    assert Q.zone(r, 61.0) == "sell:bull"


def test_bear_missing_draws_no_line(tmp_path):
    row = dict(NO_TIER, ticker="NVR", base=7193.71, bear=4783.1,
               bear_missing="deklarerad cyklisk utan nedgång")
    seen, sent, text = _run(tmp_path, [row], {"NVR": 5000.0})
    assert seen[0].zone == "bear-missing" and seen[0].row.bear is None
    assert Q.look_line(seen[0].row) is None and not sent


def test_implied_growth_solves_the_base_case_and_sensitivity_brackets_it():
    """B9: the g the price implies reproduces the price; g -/+ 1.5 pp
    brackets the base at g."""
    import json
    from vss import runrecord as RR, strike as ST
    rec = RR.RunRecord.from_dict(json.load(open("reference/run-records/ACAD.ST-2026-10-27-goodwill.json")))
    g = ST.implied_growth(rec, 124.80)
    assert abs(rec._strike_unchecked(g, case="base") - 124.80) < 0.01
    sv = ST.sensitivity(rec, 124.80, 0.045)
    assert sv["fv_minus"] < sv["fv_g"] < sv["fv_plus"]
    assert round(sv["fv_registered"], 2) == 136.87 and round(sv["fv_g"], 2) == 158.74


def test_the_table_says_what_growth_the_price_implies_not_price_over_base(tmp_path):
    row = dict(STRIKE_T3, ticker="ACAD.ST", base=158.74, bear=110.63, bull=181.95,
               source="reference/ACAD.ST-STRIKE-2026-10-27-goodwill.md")
    _, _, text = _run(tmp_path, [row], {"ACAD.ST": 124.80})
    assert "Kurs/base" not in text and "kursen implicerar" in text and "kravet är 9,5 %" in text


def test_a_failed_report_check_is_said_once_and_its_window_is_searched_again(tmp_path):
    """Granskning 2026-11-09 (2.5): a check that fails must not move the
    name's window forward, and the failure is said, once."""
    asked: list[date] = []
    answers = iter([["(report check failed: AttributeError)"],
                    ["(report check failed: AttributeError)"],
                    ["2026-11-05 10-Q"]])

    def reports(r, since, until):
        asked.append(since)
        return next(answers)

    sent: list[list[str]] = []
    qp = _queue(tmp_path, [STRIKE_T3])
    for d in (date(2026, 11, 5), date(2026, 11, 6), date(2026, 11, 7)):
        Q.run_queue(asof=d, queue_path=qp, state_path=tmp_path / "s.json", report_dir=tmp_path,
                    price=lambda t: ("2026-11-04", 120.0), reports=reports, headlines=None,
                    poster=lambda lines, title=None: sent.append(list(lines)) or "ok")
    assert asked[1] == asked[2] == asked[0]          # the failed nights did not move it
    assert len([ln for ln in sent[0] if ln.startswith("RAPPORTKONTROLL FELADE AAA")]) == 1
    assert sent[1] == []                              # the same failure is not repeated
    assert sent[2] == []                              # the report itself is not news


def test_a_pending_sell_does_not_overwrite_the_window_of_the_names_after_it(tmp_path):
    """2026-11-09: the exit reminder reused `since`, and the next new name's
    first report window became a string (TypeError on the real queue)."""
    held = {"ticker": "HHH", "kind": "strike", "ccy": "SEK", "base": 50.0, "tier": 3, "status": "HELD",
            "exit_pending": {"since": "2026-10-27", "why": "owner's exit"}}
    st = tmp_path / "state.json"
    st.write_text('{"_last_run": "2026-11-01"}')
    seen, _, _ = Q.run_queue(asof=date(2026, 11, 5), queue_path=_queue(tmp_path, [held, NO_TIER]),
                             state_path=st, report_dir=tmp_path,
                             price=lambda t: ("2026-11-04", 60.0), reports=lambda r, s, u: [],
                             headlines=None, poster=lambda lines, title=None: "ok")
    assert [s.row.ticker for s in seen] == ["HHH", "BBB"]


def test_the_builder_converts_a_strike_struck_in_the_accounts_currency_at_the_frozen_rate():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import build_queue as B
    evo = {"fx": {"pair": "EUR->SEK", "rate": 11.1142, "converted": "accounts"}}
    assert abs(B._scale("SEK", evo) - 11.1142) < 1e-12        # EUR per share -> SEK (E24)
    assert B._scale("GBX", {}) == 100.0                        # pence, as before
    assert B._scale("SEK", {"fx": {"rate": 11.0, "converted": "price"}}) == 1.0
    assert B._scale("USD", {}) == 1.0


def test_a_companys_own_mar_release_is_sent_once_and_routine_news_stays_in_the_report(tmp_path):
    """Owner 2026-12-04: Proact's Move deal (Inside information, 2026-12-03)
    was read by the feed and thrown away because it was not a report. Every
    status counts -- PACT.ST was OFF-WATCHLIST."""
    rel = [("2026-12-03 Inside information: Proact acquires Norway-based Move", True),
           ("2026-12-03 Changes in company's own shares: buyback week 49", False)]
    sent: list[list[str]] = []
    qp = _queue(tmp_path, [ROUGH])
    texts = []
    for d in (date(2026, 12, 3), date(2026, 12, 4)):
        _, text, _ = Q.run_queue(
            asof=d, queue_path=qp, state_path=tmp_path / "s.json", report_dir=tmp_path,
            price=lambda t: ("2026-12-03", 149.4), reports=lambda r, s, u: [],
            releases=lambda r, s, u: rel, headlines=None,
            poster=lambda lines, title=None: sent.append(list(lines)) or "ok")
        texts.append(text)
    assert sent[0] == ["BESKED CCC (OFF-WATCHLIST): 2026-12-03 Inside information: "
                       "Proact acquires Norway-based Move"]
    assert sent[1] == []                                           # said once
    assert "- BESKED buyback" not in texts[0] and "- BESKED 2026-12-03 Changes in company's own shares" in texts[0]
    assert "- BESKED! 2026-12-03 Inside information" in texts[0]


def test_a_failed_release_check_keeps_its_window(tmp_path):
    asked: list[date] = []
    answers = iter([[("(release check failed: URLError)", False)], []])

    def releases(r, since, until):
        asked.append(since)
        return next(answers)

    qp = _queue(tmp_path, [STRIKE_T3])
    for d in (date(2026, 11, 5), date(2026, 11, 6)):
        Q.run_queue(asof=d, queue_path=qp, state_path=tmp_path / "s.json", report_dir=tmp_path,
                    price=lambda t: ("2026-11-04", 120.0), reports=lambda r, s, u: [],
                    releases=releases, headlines=None,
                    poster=lambda lines, title=None: "ok")
    assert asked[0] == asked[1]


def test_an_8k_is_material_unless_routine_and_a_results_8k_is_left_to_the_report_path(monkeypatch):
    from vss import newsdrop as N
    monkeypatch.setattr(N, "sec_ciks", lambda: {"AAA": 1})
    monkeypatch.setattr(N, "sec_filings", lambda cik, s, u: [
        ("2026-11-19", "8-K", "1.01,2.01,2.03,9.01"), ("2026-11-20", "8-K", "2.02,9.01"),
        ("2026-11-20", "8-K", "2.02,8.01,9.01"), ("2026-11-21", "8-K", "7.01,9.01"),
        ("2026-11-22", "SC 13D", "")])
    out = Q.releases_since(Q.Row(ticker="AAA", kind="strike", ccy="USD", base=1.0),
                           date(2026, 11, 1), date(2026, 11, 30))
    assert [m for _, m in out] == [True, False, False, True]
    assert out[0][0].startswith("2026-11-19 8-K: 1.01 avtal, 2.01")


def test_a_listing_without_an_issuer_feed_is_named_in_the_report():
    assert Q.has_feed("PACT.ST") and Q.has_feed("BOUV.OL") and Q.has_feed("CPRT")
    # London, Paris and SAP are mapped in config/oam_issuers.yaml since
    # 2026-12-21; an unmapped listing there still has none.
    assert Q.has_feed("AUTO.L") and Q.has_feed("SAP.DE")
    assert not Q.has_feed("JD.L") and not Q.has_feed("UMG.AS")


def test_a_position_in_dollars_is_held_against_the_ceiling_too():
    """GNTX 2026-12-21, on made-up figures: 200 at 20.00 USD is 36,000 SEK against 30,000."""
    r = Q.Row(ticker="GNTX", kind="strike", ccy="USD", base=27.45, status="HELD", shares=200)
    line = Q.ceiling_line(r, 20.0, 500_000, 9.0)
    assert line and "36,000 SEK" in line and "~166 aktier" in line
    assert Q.ceiling_line(r, 20.0, 500_000, None) is None            # no rate: not measured
    assert Q.sek_rate("USD", lambda t: ("d", 9.2) if t == "USDSEK=X" else (None, None)) == 9.2
    assert abs(Q.sek_rate("GBX", lambda t: ("d", 12.5)) - 0.125) < 1e-9
    assert Q.sek_rate("SEK", lambda t: 1 / 0) == 1.0


def test_a_machine_value_is_read_again_weekly_and_a_refused_one_keeps_the_last(tmp_path):
    """HPQ 2026-12-21: 22.67 in the queue since November, 43.9 on the FY2026
    10-K, at 31.09."""
    qp = tmp_path / "q.yaml"
    qp.write_text(yaml.safe_dump({"names": [{"ticker": "HPQ", "kind": "machine", "ccy": "USD",
                                             "bear": 8.82, "base": 22.67, "bull": 30.0}]}))
    asked, sent = [], []

    def run(d, answer):
        def machine(r, asof, price):
            asked.append(asof)
            if isinstance(answer, Exception):
                raise answer
            return answer
        seen, text, _ = Q.run_queue(
            asof=d, queue_path=qp, state_path=tmp_path / "s.json", report_dir=tmp_path,
            price=lambda t: (d.isoformat(), 31.09), reports=lambda r, a, b: [], headlines=None,
            poster=lambda lines, title=None: sent.extend(lines) or "sent", machine=machine)
        return seen[0], text
    s, text = run(date(2026, 12, 21), {"base": 43.89, "bear": 29.1, "on": "2026-12-21"})
    assert s.row.base == 43.89 and s.zone == "look" and "i köfilen 22.67" in text
    assert s.row.bull is None and "30.00" not in text               # the old base's bull goes with it
    assert len(sent) == 1 and sent[0].startswith("TITTA HPQ 31.09 <= 32.92")
    s, _ = run(date(2026, 12, 22), RuntimeError("not asked"))
    assert s.row.base == 43.89 and len(asked) == 1                  # a week between readings
    s, text = run(date(2026, 12, 28), {"error": "no FCF0"})
    assert s.row.base == 43.89 and "lästes inte om: no FCF0" in text
    s, _ = run(date(2026, 12, 29), RuntimeError("SEC down"))
    assert s.row.base == 43.89 and len(asked) == 3 and len(sent) == 1


def test_a_size_the_owner_has_ruled_on_is_not_sent_until_the_ruling_runs_out():
    """ACAD.ST: the line went to the phone every week about a choice already
    made. It stays in the report; after the expiry it is sent again."""
    from datetime import date
    r = Q.Row(ticker="X.ST", kind="strike", ccy="SEK", base=100.0, status="HELD", shares=300,
              override={"overrides": "E157", "expires": "vid nästa rapport, 2027-02-01"})
    assert Q.size_override_stands(r, date(2026, 12, 21))
    assert not Q.size_override_stands(r, date(2027, 2, 2))
    r.override = {"overrides": "E157", "expires": "vid nästa rapport"}
    assert Q.size_override_stands(r, date(2027, 2, 2))
    r.override = None
    assert not Q.size_override_stands(r, date(2026, 12, 21))


def test_a_price_is_asked_for_once_a_run(tmp_path):
    """The dollar's rate was fetched once for every dollar holding (2026-12-23)."""
    from collections import Counter
    asked = Counter()

    def price(ticker):
        asked[ticker] += 1
        return "2026-12-22", {"USDSEK=X": 9.8}.get(ticker, 10.0)
    path = tmp_path / "queue.yaml"
    names = [{"ticker": t, "kind": "strike", "ccy": "USD", "base": 20.0, "bear": 12.0, "bull": 30.0,
              "status": "HELD", "shares": 5, "source": "x"} for t in ("AAA", "BBB", "CCC")]
    path.write_text(yaml.safe_dump({"portfolio_sek": 1000.0, "names": names}))
    Q.run_queue(asof=date(2026, 12, 22), notify=False, queue_path=path, state_path=tmp_path / "s.json",
                report_dir=tmp_path, price=price, reports=lambda *a: [], headlines=None, voids={})
    assert asked["AAA"] == asked["USDSEK=X"] == 1 and max(asked.values()) == 1


# --- the readers of the company's own news, against feeds that answer (2026-12-23) ---

def _name(ticker, **kw):
    return Q.Row(**{"ticker": ticker, "kind": "strike", "ccy": "USD", "base": 1.0, **kw})


def _edgar(monkeypatch, *filings, headers=None):
    """EDGAR's own two answers: a filer's list, and one filing's header."""
    import json

    from vss import newsdrop as N
    monkeypatch.setattr(N, "sec_ciks", lambda: {"AAA": 77})
    recent = {"form": [], "filingDate": [], "acceptanceDateTime": [], "items": [], "accessionNumber": []}
    for n, (day, form, items) in enumerate(filings):
        for k, v in zip(recent, (form, day, f"{day}T18:00:00.000Z", items, f"0001-26-{n:06d}")):
            recent[k].append(v)

    def get(url):
        if "submissions" in url:
            assert url.endswith("CIK0000000077.json")
            return json.dumps({"filings": {"recent": recent}}).encode()
        about, by = (headers or {})[int(url.split("-26-")[1][:6])]
        return "".join(f"<{tag}>\n<COMPANY-DATA>\n<CONFORMED-NAME>{n}\n<CIK>{c:010d}\n" for tag, (n, c) in
                       (("SUBJECT-COMPANY", about), ("FILED-BY", by))).encode()
    monkeypatch.setattr(N, "_sec_get", get)


WINDOW = (date(2026, 11, 1), date(2026, 11, 30))


def test_a_stake_is_told_with_its_holder_and_the_companys_own_stake_elsewhere_is_not(monkeypatch):
    """EDGAR renamed the form in December 2024 and no stake was read after it.
    Twelve on KSPI's page are its own shares in Hepsiburada."""
    us, them = ("AAA CO", 77), ("Cevian &amp; Sons  LP", 5)
    _edgar(monkeypatch, ("2026-11-18", "SCHEDULE 13D/A", ""), ("2026-11-19", "SCHEDULE 13D", ""),
           ("2026-11-20", "SC TO-T", ""), ("2026-11-21", "SC TO-T/A", ""), ("2026-11-22", "NT 10-K", ""),
           ("2026-11-23", "SCHEDULE 13G", ""), ("2026-11-24", "4", ""), ("2026-10-30", "SC 13D", ""),
           headers={0: (us, them), 1: (them, us), 2: (us, them), 3: (us, them), 7: (us, them)})
    assert Q.releases_since(_name("AAA"), *WINDOW) == [
        ("2026-11-18 SCHEDULE 13D/A: post över 5 % från Cevian & Sons LP", True),
        ("2026-11-19 SCHEDULE 13D: post över 5 % i annat bolag: Cevian & Sons LP", False),
        ("2026-11-20 SC TO-T: bud från Cevian & Sons LP", True),
        ("2026-11-21 SC TO-T/A: bud från Cevian & Sons LP", False),
        ("2026-11-22 NT 10-K: RAPPORTEN BLIR FÖRSENAD", True)]
    # a header that cannot be read costs the name, not the alert
    _edgar(monkeypatch, ("2026-11-18", "SCHEDULE 13D", ""))
    assert Q.releases_since(_name("AAA"), *WINDOW) == [("2026-11-18 SCHEDULE 13D: post över 5 %", True)]


def test_a_foreign_filers_annual_report_is_a_report(monkeypatch):
    _edgar(monkeypatch, ("2026-11-05", "20-F", ""), ("2026-11-06", "6-K", ""), ("2026-11-07", "10-Q/A", ""),
           ("2026-11-08", "8-K", "2.02,9.01"), ("2026-11-09", "8-K", "5.02"), ("2026-12-01", "10-K", ""))
    assert Q.reports_since(_name("AAA"), *WINDOW) == [
        "2026-11-05 20-F", "2026-11-06 6-K", "2026-11-07 10-Q/A", "2026-11-08 8-K item 2.02 (results)"]
    assert Q.releases_since(_name("AAA"), *WINDOW) == [("2026-11-09 8-K: 5.02 VD/CFO/styrelse", True)]
    assert Q.reports_since(_name("ZZZ"), *WINDOW) == [] == Q.releases_since(_name("ZZZ"), *WINDOW)


def _nordic(monkeypatch, *rows):
    from vss import newsdrop as N, nordic as NN
    monkeypatch.setattr(N, "feed_issuer", lambda ticker, name: (("issuer", name), "stored"))
    monkeypatch.setattr(NN, "fetch_releases", lambda issuer, limit: ([
        NN.Release(n, 0, cat, head, *(lang or ["en"]), "Main Market, Stockholm", "X", f"{day} 08:00:00", "")
        for n, (day, cat, head, *lang) in enumerate(rows)], None))


def test_a_deal_told_on_the_day_of_the_report_is_sent(tmp_path, monkeypatch):
    """Every release of the day was "the report" once one of them was, and the
    deal was read for figures and never sent."""
    _nordic(monkeypatch, ("2026-11-05", "Interim report (Q1 and Q3)", "Q3 2026"),
            ("2026-11-05", "Inside information", "AAA acquires BBB"),
            ("2026-11-05", "Changes in company's own shares", "Buyback, week 45"),
            ("2026-11-05", "Inside information", "AAA lowers its outlook"),
            ("2026-10-01", "Inside information", "old"))
    row = _name("AAA.ST")
    assert Q.reports_since(row, *WINDOW) == ["2026-11-05 Interim report (Q1 and Q3): Q3 2026",
                                             "2026-11-05 Inside information: AAA lowers its outlook"]
    assert [m for _, m in Q.releases_since(row, *WINDOW)] == [True, False, True]
    sent = []
    Q.run_queue(asof=date(2026, 11, 5), queue_path=_queue(tmp_path, [{**STRIKE_T3, "ticker": "AAA.ST", "ccy": "SEK"}]),
                state_path=tmp_path / "s.json", report_dir=tmp_path, price=lambda t: ("2026-11-04", 150.0),
                releases=Q.releases_since, headlines=None, voids={},
                poster=lambda lines, title=None: sent.extend(lines) or "sent")
    assert sent == ["BESKED AAA.ST (WATCH-PRICED): 2026-11-05 Inside information: AAA acquires BBB",
                    "BESKED AAA.ST (WATCH-PRICED): 2026-11-05 Inside information: AAA lowers its outlook"]


def test_a_mapped_listing_reads_its_regulators_archive(monkeypatch):
    from vss import oam as O
    monkeypatch.setattr(O, "issuer_for", lambda t: {"service": "fca", "id": "1"})
    monkeypatch.setattr(O, "announcements", lambda entry, since, until: [
        O.Announcement("2026-11-05", "Half Year Results", "Half-year report"),
        O.Announcement("2026-11-06", "Acquisition", "AAA buys BBB"),
        O.Announcement("2026-11-07", "Transaction in Own Shares", "Buyback")])
    assert O.Announcement("2026-07-27", "Half yearly financial reports and audit reports/limited reviews", "x").is_report
    row = _name("AAA.L")
    assert Q.reports_since(row, *WINDOW) == ["2026-11-05 Half Year Results: Half-year report"]
    assert Q.releases_since(row, *WINDOW) == [("2026-11-06 Acquisition: AAA buys BBB", True),
                                              ("2026-11-07 Transaction in Own Shares: Buyback", False)]


def test_the_headlines_name_the_company_and_the_newest_stand_first(monkeypatch):
    import io
    asked = []

    def item(day, title):
        return f"<item><title>{title}</title><pubDate>{day} Nov 2026 08:00:00 GMT</pubDate></item>"
    rss = ("<rss><channel>" + item("03", "Betsson falls") + item("05", "Betsson rises") + item("05", "Football tips")
           + item("07", "Betsson tomorrow") + "<item><title>Betsson undated</title></item>"
           + "<item><pubDate>05 Nov 2026 08:00:00 GMT</pubDate></item></channel></rss>").encode()
    monkeypatch.setattr("vss.headlines.urllib.request.urlopen", lambda req, timeout: asked.append(req.full_url) or io.BytesIO(rss))
    row = _name("BETS-B.ST", name="Betsson AB (publ)")
    assert Q.news(row, date(2026, 11, 5)) == ["2026-11-05 Betsson rises", "2026-11-03 Betsson falls"]
    assert Q.news(row, date(2026, 11, 6), n=1) == ["2026-11-07 Betsson tomorrow"]      # a feed a day ahead
    assert "%22Betsson%22" in asked[0] and "gl=SE" in asked[0]
    Q.news(_name("AAA", name="Betsson"), date(2026, 11, 5))
    assert "gl=US" in asked[-1]
    asked.clear()
    assert Q.news(_name("KO"), date(2026, 11, 5)) == [] == asked                       # no name, no search


def test_a_machine_value_is_taken_only_where_it_is_a_value(monkeypatch):
    from vss import newsdrop as N
    monkeypatch.setattr(N, "sec_ciks", lambda: {"AAA": 77, "BRK.B": 78})
    answer, asked = {}, []
    monkeypatch.setattr(N, "machine_value", lambda ticker, cik, asof, price: asked.append(cik) or dict(answer))
    day = date(2026, 11, 5)

    def read(ticker="AAA", price=20.0, **got):
        answer.clear()
        answer.update(got)
        return Q.machine_refresh(_name(ticker), day, price)
    assert read(status="ok", fv_base=30.126, fv_bear=12.345) == {"base": 30.13, "bear": 12.35, "on": "2026-11-05"} \
        or read(status="ok", fv_base=30.126, fv_bear=12.345) == {"base": 30.13, "bear": 12.34, "on": "2026-11-05"}
    assert read(status="ok", fv_base=30.0) == {"base": 30.0, "bear": None, "on": "2026-11-05"}
    assert read("BRK-B", status="ok", fv_base=30.0)["base"] == 30.0 and asked[-1] == 78
    assert read(status="no FCF0", fv_base=30.0) == {"error": "no FCF0"}
    assert read(status="ok") == {"error": "ok"}
    assert read(status="ok", fv_base=60.0)["base"] == 60.0                             # three times the price
    assert read(status="ok", fv_base=60.1)["error"].startswith("base 60.10 is over 3x")
    asked.clear()
    assert read("ZZZ") == {"error": "no SEC filer number"} and read(price=None) == {"error": "no price"} and not asked


def test_the_last_close_is_the_last_one_there_is(monkeypatch):
    from types import SimpleNamespace as NS

    import pandas as pd

    from vss import fetch as F
    frame = pd.DataFrame({"Close": [10.0, 11.0, float("nan")]}, index=pd.to_datetime(["2026-11-03", "2026-11-04", "2026-11-05"]))
    monkeypatch.setattr(F, "get_history", lambda ticker, cache, now, write: NS(frame=frame))
    assert Q.last_close("AAA") == ("2026-11-04", 11.0)
    monkeypatch.setattr(F, "get_history", lambda ticker, cache, now, write: NS(frame=frame[2:]))
    assert Q.last_close("AAA") == (None, None)
    monkeypatch.setattr(F, "get_history", lambda ticker, cache, now, write: NS(frame=None))
    assert Q.last_close("AAA") == (None, None)


def test_the_first_run_looks_back_and_a_cheaper_name_stands_higher(tmp_path):
    asked = {}
    rows = [{**STRIKE_T3, "ticker": "DEAR"}, {**STRIKE_T3, "ticker": "CHEAP", "base": 200.0},
            {**STRIKE_T3, "ticker": "NEG", "base": -5.0}]
    Q.run_queue(asof=date(2026, 11, 5), queue_path=_queue(tmp_path, rows), state_path=tmp_path / "s.json",
                report_dir=tmp_path, price=lambda t: ("2026-11-04", 150.0), headlines=None, voids={},
                reports=lambda r, s, u: asked.setdefault(r.ticker, (s, u)) and [],
                poster=lambda lines, title=None: "sent")
    from datetime import timedelta
    assert asked["DEAR"] == (date(2026, 11, 5) - timedelta(days=Q.FIRST_RUN_DAYS), date(2026, 11, 5))
    table = (tmp_path / "QUEUE-2026-11-05.md").read_text().split("## Alla namn")[1].split("## Känslighet")[0]
    assert table.index("| CHEAP |") < table.index("| DEAR |") < table.index("| NEG |")


def test_a_first_north_deal_is_sent_and_a_release_in_two_languages_once(monkeypatch):
    """ZZ-B.ST, 2026-01-26 and 2026-11-13, as the feed has them."""
    deal, board = "Company Announcement", "Inside information"
    _nordic(monkeypatch, ("2026-11-05", deal, "ZINZINO: förvärvar It Works!", "sv"),
            ("2026-11-05", deal, "ZINZINO: announces merger of It Works!", "en"),
            ("2026-11-13", deal, "ZINZINO: Valberedning inför årsstämma 2027", "sv"),
            ("2026-11-13", deal, "ZINZINO: Nomination committee", "en"),
            ("2026-11-14", board, "Only in English", "en"), ("2026-11-15", board, "Ett", "sv"),
            ("2026-11-15", board, "One", "en"), ("2026-11-15", board, "Two", "en"),
            ("2026-11-16", "Interim information", "DELÅRSRAPPORT", "sv"))
    row = _name("ZZ-B.ST")
    assert Q.releases_since(row, *WINDOW) == [
        ("2026-11-05 Company Announcement: ZINZINO: förvärvar It Works!", True),
        ("2026-11-13 Company Announcement: ZINZINO: Valberedning inför årsstämma 2027", False),
        ("2026-11-14 Inside information: Only in English", True), ("2026-11-15 Inside information: Ett", True),
        ("2026-11-15 Inside information: One", True), ("2026-11-15 Inside information: Two", True)]
    assert Q.reports_since(row, *WINDOW) == ["2026-11-16 Interim information: DELÅRSRAPPORT"]


def test_a_release_is_kept_for_the_morning_list_for_two_weeks(tmp_path):
    import json
    path, state = _queue(tmp_path, [NO_TIER]), tmp_path / "s.json"
    news = {date(2026, 11, 1): [("2026-11-01 8-K: avtal", True)], date(2026, 11, 14): [("2026-11-14 8-K: stämma", False)]}
    kept = {}
    for day in (date(2026, 11, 1), date(2026, 11, 14), date(2026, 11, 15), date(2026, 11, 16)):
        _, text, _ = Q.run_queue(asof=day, queue_path=path, state_path=state, report_dir=tmp_path, headlines=None, voids={},
                                 price=lambda t: ("2026-11-01", 80.0), reports=lambda *a: [],
                                 releases=lambda r, s, u: news.get(u, []),
                                 poster=lambda lines, title=None: (kept.setdefault("sent", []).extend(lines)) or "sent")
        kept[day] = [x[0][:10] for x in json.loads(state.read_text())["BBB"]["releases_recent"]]
    assert kept[date(2026, 11, 14)] == ["2026-11-01", "2026-11-14"] == kept[date(2026, 11, 15)]
    assert kept[date(2026, 11, 16)] == ["2026-11-14"]
    assert "värderad, dags att granska" in kept["sent"][0]                 # a strike; a rough value says otherwise


def test_the_other_language_is_dropped_only_where_it_is_the_same_release():
    from types import SimpleNamespace as NS

    def rel(at, lang, headline):
        return NS(released=f"2026-11-05 {at}:00 +0000", released_date="2026-11-05", category="Inside information",
                  language=lang, headline=headline)
    twice = [rel("07:00", "sv", "Bolaget förvärvar X"), rel("07:00", "en", "The company acquires X")]
    assert [x.headline for x in Q.in_one_language(twice)] == ["Bolaget förvärvar X"]
    two = [rel("07:00", "sv", "Vinstvarning"), rel("15:30", "en", "Acme to acquire Beta Ltd")]
    assert Q.in_one_language(two) == two                # the same day and category, another matter


def test_a_page_that_is_down_is_one_line_with_its_cause_not_one_a_name(tmp_path):
    """Sixteen Nordic names read the same page: sixteen lines, "NordicError"
    and nothing else, was what the phone would have shown (2026-12-23)."""
    import urllib.error

    from vss.nordic import NordicError

    def refused(ticker):
        try:
            try:
                raise urllib.error.URLError(ConnectionResetError(104, "Connection reset by peer"))
            except urllib.error.URLError as low:
                raise NordicError(f"URLError fetching https://x/{ticker}: {low}") from low
        except NordicError as exc:
            return Q._why(exc)
    assert refused("A") == refused("B") == "URLError: [Errno 104] Connection reset by peer"
    assert Q._why(KeyError("title")) == "KeyError: 'title'" and Q._why(ValueError()) == "ValueError"
    down = {"AAA": refused("AAA"), "BBB": refused("BBB"), "CCC": "KeyError: 'title'"}
    sent: list[str] = []
    qp = _queue(tmp_path, [dict(STRIKE_T3, ticker=t) for t in (*down, "DDD")])
    Q.run_queue(asof=date(2026, 11, 5), queue_path=qp, state_path=tmp_path / "s.json", report_dir=tmp_path,
                price=lambda t: ("2026-11-04", 120.0), headlines=None,
                reports=lambda r, a, b: [f"(report check failed: {down[r.ticker]})"] if r.ticker in down else [],
                poster=lambda lines, title=None: sent.extend(lines) or "ok")
    assert [x.split(" -- ")[0] for x in sent] == [
        "RAPPORTKONTROLL FELADE för 2 namn (AAA, BBB): URLError: [Errno 104] Connection reset by peer",
        "RAPPORTKONTROLL FELADE CCC: KeyError: 'title'"]


def test_the_queue_says_when_its_prices_are_old_once_a_streak(tmp_path):
    """With the vendor silent every zone stood on the last close it had, and
    nothing told that it did (a run with the clock ahead, 2026-12-23)."""
    qp = _queue(tmp_path, [dict(STRIKE_T3, ticker="AAA.ST"), dict(STRIKE_T3, ticker="BBB"),
                           dict(STRIKE_T3, ticker="GONE"), dict(STRIKE_T3, ticker="OUT", status="DROPPED")])
    closes = {"AAA.ST": ("2026-12-22", 120.0), "BBB": ("2026-12-22", 120.0), "GONE": (None, None), "OUT": (None, None)}

    def night(asof):
        sent: list[str] = []
        Q.run_queue(asof=asof, queue_path=qp, state_path=tmp_path / "s.json", report_dir=tmp_path, headlines=None,
                    price=lambda t: closes.get(t, (None, None)), reports=lambda *a: [], sessions=Q.sessions_old,
                    poster=lambda lines, title=None: sent.extend(lines) or "ok")
        return sent
    assert night(date(2026, 12, 22)) == ["KURS SAKNAS för 1 namn (GONE): ingen alls -- zonerna står på den gamla kursen"]
    assert Q.sessions_old("AAA.ST", "2026-12-22", date(2026, 12, 28)) == 2       # Christmas is no session
    assert night(date(2026, 12, 28)) == [] and Q.sessions_old("BBB", "2026-12-22", date(2026, 12, 28)) == 3
    assert night(date(2027, 1, 4)) == ["KURS SAKNAS för 2 namn (AAA.ST, BBB): ingen ny sedan 2026-12-22 -- "
                                       "zonerna står på den gamla kursen"]
    assert night(date(2027, 1, 5)) == []
    closes["BBB"] = ("2027-01-05", 120.0)
    assert night(date(2027, 1, 6)) == []
    assert night(date(2027, 1, 15))[0].startswith("KURS SAKNAS för 1 namn (BBB)")


def test_the_real_queue_is_read_by_the_real_readers_and_no_other_is(tmp_path, monkeypatch):
    """Planted faults, 2026-12-23: each of the six could be unplugged, the
    queue then ran on prices alone, and no test noticed."""
    from vss import outlook as OL, reportread as RR
    path = _queue(tmp_path, [{**STRIKE_T3, "source": "reference/X-2026-11-01.md"},
                             {**STRIKE_T3, "ticker": "MMM", "kind": "machine", "source": "reports/X-2026-11-01.md"}])
    asked = []

    def reader(name, answer):
        return lambda *a, **k: asked.append(name) or answer
    for module, name, answer in ((Q, "releases_since", []), (Q, "machine_refresh", {"base": 50.0, "bear": 40.0, "on": "2026-11-05"}),
                                 (Q, "splits_since", ()), (Q, "sessions_old", 0), (RR, "read_latest", "läst"),
                                 (OL, "reading", {"error": "x"})):
        monkeypatch.setattr(module, name, reader(name, answer))
    monkeypatch.setattr(OL, "STATE_PATH", tmp_path / "outlook.json")
    monkeypatch.setattr(OL, "AUTOREAD", tmp_path)

    def run(state):
        asked.clear()
        Q.run_queue(asof=date(2026, 11, 5), notify=False, queue_path=path, state_path=tmp_path / state, report_dir=tmp_path,
                    price=lambda t: ("2026-11-05", 100.0), reports=lambda *a: ["2026-11-05 10-Q"], headlines=None, voids={})
        return sorted(set(asked)), asked.count("machine_refresh")
    assert run("a.json") == ([], 0) and not (tmp_path / "outlook.json").exists()
    monkeypatch.setattr(Q, "QUEUE_PATH", path)
    monkeypatch.setattr(Q, "portfolio_sek", lambda p: None)
    # and the machine values its own row again, never one we struck ourselves
    assert run("b.json") == (["machine_refresh", "read_latest", "reading", "releases_since", "sessions_old", "splits_since"], 1)
    assert (tmp_path / "outlook.json").exists()


def test_the_close_is_the_last_one_there_is(monkeypatch):
    import pandas as pd
    frame = pd.DataFrame({"Close": [10.0, 11.0, 12.0, float("nan")]},
                         index=pd.to_datetime(["2026-12-17", "2026-12-18", "2026-12-21", "2026-12-22"]))
    monkeypatch.setattr(Q, "_series", lambda t: frame)
    assert Q.last_close("AAA") == ("2026-12-21", 12.0)
    monkeypatch.setattr(Q, "_series", lambda t: frame.iloc[3:])
    assert Q.last_close("AAA") == (None, None)
    monkeypatch.setattr(Q, "_series", lambda t: None)
    assert Q.last_close("AAA") == (None, None)


def test_some_names_alone_never_write_over_the_nights_report_or_the_master_list(tmp_path, monkeypatch):
    path = _queue(tmp_path, [STRIKE_T3, {**STRIKE_T3, "ticker": "MMM"}])
    monkeypatch.setattr(Q, "REPORT_DIR", tmp_path)
    built = []
    monkeypatch.setattr(Q, "_rebuild_master_list", lambda: built.append(1))

    def run(**more):
        Q.run_queue(asof=date(2026, 11, 5), queue_path=path, state_path=tmp_path / "s.json", report_dir=tmp_path,
                    price=lambda t: ("2026-11-05", 100.0), reports=lambda *a: [], headlines=None, voids={},
                    poster=lambda *a, **k: "sent", **more)
        return sorted(f.name for f in tmp_path.glob("QUEUE-*.md"))
    assert run() == ["QUEUE-2026-11-05.md"] and built == [1]
    night = (tmp_path / "QUEUE-2026-11-05.md").read_text()
    assert run(only=["MMM"]) == ["QUEUE-2026-11-05.MMM.md", "QUEUE-2026-11-05.md"] and built == [1]
    assert (tmp_path / "QUEUE-2026-11-05.md").read_text() == night


def test_the_press_is_sent_where_the_company_has_no_feed_of_its_own_here(tmp_path, monkeypatch):
    from vss import outlook as OL
    monkeypatch.setattr(OL, "AUTOREAD", tmp_path)
    monkeypatch.setattr(Q, "has_feed", lambda t: t != "UMG.AS")
    path = _queue(tmp_path, [{**STRIKE_T3, "ticker": t, "name": "Universal Music Group", "ccy": "EUR"} for t in ("UMG.AS", "AAA.ST")])
    seen, _, _ = Q.run_queue(
        asof=date(2026, 11, 5), notify=False, queue_path=path, state_path=tmp_path / "s.json", report_dir=tmp_path,
        price=lambda t: ("2026-11-05", 100.0), reports=lambda *a: [], releases=lambda *a: [], voids={},
        headlines=lambda r, d: ["2026-11-05 Universal Music Group CEO resigns"], outlook_path=tmp_path / "o.json",
        outlook_read=lambda t: {"error": "x"})
    assert {s.row.ticker: any("rubrik" in x for x in s.lines) for s in seen} == {"UMG.AS": True, "AAA.ST": False}
