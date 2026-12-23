"""`vss watch --read` -- the shadow reader behind the SEC arm (2026-10-05)."""
import io
import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from vss import autoread as AR
from vss import secwatch as SW

REPO = Path(__file__).resolve().parents[1]


@dataclass
class Filing:
    form: str
    accession: str
    filed: str
    period_end: str = ""
    items: str = ""
    document: str = "primary.htm"


@dataclass
class Decision:
    ticker: str
    filing: Filing


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _opener(pages):
    def opener(request, timeout=None):
        return _Resp(pages[request.full_url])
    return opener


def test_an_8K_is_read_from_its_press_release_exhibit_not_its_cover():
    base = "https://www.sec.gov/Archives/edgar/data/1467373/000146737326000037"
    index = {"directory": {"item": [{"name": "acn-20261001.htm"},
                                    {"name": "q4fy26earnings8-kexhibit.htm"}]}}
    f = Filing("8-K", "000146737326000037", "2026-10-01", items="2.02,9.01")
    url = AR.document_url(1467373, f, "x y@z",
                          _opener({f"{base}/index.json": json.dumps(index).encode()}))
    assert url == f"{base}/q4fy26earnings8-kexhibit.htm"


def test_a_press_release_named_without_its_exhibit_number_is_found():
    """CENTA 2026-11-24: 17 files, the release was q42026pressrelease.htm."""
    base = "https://www.sec.gov/Archives/edgar/data/887733/000088773326000024"
    index = {"directory": {"item": [{"name": n} for n in (
        "0000887733-26-000024-index.html", "cent-20261123.htm", "R1.htm", "q42026pressrelease.htm")]}}
    f = Filing("8-K", "0000887733-26-000024", "2026-11-23", items="2.02,9.01", document="cent-20261123.htm")
    url = AR.document_url(887733, f, "x y@z", _opener({f"{base}/index.json": json.dumps(index).encode()}))
    assert url == f"{base}/q42026pressrelease.htm"


def test_the_only_page_beside_the_cover_is_the_release_whatever_its_name():
    """HRB 2026-11-09 and INGR: `q1fy27earningrelease.htm`, `...xexx99.htm`."""
    base = "https://www.sec.gov/Archives/edgar/data/12659/000001265926000035"
    f = Filing("8-K", "0000012659-26-000035", "2026-11-09", items="2.02,9.01", document="hrb-20261109.htm")

    def url(*names):
        index = {"directory": {"item": [{"name": n} for n in ("0000012659-26-000035-index.html", "hrb-20261109.htm", "R1.htm", *names)]}}
        return AR.document_url(12659, f, "x y@z", _opener({f"{base}/index.json": json.dumps(index).encode()}))
    assert url("q1fy27earningrelease.htm") == f"{base}/q1fy27earningrelease.htm"
    for names in ((), ("a.htm", "b.htm")):                         # none, or no telling which
        with pytest.raises(LookupError):
            url(*names)


def test_a_reading_the_model_never_gave_leaves_no_file(tmp_path):
    """With a file the report counted as read and was never asked about again."""
    f = Filing("10-Q", "0000822416-26-000036", "2026-07-22")
    url = "https://www.sec.gov/Archives/edgar/data/822416/000082241626000036/primary.htm"
    out = AR.read_passed([(Decision("PHM", f), 822416)], out_dir=tmp_path, contact="x y@z", opener=_opener({url: b"x"}),
                         runner=lambda **kw: (0, "- NO READING: OpenRouter HTTP 402"))
    assert "NOT READ" in out and not list(tmp_path.glob("*.md"))


def test_a_10Q_is_read_from_its_primary_document():
    f = Filing("10-Q", "0000822416-26-000036", "2026-07-22")
    assert AR.document_url(822416, f, "x y@z").endswith(
        "/000082241626000036/primary.htm")


def test_every_reading_is_SHADOW_and_COMPARED_and_writes_only_under_out_dir(tmp_path):
    calls = []

    def runner(**kw):
        calls.append(kw)
        return 0, "# alert"

    f = Filing("10-Q", "0000822416-26-000036", "2026-07-22")
    url = "https://www.sec.gov/Archives/edgar/data/822416/000082241626000036/primary.htm"
    out = AR.read_passed([(Decision("PHM", f), 822416)], out_dir=tmp_path,
                         contact="x y@z", opener=_opener({url: b"<html>10-Q</html>"}),
                         runner=runner)
    assert calls and calls[0]["shadow"] is True and calls[0]["compare"] is True
    assert "SENT NOWHERE" in out and "read (exit 0)" in out
    assert {p.suffix for p in tmp_path.iterdir()} == {".htm", ".md"}


def test_a_failed_reading_is_named_and_never_raised(tmp_path):
    def runner(**kw):
        raise RuntimeError("model down")

    f = Filing("10-Q", "0000822416-26-000036", "2026-07-22")
    url = "https://www.sec.gov/Archives/edgar/data/822416/000082241626000036/primary.htm"
    out = AR.read_passed([(Decision("PHM", f), 822416)], out_dir=tmp_path,
                         contact="x y@z", opener=_opener({url: b"x"}), runner=runner)
    assert "NOT READ -- RuntimeError: model down" in out


def test_the_reader_runs_AFTER_the_post_and_cannot_cost_it(tmp_path):
    """The notification is the point; a reader that blows up must leave it
    sent and the cursor saved."""
    f1 = Filing("10-Q", "a1", "2026-07-22")
    state = tmp_path / "state.json"
    SW.run_secwatch(watchlist_path=REPO / "config" / "watchlist.yaml",
                    state_path=state, poster=lambda l, url=None: "x",
                    now="2026-10-05T00:00:00+00:00", fetch=lambda cik: [])
    sent = {}

    def poster(lines, url=None):
        sent["lines"] = list(lines)
        return "sent"

    def reader(items):
        raise RuntimeError("boom")

    code, report = SW.run_secwatch(
        watchlist_path=REPO / "config" / "watchlist.yaml", state_path=state,
        poster=poster, now="2026-10-05T01:00:00+00:00",
        fetch=lambda cik: [f1], reader=reader)
    assert code == 0 and sent["lines"]
    assert "AUTO-READ FAILED -- RuntimeError: boom" in report
    assert "a1" in json.loads(state.read_text())["sec"]["CTSH"]["accessions"]


def test_a_filing_read_under_either_spelling_of_its_accession_is_not_read_again(tmp_path):
    """The feed writes 18 digits, EDGAR's list writes dashes: until
    2026-12-21 the model read CTSH, HRB, DHI and four more twice."""
    (tmp_path / "2026-11-05-CTSH-0001058290-26-000040.md").write_text("x")
    assert AR.already_read(tmp_path, "CTSH", "000105829026000040")
    assert AR.already_read(tmp_path, "CTSH", "0001058290-26-000040")
    assert AR.already_read(tmp_path, "CTSH", "0001058290-26-000041") is None
    calls = []
    out = AR.read_passed([(Decision("CTSH", Filing("10-Q", "000105829026000040", "2026-11-05")), 1)],
                         out_dir=tmp_path, contact="x y@z", runner=lambda **k: calls.append(k))
    assert "already read" in out and calls == []
