"""The one sender: every line this project puts on the phone leaves here.

Three things ntfy does that the two senders before this one did not know
(docs.ntfy.sh/publish, read 2026-12-23):

* a body over 4,096 bytes is not shown: it is sent as an ATTACHMENT, and
  an attachment expires after three hours. The queue sends at 22:50, so a
  long evening was gone by morning. A long message is cut between its lines
  into several, "(1/2)" in the title;
* a header is UTF-8 or RFC 2047. Python writes Latin-1, and "vss kö" left
  here as a byte no UTF-8 reader knows;
* one refusal is not the end. A busy server or a dropped line is tried
  again twice; an answer that will not change (401, 404) is not.

What still did not leave is KEPT (`data/outbox.json`) and goes first the next
time anything is sent, under the day it was written. The callers used to be
asked to notice it again: a sell level crossed on the evening ntfy was down,
with the price back under it the next day, was never told (2026-12-23). One job
sends at a time. A server that took a line and lost the answer gets it again:
twice on the phone is the price of never not at all.
"""

from __future__ import annotations

import base64
import contextlib
import fcntl
import json
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from typing import Callable, Iterator, Sequence

from . import atomic
from .trace import swallowed

#: what did not leave, oldest first: {day, title, body}
OUTBOX = Path(__file__).resolve().parents[1] / "data" / "outbox.json"

#: ntfy's own limit is 4,096 bytes a message; under it with room to spare
MAX_BYTES = 3_800
#: seconds before the second and the third attempt
PAUSES = (5, 30)
#: the status codes that may be another tomorrow, or in half a minute
PASSING = frozenset({408, 425, 429, 500, 502, 503, 504, 507})


def header(text: str) -> str:
    """ASCII as it stands, anything else as RFC 2047."""
    if text.isascii():
        return text
    return "=?UTF-8?B?" + base64.b64encode(text.encode("utf-8")).decode("ascii") + "?="


def parts(lines: Sequence[str], limit: int = MAX_BYTES) -> Iterator[str]:
    """The lines as messages of at most `limit` bytes, cut between lines. A
    single line longer than that is cut inside, never dropped."""
    held: list[str] = []
    size = 0
    for line in lines:
        raw = str(line).encode("utf-8")
        while len(raw) > limit:
            if held:
                yield "\n".join(held)
                held, size = [], 0
            head = raw[:limit].decode("utf-8", "ignore")      # never half a character
            yield head
            raw = raw[len(head.encode("utf-8")):]
        text = raw.decode("utf-8")
        if held and size + 1 + len(raw) > limit:
            yield "\n".join(held)
            held, size = [], 0
        size += len(raw) + (1 if held else 0)
        held.append(text)
    if held:
        yield "\n".join(held)


def _post(url: str, title: str, body: str, timeout: float, opener: Callable) -> int:
    """One message, tried three times; its HTTP code, or what the last try raised."""
    request = urllib.request.Request(
        url, data=body.encode("utf-8"), method="POST",
        headers={"Title": header(title), "Content-Type": "text/plain; charset=utf-8"})
    for pause in (*PAUSES, None):
        try:
            with opener(request, timeout=timeout) as response:
                return getattr(response, "status", None) or response.getcode()
        except Exception as exc:
            if pause is None or _lasting(exc) or not isinstance(exc, OSError):
                raise
            time.sleep(pause)
    raise AssertionError("unreachable")


def _lasting(exc: Exception) -> bool:
    return isinstance(exc, urllib.error.HTTPError) and exc.code not in PASSING


def _keep(messages: list[dict]) -> None:
    if messages or OUTBOX.exists():
        OUTBOX.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_text(OUTBOX, json.dumps(messages, ensure_ascii=False, indent=1))


def waiting() -> list[dict]:
    """The messages that did not leave, oldest first. A file that cannot be
    read is said and set aside, never taken for an empty one."""
    if not OUTBOX.exists():
        return []
    try:
        return [m for m in json.loads(OUTBOX.read_text(encoding="utf-8")) if m["title"] and m["body"] and m["day"]]
    except (OSError, ValueError, KeyError, TypeError) as lost:
        swallowed("the messages that wait to be sent", lost, of=str(OUTBOX))
        OUTBOX.replace(OUTBOX.with_suffix(".unreadable.json"))
        return []


@contextlib.contextmanager
def _alone() -> Iterator[None]:
    """One sender at a time: two jobs that failed in the same minute each wrote
    the outbox as they had read it, and the first one's sell line was gone."""
    try:
        OUTBOX.parent.mkdir(parents=True, exist_ok=True)
        lock = OUTBOX.with_suffix(".lock").open("a")
    except OSError:                     # nothing can be written, so nothing can be written over
        yield
        return
    with lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def deliver(url: str, lines: Sequence[str], *, title: str, timeout: float,
            opener: Callable | None = None, today: date | None = None) -> str:
    """`_deliver`, one job at a time."""
    with _alone():
        return _deliver(url, lines, title=title, timeout=timeout, opener=opener, today=today)


def _deliver(url: str, lines: Sequence[str], *, title: str, timeout: float,
             opener: Callable | None, today: date | None) -> str:
    """Send what waited and then the lines. Never raises. Answers in words:
    "sent ...", "WAITS: ..." when some of the lines were kept for the next
    time, "NOT SENT: ..." when they could not be kept either."""
    opener = opener or urllib.request.urlopen
    day = (today or date.today()).isoformat()
    bodies = list(parts(lines))
    new = [{"day": day, "title": title if len(bodies) == 1 else f"{title} ({n}/{len(bodies)})", "body": body}
           for n, body in enumerate(bodies, 1)]
    old = waiting()
    try:
        _keep(old)                      # where nothing can be written, what waited is left to a run that can
    except OSError:
        old = []
    left, why, code, down = [], "", 0, False
    for n, m in enumerate([*old, *new]):
        try:
            if down:
                raise ConnectionError(why)
            code = _post(url, m["title"] + (f" -- väntade sedan {m['day']}" if n < len(old) else ""), m["body"],
                         timeout, opener)
        except Exception as exc:  # noqa: BLE001 -- kept and said; the run has its report
            left.append(m)
            why = why or f"{type(exc).__name__}: {exc}"
            down = down or not _lasting(exc)
        if n < len(old):
            _keep([*left, *old[n + 1:]])        # what has left is not sent twice, whatever comes after
    try:
        if left or old:
            _keep(left)
    except OSError as full:
        return f"NOT SENT: {why}; and not kept: {type(full).__name__}: {full}"
    mine = sum(any(m is x for x in new) for m in left)
    if mine:
        return f"WAITS: {why}; {mine} of {len(new)} message(s) kept, sent first by the next run"
    return ((f"sent {len(lines)} line(s) (HTTP {code})" if new else "nothing to send")
            + (f"; {len(old) - len(left)} that waited went too" if len(old) > len(left) else "")
            + (f"; {len(left)} still wait: {why}" if left else ""))


def unsent(said: str) -> bool:
    """There was something to say, it did not leave and it was not kept. What
    was seen is then not yet told, and no caller may write that it was."""
    return said.startswith("NOT SENT")


def failed(said: str) -> bool:
    """The lines are not on the phone, kept or not: the job says so by its exit."""
    return said.startswith(("NOT SENT", "WAITS"))
