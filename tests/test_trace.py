"""An error that is caught and let go leaves a trace (round 3, 2026-12-22)."""
from __future__ import annotations

import logging
from datetime import date

import pytest

from vss import queue as Q
from vss import trace as T


@pytest.fixture(autouse=True)
def _clean():
    T.reset()
    yield
    T.reset()


def test_the_reason_is_logged_and_counted(caplog):
    with caplog.at_level(logging.WARNING):
        T.swallowed("the price", ValueError("no such name"), of="HPQ")
    assert "the price (HPQ): ValueError: no such name" in caplog.text
    assert T.summary() == ["the price (HPQ): ValueError: no such name"]


def test_the_same_fault_in_a_loop_is_three_lines_and_a_count(caplog):
    with caplog.at_level(logging.WARNING):
        for i in range(500):
            T.swallowed("the price", ValueError("refused"), of=f"N{i}")
    assert len(caplog.records) == T.LINES_EACH
    assert T.summary() == ["the price (N0): ValueError: refused -- and 499 more"]


def test_nothing_lost_is_no_section():
    assert T.section() == []


def test_a_refused_news_search_is_not_no_news(monkeypatch):
    """Until 2026-12-22 a refused search and an empty one were the same []."""
    def refuse(*a, **k):
        raise OSError("HTTP Error 429: Too Many Requests")
    monkeypatch.setattr("urllib.request.urlopen", refuse)
    row = Q.Row(ticker="HPQ", name="HP Inc.", kind="machine", ccy="USD", base=30.0)
    assert Q.news(row, date(2026, 12, 22)) == []
    text = Q.render(date(2026, 12, 22), [], "")
    assert "Det här gick inte att läsa" in text and "429" in text


def test_no_catch_all_in_the_program_is_silent():
    from tools.scoreboard import silence
    _, silent = silence()
    assert not silent, f"write the reason down with vss.trace.swallowed: {silent}"


def test_a_key_in_an_address_never_reaches_the_report():
    T.swallowed("the price", OSError("refused: https://x.test/eod?api_token=abc123&fmt=json"))
    assert "abc123" not in "".join(T.section()) and "api_token=***&fmt=json" in T.summary()[0]


@pytest.mark.parametrize("text", [
    "HTTPError for https://x.test/eod?apiKey=abc123secret", "Authorization: Bearer abc123secret",
    'sent {"api_key": "abc123secret", "q": 1}', "POST https://ntfy.sh/abc123secret failed",
    "wrong key sk-abc123secret"])
def test_no_shape_of_a_key_reaches_the_report(text):
    T.swallowed("a call", OSError(text))
    assert "abc123secret" not in "".join(T.section()) and "***" in T.summary()[0]


def test_an_error_on_many_lines_is_one_line_in_the_list():
    T.swallowed("a file", ValueError("while scanning\n  line 3\n  column 1"))
    assert T.summary() == ["a file: ValueError: while scanning line 3 column 1"]


def test_a_name_without_a_store_is_not_a_fault(tmp_path):
    from vss.manual import ManualError, NoStore, load_manual
    from vss.prepare import _read_verified_count
    with pytest.raises(NoStore):
        load_manual("NOSUCH", directory=tmp_path)
    assert issubclass(NoStore, ManualError)
    assert _read_verified_count("NOSUCH", tmp_path) == 0 and T.summary() == []
    (tmp_path / "BROKEN.yaml").write_text("ticker: [")
    assert _read_verified_count("BROKEN", tmp_path) == 0 and "BROKEN" in T.summary()[0]
