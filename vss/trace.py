"""The error that was caught and let go, written down.

On 2026-12-22 sixty catch-all handlers in this program threw the reason away:
a refused news search read as "no news", a price that could not be fetched as
no price, a broken store as a name with nothing to say. Each still lets the
run go on -- one name's fault is not the night's -- but it now says so here:

    except Exception as lost:  # noqa: BLE001 -- why the run goes on
        swallowed("the news search for HPQ", lost)
        return []

One line in the log per place and kind of error, three at the most, and a
count. `summary()` is what the evening's report prints.
"""
from __future__ import annotations

import logging
import re
from collections import Counter

log = logging.getLogger("vss.swallowed")

#: the same fault in a loop over 500 names is one fault: this many lines, then only the count
LINES_EACH = 3

#: a key must not reach a log or a report: in an address, a header or a JSON body
_SECRETS = (
    (re.compile(r"""(["']?(?:api[_-]?(?:token|key)|token|key|password|secret)["']?\s*[=:]\s*["']?)[^&\s'",}]+""",
                re.I), r"\1***"),
    (re.compile(r"(bearer\s+)\S+", re.I), r"\1***"),
    (re.compile(r"(ntfy\.sh/)[^\s'\"]+", re.I), r"\1***"),
    (re.compile(r"\bsk-[\w-]{8,}"), "***"),
)


def _clean(text: str) -> str:
    """One line, without keys, 200 characters."""
    for pattern, instead in _SECRETS:
        text = pattern.sub(instead, text)
    return " ".join(text.split())[:200]

_seen: Counter = Counter()
_first: dict[tuple[str, str], str] = {}


def swallowed(what: str, lost: BaseException, *, of: str = "") -> None:
    """`what` could not be done and the run goes on. `of` is the name it
    concerned: it is printed, and does not make a new kind of fault."""
    kind = type(lost).__name__
    key = (what, kind)
    _seen[key] += 1
    text = f"{what}{f' ({of})' if of else ''}: {kind}: {_clean(str(lost))}"
    _first.setdefault(key, text)
    if _seen[key] <= LINES_EACH:
        log.warning("%s%s", text, " -- and not logged again" if _seen[key] == LINES_EACH else "")


def summary() -> list[str]:
    """One line per kind of fault since the program started, the commonest first."""
    return [_first[key] + (f" -- and {n - 1} more" if n > 1 else "")
            for key, n in _seen.most_common()]


def section() -> list[str]:
    """The end of an evening's report: what it does not know. Nothing where
    everything was read."""
    rows = summary()
    if not rows:
        return []
    return ["", "## Det här gick inte att läsa", "",
            "Körningen gick vidare utan det. En tom ruta ovan kan bero på det här, "
            "inte på att det inte finns något.", "", *(f"- {r}" for r in rows), ""]


def reset() -> None:
    _seen.clear()
    _first.clear()
