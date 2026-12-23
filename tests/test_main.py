"""vss/__main__.py: the way in. Each command is a function of its own."""
from __future__ import annotations

import argparse
import inspect

import pytest

from vss import __main__ as MAIN
from vss.config import ConfigError


def test_every_command_the_parser_knows_has_its_function_and_no_other():
    parser = MAIN.build_parser()
    known = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction)).choices
    assert set(MAIN.COMMANDS) == set(known)
    assert all(list(inspect.signature(f).parameters) == ["args", "overrides"] for f in MAIN.COMMANDS.values())


def test_the_alternate_watchlist_reaches_the_command_and_a_broken_one_is_exit_2(monkeypatch):
    seen = []

    def run(args, overrides):
        seen.append((args.ticker, args.dry_run, {k: str(v) for k, v in overrides.items()}))
        return 7
    monkeypatch.setitem(MAIN.COMMANDS, "run", run)
    assert MAIN.main(["run", "--dry-run", "--config", "other.yaml"]) == 7
    assert seen == [(None, True, {"watchlist_path": "other.yaml"})]

    def broken(args, overrides):
        raise ConfigError("no such name")
    monkeypatch.setitem(MAIN.COMMANDS, "run", broken)
    assert MAIN.main(["run"]) == 2


def test_no_command_is_an_error_and_not_a_run():
    with pytest.raises(SystemExit) as out:
        MAIN.main([])
    assert out.value.code == 2
