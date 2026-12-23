"""The regulators' archives as a feed (vss/oam.py): what is a report, what is
routine, and that a row of another issuer is refused. Nothing here calls out."""
from datetime import date

import pytest

from vss import oam as O
from vss import queue as Q

NSM = {"service": "fca-nsm", "id": "LEI1"}
AMF = {"service": "amf", "id": "FR0"}


def nsm_row(day, category, headline, lei="LEI1"):
    return {"_source": {"publication_date": f"{day}T07:00:00Z", "type": category,
                        "headline": headline, "lei": lei, "download_link": "x.html"}}


def nsm(*rows):
    return lambda req: {"hits": {"hits": list(rows)}}


def amf_row(day, subtype, title, language="Anglais", isin="FR0"):
    return {"informationdeposee_inf_dat_emt": f"{day}T17:00:00+00:00",
            "subtype_of_information": subtype, "informationdeposee_inf_tit_inf": title,
            "informationdeposee_inf_lng_inf": language,
            "identificationsociete_iso_cd_isi": isin, "url_de_recuperation": "u"}


def test_the_half_year_that_lay_unread_is_a_report():
    rows = O.announcements(NSM, date(2026, 10, 1), date(2026, 12, 21), opener=nsm(
        nsm_row("2026-12-21", "Transaction in Own Shares", "Transaction in Own Shares"),
        nsm_row("2026-11-05", "Half-year Financial Report", "Half Year Results"),
        nsm_row("2026-10-01", "Notice of Results", "Notice of Half Year Results")))
    assert [(a.released, a.is_report, a.is_routine) for a in rows] == [
        ("2026-12-21", False, True), ("2026-11-05", True, False)]    # (since, until]


@pytest.mark.parametrize("category, headline, report, routine", [
    ("Trading Statement", "Q3 RESULTS 2026", True, False),
    ("Statement re", "Rightmove Plc - Statement re Trading Update", True, False),
    ("Statement re", "Rightmove Plc - Notice of Trading Update", False, True),
    ("Statement re", "Irrevocable share buyback programme", False, True),
    ("Statement re Possible Offer", "Possible offer for X", False, False),
    ("Directorate change", "Directorate change", False, False),
    ("A category nobody has seen", "Something", False, False),
    ("Inside Information", "LVMH: Continued growth in the third quarter", True, False),
    ("Inside Information", "LVMH to acquire Y", False, False),
])
def test_what_is_a_report_and_what_is_routine(category, headline, report, routine):
    a = O.Announcement("2026-11-05", category, headline)
    assert (a.is_report, a.is_routine) == (report, routine)


def test_another_issuers_rows_are_refused_not_filtered():
    with pytest.raises(O.OamError, match="got"):
        O.announcements(NSM, date(2026, 1, 1), date(2026, 12, 21), opener=nsm(
            nsm_row("2026-11-05", "Acquisition", "x", lei="SOMEBODY ELSE")))
    with pytest.raises(O.OamError, match="holds nothing"):
        O.announcements(NSM, date(2026, 1, 1), date(2026, 12, 21), opener=nsm())
    with pytest.raises(O.OamError, match="another issuer"):
        O.announcements(AMF, date(2026, 1, 1), date(2026, 12, 21), opener=lambda r: {
            "total_count": 1, "results": [amf_row("2026-11-05", "x", "y", isin="FR9")]})


def test_a_cut_window_says_so():
    full = [nsm_row("2026-11-05", "Transaction in Own Shares", f"{i}") for i in range(O.PAGE)]
    with pytest.raises(O.OamError, match="cut"):
        O.announcements(NSM, date(2026, 10, 1), date(2026, 12, 21), opener=nsm(*full))


def test_the_french_copy_goes_where_the_english_one_stands():
    rows = O.announcements(AMF, date(2026, 10, 1), date(2026, 12, 21), opener=lambda r: {
        "total_count": 3, "results": [
            amf_row("2026-11-27", "Inside Information", "LVMH 2026 Interim dividend"),
            amf_row("2026-11-27", "Inside Information", "LVMH Acompte", "Fran\u00e7ais"),
            amf_row("2026-10-20", "Inside Information", "Seulement en fran\u00e7ais",
                    "Fran\u00e7ais")]})
    assert [a.headline for a in rows] == ["LVMH 2026 Interim dividend",
                                          "Seulement en fran\u00e7ais"]


def test_every_watched_listing_has_a_feed_or_is_dropped():
    """A watched name nobody's feed carries is a name whose report nobody
    sees. Dropped names may lack one."""
    import yaml
    raw = yaml.safe_load((O.PROJECT_ROOT / "config" / "watchlist.yaml").read_text("utf-8"))
    names = raw if isinstance(raw, list) else next(v for v in raw.values() if isinstance(v, list))
    blind = [e["ticker"] for e in names if e.get("status") not in ("DROPPED", "CLOSED", "SOLD")
             and not Q.has_feed(e["ticker"])]
    assert blind == []


def test_the_queue_reads_the_archive(monkeypatch):
    monkeypatch.setattr(O, "announcements", lambda e, s, u: [
        O.Announcement("2026-12-17", "Directorate change", "New CFO"),
        O.Announcement("2026-12-16", "Transaction in Own Shares", "Buyback"),
        O.Announcement("2026-11-05", "Half-year Financial Report", "Half Year Results")])
    row = next(r for r in Q.load_queue() if r.ticker == "AUTO.L")
    window = (date(2026, 10, 1), date(2026, 12, 21))
    assert Q.reports_since(row, *window) == [
        "2026-11-05 Half-year Financial Report: Half Year Results"]
    assert Q.releases_since(row, *window) == [
        ("2026-12-17 Directorate change: New CFO", True),
        ("2026-12-16 Transaction in Own Shares: Buyback", False)]


def test_a_full_page_that_reaches_back_is_whole_and_the_last_row_is_what_tells():
    page = [nsm_row("2026-11-05", "Half-year Report", "new")] + [nsm_row("2026-09-30", "x", f"{i}") for i in range(O.PAGE - 1)]
    got = O.announcements(NSM, date(2026, 10, 1), date(2026, 12, 21), opener=nsm(*page))
    assert [(a.headline, a.released) for a in got] == [("new", "2026-11-05")]
    # short of a page is all there is, however new the last one
    assert len(O.announcements(NSM, date(2026, 10, 1), date(2026, 12, 21), opener=nsm(page[0]))) == 1


def test_paris_says_when_there_are_more_than_it_gave():
    row = amf_row("2026-11-27", "Inside Information", "one")
    with pytest.raises(O.OamError, match="cut"):
        O.announcements(AMF, date(2026, 10, 1), date(2026, 12, 21), opener=lambda r: {"total_count": 2, "results": [row]})
    a, = O.announcements(AMF, date(2026, 10, 1), date(2026, 12, 21), opener=lambda r: {"total_count": 1, "results": [row]})
    assert a.category == "Inside Information" and a.headline == "one"
