# Add Priority-Based Shell Completion Ranking to `CompletionItem` & `ShellComplete`

Target codebase: `click` `8.5.1` (pinned at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, license `BSD-3-Clause`).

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
comp = ShellComplete(cli, {}, 'app', '_APP_COMPLETE', rank_by_priority=True)
items = comp.get_completions(['--env'], 'dev')
```
4. **Edge Cases & Preservation:**
   - Negative priorities sort after default `0` and positive priorities.
   - Equal priorities (e.g., two items both with `priority=5` or default `0`) preserve their original emission order.
   - Items filtered out by custom `shell_complete` (nonmatching prefixes) remain excluded.
   - Arbitrary extra keyword attributes on `CompletionItem` (`CompletionItem("x", custom=1)`) and existing `BashComplete`/`ZshComplete`/`FishComplete`/`PowerShellComplete` formatting remain preserved.
