"""Repo-aware Click 8.5.1 feature families for multi-task batch generation."""

from __future__ import annotations

import ast
from dataclasses import dataclass, replace
from pathlib import Path

from factory.model_client import GeneratorBackend, optional_llm_review
from factory.repo_inspector import check_keyword_novelty
from factory.specs import FeatureBlueprint, NoveltyCheck, RepoContext


@dataclass(frozen=True)
class FamilyDefinition:
    """Self-contained domain specification and AST synthesis hooks for one Click feature family."""

    task_id: str
    dimension: str
    title: str
    test_filename: str
    novelty_keywords: list[str]
    target_files: list[str]
    preferred_regressions: list[str]
    cli_example: str
    expected_behavior: str
    edge_case: str
    preserved_behavior: str
    requirement_to_tests: dict[str, list[str]]
    required_symbols: list[str]


def _insert_after_line(lines: list[str], anchor_line_idx: int, insertion: list[str]) -> list[str]:
    """Return lines with insertion inserted immediately after 0-based anchor_line_idx."""
    return lines[: anchor_line_idx + 1] + insertion + lines[anchor_line_idx + 1 :]


def _replace_line_range(
    lines: list[str], start_idx: int, end_idx: int, replacement: list[str]
) -> list[str]:
    """Replace 0-based inclusive line range [start_idx, end_idx] with replacement lines."""
    return lines[:start_idx] + replacement + lines[end_idx + 1 :]


# ---------------------------------------------------------------------------
# Family 1: Mutually Exclusive Option Groups (Pilot)
# ---------------------------------------------------------------------------


def _apply_mutex_groups(worktree_dir: Path) -> None:
    core_path = worktree_dir / "src" / "click" / "core.py"
    source = core_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(core_path))
    lines = source.splitlines(keepends=False)

    command_cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Command")
    parse_args_fn = next(
        n for n in command_cls.body if isinstance(n, ast.FunctionDef) and n.name == "parse_args"
    )
    option_cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Option")
    option_init = next(
        n for n in option_cls.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"
    )

    option_annot_idx = next(
        stmt.lineno - 1
        for stmt in option_cls.body
        if isinstance(stmt, ast.AnnAssign)
        and isinstance(stmt.target, ast.Name)
        and stmt.target.id == "show_envvar"
    )
    init_kwargs_idx = next(
        idx - 1
        for idx in range(option_init.lineno - 1, option_init.body[0].lineno - 1)
        if "**attrs:" in lines[idx]
    )
    init_validate_idx = next(
        idx - 1
        for idx in range(option_init.lineno - 1, option_init.end_lineno or option_init.lineno)
        if "self._validate(" in lines[idx]
    )
    unset_norm_idx = next(
        idx
        for idx in range(parse_args_fn.lineno - 1, parse_args_fn.end_lineno or parse_args_fn.lineno)
        if "ctx.params[name] = None" in lines[idx]
    )
    parse_args_end_idx = (parse_args_fn.end_lineno or parse_args_fn.lineno) - 1
    consume_value = next(
        n for n in option_cls.body if isinstance(n, ast.FunctionDef) and n.name == "consume_value"
    )
    source_return = next(n for n in consume_value.body if isinstance(n, ast.Return))
    lines = _insert_after_line(
        lines,
        source_return.lineno - 2,
        [
            "        if self.mutex_group is not None and source in (ParameterSource.ENVIRONMENT, ParameterSource.PROMPT):",
            "            ctx._mutex_non_cli.add(self)",
        ],
    )

    lines = _insert_after_line(
        lines,
        init_validate_idx,
        [
            "",
            "        if mutex_group is not None and not isinstance(mutex_group, str):",
            "            raise TypeError(\"'mutex_group' must be a string or None.\")",
            "        if mutex_required and not mutex_group:",
            "            raise TypeError(\"'mutex_group' is required when 'mutex_required=True'.\")",
            "        if mutex_group is not None and not mutex_group.strip():",
            "            raise ValueError(\"'mutex_group' must not be empty.\")",
            "        self.mutex_group = mutex_group",
            "        self.mutex_required = bool(mutex_required)",
        ],
    )
    lines = _insert_after_line(
        lines,
        init_kwargs_idx,
        [
            "        mutex_group: str | None = None,",
            "        mutex_required: bool = False,",
        ],
    )
    lines = _insert_after_line(
        lines,
        option_annot_idx,
        [
            "    mutex_group: str | None",
            "    mutex_required: bool",
        ],
    )
    lines = _insert_after_line(
        lines,
        parse_args_end_idx,
        [
            "",
            "    def _validate_mutex_groups(",
            "        self, ctx: Context, param_order: cabc.Sequence[Parameter]",
            "    ) -> None:",
            '        """Enforce declarative mutually exclusive option group constraints."""',
            "        groups: dict[str, list[Option]] = {}",
            "        for param in self.get_params(ctx):",
            "            if isinstance(param, Option) and param.mutex_group is not None:",
            "                groups.setdefault(param.mutex_group, []).append(param)",
            "",
            "        for group_name, group_options in groups.items():",
            "            is_required = any(opt.mutex_required for opt in group_options)",
            "            cli_names = {param.name for param in param_order}",
            "            provided: list[Option] = []",
            "            for opt in group_options:",
            "                if opt in param_order or opt in ctx._mutex_non_cli:",
            "                    provided.append(opt)",
            "                elif opt.name in cli_names and opt.value_from_envvar(ctx) is not None:",
            "                    # The parser shares a destination slot for feature switches.",
            "                    # A sibling's CLI input can mask this option's own environment value.",
            "                    provided.append(opt)",
            "",
            "            if len(provided) > 1:",
            '                hints = ", ".join(opt.get_error_hint(ctx) for opt in provided)',
            "                raise UsageError(",
            '                    _("Illegal usage: options {hints} in mutually exclusive group {group!r} cannot be used together.").format(',
            "                        hints=hints, group=group_name",
            "                    ),",
            "                    ctx=ctx,",
            "                )",
            "            if is_required and not provided:",
            '                hints = ", ".join(opt.get_error_hint(ctx) for opt in group_options)',
            "                raise UsageError(",
            '                    _("Missing required option from mutually exclusive group {group!r}: choose one of {hints}.").format(',
            "                        group=group_name, hints=hints",
            "                    ),",
            "                    ctx=ctx,",
            "                )",
        ],
    )
    lines = _insert_after_line(
        lines,
        unset_norm_idx,
        [
            "",
            "        if not ctx.resilient_parsing:",
            "            self._validate_mutex_groups(ctx, param_order)",
        ],
    )
    parse_index = next(
        i for i, line in enumerate(lines) if "opts, args, param_order = parser.parse_args" in line
    )
    lines = _insert_after_line(lines, parse_index, ["        ctx._mutex_non_cli.clear()"])
    context_source_index = next(
        i for i, line in enumerate(lines) if line.strip() == "self._parameter_source = {}"
    )
    lines = _insert_after_line(
        lines, context_source_index, ["        self._mutex_non_cli: set[Option] = set()"]
    )
    updated = "\n".join(lines) + "\n"
    ast.parse(updated, filename=str(core_path))
    core_path.write_text(updated, encoding="utf-8", newline="\n")


def _instruction_mutex(bp: FeatureBlueprint, repo_ctx: RepoContext) -> str:
    return f"""# Add Declarative Mutually Exclusive Option Groups to `click.Option`

Target codebase: `{repo_ctx.project_name}` `{repo_ctx.project_version}` (pinned at `{repo_ctx.base_commit}`, license `{repo_ctx.license_id}`).

## Overview

Add declarative support for **mutually exclusive option groups** to `click.Option` (and via `@click.option`, which forwards keyword arguments to `Option`):

- `mutex_group: str | None = None`: Optional non-empty group name linking options in the same mutually exclusive group.
- `mutex_required: bool = False`: When `True` on **any** option in a `mutex_group`, at least one option from that group must be explicitly provided.

## Public API & Validation Rules

1. `Option.__init__` accepts `mutex_group: str | None = None` and `mutex_required: bool = False`.
   - Non-`None` non-`str` `mutex_group` raises `TypeError`.
   - An empty string with `mutex_required=False`, or any whitespace-only nonempty string, raises `ValueError`.
   - `mutex_required=True` with `mutex_group=None` or `mutex_group=""` raises `TypeError`.
2. **CLI Example:**
```python
{bp.cli_example}
```
   - `export --json` -> exit `0`
   - `export --yaml` -> exit `0`
   - `export --json --yaml` -> exit `2` (`click.UsageError`), message mentions `--json`, `--yaml`, and `'output_format'`
   - `export` -> exit `2` (`click.UsageError`), message mentions `'output_format'` and candidate flags
3. **Behavioral & Edge Cases:**
   - More than one distinct `Option` in the same `mutex_group` explicitly provided via CLI, `ENVIRONMENT`, or `PROMPT` (including shared-destination feature switches) raises `UsageError` (exit `2`).
   - `mutex_required=True` with zero explicitly provided options raises `UsageError` (exit `2`).
   - Optional groups (`mutex_required=False` on all members) permit 0 or 1 provided options and reject 2+.
   - Multiple distinct `mutex_group` names on one command validate independently.
   - Repeating the same `Option` (e.g., `multiple=True`) counts as one option and succeeds.
   - `ParameterSource.DEFAULT` and `ParameterSource.DEFAULT_MAP` values do **not** count as explicitly provided.
   - `--help` and `ctx.resilient_parsing=True` remain functional even when required mutex options are omitted.
   - Commands without `mutex_group`, `required=True`, `multiple=True`, and existing `UsageError` behavior remain preserved.
"""


def _tests_mutex() -> str:
    return '''"""Behavioral tests for declarative mutually exclusive option groups."""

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


def test_mutex_group_counts_prompt_and_excludes_default_map() -> None:
    """A prompted answer conflicts with a CLI selection, but a default does not."""

    @click.command()
    @click.option("--name", prompt=True, mutex_group="identity")
    @click.option("--anonymous", is_flag=True, mutex_group="identity")
    def cmd(name: str, anonymous: bool) -> None:
        click.echo(name)

    runner = CliRunner()
    conflict = runner.invoke(cmd, ["--anonymous"], input="Tom\\n")
    assert conflict.exit_code == 2
    assert "identity" in conflict.output
    ok = runner.invoke(cmd, default_map={"anonymous": True}, input="Tom\\n")
    assert ok.exit_code == 0
    assert ok.output.strip().endswith("Tom")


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
'''


# ---------------------------------------------------------------------------
# Family 2: Prompt Retry Budget (`src/click/termui.py`)
# ---------------------------------------------------------------------------


def _apply_prompt_retry_budget(worktree_dir: Path) -> None:
    termui_path = worktree_dir / "src" / "click" / "termui.py"
    source = termui_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(termui_path))
    lines = source.splitlines(keepends=False)

    prompt_defs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "prompt"]
    if len(prompt_defs) != 3:
        raise RuntimeError(f"Expected 2 overloads + 1 impl for prompt, found {len(prompt_defs)}")

    impl_fn = prompt_defs[-1]

    # Locate anchors inside impl_fn from bottom to top.
    confirm_mismatch_idx = next(
        idx
        for idx in range(impl_fn.lineno - 1, impl_fn.end_lineno or impl_fn.lineno)
        if "The two entered values do not match." in lines[idx]
    )
    usage_err_continue_idx = next(
        idx
        for idx in range(impl_fn.lineno - 1, impl_fn.end_lineno or impl_fn.lineno)
        if idx > impl_fn.lineno and lines[idx].strip() == "continue"
    )
    outer_while_idx = next(
        idx
        for idx in range(impl_fn.lineno - 1, impl_fn.end_lineno or impl_fn.lineno)
        if lines[idx].strip() == "while True:"
    )

    lines = _insert_after_line(
        lines,
        confirm_mismatch_idx,
        [
            "        attempts += 1",
            "        if max_attempts is not None and attempts >= max_attempts:",
            "            raise Abort() from None",
        ],
    )
    lines = _insert_after_line(
        lines,
        usage_err_continue_idx - 1,
        [
            "            attempts += 1",
            "            if max_attempts is not None and attempts >= max_attempts:",
            "                raise Abort() from None",
        ],
    )
    lines = _insert_after_line(
        lines,
        outer_while_idx - 1,
        [
            "    if max_attempts is not None and (",
            "        isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or max_attempts < 1",
            "    ):",
            "        raise ValueError(\"'max_attempts' must be a positive integer or None.\")",
            "    attempts = 0",
        ],
    )

    # Add `max_attempts: int | None = None` to impl and both overload signatures (bottom to top).
    for fn in reversed(prompt_defs):
        show_choices_idx = next(
            idx
            for idx in range(fn.lineno - 1, min(fn.end_lineno or fn.lineno, fn.lineno + 20))
            if "show_choices: bool = True," in lines[idx]
        )
        lines = _insert_after_line(
            lines,
            show_choices_idx,
            ["    max_attempts: int | None = None,"],
        )

    updated = "\n".join(lines) + "\n"
    ast.parse(updated, filename=str(termui_path))
    termui_path.write_text(updated, encoding="utf-8", newline="\n")


def _instruction_prompt_retry(bp: FeatureBlueprint, repo_ctx: RepoContext) -> str:
    return f"""# Add Opt-In Retry Budget (`max_attempts`) to `click.prompt`

Target codebase: `{repo_ctx.project_name}` `{repo_ctx.project_version}` (pinned at `{repo_ctx.base_commit}`, license `{repo_ctx.license_id}`).

## Overview

By default, `click.prompt()` retries indefinitely when type validation fails (`UsageError`) or when `confirmation_prompt` inputs do not match. Add an opt-in `max_attempts: int | None = None` parameter to `click.prompt` (both runtime function and typing overloads) to bound the total number of prompt attempts.

## Public API & Behavior

1. **Signature (`click.prompt` in `src/click/termui.py`):**
   - Add keyword parameter `max_attempts: int | None = None` after `show_choices: bool = True`.
   - If `max_attempts is not None` and (`isinstance(max_attempts, bool)` or not `isinstance(max_attempts, int)` or `max_attempts < 1`), raise `ValueError` immediately before prompting.
2. **CLI Example:**
```python
{bp.cli_example}
```
   - With `max_attempts=2`:
     - Input `"abc\\n42\\n"` -> echoes conversion error after `"abc"`, accepts `42` on the 2nd attempt, returns `42` (exit `0`).
     - Input `"abc\\ndef\\n99\\n"` -> echoes error after `"abc"`, echoes error after `"def"`, raises `click.Abort` (exit `1`, `"Aborted!"`) **without requesting or consuming a 3rd input** (`"99"`).
3. **Behavioral & Edge Cases:**
   - Both type/value validation failures (`UsageError`) and `confirmation_prompt` mismatches consume 1 attempt.
   - `max_attempts=1` allows one attempt and aborts immediately on the first invalid or mismatched input.
   - `max_attempts=None` preserves the existing infinite retry loop.
   - `EOFError` / `KeyboardInterrupt` continue to raise `click.Abort()`.
   - Existing `click.prompt` defaults, `show_choices`, `value_proc`, `hide_input`, and `click.confirm` behavior remain unchanged.
"""


def _tests_prompt_retry() -> str:
    return r'''"""Behavioral tests for click.prompt max_attempts retry budget."""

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


def test_prompt_mixed_failures_share_budget() -> None:
    """A conversion failure and a confirmation mismatch exhaust a two-try budget."""

    @click.command()
    def cmd() -> None:
        try:
            click.prompt("Port", type=int, confirmation_prompt=True, max_attempts=2)
        except click.Abort:
            click.echo(f"remaining={sys.stdin.readline().strip()}")
            raise

    result = CliRunner().invoke(cmd, input="bad\n5\n6\n8\n8\n")
    assert result.exit_code == 1
    assert "do not match" in result.output
    assert "remaining=8" in result.output


def test_prompt_max_attempts_rejects_invalid_budget_values() -> None:
    """Zero, negative, or bool max_attempts fails eagerly with ValueError."""
    for bad in (0, -2, True, 1.5, "2"):
        with pytest.raises(ValueError):
            click.prompt("Item", max_attempts=bad)
'''


# ---------------------------------------------------------------------------
# Family 3: Group Help Section Placement (`src/click/core.py`)
# ---------------------------------------------------------------------------


def _apply_group_help_sections(worktree_dir: Path) -> None:
    core_path = worktree_dir / "src" / "click" / "core.py"
    source = core_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(core_path))
    lines = source.splitlines(keepends=False)

    command_cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Command")
    cmd_init = next(
        n for n in command_cls.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"
    )
    group_cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Group")
    grp_init = next(
        n for n in group_cls.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"
    )
    grp_format = next(
        n for n in group_cls.body if isinstance(n, ast.FunctionDef) and n.name == "format_commands"
    )

    cmd_annot_idx = next(
        stmt.lineno - 1
        for stmt in command_cls.body
        if isinstance(stmt, ast.AnnAssign)
        and isinstance(stmt.target, ast.Name)
        and stmt.target.id == "deprecated"
    )
    cmd_param_idx = next(
        idx
        for idx in range(cmd_init.lineno - 1, cmd_init.body[0].lineno - 1)
        if "deprecated: bool | str = False," in lines[idx]
    )
    cmd_body_idx = next(
        idx
        for idx in range(cmd_init.lineno - 1, cmd_init.end_lineno or cmd_init.lineno)
        if "self.deprecated = deprecated" in lines[idx]
    )

    grp_annot_idx = next(
        stmt.lineno - 1
        for stmt in group_cls.body
        if isinstance(stmt, ast.AnnAssign)
        and isinstance(stmt.target, ast.Name)
        and stmt.target.id == "_result_callback"
    )
    grp_param_idx = (
        next(
            idx
            for idx in range(grp_init.lineno - 1, grp_init.body[0].lineno - 1)
            if "**kwargs: t.Any," in lines[idx]
        )
        - 1
    )
    grp_body_idx = next(
        idx
        for idx in range(grp_init.lineno - 1, grp_init.end_lineno or grp_init.lineno)
        if "self._result_callback = result_callback" in lines[idx]
    )

    grp_fmt_start = grp_format.lineno - 1
    grp_fmt_end = (grp_format.end_lineno or grp_format.lineno) - 1

    # Apply bottom to top.
    lines = _replace_line_range(
        lines,
        grp_fmt_start,
        grp_fmt_end,
        [
            "    def format_commands(self, ctx: Context, formatter: HelpFormatter) -> None:",
            '        """Extra format methods for multi methods that adds all the commands',
            "        after the options, optionally grouped into configured help sections.",
            '        """',
            "        commands = []",
            "        for subcommand in self.list_commands(ctx):",
            "            cmd = self.get_command(ctx, subcommand)",
            "            if cmd is None:",
            "                continue",
            "            if cmd.hidden:",
            "                continue",
            "            commands.append((subcommand, cmd))",
            "",
            "        if not commands:",
            "            return",
            "",
            "        limit = formatter.width - 6 - max(len(cmd[0]) for cmd in commands)",
            '        default_heading = _("Commands")',
            "        buckets: dict[str, list[tuple[str, str]]] = {}",
            "        has_custom_section = False",
            "",
            "        for subcommand, cmd in commands:",
            "            heading = cmd.section if cmd.section is not None else default_heading",
            "            if cmd.section is not None:",
            "                has_custom_section = True",
            "            buckets.setdefault(heading, []).append(",
            "                (subcommand, cmd.get_short_help_str(limit))",
            "            )",
            "",
            "        if not has_custom_section and self.section_order is None:",
            "            rows = buckets.get(default_heading, [])",
            "            if rows:",
            "                with formatter.section(default_heading):",
            "                    formatter.write_dl(rows)",
            "            return",
            "",
            "        ordered_headings: list[str] = []",
            "        if self.section_order is not None:",
            "            for name in self.section_order:",
            "                if name in buckets and name not in ordered_headings:",
            "                    ordered_headings.append(name)",
            "        for name in buckets:",
            "            if name != default_heading and name not in ordered_headings:",
            "                ordered_headings.append(name)",
            "        if default_heading in buckets and default_heading not in ordered_headings:",
            "            ordered_headings.append(default_heading)",
            "",
            "        column_width = min(30, max(len(name) for name, _cmd in commands))",
            "        for heading in ordered_headings:",
            "            with formatter.section(heading):",
            "                rows = [(name.ljust(column_width), help_text) for name, help_text in buckets[heading]]",
            "                formatter.write_dl(rows)",
        ],
    )
    lines = _insert_after_line(
        lines,
        grp_body_idx,
        [
            "        if section_order is not None:",
            "            normalized_sections: list[str] = []",
            "            for entry in section_order:",
            "                if not isinstance(entry, str):",
            "                    raise TypeError(\"'section_order' entries must be strings.\")",
            "                if not entry.strip():",
            "                    raise ValueError(\"'section_order' entries must not be empty.\")",
            "                normalized_sections.append(entry)",
            "            self.section_order = tuple(normalized_sections)",
            "        else:",
            "            self.section_order = None",
        ],
    )
    lines = _insert_after_line(
        lines,
        grp_param_idx,
        ["        section_order: cabc.Sequence[str] | None = None,"],
    )
    lines = _insert_after_line(
        lines,
        grp_annot_idx,
        ["    section_order: tuple[str, ...] | None"],
    )
    lines = _insert_after_line(
        lines,
        cmd_body_idx,
        [
            "        if section is not None and not isinstance(section, str):",
            "            raise TypeError(\"'section' must be a string or None.\")",
            "        if section is not None and not section.strip():",
            "            raise ValueError(\"'section' must not be empty.\")",
            "        self.section = section",
        ],
    )
    lines = _insert_after_line(
        lines,
        cmd_param_idx,
        ["        section: str | None = None,"],
    )
    lines = _insert_after_line(
        lines,
        cmd_annot_idx,
        ["    section: str | None"],
    )

    updated = "\n".join(lines) + "\n"
    ast.parse(updated, filename=str(core_path))
    core_path.write_text(updated, encoding="utf-8", newline="\n")


def _instruction_help_sections(bp: FeatureBlueprint, repo_ctx: RepoContext) -> str:
    return f"""# Add Help Section Placement (`section` & `section_order`) to `Command` and `Group`

Target codebase: `{repo_ctx.project_name}` `{repo_ctx.project_version}` (pinned at `{repo_ctx.base_commit}`, license `{repo_ctx.license_id}`).

## Overview

Large Click CLIs with many subcommands render all commands under a single `"Commands"` help heading. Add opt-in help section placement so subcommands can declare a section name and groups can configure section display order.

## Public API & Behavior

1. **`click.Command` / `@click.command` / `@group.command`:**
   - Accept `section: str | None = None` (stored as `self.section`).
   - Non-`None` non-`str` raises `TypeError`; empty/whitespace-only string raises `ValueError`.
2. **`click.Group` / `@click.group`:**
   - Accept `section_order: Sequence[str] | None = None` (stored as `tuple[str, ...] | None`).
   - Non-`str` entries raise `TypeError`; empty/whitespace-only entries raise `ValueError`.
3. **CLI Example:**
```python
{bp.cli_example}
```
4. **Formatting & Edge Cases (`Group.format_commands`):**
   - When no visible subcommand sets `section` (and `section_order` is `None`), keep the exact legacy single `"Commands"` heading.
   - When any visible subcommand sets `section`:
     - Visible subcommands (`not cmd.hidden`) with `section` are grouped under their section heading; unassigned (`section=None`) subcommands appear under `"Commands"`.
     - Empty sections (or sections whose subcommands are all `hidden=True`) are **omitted** from `--help` output.
     - Section ordering: first non-empty sections in `section_order`, then any remaining named sections in order of first appearance from `list_commands(ctx)`, then `"Commands"` last (unless explicitly ordered in `section_order`).
     - Within each section, subcommand ordering follows `list_commands(ctx)` and uses shared column alignment across all visible subcommands.
     - Direct invocation of subcommands (including hidden ones) and `Command.to_info_dict()` remain unchanged.
"""


def _tests_help_sections() -> str:
    return '''"""Behavioral tests for Group subcommand help section placement."""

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


def test_group_help_explicit_commands_then_first_seen_sections() -> None:
    """Ordering Commands explicitly overrides its normal last position."""
    cli = click.Group("cli", section_order=["Commands", "Deploy"])
    for name, section in (("alpha", "Zoo"), ("beta", "Admin"), ("gamma", "Zoo"),
                          ("push", "Deploy"), ("status", None)):
        cli.add_command(click.Command(name, section=section))
    assert cli.section_order == ("Commands", "Deploy")
    result = CliRunner().invoke(cli, ["--help"])
    assert result.exit_code == 0
    out = result.output
    assert out.index("Commands:") < out.index("Deploy:") < out.index("Zoo:") < out.index("Admin:")
    assert out.index("Zoo:") < out.index("alpha") < out.index("gamma") < out.index("Admin:")
    assert out.count("Zoo:") == 1


def test_group_help_section_validation_errors() -> None:
    """Invalid section or section_order entries raise ValueError or TypeError."""
    with pytest.raises(ValueError):
        click.Command("bad", section="   ")
    with pytest.raises(TypeError):
        click.Command("bad", section=123)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        click.Group("bad", section_order=["Core", ""])
    with pytest.raises(TypeError):
        click.Group("bad", section_order=["Core", 1])
'''


# ---------------------------------------------------------------------------
# Family 4: Shell Completion Ranking (`src/click/shell_completion.py`)
# ---------------------------------------------------------------------------


def _apply_completion_ranking(worktree_dir: Path) -> None:
    sc_path = worktree_dir / "src" / "click" / "shell_completion.py"
    source = sc_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(sc_path))
    lines = source.splitlines(keepends=False)

    item_cls = next(
        n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "CompletionItem"
    )
    item_init = next(
        n for n in item_cls.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"
    )
    sc_cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "ShellComplete")
    sc_init = next(
        n for n in sc_cls.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"
    )
    sc_get = next(
        n for n in sc_cls.body if isinstance(n, ast.FunctionDef) and n.name == "get_completions"
    )

    slots_idx = next(
        idx
        for idx in range(item_cls.lineno - 1, item_init.lineno - 1)
        if "__slots__ =" in lines[idx]
    )
    item_help_param_idx = next(
        idx
        for idx in range(item_init.lineno - 1, item_init.body[0].lineno - 1)
        if "help: str | None = None," in lines[idx]
    )
    item_body_idx = next(
        idx
        for idx in range(item_init.lineno - 1, item_init.end_lineno or item_init.lineno)
        if "self.help: str | None = help" in lines[idx]
    )

    sc_annot_idx = next(
        stmt.lineno - 1
        for stmt in sc_cls.body
        if isinstance(stmt, ast.AnnAssign)
        and isinstance(stmt.target, ast.Name)
        and stmt.target.id == "complete_var"
    )
    sc_param_idx = next(
        idx
        for idx in range(sc_init.lineno - 1, sc_init.body[0].lineno - 1)
        if "complete_var: str," in lines[idx]
    )
    sc_body_idx = next(
        idx
        for idx in range(sc_init.lineno - 1, sc_init.end_lineno or sc_init.lineno)
        if "self.complete_var = complete_var" in lines[idx]
    )
    sc_get_ret_idx = next(
        idx
        for idx in range(sc_get.lineno - 1, sc_get.end_lineno or sc_get.lineno)
        if "return obj.shell_complete(ctx, incomplete)" in lines[idx]
    )

    # Apply bottom to top.
    lines = _replace_line_range(
        lines,
        sc_get_ret_idx,
        sc_get_ret_idx,
        [
            "        items = obj.shell_complete(ctx, incomplete)",
            "        if self.rank_by_priority:",
            "            return sorted(items, key=lambda item: -item.priority)",
            "        return items",
        ],
    )
    lines = _insert_after_line(
        lines,
        sc_body_idx,
        ["        self.rank_by_priority = bool(rank_by_priority)"],
    )
    lines = _insert_after_line(
        lines,
        sc_param_idx,
        ["        rank_by_priority: bool = False,"],
    )
    lines = _insert_after_line(
        lines,
        sc_annot_idx,
        ["    rank_by_priority: bool"],
    )
    lines = _insert_after_line(
        lines,
        item_body_idx,
        [
            "        if isinstance(priority, bool) or not isinstance(priority, int):",
            "            raise TypeError(\"'priority' must be an int.\")",
            "        self.priority: int = priority",
        ],
    )
    lines = _insert_after_line(
        lines,
        item_help_param_idx,
        ["        priority: int = 0,"],
    )
    lines = _replace_line_range(
        lines,
        slots_idx,
        slots_idx,
        ['    __slots__ = ("value", "type", "help", "priority", "_info")'],
    )

    updated = "\n".join(lines) + "\n"
    ast.parse(updated, filename=str(sc_path))
    sc_path.write_text(updated, encoding="utf-8", newline="\n")


def _instruction_completion_ranking(bp: FeatureBlueprint, repo_ctx: RepoContext) -> str:
    return f"""# Add Priority-Based Shell Completion Ranking to `CompletionItem` & `ShellComplete`

Target codebase: `{repo_ctx.project_name}` `{repo_ctx.project_version}` (pinned at `{repo_ctx.base_commit}`, license `{repo_ctx.license_id}`).

## Overview

Custom `shell_complete` callbacks return `CompletionItem` instances whose order currently depends only on emission order. Add an explicit priority attribute on `CompletionItem` and an opt-in ranking policy on `ShellComplete` so preferred candidates appear first while preserving stable relative tie-breaking and metadata.

## Public API & Behavior

1. **`CompletionItem` (`src/click/shell_completion.py`):**
   - Accept `priority: int = 0` after `help: str | None = None` and store `self.priority`.
   - Reject `bool` or non-`int` values for `priority` with `TypeError`.
2. **`ShellComplete` (`src/click/shell_completion.py`):**
   - Accept `rank_by_priority: bool = False` in `ShellComplete.__init__`.
   - In `ShellComplete.get_completions(args, incomplete)`:
     - When `rank_by_priority=False` (default), return items in exact original order.
     - When `rank_by_priority=True`, return items sorted by **descending `priority`** (`-item.priority`), preserving original relative order on equal priorities (stable sort) and keeping `type`, `help`, and extra metadata untouched.
3. **CLI Example:**
```python
{bp.cli_example}
```
4. **Edge Cases & Preservation:**
   - Negative priorities sort after default `0` and positive priorities.
   - Equal priorities (e.g., two items both with `priority=5` or default `0`) preserve their original emission order.
   - Items filtered out by custom `shell_complete` (nonmatching prefixes) remain excluded.
   - Arbitrary extra keyword attributes on `CompletionItem` (`CompletionItem("x", custom=1)`) and existing `BashComplete`/`ZshComplete`/`FishComplete`/`PowerShellComplete` formatting remain preserved.
"""


def _tests_completion_ranking() -> str:
    return r'''"""Behavioral tests for CompletionItem priority and ShellComplete ranking."""

from __future__ import annotations

import pytest

import click
from click.shell_completion import BashComplete, CompletionItem, FishComplete, ShellComplete
from click.shell_completion import PowerShellComplete, ZshComplete


def _make_ranked_cli() -> click.Command:
    def complete_env(
        ctx: click.Context, param: click.Parameter, incomplete: str
    ) -> list[CompletionItem]:
        candidates = [
            CompletionItem("dev-legacy", help="Legacy env", priority=-10),
            CompletionItem("dev-local", help="Local env"),
            CompletionItem("dev-staging", help="Staging env", priority=10, region="west"),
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


def test_completion_default_and_ranked_metadata() -> None:
    """The default stays unsorted and ranked candidates retain custom metadata."""
    cli = _make_ranked_cli()
    default = ShellComplete(cli, {}, "app", "_APP_COMPLETE")
    assert default.get_completions(["--env"], "dev")[0].value == "dev-legacy"
    for shell in (ZshComplete, PowerShellComplete):
        comp = shell(cli, {}, "app", "_APP_COMPLETE", rank_by_priority=True)
        first = comp.get_completions(["--env"], "dev")[0]
        assert first.region == "west"
        assert comp.format_completion(first) == "plain\ndev-staging\nStaging env"


def test_completion_item_rejects_non_int_priority() -> None:
    """Invalid priority values fail eagerly on CompletionItem construction."""
    with pytest.raises(TypeError):
        CompletionItem("x", priority=True)
    with pytest.raises(TypeError):
        CompletionItem("x", priority="high")  # type: ignore[arg-type]
'''


# ---------------------------------------------------------------------------
# Family 5: Choice Input Aliases (`src/click/types.py`)
# ---------------------------------------------------------------------------


def _apply_choice_aliases(worktree_dir: Path) -> None:
    types_path = worktree_dir / "src" / "click" / "types.py"
    source = types_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(types_path))
    lines = source.splitlines(keepends=False)

    choice_cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Choice")
    choice_init = next(
        n for n in choice_cls.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"
    )
    choice_convert = next(
        n for n in choice_cls.body if isinstance(n, ast.FunctionDef) and n.name == "convert"
    )

    annot_idx = next(
        stmt.lineno - 1
        for stmt in choice_cls.body
        if isinstance(stmt, ast.AnnAssign)
        and isinstance(stmt.target, ast.Name)
        and stmt.target.id == "case_sensitive"
    )
    init_param_idx = next(
        idx
        for idx in range(choice_init.lineno - 1, choice_init.body[0].lineno - 1)
        if "case_sensitive: bool = True" in lines[idx]
    )
    init_end_idx = (choice_init.end_lineno or choice_init.lineno) - 1
    convert_fail_idx = next(
        idx
        for idx in range(
            choice_convert.lineno - 1, choice_convert.end_lineno or choice_convert.lineno
        )
        if "except StopIteration:" in lines[idx]
    )

    # Apply bottom to top.
    lines = _insert_after_line(
        lines,
        convert_fail_idx,
        [
            "            for alias_key, target in self.aliases.items():",
            "                if self.normalize_choice(choice=alias_key, ctx=ctx) == normed_value:",
            "                    return target",
        ],
    )
    lines = _insert_after_line(
        lines,
        init_end_idx,
        [
            "        self.aliases: dict[str, _ValueT_co] = {}",
            "        if aliases is not None:",
            "            canonical = {choice: choice for choice in self.choices}",
            "            canonical_keys = {",
            "                (",
            "                    (c.name if isinstance(c, enum.Enum) else str(c))",
            "                    if self.case_sensitive",
            "                    else (c.name if isinstance(c, enum.Enum) else str(c)).casefold()",
            "                )",
            "                for c in self.choices",
            "            }",
            "            seen_aliases: set[str] = set()",
            "            for alias_key, target in aliases.items():",
            "                if not isinstance(alias_key, str) or not alias_key.strip():",
            '                    raise ValueError("Alias keys must be non-empty strings.")',
            "                try:",
            "                    original = canonical[target]",
            "                except (KeyError, TypeError):",
            '                    raise ValueError(f"Alias target {target!r} is not in choices.") from None',
            "                norm_key = alias_key if self.case_sensitive else alias_key.casefold()",
            "                if norm_key in canonical_keys:",
            '                    raise ValueError(f"Alias {alias_key!r} collides with a canonical choice.")',
            "                if norm_key in seen_aliases:",
            '                    raise ValueError(f"Ambiguous duplicate alias {alias_key!r}.")',
            "                seen_aliases.add(norm_key)",
            "                self.aliases[alias_key] = original",
        ],
    )
    lines = _replace_line_range(
        lines,
        init_param_idx,
        init_param_idx,
        [
            "        self,",
            "        choices: cabc.Iterable[_ValueT_co],",
            "        case_sensitive: bool = True,",
            "        aliases: cabc.Mapping[str, _ValueT_co] | None = None,",
        ],
    )
    lines = _insert_after_line(
        lines,
        annot_idx,
        ["    aliases: dict[str, _ValueT_co]"],
    )

    updated = "\n".join(lines) + "\n"
    ast.parse(updated, filename=str(types_path))
    types_path.write_text(updated, encoding="utf-8", newline="\n")


def _instruction_choice_aliases(bp: FeatureBlueprint, repo_ctx: RepoContext) -> str:
    return f"""# Add Input Aliases (`aliases`) to `click.Choice`

Target codebase: `{repo_ctx.project_name}` `{repo_ctx.project_version}` (pinned at `{repo_ctx.base_commit}`, license `{repo_ctx.license_id}`).

## Overview

Add opt-in input alias support to `click.Choice` so a CLI can accept short or alternate inputs (such as `"j"` -> `"json"`) while still returning and displaying the canonical choice values.

## Public API & Validation Rules

1. **Signature (`click.Choice.__init__` in `src/click/types.py`):**
   - Accept optional `aliases: Mapping[str, _ValueT_co] | None = None` after `case_sensitive: bool = True`.
   - Validate at construction time (raising `ValueError`):
     - Empty or non-string alias keys.
     - Any alias target not present in `self.choices`.
     - Any alias key colliding with a canonical choice (respecting `case_sensitive`).
     - Ambiguous duplicate alias keys (e.g., `"J"` and `"j"` when `case_sensitive=False`).
2. **CLI Example:**
```python
{bp.cli_example}
```
   - `--format j` -> returns `"json"` (canonical choice)
   - `--format json` -> returns `"json"`
   - `--format xml` -> fails with `BadParameter` (exit `2`) using the standard invalid-choice message listing canonical choices.
3. **Behavioral & Edge Cases:**
   - `case_sensitive=False` and `Context.token_normalize_func` apply consistently to aliases via `normalize_choice`.
   - Works with both `str` choices and `enum.Enum` choices. If a target compares equal to a choice, return the actual object from `self.choices` (e.g. the `IntEnum` member for an equal integer).
   - Canonical choices take precedence if a context's token normalizer makes an alias and a choice equivalent.
   - `Choice.get_metavar`, `Choice.get_invalid_choice_message`, and `Choice.to_info_dict()` remain backwards-compatible for canonical choices.
"""


def _tests_choice_aliases() -> str:
    return '''"""Behavioral tests for click.Choice input aliases."""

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


def test_choice_aliases_return_original_and_normalize_with_context() -> None:
    """An equal target must resolve to the stored object, with canonical priority."""

    class Color(enum.IntEnum):
        RED = 1
        BLUE = 2

    choices = click.Choice([Color.RED, Color.BLUE], aliases={"r-1": 1, "R-ED": Color.BLUE})
    ctx = click.Context(click.Command("cli"), token_normalize_func=lambda s: s.replace("-", ""))
    assert choices.convert("r1", None, ctx) is Color.RED
    assert choices.convert("R-ED", None, ctx) is Color.RED
    assert choices.to_info_dict() == click.Choice([Color.RED, Color.BLUE]).to_info_dict()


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
'''


# ---------------------------------------------------------------------------
# Family Registry & Dispatch
# ---------------------------------------------------------------------------

FAMILY_DEFINITIONS: tuple[FamilyDefinition, ...] = (
    FamilyDefinition(
        task_id="click-mutex-option-groups",
        dimension="declarative-option-group-constraints",
        title="Declarative Mutually Exclusive Option Groups on click.Option",
        test_filename="test_mutex_groups.py",
        novelty_keywords=["mutex_group", "mutex_required", "mutually_exclusive_group"],
        target_files=["src/click/core.py"],
        preferred_regressions=[
            "tests/test_options.py::test_multiple_required",
            "tests/test_options.py::test_missing_required_flag",
            "tests/test_options.py::test_missing_choice",
            "tests/test_options.py::test_missing_envvar",
            "tests/test_options.py::test_option_custom_class",
        ],
        cli_example=(
            "@click.command()\n"
            "@click.option('--json', 'fmt_json', is_flag=True, mutex_group='output_format', mutex_required=True)\n"
            "@click.option('--yaml', 'fmt_yaml', is_flag=True, mutex_group='output_format', mutex_required=True)\n"
            "def export(fmt_json, fmt_yaml): ..."
        ),
        expected_behavior=(
            "Options sharing `mutex_group` allow at most one explicit selection; if any sets "
            "`mutex_required=True`, at least one must be provided (`UsageError`, exit 2)."
        ),
        edge_case=(
            "Repeating the same option (`multiple=True`) succeeds; `DEFAULT`/`DEFAULT_MAP` values do not "
            "trigger conflicts; `--help` and `resilient_parsing=True` stay functional; invalid constructor "
            "combinations raise `TypeError`/`ValueError`."
        ),
        preserved_behavior=(
            "Ungrouped options, `required=True`, `multiple=True`, boolean `--on/--off` flags, and "
            "existing `UsageError` behavior remain unchanged."
        ),
        requirement_to_tests={
            "REQ-1 (Mutual exclusion conflict -> exit 2)": [
                "tests/test_mutex_groups.py::test_mutex_group_rejects_conflicting_options",
                "tests/test_mutex_groups.py::test_mutex_group_rejects_envvar_plus_cli_conflict",
                "tests/test_mutex_groups.py::test_mutex_group_counts_prompt_and_excludes_default_map",
                "tests/test_mutex_groups.py::test_mutex_group_rejects_shared_dest_feature_switches",
            ],
            "REQ-2 (Required group missing -> exit 2)": [
                "tests/test_mutex_groups.py::test_mutex_required_group_rejects_missing_options",
            ],
            "REQ-3 (Optional/required valid selection & independent groups)": [
                "tests/test_mutex_groups.py::test_mutex_group_accepts_single_or_optional_empty",
                "tests/test_mutex_groups.py::test_multiple_independent_mutex_groups",
            ],
            "REQ-4 (Edge cases: repeated flag, defaults, help, invalid ctor)": [
                "tests/test_mutex_groups.py::test_mutex_group_allows_repeated_same_option",
                "tests/test_mutex_groups.py::test_mutex_group_ignores_unset_defaults_and_preserves_help",
                "tests/test_mutex_groups.py::test_mutex_required_without_group_raises_type_error",
            ],
        },
        required_symbols=[
            "src/click/core.py:Command.parse_args",
            "src/click/core.py:Option.__init__",
            "src/click/core.py:ParameterSource",
        ],
    ),
    FamilyDefinition(
        task_id="click-prompt-retry-limit",
        dimension="interactive-prompt-retry-budget",
        title="Opt-In Retry Attempt Budget (`max_attempts`) on click.prompt",
        test_filename="test_prompt_retry_limit.py",
        novelty_keywords=["max_attempts", "retry_budget", "max_retries"],
        target_files=["src/click/termui.py"],
        preferred_regressions=[
            "tests/test_utils/test_prompt.py::test_prompt_cast_default",
            "tests/test_utils/test_prompt.py::test_prompt_default_round_trips_through_type",
            "tests/test_utils/test_prompt.py::test_prompt_default_validated_by_type",
            "tests/test_utils/test_prompt.py::test_prompts_eof",
            "tests/test_termui.py::test_choices_list_in_prompt",
        ],
        cli_example=(
            "@click.command()\n"
            "def cmd():\n"
            "    val = click.prompt('Count', type=int, max_attempts=2)\n"
            "    click.echo(val)"
        ),
        expected_behavior=(
            "`click.prompt(..., max_attempts=N)` caps failed conversion or confirmation-mismatch "
            "attempts at `N`, raising `click.Abort` after the Nth invalid input without prompting again."
        ),
        edge_case=(
            "Succeeds on the final allowed attempt; `max_attempts=1` aborts immediately on first error; "
            "`max_attempts <= 0` or `bool` raises `ValueError`; `max_attempts=None` keeps legacy infinite loop."
        ),
        preserved_behavior=(
            "Default `click.prompt` retries, `default` round-trip validation, EOF abort, and `click.confirm` "
            "remain unchanged."
        ),
        requirement_to_tests={
            "REQ-1 (Accepts valid input up to final attempt)": [
                "tests/test_prompt_retry_limit.py::test_prompt_max_attempts_succeeds_on_last_attempt",
            ],
            "REQ-2 (Aborts on budget exhaustion without extra read)": [
                "tests/test_prompt_retry_limit.py::test_prompt_max_attempts_aborts_without_reading_extra_attempt",
                "tests/test_prompt_retry_limit.py::test_prompt_max_attempts_one_aborts_on_first_invalid",
            ],
            "REQ-3 (Confirmation mismatch & eager budget validation)": [
                "tests/test_prompt_retry_limit.py::test_prompt_max_attempts_applies_to_confirmation_mismatch",
                "tests/test_prompt_retry_limit.py::test_prompt_mixed_failures_share_budget",
                "tests/test_prompt_retry_limit.py::test_prompt_max_attempts_rejects_invalid_budget_values",
            ],
        },
        required_symbols=["src/click/termui.py:prompt"],
    ),
    FamilyDefinition(
        task_id="click-group-help-sections",
        dimension="help-section-subcommand-grouping",
        title="Opt-In Help Section Placement on Command and Group",
        test_filename="test_group_help_sections.py",
        novelty_keywords=["section_order", "help_section"],
        target_files=["src/click/core.py"],
        preferred_regressions=[
            "tests/test_formatting.py::test_basic_functionality",
            "tests/test_formatting.py::test_wrapping_long_options_strings",
            "tests/test_formatting.py::test_wrapping_long_command_name",
            "tests/test_commands.py::test_auto_shorthelp",
            "tests/test_commands.py::test_group_add_command_name",
        ],
        cli_example=(
            "@click.group(section_order=['Database', 'Deployment'])\n"
            "def cli(): pass\n"
            "@cli.command(section='Database')\n"
            "def migrate(): ..."
        ),
        expected_behavior=(
            "`Command(..., section=...)` and `Group(..., section_order=...)` group visible subcommands "
            "into ordered help headings, placing unassigned subcommands under `Commands:`."
        ),
        edge_case=(
            "Empty sections and sections containing only `hidden=True` commands are omitted from `--help`, "
            "while direct invocation of hidden commands continues to work; invalid section names raise `ValueError`/`TypeError`."
        ),
        preserved_behavior=(
            "Groups without section metadata render the exact legacy `Commands:` section; `Command.to_info_dict` "
            "and direct subcommand dispatch remain unchanged."
        ),
        requirement_to_tests={
            "REQ-1 (Ordered headings & unassigned Commands section)": [
                "tests/test_group_help_sections.py::test_group_help_renders_ordered_sections_and_unassigned",
                "tests/test_group_help_sections.py::test_group_help_explicit_commands_then_first_seen_sections",
            ],
            "REQ-2 (Empty/hidden section omission & direct dispatch)": [
                "tests/test_group_help_sections.py::test_group_help_omits_empty_and_all_hidden_sections",
            ],
            "REQ-3 (Legacy unsectioned fallback & constructor validation)": [
                "tests/test_group_help_sections.py::test_group_help_unsectioned_preserves_single_commands_header",
                "tests/test_group_help_sections.py::test_group_help_section_validation_errors",
            ],
        },
        required_symbols=[
            "src/click/core.py:Command.__init__",
            "src/click/core.py:Group.__init__",
            "src/click/core.py:Group.format_commands",
        ],
    ),
    FamilyDefinition(
        task_id="click-completion-ranking",
        dimension="shell-completion-priority-ranking",
        title="Priority-Ordered Shell Completion Ranking on CompletionItem and ShellComplete",
        test_filename="test_completion_ranking.py",
        novelty_keywords=["rank_by_priority", "completion_priority"],
        target_files=["src/click/shell_completion.py"],
        preferred_regressions=[
            "tests/test_shell_completion.py::test_command",
            "tests/test_shell_completion.py::test_group",
            "tests/test_shell_completion.py::test_chained",
            "tests/test_shell_completion.py::test_completion_item_data",
            "tests/test_shell_completion.py::test_add_completion_class",
        ],
        cli_example=(
            "comp = ShellComplete(cli, {}, 'app', '_APP_COMPLETE', rank_by_priority=True)\n"
            "items = comp.get_completions(['--env'], 'dev')"
        ),
        expected_behavior=(
            "`CompletionItem(..., priority=0)` and `ShellComplete(..., rank_by_priority=True)` sort matching "
            "completions in descending `priority` order while preserving stable tie ordering and metadata."
        ),
        edge_case=(
            "Equal priorities preserve emission order; negative priorities trail default `0`; nonmatching items stay "
            "excluded; `bool` or non-`int` priority raises `TypeError`."
        ),
        preserved_behavior=(
            "`rank_by_priority=False` (default) preserves original completion order; arbitrary `CompletionItem` "
            "kwargs and shell script formatting remain intact."
        ),
        requirement_to_tests={
            "REQ-1 (Descending priority sort & stable tie-breaking)": [
                "tests/test_completion_ranking.py::test_completion_ranking_sorts_by_priority_with_stable_ties",
            ],
            "REQ-2 (Default emission order preserved when opt-in disabled)": [
                "tests/test_completion_ranking.py::test_completion_default_order_preserved_when_ranking_disabled",
            ],
            "REQ-3 (Formatting metadata, filtering & priority type guard)": [
                "tests/test_completion_ranking.py::test_completion_ranking_preserves_formatting_and_filters_nonmatching",
                "tests/test_completion_ranking.py::test_completion_default_and_ranked_metadata",
                "tests/test_completion_ranking.py::test_completion_item_rejects_non_int_priority",
            ],
        },
        required_symbols=[
            "src/click/shell_completion.py:CompletionItem.__init__",
            "src/click/shell_completion.py:ShellComplete.__init__",
            "src/click/shell_completion.py:ShellComplete.get_completions",
        ],
    ),
    FamilyDefinition(
        task_id="click-choice-aliases",
        dimension="choice-type-alias-mapping",
        title="Input Alias Resolution on click.Choice",
        test_filename="test_choice_aliases.py",
        novelty_keywords=["aliases"],
        target_files=["src/click/types.py"],
        preferred_regressions=[
            "tests/test_types/test_Choice.py::test_choice_get_invalid_choice_message",
            "tests/test_basic.py::test_choice_option",
            "tests/test_basic.py::test_choice_argument_enum",
            "tests/test_options.py::test_case_insensitive_choice",
            "tests/test_options.py::test_case_insensitive_choice_returned_exactly",
            "tests/test_options.py::test_missing_choice",
        ],
        cli_example=(
            "@click.command()\n"
            "@click.option('--format', 'fmt', type=click.Choice(['json', 'yaml'], aliases={'j': 'json'}))\n"
            "def cmd(fmt): click.echo(fmt)"
        ),
        expected_behavior=(
            "`click.Choice(..., aliases={'j': 'json'})` accepts declared alias tokens and returns the "
            "corresponding canonical choice while validating unknown inputs with the canonical error message."
        ),
        edge_case=(
            "Applies `case_sensitive` and `token_normalize_func` to aliases; supports `Enum` targets; rejects unknown "
            "targets, canonical collisions, empty keys, and casefolded alias collisions with `ValueError`."
        ),
        preserved_behavior=(
            "Canonical choice matching, invalid-choice error text, metavars, and `Choice.to_info_dict()` remain unchanged."
        ),
        requirement_to_tests={
            "REQ-1 (Alias resolution & canonical choice pass-through)": [
                "tests/test_choice_aliases.py::test_choice_aliases_resolve_to_canonical_and_accept_canonical",
            ],
            "REQ-2 (Case-insensitivity & Enum choice support)": [
                "tests/test_choice_aliases.py::test_choice_aliases_respect_case_sensitivity_and_enum",
                "tests/test_choice_aliases.py::test_choice_aliases_return_original_and_normalize_with_context",
            ],
            "REQ-3 (Standard error path & constructor collision validation)": [
                "tests/test_choice_aliases.py::test_choice_aliases_reject_unknown_input_with_standard_error",
                "tests/test_choice_aliases.py::test_choice_aliases_reject_invalid_or_colliding_configs",
            ],
        },
        required_symbols=[
            "src/click/types.py:Choice.__init__",
            "src/click/types.py:Choice.convert",
        ],
    ),
)

_APPLY_HANDLERS = {
    "click-mutex-option-groups": _apply_mutex_groups,
    "click-prompt-retry-limit": _apply_prompt_retry_budget,
    "click-group-help-sections": _apply_group_help_sections,
    "click-completion-ranking": _apply_completion_ranking,
    "click-choice-aliases": _apply_choice_aliases,
}

_INSTRUCTION_HANDLERS = {
    "click-mutex-option-groups": _instruction_mutex,
    "click-prompt-retry-limit": _instruction_prompt_retry,
    "click-group-help-sections": _instruction_help_sections,
    "click-completion-ranking": _instruction_completion_ranking,
    "click-choice-aliases": _instruction_choice_aliases,
}

_TEST_HANDLERS = {
    "click-mutex-option-groups": _tests_mutex,
    "click-prompt-retry-limit": _tests_prompt_retry,
    "click-group-help-sections": _tests_help_sections,
    "click-completion-ranking": _tests_completion_ranking,
    "click-choice-aliases": _tests_choice_aliases,
}


def target_novelty_hits(
    family: FamilyDefinition, novelty: NoveltyCheck
) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Filter raw keyword evidence to the exact files this family would change."""
    targets = set(family.target_files)
    base = {path: hits for path, hits in novelty.base_hits.items() if path in targets}
    upstream: dict[str, list[str]] = {}
    for keyword, lines in novelty.upstream_hits.items():
        matches = [line for line in lines if line.partition(":")[0] in targets]
        if matches:
            upstream[keyword] = matches
    return base, upstream


def evaluate_family_novelty(family: FamilyDefinition, repo_ctx: RepoContext) -> NoveltyCheck:
    """Decide target-file novelty and keep the full scan for manual review."""
    scan = check_keyword_novelty(
        repo_ctx.repo_path, family.novelty_keywords, repo_ctx.upstream_head
    )
    base, upstream = target_novelty_hits(family, scan)
    if not scan.upstream_sha:
        summary = "Cannot check upstream target files without origin/main."
    elif base or upstream:
        paths = set(base)
        paths.update(line.partition(":")[0] for lines in upstream.values() for line in lines)
        summary = f"Target keyword matches in {', '.join(sorted(paths))}."
    else:
        summary = "No target-file keyword matches at the base or upstream revision."
        if scan.base_hits or scan.upstream_hits or scan.changelog_hits:
            summary += " Matches outside the target files are retained for review."
    return replace(
        scan, is_novel=bool(scan.upstream_sha) and not base and not upstream, summary=summary
    )


def build_blueprint_for_family(
    family: FamilyDefinition,
    repo_ctx: RepoContext,
    backend: GeneratorBackend,
) -> FeatureBlueprint:
    """Verify AST symbol anchors, upstream novelty, and regression selectors for one family."""
    if not repo_ctx.clean_status or not repo_ctx.upstream_head:
        raise ValueError("Generation needs a clean Click checkout with origin/main.")
    for sym in family.required_symbols:
        if sym not in repo_ctx.symbol_locations:
            raise RuntimeError(f"Required AST symbol missing in repo: {sym}")

    novelty = evaluate_family_novelty(family, repo_ctx)
    if not novelty.is_novel:
        raise RuntimeError(f"Candidate {family.task_id} rejected. {novelty.summary}")

    available = set(repo_ctx.collected_regressions)
    regressions = [nid for nid in family.preferred_regressions if nid in available]
    if len(regressions) < 3:
        raise RuntimeError(
            f"Insufficient native regressions resolved for {family.task_id}: found {regressions}"
        )

    llm_note = optional_llm_review(
        backend,
        f"Review this Click 8.5.1 feature specification in 2 sentences:\n{family.cli_example}",
    )
    summary = family.expected_behavior + (f" (Reviewed by {backend.model_id})" if llm_note else "")

    return FeatureBlueprint(
        task_id=family.task_id,
        dimension=family.dimension,
        title=family.title,
        summary=summary,
        cli_example=family.cli_example,
        expected_behavior=family.expected_behavior,
        edge_case=family.edge_case,
        preserved_behavior=family.preserved_behavior,
        target_files=list(family.target_files),
        regression_targets=regressions,
        requirement_to_tests=family.requirement_to_tests,
        novelty=novelty,
    )


def apply_family_to_worktree(task_id: str, worktree_dir: Path) -> None:
    """Apply AST-anchored implementation edit for task_id inside a clean detached worktree."""
    _APPLY_HANDLERS[task_id](worktree_dir)


def render_family_instruction(blueprint: FeatureBlueprint, repo_ctx: RepoContext) -> str:
    """Render solver-facing instruction.md for task_id."""
    return _INSTRUCTION_HANDLERS[blueprint.task_id](blueprint, repo_ctx)


def render_family_tests(task_id: str) -> tuple[str, str]:
    """Return (test_filename, test_source_code) for task_id."""
    family = next(f for f in FAMILY_DEFINITIONS if f.task_id == task_id)
    return family.test_filename, _TEST_HANDLERS[task_id]()
