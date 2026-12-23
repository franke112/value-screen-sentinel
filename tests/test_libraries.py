"""The libraries are the tested ones, known holes are said, and nothing from
the internet is read without a limit (improvement round 7, 2026-12-22)."""
from __future__ import annotations

import io
import json
import re
import zipfile
from pathlib import Path

import pytest

from vss import bounded, doctor as D, libraries as L

ROOT = Path(__file__).resolve().parents[1]


def test_every_library_the_program_names_is_locked_to_the_same_version():
    lines = [x.split("#")[0].strip() for x in (ROOT / "requirements.txt").read_text().splitlines()]
    named = {}
    for line in filter(None, lines):
        m = re.fullmatch(r"([\w.-]+)(?:\[[\w,]+\])?==([\w.]+)", line)
        assert m, f"{line!r} names no exact version"
        named[L._name(m.group(1))] = m.group(2)
    lock = L.locked()
    assert named and {k: lock.get(k) for k in named} == named


def test_every_locked_library_carries_its_checksum():
    text = (ROOT / "requirements.lock").read_text()
    lines = [b for b in re.split(r"(?m)^(?=[A-Za-z0-9][\w.\[\],-]*==)", text) if "==" in b[:60] and not b.startswith("#")]
    assert len(lines) == len(L.locked()) and all("--hash=sha256:" in b for b in lines)


def test_another_version_and_a_missing_library_are_named(tmp_path):
    lock = tmp_path / "x.lock"
    lock.write_text("# c\npypdf==7.4.2 \\\n    --hash=sha256:aa\nNo_Such.Lib[extra]==1.0\npandas==0.0.1 ; python_version > '3'\n")
    want = L.locked(lock)
    assert want == {"pypdf": "7.4.2", "no-such-lib": "1.0", "pandas": "0.0.1"}
    assert L.differences(want, {"pypdf": "7.4.2", "pandas": "3.0"}) == [
        "no-such-lib is not installed (tested: 1.0)", "pandas 3.0 (tested: 0.0.1)"]
    assert D._libraries(lock).state == D.WARN
    assert D._libraries(tmp_path / "none").state == D.WARN


class _Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _osv(results, seen=None):
    def opener(request, timeout):
        if seen is not None:
            seen.append(request)
        return _Answer(json.dumps({"results": results}).encode())
    return opener


def test_a_library_with_a_known_hole_is_named_and_only_public_names_are_sent():
    seen = []
    found = L.vulnerable({"b": "2", "a": "1"}, _osv([{}, {"vulns": [{"id": "V1"}, {"id": "V2"}]}], seen))
    assert found == ["b 2: 2 known (V1, V2)"]
    sent = json.loads(seen[0].data)
    assert sent == {"queries": [{"package": {"name": "a", "ecosystem": "PyPI"}, "version": "1"},
                                {"package": {"name": "b", "ecosystem": "PyPI"}, "version": "2"}]}
    assert {k.lower() for k in seen[0].headers} == {"content-type"}


def test_a_database_that_does_not_answer_is_not_a_clean_bill():
    def down(request, timeout):
        raise OSError("no route")
    c = D._vulnerabilities(down)
    assert c.state == D.WARN and "NOT CHECKED" in c.detail
    assert D._vulnerabilities(_osv([{}])).state == D.WARN        # fewer answers than questions
    n = len(L.installed())
    assert D._vulnerabilities(_osv([{}] * n)).state == D.OK
    assert D._vulnerabilities(_osv([{"vulns": [{"id": "V"}]}] + [{}] * (n - 1))).state == D.FAIL


def test_the_ordinary_check_asks_nobody(monkeypatch):
    monkeypatch.setattr(L, "vulnerable", lambda *a, **k: pytest.fail("asked the network"))
    D.run()


def test_an_answer_over_the_limit_is_refused_and_never_cut():
    assert bounded.read(io.BytesIO(b"12345"), 5) == b"12345"
    with pytest.raises(bounded.TooLarge):
        bounded.read(io.BytesIO(b"123456"), 5)


def test_an_answer_that_stops_before_its_end_is_an_error():
    """100 of 1,000 bytes came and the line went dead. `read()` raises there and
    `read(n)` does not: every report fetched with a limit had that hole."""
    import http.client
    import socket
    here, there = socket.socketpair()
    there.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 1000\r\n\r\n" + b"x" * 100)
    there.close()
    response = http.client.HTTPResponse(here)
    response.begin()
    with pytest.raises(http.client.IncompleteRead):
        bounded.read(response)
    here.close()


def test_a_small_archive_that_unpacks_to_much_is_refused():
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("big", b"0" * 100_000)
        z.writestr("ok", b"fine")
    with zipfile.ZipFile(raw) as z:
        assert bounded.unpack(z, "ok", 10) == b"fine"
        with pytest.raises(bounded.TooLarge):
            bounded.unpack(z, "big", 10_000)


def test_no_module_reads_an_answer_without_a_limit():
    loose = [f"{p.name}:{i}" for p in sorted((ROOT / "vss").glob("*.py"))
             for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
             if re.search(r"\bresponse\.read\(|\b(r|resp)\.read\(|\.read\(\)", line) and p.name != "bounded.py"]
    assert not loose, loose
