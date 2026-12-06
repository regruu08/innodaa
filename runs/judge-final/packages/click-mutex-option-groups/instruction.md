# Add Declarative Mutually Exclusive Option Groups to `click.Option`

Target codebase: `click` `8.5.1` (pinned at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, license `BSD-3-Clause`).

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
@click.command()
@click.option('--json', 'fmt_json', is_flag=True, mutex_group='output_format', mutex_required=True)
@click.option('--yaml', 'fmt_yaml', is_flag=True, mutex_group='output_format', mutex_required=True)
def export(fmt_json, fmt_yaml): ...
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
