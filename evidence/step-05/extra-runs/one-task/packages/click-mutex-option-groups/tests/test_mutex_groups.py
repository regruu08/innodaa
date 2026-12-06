"""Behavioral tests for declarative mutually exclusive option groups."""

from __future__ import annotations

import pytest

import click
from click.testing import CliRunner


def test_mutex_group_rejects_conflicting_options() -> None:
    """Passing two options from the same mutex_group fails with UsageError (exit 2)."""

    @click.command()
    @click.option("--json", "use_json", is_flag=True, mutex_group="format")
    @click.option("--yaml", "use_yaml", is_flag=True, mutex_group="format")
    def cmd(use_json: bool, use_yaml: bool) -> None:
        click.echo(f"json={use_json},yaml={use_yaml}")

    runner = CliRunner()
    result = runner.invoke(cmd, ["--json", "--yaml"])
    assert result.exit_code == 2
    assert "format" in result.output
    assert "--json" in result.output
    assert "--yaml" in result.output


def test_mutex_required_group_rejects_missing_options() -> None:
    """Omitting all options in a mutex_required=True group fails with exit code 2."""

    @click.command()
    @click.option("--json", "use_json", is_flag=True, mutex_group="format", mutex_required=True)
    @click.option("--yaml", "use_yaml", is_flag=True, mutex_group="format")
    def cmd(use_json: bool, use_yaml: bool) -> None:
        click.echo(f"json={use_json},yaml={use_yaml}")

    runner = CliRunner()
    result = runner.invoke(cmd, [])
    assert result.exit_code == 2
    assert "format" in result.output
    assert "--json" in result.output
    assert "--yaml" in result.output


def test_mutex_group_accepts_single_or_optional_empty() -> None:
    """Optional mutex_group allows zero or one selection; required group accepts one."""

    @click.command()
    @click.option("--fast", is_flag=True, mutex_group="mode")
    @click.option("--safe", is_flag=True, mutex_group="mode")
    @click.option("--in-file", mutex_group="source", mutex_required=True)
    @click.option("--stdin", is_flag=True, mutex_group="source", mutex_required=True)
    def cmd(fast: bool, safe: bool, in_file: str | None, stdin: bool) -> None:
        click.echo(f"fast={fast};safe={safe};in={in_file};stdin={stdin}")

    runner = CliRunner()
    r1 = runner.invoke(cmd, ["--in-file", "data.txt"])
    assert r1.exit_code == 0
    assert "in=data.txt" in r1.output

    r2 = runner.invoke(cmd, ["--safe", "--stdin"])
    assert r2.exit_code == 0
    assert "safe=True;in=None;stdin=True" in r2.output


def test_multiple_independent_mutex_groups() -> None:
    """Separate mutex_group names validate independently without cross-conflict."""

    @click.command()
    @click.option("--a", is_flag=True, mutex_group="g1", mutex_required=True)
    @click.option("--b", is_flag=True, mutex_group="g1", mutex_required=True)
    @click.option("--x", is_flag=True, mutex_group="g2")
    @click.option("--y", is_flag=True, mutex_group="g2")
    def cmd(a: bool, b: bool, x: bool, y: bool) -> None:
        click.echo(f"{a},{b},{x},{y}")

    runner = CliRunner()
    ok = runner.invoke(cmd, ["--a", "--y"])
    assert ok.exit_code == 0
    assert ok.output.strip() == "True,False,False,True"

    bad = runner.invoke(cmd, ["--a", "--x", "--y"])
    assert bad.exit_code == 2
    assert "g2" in bad.output


def test_mutex_group_allows_repeated_same_option() -> None:
    """Repeating the same multiple=True option counts as one provided option."""

    @click.command()
    @click.option("-f", "--file", "files", multiple=True, mutex_group="input", mutex_required=True)
    @click.option("--stdin", is_flag=True, mutex_group="input", mutex_required=True)
    def cmd(files: tuple[str, ...], stdin: bool) -> None:
        click.echo(",".join(files) if files else str(stdin))

    runner = CliRunner()
    res = runner.invoke(cmd, ["-f", "one.txt", "-f", "two.txt"])
    assert res.exit_code == 0
    assert res.output.strip() == "one.txt,two.txt"


def test_mutex_group_rejects_envvar_plus_cli_conflict() -> None:
    """An envvar-supplied option conflicts with a sibling CLI flag in the same group."""

    @click.command()
    @click.option("--token", envvar="APP_TOKEN", mutex_group="auth", mutex_required=True)
    @click.option("--anonymous", is_flag=True, mutex_group="auth", mutex_required=True)
    def cmd(token: str | None, anonymous: bool) -> None:
        click.echo(f"token={token};anon={anonymous}")

    runner = CliRunner()
    ok = runner.invoke(cmd, [], env={"APP_TOKEN": "sec"})
    assert ok.exit_code == 0
    assert "token=sec" in ok.output

    conflict = runner.invoke(cmd, ["--anonymous"], env={"APP_TOKEN": "sec"})
    assert conflict.exit_code == 2
    assert "auth" in conflict.output


def test_mutex_group_rejects_shared_dest_feature_switches() -> None:
    """Two options sharing a destination parameter name still conflict when both are passed."""

    @click.command()
    @click.option("--json", "fmt", flag_value="json", mutex_group="fmt", mutex_required=True, envvar="FMT_JSON")
    @click.option("--yaml", "fmt", flag_value="yaml", mutex_group="fmt", mutex_required=True, envvar="FMT_YAML")
    def cmd(fmt: str) -> None:
        click.echo(fmt)

    runner = CliRunner()
    ok = runner.invoke(cmd, ["--json"])
    assert ok.exit_code == 0
    assert ok.output.strip() == "json"

    conflict = runner.invoke(cmd, ["--json", "--yaml"])
    assert conflict.exit_code == 2
    assert "fmt" in conflict.output

    from_env = runner.invoke(cmd, [], env={"FMT_JSON": "1"})
    assert from_env.exit_code == 0
    assert from_env.output.strip() == "json"
    mixed = runner.invoke(cmd, ["--yaml"], env={"FMT_JSON": "1"})
    assert mixed.exit_code == 2
    assert "--json" in mixed.output and "--yaml" in mixed.output
    both_env = runner.invoke(cmd, [], env={"FMT_JSON": "1", "FMT_YAML": "1"})
    assert both_env.exit_code == 2


def test_mutex_group_ignores_unset_defaults_and_preserves_help() -> None:
    """Default values and default_map do not satisfy/conflict; --help and resilient_parsing work."""

    @click.command()
    @click.option("--file", default="fallback.txt", mutex_group="src", mutex_required=True)
    @click.option("--url", default=None, mutex_group="src", mutex_required=True)
    def cmd(file: str, url: str | None) -> None:
        click.echo(f"{file}|{url}")

    runner = CliRunner()
    help_res = runner.invoke(cmd, ["--help"])
    assert help_res.exit_code == 0
    assert "--file" in help_res.output

    missing_res = runner.invoke(cmd, [], default_map={"file": "mapped.txt"})
    assert missing_res.exit_code == 2

    explicit_res = runner.invoke(cmd, ["--url", "https://example.invalid"])
    assert explicit_res.exit_code == 0
    assert explicit_res.output.strip() == "fallback.txt|https://example.invalid"

    ctx = click.Context(cmd, resilient_parsing=True)
    cmd.parse_args(ctx, [])


def test_mutex_required_without_group_raises_type_error() -> None:
    """Invalid Option mutex configuration fails eagerly at construction time."""
    with pytest.raises(TypeError):
        click.Option(["--bad"], mutex_required=True)

    with pytest.raises(TypeError):
        click.Option(["--bad"], mutex_group="", mutex_required=True)

    with pytest.raises(ValueError):
        click.Option(["--empty"], mutex_group="   ")
