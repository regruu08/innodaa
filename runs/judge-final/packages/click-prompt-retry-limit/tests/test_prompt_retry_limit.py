"""Behavioral tests for click.prompt max_attempts retry budget."""

from __future__ import annotations

import sys

import pytest

import click
from click.testing import CliRunner


def test_prompt_max_attempts_succeeds_on_last_attempt() -> None:
    """Two-attempt prompt accepts invalid input followed by valid input on attempt 2."""

    @click.command()
    def cmd() -> None:
        val = click.prompt("Port", type=int, max_attempts=2)
        click.echo(f"port={val}")

    runner = CliRunner()
    res = runner.invoke(cmd, input="not-an-int\n8080\n")
    assert res.exit_code == 0
    assert "Error:" in res.output
    assert "port=8080" in res.output


def test_prompt_max_attempts_aborts_without_reading_extra_attempt() -> None:
    """Two-attempt prompt aborts after 2nd invalid value without consuming 3rd line."""

    @click.command()
    def cmd() -> None:
        try:
            click.prompt("Count", type=int, max_attempts=2)
        except click.Abort:
            leftover = sys.stdin.readline().strip()
            click.echo(f"ABORTED;leftover={leftover}")
            raise

    runner = CliRunner()
    res = runner.invoke(cmd, input="bad1\nbad2\n999\n")
    assert res.exit_code == 1
    assert res.output.count("Count:") == 2
    assert "ABORTED;leftover=999" in res.output
    assert "Aborted!" in res.output


def test_prompt_max_attempts_one_aborts_on_first_invalid() -> None:
    """max_attempts=1 succeeds on valid first input and aborts on first invalid input."""

    @click.command()
    def cmd() -> None:
        val = click.prompt("Num", type=int, max_attempts=1)
        click.echo(f"num={val}")

    runner = CliRunner()
    ok = runner.invoke(cmd, input="7\n")
    assert ok.exit_code == 0
    assert "num=7" in ok.output

    bad = runner.invoke(cmd, input="oops\n7\n")
    assert bad.exit_code == 1
    assert "Aborted!" in bad.output


def test_prompt_max_attempts_applies_to_confirmation_mismatch() -> None:
    """Confirmation mismatch consumes an attempt and aborts upon exhaustion."""

    @click.command()
    def cmd() -> None:
        secret = click.prompt("Token", confirmation_prompt=True, max_attempts=2)
        click.echo(f"token={secret}")

    runner = CliRunner()
    ok = runner.invoke(cmd, input="a\nb\nok\nok\n")
    assert ok.exit_code == 0
    assert "token=ok" in ok.output

    aborted = runner.invoke(cmd, input="a\nb\nc\nd\nok\nok\n")
    assert aborted.exit_code == 1
    assert "do not match" in aborted.output
    assert "Aborted!" in aborted.output
    assert "token=ok" not in aborted.output


def test_prompt_max_attempts_rejects_invalid_budget_values() -> None:
    """Zero, negative, or bool max_attempts fails eagerly with ValueError."""
    for bad in (0, -2, True):
        with pytest.raises(ValueError):
            click.prompt("Item", max_attempts=bad)
