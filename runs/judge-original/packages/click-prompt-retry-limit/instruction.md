# Add Opt-In Retry Budget (`max_attempts`) to `click.prompt`

Target codebase: `click` `8.5.1` (pinned at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, license `BSD-3-Clause`).

## Overview

By default, `click.prompt()` retries indefinitely when type validation fails (`UsageError`) or when `confirmation_prompt` inputs do not match. Add an opt-in `max_attempts: int | None = None` parameter to `click.prompt` (both runtime function and typing overloads) to bound the total number of prompt attempts.

## Public API & Behavior

1. **Signature (`click.prompt` in `src/click/termui.py`):**
   - Add keyword parameter `max_attempts: int | None = None` after `show_choices: bool = True`.
   - If `max_attempts is not None` and (`isinstance(max_attempts, bool)` or not `isinstance(max_attempts, int)` or `max_attempts < 1`), raise `ValueError` immediately before prompting.
2. **CLI Example:**
```python
@click.command()
def cmd():
    val = click.prompt('Count', type=int, max_attempts=2)
    click.echo(val)
```
   - With `max_attempts=2`:
     - Input `"abc\n42\n"` -> echoes conversion error after `"abc"`, accepts `42` on the 2nd attempt, returns `42` (exit `0`).
     - Input `"abc\ndef\n99\n"` -> echoes error after `"abc"`, echoes error after `"def"`, raises `click.Abort` (exit `1`, `"Aborted!"`) **without requesting or consuming a 3rd input** (`"99"`).
3. **Behavioral & Edge Cases:**
   - Both type/value validation failures (`UsageError`) and `confirmation_prompt` mismatches consume 1 attempt.
   - `max_attempts=1` allows one attempt and aborts immediately on the first invalid or mismatched input.
   - `max_attempts=None` preserves the existing infinite retry loop.
   - `EOFError` / `KeyboardInterrupt` continue to raise `click.Abort()`.
   - Existing `click.prompt` defaults, `show_choices`, `value_proc`, `hide_input`, and `click.confirm` behavior remain unchanged.
