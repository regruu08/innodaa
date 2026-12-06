# Add Input Aliases (`aliases`) to `click.Choice`

Target codebase: `click` `8.5.1` (pinned at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, license `BSD-3-Clause`).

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
@click.command()
@click.option('--format', 'fmt', type=click.Choice(['json', 'yaml'], aliases={'j': 'json'}))
def cmd(fmt): click.echo(fmt)
```
   - `--format j` -> returns `"json"` (canonical choice)
   - `--format json` -> returns `"json"`
   - `--format xml` -> fails with `BadParameter` (exit `2`) using the standard invalid-choice message listing canonical choices.
3. **Behavioral & Edge Cases:**
   - `case_sensitive=False` and `Context.token_normalize_func` apply consistently to aliases via `normalize_choice`.
   - Works with both `str` choices and `enum.Enum` choices.
   - `Choice.get_metavar`, `Choice.get_invalid_choice_message`, and `Choice.to_info_dict()` remain backwards-compatible for canonical choices.
