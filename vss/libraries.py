"""The libraries this program stands on: the ones that were tested, and
whether any has a known hole.

On 2026-12-22 nine names stood in requirements.txt without a version, and the
installed PDF reader -- which opens every report fetched from the internet --
had 35 published vulnerabilities. Nothing said so.
"""
from __future__ import annotations

import json
import re
import urllib.request
from importlib import metadata
from pathlib import Path
from typing import Callable

from . import bounded

LOCK = Path(__file__).resolve().parents[1] / "requirements.lock"
#: the open database pip-audit reads. It is sent the names and versions of
#: public libraries and nothing else.
OSV = "https://api.osv.dev/v1/querybatch"


def _name(raw: str) -> str:
    return re.sub(r"[-_.]+", "-", raw).lower()


def locked(path: Path = LOCK) -> dict[str, str]:
    """{library: version} as the lock file names them."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"([A-Za-z0-9][\w.-]*)(?:\[[^\]]*\])?==([^\s;\\]+)", line)
        if m:
            out[_name(m.group(1))] = m.group(2)
    return out


def installed() -> dict[str, str]:
    return {_name(d.metadata["Name"]): d.version for d in metadata.distributions() if d.metadata["Name"]}


def differences(want: dict[str, str], have: dict[str, str]) -> list[str]:
    """Every library that is not the version the tests were run on."""
    return [f"{name} {have.get(name, 'is not installed')} (tested: {version})"
            for name, version in sorted(want.items()) if have.get(name) != version]


def vulnerable(have: dict[str, str], opener: Callable | None = None) -> list[str]:
    """One line per library with a published vulnerability. Raises where the
    database does not answer: not asked is not safe."""
    names = sorted(have)
    body = json.dumps({"queries": [{"package": {"name": n, "ecosystem": "PyPI"}, "version": have[n]}
                                   for n in names]}).encode()
    request = urllib.request.Request(OSV, data=body, headers={"Content-Type": "application/json"})
    with (opener or urllib.request.urlopen)(request, timeout=30) as response:
        results = json.loads(bounded.read(response))["results"]
    if len(results) != len(names):
        raise ValueError(f"asked about {len(names)} libraries, answered on {len(results)}")
    out = []
    for name, result in zip(names, results):
        ids = [v["id"] for v in result.get("vulns") or []]
        if ids:
            out.append(f"{name} {have[name]}: {len(ids)} known ({', '.join(ids[:3])}"
                       f"{', ...' if len(ids) > 3 else ''})")
    return out
