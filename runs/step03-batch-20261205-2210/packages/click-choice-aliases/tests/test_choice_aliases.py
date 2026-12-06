"""Behavioral tests for click.Choice input aliases."""

from __future__ import annotations

import enum

import pytest

import click
from click.testing import CliRunner


def test_choice_aliases_resolve_to_canonical_and_accept_canonical() -> None:
    """Declared aliases convert to canonical choice while canonical inputs stay valid."""

    @click.command()
    @click.option(
        "--format",
        "fmt",
        type=click.Choice(["json", "yaml"], aliases={"j": "json", "y": "yaml"}),
        required=True,
    )
    def cmd(fmt: str) -> None:
        click.echo(fmt)

    runner = CliRunner()
    r_alias = runner.invoke(cmd, ["--format", "j"])
    assert r_alias.exit_code == 0
    assert r_alias.output.strip() == "json"

    r_canon = runner.invoke(cmd, ["--format", "yaml"])
    assert r_canon.exit_code == 0
    assert r_canon.output.strip() == "yaml"


def test_choice_aliases_respect_case_sensitivity_and_enum() -> None:
    """Case-insensitive mode matches aliases case-insensitively and supports Enum targets."""

    class Color(enum.Enum):
        RED = "red"
        GREEN = "green"

    @click.command()
    @click.option(
        "--color",
        type=click.Choice(
            [Color.RED, Color.GREEN],
            case_sensitive=False,
            aliases={"r": Color.RED, "g": Color.GREEN},
        ),
        required=True,
    )
    def cmd(color: Color) -> None:
        click.echo(color.name)

    runner = CliRunner()
    res = runner.invoke(cmd, ["--color", "R"])
    assert res.exit_code == 0
    assert res.output.strip() == "RED"


def test_choice_aliases_reject_unknown_input_with_standard_error() -> None:
    """Unknown input fails via standard invalid-choice UsageError (exit 2)."""

    @click.command()
    @click.option(
        "--format",
        "fmt",
        type=click.Choice(["json", "yaml"], aliases={"j": "json"}),
    )
    def cmd(fmt: str | None) -> None:
        click.echo(fmt or "")

    runner = CliRunner()
    bad = runner.invoke(cmd, ["--format", "xml"])
    assert bad.exit_code == 2
    assert "'xml' is not one of 'json', 'yaml'." in bad.output


def test_choice_aliases_reject_invalid_or_colliding_configs() -> None:
    """Invalid targets, canonical collisions, empty keys, and casefold duplicates raise ValueError."""
    with pytest.raises(ValueError):
        click.Choice(["json", "yaml"], aliases={"x": "xml"})

    with pytest.raises(ValueError):
        click.Choice(["json", "yaml"], aliases={"JSON": "yaml"}, case_sensitive=False)

    with pytest.raises(ValueError):
        click.Choice(["json", "yaml"], aliases={"J": "json", "j": "yaml"}, case_sensitive=False)

    with pytest.raises(ValueError):
        click.Choice(["json"], aliases={"   ": "json"})
