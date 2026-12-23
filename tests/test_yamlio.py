"""The fast reader gives the document the plain one gives."""

from pathlib import Path

import pytest
import yaml

from vss import yamlio

CONFIG = Path(__file__).resolve().parents[1] / "config"


@pytest.mark.parametrize("name", ["watchlist.yaml", "queue.yaml"])
def test_the_fast_reader_equals_the_plain_one(name):
    text = (CONFIG / name).read_text(encoding="utf-8")
    assert yamlio.load(text) == yaml.safe_load(text)


def test_an_unsafe_tag_and_a_broken_document_are_refused():
    with pytest.raises(yaml.YAMLError):
        yamlio.load("a: !!python/object/apply:os.getcwd []")
    with pytest.raises(yaml.YAMLError):
        yamlio.load("a: [1, 2")


def test_a_key_written_twice_in_one_block_is_refused_with_its_line():
    """GDDY, RKT.L and RMV.L each held a figure twice (found 2026-12-21)."""
    with pytest.raises(yaml.YAMLError, match="`cash` is written twice"):
        yamlio.load("figures:\n  cash: 1\n  debt: 2\n  cash: 3\n")
    # one name in two blocks is two facts
    assert yamlio.load("a:\n  cash: 1\nb:\n  cash: 2\n") == {
        "a": {"cash": 1}, "b": {"cash": 2}}


@pytest.mark.parametrize("path", sorted(CONFIG.rglob("*.yaml")),
                         ids=lambda p: str(p.relative_to(CONFIG)))
def test_no_config_file_names_a_key_twice(path):
    yamlio.load(path.read_text(encoding="utf-8"))
