"""Behavioral tests for Group subcommand help section placement."""

from __future__ import annotations

import pytest

import click
from click.testing import CliRunner


def test_group_help_renders_ordered_sections_and_unassigned() -> None:
    """Configured section_order controls heading order; unassigned fall under Commands."""

    @click.group(section_order=["Database", "Deployment"])
    def cli() -> None:
        pass

    @cli.command(section="Deployment")
    def deploy() -> None:
        """Deploy app."""

    @cli.command(section="Database")
    def migrate() -> None:
        """Run migrations."""

    @cli.command(section="Analytics")
    def report() -> None:
        """Generate metrics."""

    @cli.command()
    def version() -> None:
        """Show version."""

    runner = CliRunner()
    res = runner.invoke(cli, ["--help"])
    assert res.exit_code == 0
    out = res.output
    db_pos = out.index("Database:")
    dep_pos = out.index("Deployment:")
    ana_pos = out.index("Analytics:")
    cmd_pos = out.index("Commands:")
    assert db_pos < dep_pos < ana_pos < cmd_pos
    assert "migrate" in out[db_pos:dep_pos]
    assert "deploy" in out[dep_pos:ana_pos]
    assert "report" in out[ana_pos:cmd_pos]
    assert "version" in out[cmd_pos:]
    descriptions = ("Deploy app.", "Run migrations.", "Generate metrics.", "Show version.")
    columns = [line.index(desc) for line in out.splitlines() for desc in descriptions if desc in line]
    assert len(columns) == 4 and len(set(columns)) == 1


def test_group_help_omits_empty_and_all_hidden_sections() -> None:
    """Empty configured sections and sections with only hidden commands are omitted."""

    @click.group(section_order=["EmptySection", "SecretOps", "PublicOps"])
    def cli() -> None:
        pass

    @cli.command(section="SecretOps", hidden=True)
    def wipe() -> None:
        click.echo("wiped")

    @cli.command(section="PublicOps")
    def status() -> None:
        """Check status."""
        click.echo("ok")

    runner = CliRunner()
    help_res = runner.invoke(cli, ["--help"])
    assert help_res.exit_code == 0
    assert "EmptySection:" not in help_res.output
    assert "SecretOps:" not in help_res.output
    assert "PublicOps:" in help_res.output
    assert "status" in help_res.output

    # Direct invocation of hidden sectioned command still works.
    direct = runner.invoke(cli, ["wipe"])
    assert direct.exit_code == 0
    assert direct.output.strip() == "wiped"


def test_group_help_unsectioned_preserves_single_commands_header() -> None:
    """Explicit section=None and section_order=None preserve a single Commands section."""

    @click.group(section_order=None)
    def cli() -> None:
        pass

    @cli.command(section=None)
    def alpha() -> None:
        """First."""

    @cli.command(section=None)
    def beta() -> None:
        """Second."""

    assert cli.section_order is None
    assert alpha.section is None

    runner = CliRunner()
    res = runner.invoke(cli, ["--help"])
    assert res.exit_code == 0
    assert res.output.count("Commands:") == 1


def test_group_help_section_validation_errors() -> None:
    """Invalid section or section_order entries raise ValueError or TypeError."""
    with pytest.raises(ValueError):
        click.Command("bad", section="   ")
    with pytest.raises(TypeError):
        click.Command("bad", section=123)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        click.Group("bad", section_order=["Core", ""])
