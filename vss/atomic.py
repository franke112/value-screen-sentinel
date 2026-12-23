"""A file is replaced whole or not at all.

`Path.write_text` empties the file first and then fills it. A full disk (98 %
on 2026-12-22), a power cut or a stopped job between the two leaves the
watchlist, the queue's memory or a store empty or cut in half, and the next
night reads that. Here the text is written beside the file, put on the disk,
and takes its place in one step.
"""
from __future__ import annotations

import io
import os
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


#: asked once: asking sets it, and another thread would write under it
_UMASK = os.umask(0o022)
os.umask(_UMASK)


def write_bytes(path: Path | str, data: bytes) -> None:
    """Write `data` to `path`. On any failure the file is as it was."""
    path = Path(path).resolve()                 # a link keeps pointing where it did
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
    except FileNotFoundError:
        mode = 0o666 & ~_UMASK
    handle, beside = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".part", dir=path.parent)
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.chmod(beside, mode)
        os.replace(beside, path)
    except BaseException:
        Path(beside).unlink(missing_ok=True)
        raise


def write_text(path: Path | str, text: str) -> None:
    """UTF-8, always: the machine's own setting is never asked."""
    write_bytes(path, text.encode("utf-8"))


@contextmanager
def opened(path: Path | str) -> Iterator[io.StringIO]:
    """For a csv writer: the file is written when the block ends without an
    error, line ends as the writer made them."""
    out = io.StringIO(newline="")
    yield out
    write_text(path, out.getvalue())
