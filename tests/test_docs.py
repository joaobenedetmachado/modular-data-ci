"""Docs must keep up with the code: every command, option and module is documented."""

import argparse
from pathlib import Path

import pytest

from modular_data_ci.cli import build_parser
from modular_data_ci.registry import ModuleRegistry

ROOT = Path(__file__).parent.parent
CLI_DOC = (ROOT / "docs" / "cli.md").read_text()
CONFIG_DOC = (ROOT / "docs" / "configuration.md").read_text()
README = (ROOT / "README.md").read_text()


def _subparsers():
    parser = build_parser()
    action = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    return action.choices


@pytest.mark.parametrize("command", sorted(_subparsers()))
def test_every_command_is_documented(command):
    assert f"`{command}" in CLI_DOC


@pytest.mark.parametrize(
    "option",
    sorted(
        option
        for option in (o for a in _subparsers()["run"]._actions for o in a.option_strings)
        if option.startswith("--") and option != "--help"
    ),
)
def test_every_run_option_is_documented(option):
    assert f"`{option}" in CLI_DOC


@pytest.mark.parametrize("module", ModuleRegistry.default().names())
def test_every_module_is_documented(module):
    assert f"### `{module}`" in CONFIG_DOC
    assert f"| `{module}` |" in README
