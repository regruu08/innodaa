"""Behavioral tests for CompletionItem priority and ShellComplete ranking."""

from __future__ import annotations

import pytest

import click
from click.shell_completion import BashComplete, CompletionItem, FishComplete, ShellComplete


def _make_ranked_cli() -> click.Command:
    def complete_env(
        ctx: click.Context, param: click.Parameter, incomplete: str
    ) -> list[CompletionItem]:
        candidates = [
            CompletionItem("dev-legacy", help="Legacy env", priority=-10),
            CompletionItem("dev-local", help="Local env"),
            CompletionItem("dev-staging", help="Staging env", priority=10),
            CompletionItem("dev-canary", help="Canary env", priority=10),
            CompletionItem("prod", help="Production env", priority=100),
        ]
        return [c for c in candidates if c.value.startswith(incomplete)]

    @click.command("app")
    @click.option("--env", shell_complete=complete_env)
    def app(env: str | None) -> None:
        click.echo(env or "")

    return app


def test_completion_ranking_sorts_by_priority_with_stable_ties() -> None:
    """rank_by_priority=True orders highest priority first and preserves tie order."""
    cli = _make_ranked_cli()
    comp = ShellComplete(cli, {}, "app", "_APP_COMPLETE", rank_by_priority=True)
    items = comp.get_completions(["--env"], "dev")
    assert [i.value for i in items] == [
        "dev-staging",
        "dev-canary",
        "dev-local",
        "dev-legacy",
    ]
    assert [i.help for i in items] == [
        "Staging env",
        "Canary env",
        "Local env",
        "Legacy env",
    ]
    assert [i.priority for i in items] == [10, 10, 0, -10]


def test_completion_default_order_preserved_when_ranking_disabled() -> None:
    """Explicit rank_by_priority=False leaves completion emission order unchanged."""
    cli = _make_ranked_cli()
    comp = ShellComplete(cli, {}, "app", "_APP_COMPLETE", rank_by_priority=False)
    assert comp.rank_by_priority is False
    items = comp.get_completions(["--env"], "dev")
    assert [i.value for i in items] == [
        "dev-legacy",
        "dev-local",
        "dev-staging",
        "dev-canary",
    ]
    assert items[1].priority == 0


def test_completion_ranking_preserves_formatting_and_filters_nonmatching() -> None:
    """Nonmatching items stay excluded and shell formatters keep help metadata."""
    cli = _make_ranked_cli()
    comp = BashComplete(cli, {}, "app", "_APP_COMPLETE", rank_by_priority=True)
    items = comp.get_completions(["--env"], "dev-s")
    assert [i.value for i in items] == ["dev-staging"]
    formatted = comp.format_completion(items[0])
    assert formatted == "plain,dev-staging"

    fish_comp = FishComplete(cli, {}, "app", "_APP_COMPLETE", rank_by_priority=True)
    fish_items = fish_comp.get_completions(["--env"], "dev-s")
    assert fish_comp.format_completion(fish_items[0]) == "plain,dev-staging\tStaging env"


def test_completion_item_rejects_non_int_priority() -> None:
    """Invalid priority values fail eagerly on CompletionItem construction."""
    with pytest.raises(TypeError):
        CompletionItem("x", priority=True)
    with pytest.raises(TypeError):
        CompletionItem("x", priority="high")  # type: ignore[arg-type]
