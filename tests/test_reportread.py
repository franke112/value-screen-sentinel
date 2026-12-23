"""Which paper `vss/reportread.py` takes for a name's newest report. No network.
(Planted faults, 2026-12-23: 16 of 23 in this module went unseen.)"""
from __future__ import annotations

import json
from datetime import date

import pytest

from vss import reportread as RR
from vss.nordic import Attachment, Release

SINCE = date(2026, 11, 1)
REPORT = "Interim report (Q1 and Q3)"


def _release(n, day, *files, language="en", category=REPORT, at="07:30"):
    return Release(n, 1, category, "", language, "", "", f"{day} {at}", "",
                   attachments=tuple(Attachment(i, "", f, f"https://x/{n}/{i}") for i, f in enumerate(files)))


def test_the_filers_own_reports_since_the_day_newest_first(monkeypatch):
    rows = [("8-K", "a1", "d1", "2026-11-19", "2.02,9.01"), ("8-K", "a2", "d2", "2026-11-18", "5.02"),
            ("4", "a3", "d3", "2026-11-18", ""), ("10-Q", "a4", "d4", "2026-11-17", ""), ("6-K", "a5", "d5", "2026-11-02", ""),
            ("8-K", "a6", "d6", "2026-11-02", None), ("10-K", "a7", "d7", "2026-11-01", ""), ("10-Q", "a8", "d8", "2026-08-01", "")]
    recent = dict(zip(("form", "accessionNumber", "primaryDocument", "filingDate", "items"), map(list, zip(*rows))))
    asked = []

    class Page:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, *a): return json.dumps({"filings": {"recent": recent}}).encode()
    monkeypatch.setattr(RR.urllib.request, "urlopen", lambda req, timeout: asked.append(req.full_url) or Page())
    monkeypatch.setattr("vss.newsdrop.sec_ciks", lambda: {"INTU": 7})
    cik, got = RR._us_latest("intu", SINCE, "a b@c")
    assert cik == 7 and [f.accession for f in got] == ["a1", "a4", "a5"] and got[0].form == "8-K"
    assert RR._us_latest("NOBODY", SINCE, "a b@c") == (0, [])
    # listed in Frankfurt, files with SEC: by its number
    assert RR._us_latest("SAP.DE", SINCE, "a b@c", 1000184)[0] == 1000184 and asked[-1].endswith("CIK0001000184.json")
    del recent["items"]
    assert [f.accession for f in RR._us_latest("INTU", SINCE, "a b@c")[1]] == ["a4", "a5"]


@pytest.mark.parametrize("files,takes", [
    (("release.pdf", "BioMar Group - First Half 2026 Interim Report.pdf"), 1),
    (("Pressrelease Interim Report Q2 EN.pdf", "08241503.pdf"), 1),
    (("11044962.pdf", "Sinch Q3 report 2026 Eng.pdf"), 0), (("Pressmeddelande Q-rapport Q3.pdf", "11044969.pdf"), 1),
    (("11169994.pdf", "2611 Pressrelease Interim Report Q3 EN.pdf"), 0), (("x-2025-12-31-en.zip", "Annual Report 2025.pdf"), 1),
    (("261023-ab-volvo-volvokoncernen-det-tredje-kvartalet-2026-se .pdf", "10228801.pdf"), 1),
    (("Ersattningsrapport.pdf", "Bokslutskommunike 2026.pdf"), 1), (("Corporate Governance Report 2025.pdf", "Annual Report 2025.pdf"), 1),
    (("Sustainability report 2025.pdf", "Annual and Sustainability Report 2025.pdf"), 1),
    (("Transparency Act Statement 2025.pdf", "L\u00f8nnsomhet og regnskap Q3 rapport.pdf"), 1),
    (("L\u00f8nnsrapport 2025.pdf", "Q3 rapport.pdf"), 1),
    (("Transparency Act Statement 2025.pdf", "Annual-and-sustainability-report-2025.pdf"), 1),
    (("Payments to governments report 2025.pdf", "Annual & Sustainability Report 2025.pdf"), 1),
    (("only the release.pdf",), 0), (("Interim report Q4.pdf", "Annual Report.pdf"), 0)])
def test_the_report_and_not_the_release_beside_it(monkeypatch, files, takes):
    """Real filings of 2026, and what the reviewer put beside one; the first file was
    taken, whatever it was. Sinch's "Q3 report" is the release: 2 pages against 22."""
    monkeypatch.setattr("vss.newsdrop.feed_issuer", lambda t, n: ("issuer", "config"))
    monkeypatch.setattr("vss.nordic.fetch_releases", lambda issuer, limit: ([_release(1, "2026-11-05", *files)], 1))
    assert RR._nordic_latest("X.ST", "X", SINCE)[1].file_name == files[takes]


def test_the_english_one_of_a_pair_and_only_a_report(monkeypatch):
    feed = [_release(9, "2026-11-20", "a.pdf", category="Inside information"), _release(8, "2026-11-19", "a.zip"),
            _release(1, "2026-11-05", "sv.pdf", language="sv"), _release(2, "2026-11-05", "en.pdf"),
            _release(3, "2026-11-02", "older.pdf")]
    monkeypatch.setattr("vss.newsdrop.feed_issuer", lambda t, n: ("issuer", "config") if n == "Betsson" else (None, "none"))
    monkeypatch.setattr("vss.nordic.fetch_releases", lambda issuer, limit: (feed, len(feed)))
    release, paper = RR._nordic_latest("BETS-B.ST", "Betsson", SINCE)
    assert release.disclosure_id == 2 and paper.file_name == "en.pdf"
    feed[:] = [feed[2], feed[4]]
    assert RR._nordic_latest("BETS-B.ST", "Betsson", SINCE)[0].disclosure_id == 1       # no English one: the Swedish
    assert RR._nordic_latest("BETS-B.ST", "Betsson", date(2026, 11, 5)) is None         # the day itself is read already
    assert RR._nordic_latest("BETS-B.ST", "", SINCE) is None


def test_a_norwegian_report_is_known_by_its_file(monkeypatch):
    """Every one was looked for at Nasdaq, which has no Oslo names."""
    from vss import oslo
    whole = {3: _release(3, "2026-11-04", "WAWI Q3 26 Presentation Final.pdf"), 2: _release(2, "2026-11-04", "Bouvet Q3 Report 2026 EN Web.pdf"),
             1: _release(1, "2026-11-04", "Bouvet Q3 Report 2026 NO Web.pdf", "Presentasjon Q3 2026.pdf"),
             0: _release(0, "2026-11-02", "Old Report EN.pdf")}
    monkeypatch.setattr(oslo, "issuer_for", lambda t: "issuer")
    asked = []
    monkeypatch.setattr(oslo, "fetch_releases", lambda i, since, until: asked.append((since, until)) or (
        [whole[n] for n in order], False))
    monkeypatch.setattr(oslo, "find_release", lambda i, n: whole[n])
    monkeypatch.setattr("vss.oam.issuer_for", lambda t: None)
    order = (3, 1, 2, 0)
    assert RR._latest_elsewhere("BOUV.OL", "", SINCE, date(2026, 11, 5)) == RR._Paper("2", "https://x/2/0", ".pdf")
    assert asked == [(date(2026, 11, 2), date(2026, 11, 5))]
    order = (3, 1, 0)
    assert RR._latest_elsewhere("BOUV.OL", "", SINCE, date(2026, 11, 5)).id == "1"      # never the older day's English one
    order = (3,)
    assert RR._latest_elsewhere("BOUV.OL", "", SINCE, date(2026, 11, 5)) is None
    # what the board is paid is newer; a report that only says its quarter; interest set, under a number
    whole.update({5: _release(5, "2026-11-05", "WAWI Remuneration report 2025.pdf"), 6: _release(6, "2026-11-05", "11044962.pdf"),
                  4: _release(4, "2026-11-04", "WAWI Q3 2026.pdf")})
    order = (6, 5, 4)
    assert RR._latest_elsewhere("WAWI.OL", "", SINCE, date(2026, 11, 5)).id == "4"


def test_london_and_paris_are_read_off_their_archives(monkeypatch, tmp_path):
    from vss import oam
    A = oam.Announcement
    out = [A("2026-11-03", "Trading Statement", "", "https://a/NSM/RNS/old.html"), A("2026-11-05", "Half-year Financial Report", "", "https://a/NSM/RNS/new.html"),
           A("2026-11-06", "Holding(s) in Company", "", "https://a/NSM/RNS/other.html"), A("2026-11-07", "Trading Statement", "", "")]
    monkeypatch.setattr(oam, "issuer_for", lambda t: {"service": "fca-nsm", "id": "L"})
    monkeypatch.setattr(oam, "announcements", lambda entry, since, until: out)
    assert RR._latest_elsewhere("AUTO.L", "", SINCE, date(2026, 11, 8)) == RR._Paper("new", "https://a/NSM/RNS/new.html", ".htm")
    out[:] = [A("2026-10-12", "Half yearly financial reports and audit reports/limited reviews", "", "https://b/FC_20261012.pdf?x=1")]
    assert RR._latest_elsewhere("MC.PA", "", SINCE, date(2026, 11, 8)) == RR._Paper("FC_20261012", "https://b/FC_20261012.pdf?x=1", ".pdf")
    out.clear()
    assert RR.read_latest("MC.PA", out_dir=tmp_path, today=date(2026, 11, 8), runner=lambda **k: (0, "ok")) == "ingen ny rapport på flödet att läsa"


def test_a_paper_is_read_once_and_a_scratch_watchlist_only_where_ours_lacks_the_name(monkeypatch, tmp_path):
    from vss.config import load_watchlist
    monkeypatch.setattr("vss.oam.issuer_for", lambda t: None)
    windows = []
    monkeypatch.setattr(RR, "_nordic_latest", lambda t, n, since: windows.append(since) or (
        _release(5, "2026-11-05", "a.pdf"), Attachment(0, "", "a.pdf", "https://x/5/0")))

    class Page:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, *a): return b"%PDF"
    monkeypatch.setattr(RR.urllib.request, "urlopen", lambda *a, **k: Page())
    lists = []
    read = lambda t: RR.read_latest(t, name="N", ccy="SEK", out_dir=tmp_path, today=date(2026, 11, 8), runner=lambda **k: (
        lists.append(k["watchlist_path"]) or (0, "ok")))
    assert read("NEW.ST").startswith("läst (2026-11-08-NEW.ST-5.pdf") and read("NEW.ST").startswith("redan läst")
    assert windows[0] == date(2026, 10, 29) and lists == [tmp_path / "_watchlists" / "NEW.ST.yaml"]
    assert [(e.ticker, e.currency, e.status) for e in load_watchlist(lists[0])] == [("NEW.ST", "SEK", "INTAKE")]
    ours = load_watchlist(RR.WATCHLIST_PATH)[0].ticker
    assert RR._watchlist_for(ours.lower(), "", "", tmp_path) == RR.WATCHLIST_PATH


def test_a_6k_is_a_cover_and_its_exhibit_the_report():
    """SAP's Q3 2026: 3,195 letters of cover, 49,166 of report."""
    from vss.autoread import document_url
    f = RR._Filing("0001-26-1", "6-K", "x_6k.htm", "2026-10-26")
    for names, page in ((("x_6k.htm", "x_ex99-1.htm", "x_ex99-2.htm"), "x_ex99-1.htm"), (("x_6k.htm", "R1.htm"), "x_6k.htm"),
                        # the report is the page itself, and what the reviewer laid beside it
                        (("x_6k.htm", "cert_ex121.htm", "cert_ex131.htm"), "x_6k.htm"), (("x_6k.htm", "d1_ex31.htm"), "x_6k.htm"),
                        (("x_6k.htm", "x_exhibit15-1.htm", "x_q3.htm"), "x_q3.htm")):
        class Page:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, *a): return json.dumps({"directory": {"item": [{"name": n} for n in names]}}).encode()
        assert document_url(7, f, "a b@c", opener=lambda *a, **k: Page()).endswith(f"/7/0001261/{page}")
