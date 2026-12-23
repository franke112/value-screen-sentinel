"""One fast YAML reader for the files read many times a night.

The watchlist is 5,000 lines; the pure-Python reader takes 0.35 s a time and
the queue reads it four times a run. libyaml's takes a tenth of that and
builds the same document (`tests/test_yamlio.py` holds the two equal on
every file under config/). Where libyaml is not installed the plain one is
used: same rules, only slower.

A KEY WRITTEN TWICE IS REFUSED (2026-12-21). YAML keeps the last one without
a word, so a figure entered twice in one period is decided by its place in
the file: GDDY, RKT.L and RMV.L each held such pairs, equal by luck.
"""

from __future__ import annotations

import yaml

_BASE = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


class _LOADER(_BASE):  # type: ignore[misc, valid-type]
    """The safe loader, refusing a mapping that names one key twice."""


def _mapping(loader, node):
    first: dict = {}
    for key_node, _ in node.value:
        if key_node.tag == "tag:yaml.org,2002:merge":
            continue
        key = loader.construct_object(key_node, deep=True)
        if key in first:
            raise yaml.constructor.ConstructorError(
                "in one block", first[key],
                f"`{key}` is written twice; YAML would keep the last and drop "
                f"the first without a word", key_node.start_mark)
        first[key] = key_node.start_mark
    data: dict = {}
    yield data
    data.update(loader.construct_mapping(node))


_LOADER.add_constructor("tag:yaml.org,2002:map", _mapping)


def load(text: str):
    """`yaml.safe_load`, by libyaml where it is there, one key once."""
    return yaml.load(text, Loader=_LOADER)  # noqa: S506 -- a SafeLoader either way
