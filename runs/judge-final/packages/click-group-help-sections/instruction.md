# Add Help Section Placement (`section` & `section_order`) to `Command` and `Group`

Target codebase: `click` `8.5.1` (pinned at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, license `BSD-3-Clause`).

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
@click.group(section_order=['Database', 'Deployment'])
def cli(): pass
@cli.command(section='Database')
def migrate(): ...
```
4. **Formatting & Edge Cases (`Group.format_commands`):**
   - When no visible subcommand sets `section` (and `section_order` is `None`), keep the exact legacy single `"Commands"` heading.
   - When any visible subcommand sets `section`:
     - Visible subcommands (`not cmd.hidden`) with `section` are grouped under their section heading; unassigned (`section=None`) subcommands appear under `"Commands"`.
     - Empty sections (or sections whose subcommands are all `hidden=True`) are **omitted** from `--help` output.
     - Section ordering: first non-empty sections in `section_order`, then any remaining named sections in order of first appearance from `list_commands(ctx)`, then `"Commands"` last (unless explicitly ordered in `section_order`).
     - Within each section, subcommand ordering follows `list_commands(ctx)` and uses shared column alignment across all visible subcommands.
     - Direct invocation of subcommands (including hidden ones) and `Command.to_info_dict()` remain unchanged.
