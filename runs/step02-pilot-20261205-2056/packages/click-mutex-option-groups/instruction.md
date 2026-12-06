# Add Declarative Mutually Exclusive Option Groups to `click.Option`

Target codebase: `click` `8.5.1` (pinned at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, license `BSD-3-Clause`).

## Overview

Add declarative support for **mutually exclusive option groups** to `click.Option` (and automatically via `@click.option`, which forwards keyword arguments to `Option`).

Currently, Click has no built-in way to declare that a set of options cannot be passed together or that exactly one option from a group is required without writing custom callbacks. Implement two new keyword parameters on `click.Option`:

- `mutex_group: str | None = None`: Optional non-empty group name linking options that belong to the same mutually exclusive group on a command.
- `mutex_required: bool = False`: When `True` on **any** option in a `mutex_group`, at least one option from that group must be explicitly provided at invocation time.

## Public API & Validation Rules

### 1. Option Construction (`click.Option` / `@click.option`)
- `Option.__init__` accepts `mutex_group: str | None = None` and `mutex_required: bool = False`, storing `self.mutex_group` and `self.mutex_required`.
- If `mutex_group` is not `None` and not a `str`, raise `TypeError`.
- If `mutex_group` is an empty or whitespace-only string, raise `ValueError`.
- If `mutex_required=True` and `mutex_group` is `None` (or empty), raise `TypeError`.

### 2. CLI Example
```python
import click

@click.command()
@click.option("--json", "fmt_json", is_flag=True, mutex_group="format", mutex_required=True)
@click.option("--yaml", "fmt_yaml", is_flag=True, mutex_group="format", mutex_required=True)
def export(fmt_json: bool, fmt_yaml: bool) -> None:
    click.echo("json" if fmt_json else "yaml")
```

- `export --json` -> exit code `0`, prints `json`
- `export --yaml` -> exit code `0`, prints `yaml`
- `export --json --yaml` -> exit code `2` (`click.UsageError`), error output mentions `'--json'`, `'--yaml'`, and group `'format'`
- `export` (neither passed) -> exit code `2` (`click.UsageError`), error output mentions group `'format'` and the candidate option flags (`'--json'`, `'--yaml'`)

### 3. Behavioral & Edge-Case Requirements
1. **Mutual Exclusion (At Most One):** If two or more distinct `Option` instances in the same `mutex_group` are explicitly provided for a command invocation, raise `click.UsageError` (CLI exit code `2`) whose message mentions the group name and the conflicting option hints.
2. **Required Group (`mutex_required=True`):** If at least one option in a `mutex_group` has `mutex_required=True` and zero options in that group are explicitly provided, raise `click.UsageError` (CLI exit code `2`) whose message mentions the group name and the available option hints.
3. **Optional Group (`mutex_required=False`):** When every option in a `mutex_group` has `mutex_required=False`, providing zero options or one option succeeds; providing two or more raises `click.UsageError`.
4. **Multiple Independent Groups:** A command may define multiple distinct `mutex_group` names (e.g., `"input"` and `"output"`); each group is validated independently.
5. **What Counts as Explicitly Provided:**
   - Options passed on the command line (including feature-switch options sharing the same destination `name`, and options supplied via `ENVIRONMENT` or `PROMPT`) count as explicitly provided.
   - Values originating only from `ParameterSource.DEFAULT` or `ParameterSource.DEFAULT_MAP` must **not** count as explicitly provided for conflict or required-group satisfaction.
   - Repeating the **same** option on the command line (e.g., a `multiple=True` option passed as `-f a -f b`) counts as **one** provided option and must succeed.
6. **Help & Resilient Parsing:** Invoking `--help` on a command with a required mutex group, or parsing with `ctx.resilient_parsing=True` (shell completion), must still succeed without triggering group constraint errors.
7. **Preservation:** All existing Click option behaviors (commands without `mutex_group`, `required=True`, `multiple=True`, `--on/--off` boolean flags, `default_map`, and existing `UsageError` messages) must remain completely intact.
