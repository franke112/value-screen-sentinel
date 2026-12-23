"""The one sender: what leaves, in what form, and what happens when it does not."""

from __future__ import annotations

import email.header
import json
import urllib.error
from datetime import date

import pytest
import yaml

from vss import notify as N
from vss import queue as Q
from vss import watch as W
from vss.config import ConfigError


class _Ok:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _server(*answers):
    """An opener that gives the answers in turn (then 200), and what it was sent."""
    got, left = [], list(answers)

    def opener(request, timeout=None):
        got.append((request.headers["Title"], request.data))
        answer = left.pop(0) if left else None
        if isinstance(answer, Exception):
            raise answer
        return _Ok()
    return opener, got


def _refused(code):
    return urllib.error.HTTPError("https://ntfy.invalid/t", code, "x", {}, None)


def test_a_title_with_swedish_letters_reaches_the_phone_as_written():
    opener, got = _server()
    N.deliver("https://ntfy.invalid/t", ["TITTA å"], title="vss kö: 1 händelse(r)", timeout=1, opener=opener)
    (title, body), = got
    assert title.isascii() and str(email.header.make_header(email.header.decode_header(title))) == "vss kö: 1 händelse(r)"
    assert body.decode("utf-8") == "TITTA å"
    assert N.header("vss watch: 2 disclosure(s)") == "vss watch: 2 disclosure(s)"


def test_a_long_message_is_cut_between_its_lines_and_loses_nothing():
    lines = [f"BESKED {n} " + "å" * 200 for n in range(40)]
    opener, got = _server()
    N.deliver("https://ntfy.invalid/t", lines, title="vss", timeout=1, opener=opener)
    assert len(got) > 1 and all(len(b) <= N.MAX_BYTES for _, b in got)
    assert "\n".join(b.decode("utf-8") for _, b in got).split("\n") == lines
    assert [t for t, _ in got] == [f"vss ({n}/{len(got)})" for n in range(1, len(got) + 1)]
    # one line longer than a whole message is cut inside, never within a letter
    one = "x" + "å" * 3000
    cut = list(N.parts(["before", one, "after"]))
    assert all(len(b.encode()) <= N.MAX_BYTES for b in cut) and "".join(cut).replace("\n", "") == "before" + one + "after"
    exact = ["a" * 1900, "b" * 1899]                                       # 3,800 with its line break
    assert len(list(N.parts(exact))) == 1 and len(list(N.parts([exact[0], exact[1] + "b"]))) == 2


@pytest.mark.parametrize("answers, tries", [
    ([TimeoutError("slow"), _refused(503)], 3), ([_refused(429)], 2), ([], 1)])
def test_a_passing_fault_is_tried_again(answers, tries):
    opener, got = _server(*answers)
    assert N.deliver("https://ntfy.invalid/t", ["x"], title="t", timeout=1, opener=opener) == "sent 1 line(s) (HTTP 200)"
    assert len(got) == tries and N.waiting() == []


URL, DAY1, DAY2 = "https://ntfy.invalid/t", date(2026, 12, 21), date(2026, 12, 22)


@pytest.mark.parametrize("answers, tries", [([_refused(404)] * 3, 1), ([OSError("no dns")] * 4, 3)])
def test_what_did_not_leave_goes_first_the_next_time_and_only_once(answers, tries):
    opener, got = _server(*answers)
    said = N.deliver(URL, ["SÄLJ AAA 125.00 >= 120"], title="vss kö", timeout=1, opener=opener, today=DAY1)
    assert said.startswith("WAITS") and N.failed(said) and not N.unsent(said) and len(got) == tries
    opener, got = _server()
    assert N.deliver(URL, [], title="x", timeout=1, opener=opener, today=DAY2) == "nothing to send; 1 that waited went too"
    assert [b.decode() for _, b in got] == ["SÄLJ AAA 125.00 >= 120"]
    assert "väntade sedan 2026-12-21" in str(email.header.make_header(email.header.decode_header(got[0][0])))
    assert N.waiting() == []
    opener, got = _server()
    assert N.deliver(URL, [], title="x", timeout=1, opener=opener) == "nothing to send" and got == []


def test_a_message_in_two_parts_waits_with_the_part_that_did_not_leave():
    lines = ["a" * 3000, "b" * 3000]
    opener, got = _server(None, _refused(404))
    assert "1 of 2 message(s) kept" in N.deliver(URL, lines, title="vss", timeout=1, opener=opener, today=DAY1)
    assert [m["title"] for m in N.waiting()] == ["vss (2/2)"] and N.waiting()[0]["body"] == lines[1]


def test_a_server_that_is_down_is_asked_once_and_everything_waits_in_order():
    opener, got = _server(*[TimeoutError("down")] * 9)
    N.deliver(URL, ["one"], title="t", timeout=1, opener=opener, today=DAY1)
    N.deliver(URL, ["two"], title="t", timeout=1, opener=opener, today=DAY2)
    assert len(got) == 6 and [m["body"] for m in N.waiting()] == ["one", "two"]
    # a message the server will never take does not stop the ones after it
    opener, got = _server(_refused(413))
    said = N.deliver(URL, ["three"], title="t", timeout=1, opener=opener, today=DAY2)
    assert said.startswith("sent 1 line(s) (HTTP 200); 1 that waited went too; 1 still wait: HTTPError")
    assert not N.failed(said) and [m["body"] for m in N.waiting()] == ["one"]


def test_what_can_be_neither_sent_nor_kept_is_said_to_be_neither(monkeypatch, tmp_path):
    N._keep([{"day": "2026-12-20", "title": "t", "body": "old"}])
    monkeypatch.setattr(N.atomic, "write_text", lambda *a, **k: (_ for _ in ()).throw(OSError(30, "Read-only file system")))
    opener, got = _server(_refused(404))
    said = N.deliver(URL, ["x"], title="t", timeout=1, opener=opener)
    assert said.startswith("NOT SENT") and "Read-only" in said and N.unsent(said)
    opener, got = _server()             # the check-in's sandbox: what waits is left to a run that can note it as sent
    assert N.deliver(URL, ["x"], title="t", timeout=1, opener=opener) == "sent 1 line(s) (HTTP 200)" and len(got) == 1


def test_an_outbox_that_cannot_be_read_is_set_aside_and_said(isolated_outbox):
    isolated_outbox.write_text("[{")
    assert N.waiting() == [] and isolated_outbox.with_suffix(".unreadable.json").exists()


def _queue(tmp_path, poster, price=14.0):
    path = tmp_path / "queue.yaml"
    path.write_text(yaml.safe_dump({"names": [{"ticker": "AAA", "kind": "strike", "ccy": "USD", "base": 20.0,
                                               "bear": 12.0, "bull": 30.0, "status": "WATCH-PRICED",
                                               "look_at": 15.0, "source": "x"}]}))
    return Q.run_queue(asof=date(2026, 12, 22), queue_path=path, state_path=tmp_path / "s.json",
                       report_dir=tmp_path, price=lambda t: ("2026-12-22", price), reports=lambda *a: [],
                       headlines=None, voids={}, poster=poster)


def test_an_alert_that_did_not_leave_waits_for_the_next_night(tmp_path, monkeypatch):
    monkeypatch.delenv(W.NTFY_ENV, raising=False)
    with pytest.raises(ConfigError, match="did not reach the phone"):       # no address at all: nothing is told
        _queue(tmp_path, None)
    assert not (tmp_path / "s.json").exists()
    report = (tmp_path / "QUEUE-2026-12-22.md").read_text()
    assert "INTE SKICKAT" in report and "TITTA AAA" in report
    sent = []
    _queue(tmp_path, lambda lines, title=None: sent.extend(lines) or "sent 1 line(s) (HTTP 200)")
    assert [x[:9] for x in sent] == ["TITTA AAA"]
    assert "## Skickat i kväll" in (tmp_path / "QUEUE-2026-12-22.md").read_text()


def test_a_level_crossed_while_the_phone_was_out_of_reach_is_told_though_the_price_went_back(tmp_path, monkeypatch):
    """The reviewer, 2026-12-23: the line waited to be found again, and a price
    that had turned by the next night never found it."""
    monkeypatch.setenv(W.NTFY_ENV, URL)
    down, _ = _server(*[OSError("no dns")] * 3)
    monkeypatch.setattr(N.urllib.request, "urlopen", down)
    with pytest.raises(ConfigError, match="did not reach the phone"):
        _queue(tmp_path, None)
    assert json.loads((tmp_path / "s.json").read_text())["AAA"]["zone"] == "look"
    up, got = _server()
    monkeypatch.setattr(N.urllib.request, "urlopen", up)
    _queue(tmp_path, None, price=19.0)
    assert [b.decode()[:9] for _, b in got] == ["TITTA AAA"]
    _queue(tmp_path, None, price=19.0)
    assert len(got) == 1


def test_of_three_that_waited_the_one_refused_stays_and_each_that_left_says_since_when(isolated_outbox):
    """(Planted faults, 2026-12-23: which of the old and the new is which went unseen.)"""
    N._keep([{"day": f"2026-12-0{n}", "title": f"t{n}", "body": f"b{n}"} for n in (1, 2, 3)])
    kept = []
    opener, got = _server(None, _refused(413), None)

    def watched(request, timeout=None):
        kept.append([m["body"] for m in N.waiting()])
        return opener(request, timeout)
    said = N.deliver("https://ntfy.invalid/t", ["new"], title="now", timeout=1, opener=watched)
    titles = [str(email.header.make_header(email.header.decode_header(t))) for t, _ in got]
    assert titles == ["t1 -- väntade sedan 2026-12-01", "t2 -- väntade sedan 2026-12-02", "t3 -- väntade sedan 2026-12-03", "now"]
    assert kept == [["b1", "b2", "b3"], ["b2", "b3"], ["b2", "b3"], ["b2"]]        # what has left is off the file at once
    assert [m["body"] for m in N.waiting()] == ["b2"] and "sent 1 line(s)" in said and "2 that waited went too" in said


@pytest.mark.parametrize("gone", ["title", "body", "day"])
def test_a_waiting_message_without_its_text_is_not_sent_as_an_empty_one(isolated_outbox, gone):
    whole = {"day": "2026-12-01", "title": "t", "body": "b"}
    isolated_outbox.write_text(json.dumps([{**whole, gone: ""}, whole]))
    assert N.waiting() == [whole]


def test_a_part_is_filled_to_the_limit_and_no_further():
    """The newline between two lines counts: 5 + 1 + 5 is eleven."""
    assert list(N.parts(["aaaaa", "bbbbb", "c"], limit=11)) == ["aaaaa\nbbbbb", "c"]
    assert list(N.parts(["aaaaa", "bbbbb", "c"], limit=13)) == ["aaaaa\nbbbbb\nc"]
    assert list(N.parts(["aaaaa", "bbbbb", "c"], limit=10)) == ["aaaaa", "bbbbb\nc"]


def test_two_jobs_that_fail_in_the_same_minute_keep_both_their_lines(isolated_outbox):
    """Each used to write the outbox as it had read it: the later one's list
    was the only one, and a sell line was gone (the reviewer, 2026-12-23)."""
    import threading
    import time

    from vss import notify

    def down(request, timeout):
        time.sleep(0.05)
        raise urllib.error.HTTPError(request.full_url, 403, "no", {}, None)
    said = []
    jobs = [threading.Thread(target=lambda n=n: said.append(notify.deliver(
        "https://ntfy.sh/x", [f"line {n}"], title="t", timeout=1, opener=down))) for n in range(6)]
    [j.start() for j in jobs]
    [j.join(20) for j in jobs]
    assert len(said) == 6 and all(s.startswith("WAITS") for s in said)
    assert sorted(m["body"] for m in notify.waiting()) == [f"line {n}" for n in range(6)]
