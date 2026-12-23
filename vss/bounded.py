"""No answer from the internet is read without a limit.

A server that sends without end, or a small archive that unpacks to more than
the machine holds, takes the whole night's run with it. The limits stand well
over the largest that has been met (2026-12-22: 157 MB sent, 212 MB unpacked).
"""
from __future__ import annotations

import http.client
import zipfile

MOST_SENT = 400 << 20
MOST_UNPACKED = 800 << 20


class TooLarge(ValueError):
    """More than the limit; nothing of it is used."""


def read(response, limit: int = MOST_SENT) -> bytes:
    """The whole answer or an error: a cut one never passes for a whole.

    `read()` raises where the line went dead before the announced length;
    `read(n)` does not, it hands over what came. `response.length` is what
    was announced and has not arrived."""
    body = response.read(limit + 1)
    if len(body) > limit:
        raise TooLarge(f"the answer exceeds {limit} bytes and was not used")
    missing = getattr(response, "length", None)
    if isinstance(missing, int) and missing > 0:
        raise http.client.IncompleteRead(body, missing)
    return body


def unpack(archive: zipfile.ZipFile, name: str, limit: int = MOST_UNPACKED) -> bytes:
    """One file of an archive. What the archive SAYS its size is is not
    trusted: no more than the limit is ever unpacked."""
    with archive.open(name) as member:
        body = member.read(limit + 1)
    if len(body) > limit:
        raise TooLarge(f"{name} unpacks to over {limit} bytes and was not used")
    return body
