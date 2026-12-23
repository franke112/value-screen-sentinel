"""`vss sales` (FRAMEWORK-EDITS B45): fills against the index from their own
sale date, fixed marks, and the one thing it must never do -- read a price
off a bar for a fill the owner has not entered."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from vss import sales as S
from vss.config import parse_entry
from vss.fetch import FetchResult


def frame(closes: dict[str, float]):
    """A daily frame keyed by ISO date -> Close."""
    index = pd.to_datetime(list(closes))
    return pd.DataFrame({"Close": list(closes.values()),
                         "Volume": [1000.0] * len(closes)}, index=index)


def closes(mapping: dict[str, float], settled: date = date(2026, 8, 29)):
    return S.settled_closes(frame(mapping), settled)


NAME = {"2026-08-20": 100.0, "2026-08-21": 101.0, "2026-08-24": 103.0,
        "2026-08-26": 104.0, "2026-08-28": 110.0}
OMX = {"2026-08-20": 3000.0, "2026-08-21": 3010.0, "2026-08-24": 3020.0,
       "2026-08-26": 3030.0, "2026-08-28": 3040.0}
SPX = {"2026-08-20": 7000.0, "2026-08-21": 7010.0, "2026-08-24": 7020.0,
       "2026-08-26": 7030.0, "2026-08-28": 7050.0}
SETTLED = date(2026, 8, 29)


def entry(**overrides):
    raw = {"ticker": "MSFT", "name": "Microsoft", "currency": "USD",
           "status": "DROPPED"}
    raw.update(overrides)
    return parse_entry(raw, 0)


def index_closes():
    return {"OMXS30": closes(OMX), "S&P 500": closes(SPX)}


# --- settled closes --------------------------------------------------------------


def test_settled_closes_drops_unsettled_bars_and_nan_closes():
    f = frame({"2026-08-27": 1.0, "2026-08-28": float("nan"), "2026-08-31": 3.0})
    got = S.settled_closes(f, date(2026, 8, 29))
    assert list(got.index) == [date(2026, 8, 27)]


def test_close_on_or_before_takes_the_prior_bar_when_the_day_has_none():
    got = S.close_on_or_before(closes(NAME), date(2026, 8, 22))  # a Saturday
    assert got == (101.0, date(2026, 8, 21))


def test_close_on_or_before_is_none_before_the_first_bar():
    assert S.close_on_or_before(closes(NAME), date(2026, 8, 1)) is None


# --- one fill ---------------------------------------------------------------------


def test_a_priced_fill_is_set_against_the_last_settled_close_and_both_indices():
    e = entry(sales=[{"date": "2026-08-21", "price": 100.0, "shares": 4, "rule": "C4"}])
    row = S.fill_row(e, e.sales[0], closes(NAME), index_closes(), SETTLED)
    assert row.priced
    assert row.last == 110.0 and row.last_date == date(2026, 8, 28)
    assert row.price_change == pytest.approx(0.10)
    legs = {leg.label: leg for leg in row.index_legs}
    assert legs["OMXS30"].at_sale == 3010.0 and legs["OMXS30"].at_sale_date == date(2026, 8, 21)
    assert legs["OMXS30"].change == pytest.approx(3040.0 / 3010.0 - 1)
    assert legs["S&P 500"].change == pytest.approx(7050.0 / 7010.0 - 1)


def test_a_fill_with_no_price_is_data_missing_and_the_index_legs_still_form():
    e = entry(sales=[{"date": "2026-08-24", "shares": 42, "rule": "C4"}])
    row = S.fill_row(e, e.sales[0], closes(NAME), index_closes(), SETTLED)
    assert not row.priced
    assert row.price_change is None
    assert row.last == 110.0  # the close is known; the FILL is not
    legs = {leg.label: leg for leg in row.index_legs}
    assert legs["OMXS30"].change == pytest.approx(3040.0 / 3020.0 - 1)
    text = S.render([row], run_ts=datetime(2026, 8, 30, 12, tzinfo=ZoneInfo("Europe/Stockholm")),
                    settled=SETTLED, written_to=None)
    assert "DATA MISSING" in text
    assert "never read off a bar" in text or "nothing here reads it off a bar" in text


def test_a_sale_on_a_day_with_no_index_bar_starts_from_the_prior_index_close():
    e = entry(sales=[{"date": "2026-08-22", "price": 101.0, "shares": 1, "rule": "owner"}])
    row = S.fill_row(e, e.sales[0], closes(NAME), index_closes(), SETTLED)
    leg = next(l for l in row.index_legs if l.label == "OMXS30")
    assert leg.at_sale_date == date(2026, 8, 21) and leg.at_sale == 3010.0


# --- the fixed marks -----------------------------------------------------------------


def test_marks_are_not_yet_until_the_mark_date_has_settled():
    e = entry(sales=[{"date": "2026-08-21", "price": 100.0, "shares": 1, "rule": "C4"}])
    row = S.fill_row(e, e.sales[0], closes(NAME), index_closes(), SETTLED)
    assert [m.days for m in row.marks] == list(S.MARK_DAYS)
    assert all(not m.reached for m in row.marks)
    assert row.marks[0].mark_date == date(2026, 9, 20)
    text = S.render([row], run_ts=datetime(2026, 8, 30, 12, tzinfo=ZoneInfo("Europe/Stockholm")),
                    settled=SETTLED, written_to=None)
    assert "not yet (2026-09-20)" in text


def test_a_reached_mark_reads_the_close_on_or_before_the_mark_date():
    long_name = {(date(2026, 1, 1) + timedelta(days=i)).isoformat(): 100.0 + i
                 for i in range(0, 200, 1)}
    long_omx = {(date(2026, 1, 1) + timedelta(days=i)).isoformat(): 3000.0 + i
                for i in range(0, 200, 1)}
    settled = date(2026, 7, 15)
    e = entry(sales=[{"date": "2026-02-01", "price": 120.0, "shares": 1, "rule": "C1"}])
    row = S.fill_row(e, e.sales[0], closes(long_name, settled),
                     {"OMXS30": closes(long_omx, settled)}, settled)
    m30, m90, m365 = row.marks
    assert m30.reached and m30.mark_date == date(2026, 3, 3)
    # 2026-03-03 is day index 61 -> close 161.0
    assert m30.name_close == 161.0 and m30.name_change == pytest.approx(161.0 / 120.0 - 1)
    omx = dict(m30.index_changes)["OMXS30"]
    assert omx == pytest.approx(3061.0 / 3031.0 - 1)  # 02-01 is index 31
    assert m90.reached and not m365.reached


# --- the command -----------------------------------------------------------------------


def test_run_sales_reads_only_entries_with_a_sales_block_and_writes_the_record(tmp_path):
    watchlist = tmp_path / "watchlist.yaml"
    watchlist.write_text(
        "tickers:\n"
        "  - ticker: MSFT\n    name: Microsoft\n    currency: USD\n    status: DROPPED\n"
        "    sales:\n      - date: 2026-08-21\n        price: 100.0\n        shares: 4\n"
        "        rule: C4\n        proceeds_sek: 12345.67\n        account: 'ACCOUNT-B'\n"
        "  - ticker: SAP.DE\n    name: SAP SE\n    currency: EUR\n    status: WATCH-PRICED\n"
        "    sales:\n      - date: 2026-08-26\n        shares: 6\n        rule: C4\n"
        "  - ticker: NKE\n    name: Nike\n    currency: USD\n    status: DROPPED\n",
        encoding="utf-8")
    frames = {"MSFT": frame(NAME), "SAP.DE": frame(NAME), "^OMX": frame(OMX),
              "^GSPC": frame(SPX)}
    asked = []

    def fetch(ticker):
        asked.append(ticker)
        return FetchResult(ticker, frames[ticker], "live", None)

    now = datetime(2026, 8, 30, 12, tzinfo=ZoneInfo("Europe/Stockholm"))
    code, text = S.run_sales(watchlist_path=watchlist, reports_dir=tmp_path / "reports",
                             now=now, fetch=fetch)
    assert code == 0
    assert "NKE" not in asked and set(asked) == {"MSFT", "SAP.DE", "^OMX", "^GSPC"}
    assert "`MSFT`" in text and "`SAP.DE`" in text
    assert "+10.0%" in text            # MSFT 100 -> 110
    assert "12,345.67" in text
    assert "DATA MISSING" in text      # SAP.DE has no fill price
    written = tmp_path / "reports" / "SALES-RECORD-2026-08-30.md"
    assert written.exists() and written.read_text(encoding="utf-8").startswith("# vss sales")
    assert "3 fill" not in text and "2 fill(s) across 2 position(s), 1 priced" in text


def test_run_sales_dry_run_writes_nothing(tmp_path):
    watchlist = tmp_path / "watchlist.yaml"
    watchlist.write_text(
        "tickers:\n  - ticker: MSFT\n    name: Microsoft\n    currency: USD\n"
        "    status: DROPPED\n    sales:\n      - date: 2026-08-21\n        price: 100.0\n"
        "        shares: 1\n        rule: C4\n", encoding="utf-8")
    frames = {"MSFT": frame(NAME), "^OMX": frame(OMX), "^GSPC": frame(SPX)}
    now = datetime(2026, 8, 30, 12, tzinfo=ZoneInfo("Europe/Stockholm"))
    code, text = S.run_sales(watchlist_path=watchlist, reports_dir=tmp_path / "reports",
                             now=now, dry_run=True,
                             fetch=lambda t: FetchResult(t, frames[t], "live", None))
    assert code == 0 and "DRY RUN" in text
    assert not (tmp_path / "reports").exists()


def test_a_name_whose_prices_cannot_be_fetched_is_named_not_dropped(tmp_path):
    watchlist = tmp_path / "watchlist.yaml"
    watchlist.write_text(
        "tickers:\n  - ticker: XXX.ST\n    name: Gone AB\n    currency: SEK\n"
        "    status: DROPPED\n    sales:\n      - date: 2026-08-21\n        price: 10.0\n"
        "        shares: 1\n        rule: C2\n", encoding="utf-8")
    frames = {"^OMX": frame(OMX), "^GSPC": frame(SPX)}

    def fetch(t):
        if t in frames:
            return FetchResult(t, frames[t], "live", None)
        return FetchResult(t, None, "none", None, "delisted")

    now = datetime(2026, 8, 30, 12, tzinfo=ZoneInfo("Europe/Stockholm"))
    code, text = S.run_sales(watchlist_path=watchlist, reports_dir=tmp_path / "reports",
                             now=now, dry_run=True, fetch=fetch)
    assert code == 0 and "`XXX.ST`" in text and "delisted" in text


# --- E165: sales: reconciled against an account export ---------------------

def _export(tmp_path, rows):
    p = tmp_path / "export.csv"
    head = ("Datum;Konto;Typ av transaktion;Värdepapper/beskrivning;Antal;Kurs;"
            "Belopp;Transaktionsvaluta;Courtage;Valutakurs;Instrumentvaluta;ISIN;Resultat")
    p.write_text("﻿" + head + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return p


def test_e165_reconcile_matches_fills_and_names_every_difference(tmp_path):
    from datetime import date
    from vss.config import SaleRecord
    from vss.sales_reconcile import read_export, reconcile
    export = _export(tmp_path, [
        "2026-10-21;ACCOUNT-A;Sälj;Cirrus Logic;-7;110,65;5555,5;SEK;19,13;;USD;;",
        "2026-10-20;ACCOUNT-A;Sälj;Cirrus Logic;-10;110,43;20000,55;SEK;27,25;;USD;;",
        "2026-11-04;ACCOUNT-B;Sälj;Avanza Zero;-70,123456;570,18;40000,11;SEK;;;SEK;;",
        "2026-11-04;ACCOUNT-A;Köp;AcadeMedia;10;123;-1000,55;SEK;3,08;;SEK;;",
    ])
    booked = [("CRUS", SaleRecord(date(2026, 10, 20), 10, "owner", 110.43, "USD", "ACCOUNT-A",
                                  proceeds_sek=20000.55)),
              ("CRUS", SaleRecord(date(2026, 10, 23), 7, "owner", 110.65, "USD", "ACCOUNT-A",
                                  proceeds_sek=5555.50))]          # the old guessed date
    fills, first, last = read_export(export)
    r = reconcile(booked, fills, export_name="x", export_from=first, export_through=last,
                  since=date(2026, 5, 1))
    assert r.matched == 1 and not r.clean
    assert any("Cirrus Logic" in x and "2026-10-21" in x for x in r.not_booked)
    assert r.not_on_export == ["CRUS 2026-10-23 7 at 110.65"]
    assert len(r.core_funds) == 1 and "Avanza Zero" in r.core_funds[0]


def test_e165_the_report_prints_the_last_reconciliation_and_what_it_misses():
    from datetime import date
    from vss.config import SaleRecord
    from vss.sales_reconcile import stamp_lines
    assert "NOT RECONCILED" in stamp_lines(None, [])[0]
    stamp = {"reconciled_on": "2026-11-08", "export": "e.csv", "export_from": "2020-05-27",
             "export_through": "2026-11-04", "status": "CLEAN", "matched": 30}
    lines = stamp_lines(stamp, [SaleRecord(date(2026, 11, 20), 1, "owner", 1.0)])
    assert "2026-11-08" in lines[0] and "CLEAN" in lines[0]
    assert any("NOT COVERED" in l and "2026-11-04" in l for l in lines)


# --- owner 2026-11-08: a counterfactual fill never reaches the realised record ---

def test_a_counterfactual_fill_never_reaches_the_totals_or_the_by_rule_table():
    from datetime import date, datetime
    from types import SimpleNamespace
    from vss.config import SaleRecord
    from vss import sales as S
    def r(ticker, sale):
        return SimpleNamespace(ticker=ticker, name=ticker, status="HELD", sale=sale,
                               last=100.0, last_date=date(2026, 11, 6), error=None,
                               priced=True, price_change=0.1, index_legs=[], marks=[], divided="")
    real = SaleRecord(date(2026, 10, 20), 10, "owner", 110.43, "USD", "ACCOUNT-A",
                      proceeds_sek=20000.55)
    cf = SaleRecord(date(2026, 11, 6), 300, "owner", 124.80, "SEK",
                    proceeds_sek=50000, counterfactual=True, overrides="E157",
                    to="Avanza Zero")
    md = S.render([r("CRUS", real), r("ACAD.ST", cf)], run_ts=datetime(2026, 11, 8, 20),
                  settled=date(2026, 11, 7), written_to=None)
    realised, _, apart = md.partition("## Undantag mot regel")
    assert "ACAD.ST" not in realised and "50,000" not in realised
    assert "1 fill(s) across 1 position(s)" in realised
    assert "| owner | 1 |" in realised                 # by-rule counts the real fill only
    assert "ACAD.ST" in apart and "E157" in apart and "Avanza Zero" in apart


def test_a_counterfactual_fill_is_validated_and_never_reconciled(tmp_path):
    from datetime import date
    import pytest
    from vss.config import ConfigError, SaleRecord, _parse_sales
    with pytest.raises(ConfigError, match="overrides"):
        _parse_sales([{"date": "2026-11-06", "shares": 1, "rule": "owner",
                       "counterfactual": True}], 0, "X", "SEK")
    with pytest.raises(ConfigError, match="counterfactual fill only"):
        _parse_sales([{"date": "2026-11-06", "shares": 1, "rule": "owner",
                       "overrides": "E157"}], 0, "X", "SEK")
    from vss.sales_reconcile import reconcile, stamp_lines
    cf = SaleRecord(date(2026, 11, 6), 300, "owner", 124.80, counterfactual=True,
                    overrides="E157")
    res = reconcile([("ACAD.ST", cf)], [], export_name="x", export_from=date(2020, 1, 1),
                    export_through=date(2026, 11, 8), since=date(2026, 1, 1))
    assert res.clean and res.not_on_export == []
    stamp = {"reconciled_on": "2026-11-08", "export": "e", "export_from": "2020-05-27",
             "export_through": "2026-11-04", "status": "CLEAN", "matched": 0}
    assert not any("NOT COVERED" in l for l in stamp_lines(stamp, [cf]))


def test_a_sell_that_cannot_be_read_is_named_and_the_result_is_not_clean(tmp_path):
    """It was left out in silence, and the reconciliation said CLEAN."""
    from datetime import date
    export = _export(tmp_path, [
        "2026-10-20;1;Sälj;Cirrus Logic;\u22121\u00a0010;110,43;20\u202f000,55;SEK;;;USD;;",     # any space, any minus
        "2026-10-21;1;Sälj;Cirrus Logic;-7;;5555,5;SEK;;;USD;;",
        "21/10 2026;1;Sälj;Gentex;-7;20;140;SEK;;;USD;;",
        "2026-10-22;1;Sälj;Gentex;-7;tjugo;140;SEK;;;USD;;",
        "2026-10-23;1;Köp;Gentex;x;y;z;SEK;;;USD;;"])
    from vss.sales_reconcile import read_export
    unread = []
    fills, first, last = read_export(export, unread)
    assert [(f.shares, f.price, f.proceeds_sek) for f in fills] == [(1010.0, 110.43, 20000.55)]
    assert (first, last) == (date(2026, 10, 20), date(2026, 10, 23)) and len(unread) == 3
    assert [day for day, _ in unread] == [date(2026, 10, 21), None, date(2026, 10, 22)]
    assert unread[0][1] == "Datum 2026-10-21, Värdepapper/beskrivning Cirrus Logic, Antal -7, Kurs (blank), Belopp 5555,5"
    watchlist = tmp_path / "w.yaml"
    watchlist.write_text("tickers:\n  - {ticker: NKE, name: Nike, currency: USD, status: DROPPED}\n")
    code, text = S.run_reconcile(export, watchlist_path=watchlist, stamp_path=tmp_path / "stamp.yaml", since=date(2026, 10, 22))
    assert code == 1 and "**DIFF**" in text and "## On the export, could not be read" in text
    assert "Datum 2026-10-21" not in text and "Datum 2026-10-22" in text and "Datum 21/10 2026" in text   # before `since`: not asked about
    assert "status: DIFF" in (tmp_path / "stamp.yaml").read_text() and "Gentex" in (tmp_path / "stamp.yaml").read_text()


def test_a_share_divided_since_the_sale_is_measured_as_it_was_sold():
    """The vendor's closes are per share of today: a 2:1 split after the sale
    would have read as a fall of half, and the sale as a good one."""
    e = entry(sales=[{"date": "2026-08-01", "price": 105.0, "shares": 4, "rule": "C4"}])
    sale, settled = e.sales[0], date(2026, 9, 5)
    whole = S.fill_row(e, sale, closes(NAME), index_closes(), settled)
    half = S.fill_row(e, sale, closes(NAME) / 2, index_closes(), settled, split=((date(2026, 8, 20), 2.0),))
    assert half.price_change == pytest.approx(whole.price_change)
    assert [m.name_change for m in half.marks] == [m.name_change for m in whole.marks]
    assert any(m.reached for m in whole.marks) and half.last == pytest.approx(whole.last / 2) and half.divided == "2:1 on 2026-08-20" and not whole.divided
    text = S.render([half], run_ts=datetime(2026, 8, 29, 9), settled=settled, written_to=None)
    assert "divided 2:1 on 2026-08-20, the change is per share as sold" in text
    assert half.index_legs == whole.index_legs


def test_the_rule_rows_carry_the_mean_against_each_index_by_hand():
    """Nothing held these two columns: a plus for the minus passed (planted faults, 2026-12-23)."""
    sold = [{"date": "2026-08-21", "price": 100.0, "shares": 4, "rule": "C4"},
            {"date": "2026-08-24", "price": 88.0, "shares": 2, "rule": "C4"},
            {"date": "2026-08-24", "shares": 1, "rule": "C4"}]
    e = entry(sales=sold)
    rows = [S.fill_row(e, s, closes(NAME), index_closes(), SETTLED) for s in e.sales]
    text = S.render(rows, run_ts=datetime(2026, 8, 30, 12, tzinfo=ZoneInfo("Europe/Stockholm")), settled=SETTLED, written_to=None)
    line = next(l for l in text.split("## By rule")[1].splitlines() if l.startswith("| C4 |"))
    # +10.0 % and +25.0 % since the fills; OMXS30 +0.997 % and +0.662 %, S&P 500 +0.571 % and +0.427 %
    assert line == "| C4 | 3 | 2 | 1 | +17.5% | +16.7% | +17.0% |"
    fills = [l for l in text.split("## Every fill")[1].split("## ")[0].splitlines() if l.startswith("| `MSFT`")]
    assert "| 100.00 USD |" in fills[0] and "+10.0%" in fills[0] and fills[2].count("DATA MISSING") >= 2
    assert text.split("## Fills with no price on file")[1].split("## ")[0].count("- `MSFT`") == 1


def test_a_fill_prints_the_decimals_it_was_dealt_at():
    e = entry(sales=[{"date": "2026-08-21", "price": 482.425, "shares": 4, "rule": "C4"}, {"date": "2026-08-21", "price": 482.4, "shares": 4, "rule": "C4"}])
    cells = [S._fill_cell(S.fill_row(e, s, closes(NAME), index_closes(), SETTLED)) for s in e.sales]
    assert cells == ["482.425 USD", "482.40 USD"]


def test_no_closes_at_all_is_no_close():
    assert S.close_on_or_before(None, SETTLED) is None
    assert S.close_on_or_before(pd.Series(dtype=float), SETTLED) is None
    assert S.last_close(None) is None and S.last_close(pd.Series(dtype=float)) is None


def test_the_last_reconciliation_says_when_it_did_not_agree(tmp_path):
    from vss import sales_reconcile as SR
    assert SR.load_stamp(tmp_path / "none.yaml") is None
    path = tmp_path / "stamp.yaml"
    for result, warned in ((SR.Reconciliation("e.csv", None, None, date(2026, 1, 1), matched=3), False),
                           (SR.Reconciliation("e.csv", None, None, date(2026, 1, 1), not_booked=["x"]), True)):
        SR.write_stamp(result, on=date(2026, 12, 23), path=path)
        assert any("found differences" in line for line in SR.stamp_lines(SR.load_stamp(path), [])) is warned


def test_a_booked_sale_without_its_proceeds_differs():
    from vss import sales_reconcile as SR
    e = entry(sales=[{"date": "2026-08-21", "price": 100.0, "shares": 4, "rule": "C4", "account": "1"}])
    fill = SR.ExportFill(date(2026, 8, 21), "1", "Microsoft", 4.0, 100.0, 3800.0)
    got = SR.reconcile([("MSFT", e.sales[0])], [fill], export_name="e", export_from=None, export_through=None, since=date(2026, 1, 1))
    assert got.differing and "proceeds None" in got.differing[0] and not got.clean
