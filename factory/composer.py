"""Compose Click sequence features from independent conversion and validation rules."""

from __future__ import annotations

import ast
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from textwrap import indent

from factory.families import FamilyDefinition
from factory.specs import FeatureBlueprint, RepoContext

SOURCE = "src/click/core.py"


@dataclass(frozen=True)
class Transform:
    description: str
    implementation: str
    # Independent examples for (3, 3, 1, 3, 2). The oracle never reads expected results.
    expected: tuple[int, ...]


TRANSFORMS = {
    "unique": Transform(
        "Keep only the first occurrence of each equal value, preserving input order",
        """seen = []
for item in values:
    if item not in seen:
        seen.append(item)
values = tuple(seen)""",
        (3, 1, 2),
    ),
    "compact": Transform(
        "Collapse adjacent equal values into one, retaining later nonadjacent repeats",
        "values = tuple(x for i, x in enumerate(values) if i == 0 or x != values[i - 1])",
        (3, 1, 3, 2),
    ),
    "reverse": Transform(
        "Reverse the sequence without removing duplicates",
        "values = values[::-1]",
        (2, 3, 1, 3, 3),
    ),
}


@dataclass(frozen=True)
class Guard:
    rule: str
    violation: str
    invalid: tuple[int, ...]
    numeric: bool = False


GUARDS = {
    "min_items": Guard("require at least N entries", "len(values) < limit", (1,)),
    "max_items": Guard("allow at most N entries", "len(values) > limit", (1, 2, 3, 4, 5, 6)),
    "group_size": Guard(
        "require a whole number of groups of N entries", "len(values) % limit != 0", (1, 2)
    ),
    "max_total": Guard("limit the sum to N inclusive", "sum(values) > limit", (20, 1), True),
    "max_span": Guard(
        "limit the difference between largest and smallest to N inclusive",
        "max(values) - min(values) > limit",
        (1, 20),
        True,
    ),
}

TARGETS = {
    "option": ("Option", "multiple=True", "self.multiple"),
    "argument": ("Argument", "nargs=-1", "self.nargs == -1"),
}


@dataclass(frozen=True)
class Recipe:
    target: str
    transform: str
    guard: str

    @property
    def task_id(self) -> str:
        return f"click-{self.target}-{self.transform}-{self.guard.replace('_', '-')}"

    @property
    def switch(self) -> str:
        return f"{self.transform}_values"

    @property
    def boundary(self) -> int:
        values = TRANSFORMS[self.transform].expected
        return {"max_total": sum(values), "max_span": max(values) - min(values)}.get(
            self.guard, len(values)
        )

    @property
    def filename(self) -> str:
        return "test_" + self.task_id.replace("-", "_") + ".py"

    @property
    def title(self) -> str:
        return f"{TARGETS[self.target][0]} · {self.transform.title()} values / {self.guard.replace('_', ' ')}"

    def describe(self) -> dict[str, str]:
        return {
            "task_id": self.task_id,
            "title": self.title,
            "target": self.target,
            "transform": self.transform,
            "guard": self.guard,
            "rule": GUARDS[self.guard].rule,
            "effect": TRANSFORMS[self.transform].description,
        }

    def family(self, repo: RepoContext) -> FamilyDefinition:
        cls, setting, _ = TARGETS[self.target]
        guard = GUARDS[self.guard]
        transform = TRANSFORMS[self.transform]
        names = ["conversion", "guard", "configuration", "fallback", "callback", "legacy"]
        links = {name: [f"tests/{self.filename}::test_{name}"] for name in names}
        # Resolve actual native selectors in the inspected checkout.
        terms = (
            ("multiple", "nargs")
            if self.target == "option"
            else ("nargs_star", "empty_nargs", "missing_arg", "implicit_non_required")
        )
        tests = [
            node
            for node in repo.collected_regressions
            if node.startswith(f"tests/test_{self.target}s.py::")
            and any(term in node for term in terms)
        ]
        if len(tests) < 5:
            raise ValueError("Insufficient matching regression tests")
        declaration = "--items" if self.target == "option" else "items"
        example = (
            f"@click.command()\n@click.{self.target}({declaration!r}, {setting}, type=int, "
            f"{self.switch}=True, {self.guard}={self.boundary})\n"
            "def collect(items):\n    click.echo(repr(items))"
        )
        return FamilyDefinition(
            task_id=self.task_id,
            dimension=self.guard,
            title=self.title,
            test_filename=self.filename,
            novelty_keywords=[self.switch, self.guard],
            target_files=[SOURCE],
            preferred_regressions=tests[:5],
            cli_example=example,
            expected_behavior=f"{transform.description}. Then {guard.rule} for nonempty sequences.",
            edge_case="Convert first, then transform, then validate. Callbacks see the resulting tuple.",
            preserved_behavior="Preserve existing behavior when disabled, native conversion errors, required checks and help.",
            requirement_to_tests=links,
            required_symbols=[
                f"{SOURCE}:{cls}.__init__",
                f"{SOURCE}:Parameter.type_cast_value",
                f"{SOURCE}:Parameter.process_value",
            ],
        )

    def instruction(self, bp: FeatureBlueprint, repo: RepoContext) -> str:
        cls, setting, _ = TARGETS[self.target]
        numeric = (
            "When the limit is enabled, reject non-integer elements (including booleans) with the same BadParameter."
            if GUARDS[self.guard].numeric
            else ""
        )
        return f"""# {bp.title}

Implement two independent, keyword-only options on click.{cls} and its decorator in
Pallets Click {repo.project_version}, commit {repo.base_commit} ({repo.license_id}).

A batch command needs a consistent sequence of inputs before its callback runs.
{bp.expected_behavior}

1. {self.switch}: bool = False. {TRANSFORMS[self.transform].description} when true.
   Compare by equality after Click conversion. Reject non-bool settings with TypeError.
2. {self.guard}: int | None = None. When set to N, {GUARDS[self.guard].rule}.
   Reject bool, non-integer and non-positive limits with ValueError at construction.
   A violation raises click.BadParameter mentioning {self.guard} (CLI exit 2). {numeric}
3. Either active setting requires {setting}. Reject scalar use with TypeError.
   {bp.edge_case} Apply the same rules to CLI values, environment values and defaults.
   An absent optional sequence stays empty and bypasses the limit.
4. {bp.preserved_behavior}

```python
{bp.cli_example}
```

With integer inputs 03, 3, 1, 3, 2 the callback receives {TRANSFORMS[self.transform].expected}.
"""

    def apply(self, root: Path) -> None:
        """Add the selected subclass API and override the inherited conversion hook."""
        path = root / SOURCE
        source = path.read_text(encoding="utf-8")
        cls, setting, eligible = TARGETS[self.target]
        classes = {n.name: n for n in ast.parse(source).body if isinstance(n, ast.ClassDef)}
        owner = classes[cls]
        methods = {n.name: n for n in owner.body if isinstance(n, ast.FunctionDef)}
        init = methods["__init__"]
        kw = init.args.kwarg
        if not kw or init.args.kwonlyargs or "type_cast_value" in methods or not init.end_lineno:
            raise ValueError("Unsupported Click parameter signature")
        if not any(isinstance(n, ast.Name) and n.id == "Parameter" for n in owner.bases):
            raise ValueError("Unexpected Click inheritance")
        lines = source.splitlines()
        guard = GUARDS[self.guard]
        check = guard.violation
        if guard.numeric:
            check = f"any(type(x) is not int for x in values) or {check}"
        code = f"""
        if not isinstance({self.switch}, bool):
            raise TypeError("{self.switch} must be a boolean")
        if {self.guard} is not None and (
            isinstance({self.guard}, bool) or not isinstance({self.guard}, int) or {self.guard} < 1
        ):
            raise ValueError("{self.guard} must be a positive integer")
        if ({self.switch} or {self.guard} is not None) and not ({eligible}):
            raise TypeError("Sequence rules require {setting}")
        self.{self.switch} = {self.switch}
        self.{self.guard} = {self.guard}

    def type_cast_value(self, ctx: Context, value: t.Any) -> t.Any:
        values = super().type_cast_value(ctx, value)
        if self.{self.switch}:
{indent(TRANSFORMS[self.transform].implementation, "            ")}
        limit = self.{self.guard}
        if limit is not None and values and ({check}):
            raise BadParameter("Invalid {self.guard}", ctx=ctx, param=self)
        return values"""
        lines[init.end_lineno : init.end_lineno] = code.splitlines()
        lines[kw.lineno - 1 : kw.lineno - 1] = [
            "        *,",
            f"        {self.switch}: bool = False,",
            f"        {self.guard}: int | None = None,",
        ]
        updated = "\n".join(lines) + "\n"
        ast.parse(updated)
        path.write_text(updated, encoding="utf-8", newline="\n")

    def tests(self) -> str:
        cls, setting, _ = TARGETS[self.target]
        declaration = "--items" if self.target == "option" else "items"
        args = (
            '[part for value in values for part in ("--items", str(value))]'
            if self.target == "option"
            else "[str(value) for value in values]"
        )
        expected = TRANSFORMS[self.transform].expected
        guard = GUARDS[self.guard]
        invalid_type = (
            f"""
    text = make(type=str, {self.guard}=2)
    with pytest.raises(click.BadParameter):
        text.type_cast_value(click.Context(click.Command("batch")), ("a", "b"))"""
            if guard.numeric
            else ""
        )
        return f'''import click
import pytest
from click.testing import CliRunner


def make(**kwargs):
    return click.{cls}([{declaration!r}], {setting}, **kwargs)


def invoke(values, **kwargs):
    param = make(type=int, **kwargs)
    cmd = click.Command("batch", params=[param], callback=lambda items: click.echo(repr(items)))
    return CliRunner().invoke(cmd, {args})


def test_conversion():
    result = invoke(("03", 3, 1, 3, 2), {self.switch}=True, {self.guard}={self.boundary})
    assert result.exit_code == 0
    assert result.output.strip() == "{expected}"


def test_guard():
    result = invoke({guard.invalid}, {self.guard}={self.boundary})
    assert result.exit_code == 2 and "{self.guard}" in result.output
    assert invoke({expected}, {self.guard}={self.boundary}).exit_code == 0
    assert invoke((), {self.guard}={self.boundary}).output.strip() == "()"{invalid_type}


def test_configuration():
    make({self.switch}=False, {self.guard}=None)
    for bad in (True, 0, -2, 1.5, "3"):
        with pytest.raises(ValueError):
            make({self.guard}=bad)
    with pytest.raises(TypeError):
        make({self.switch}=1)
    with pytest.raises(TypeError):
        click.{cls}([{declaration!r}], {self.guard}=3)


def test_fallback():
    for source in (dict(default=(3,3,1,3,2)), dict(envvar="BATCH_INPUT")):
        param = make(type=int, {self.switch}=True, {self.guard}={self.boundary}, **source)
        cmd = click.Command("batch", params=[param], callback=lambda items: click.echo(repr(items)))
        result = CliRunner().invoke(cmd, [], env={{"BATCH_INPUT": "3 3 1 3 2"}})
        assert result.exit_code == 0
        assert result.output.strip() == "{expected}"


def test_callback():
    seen = []
    result = invoke((3,3,1,3,2), {self.switch}=True, callback=lambda c,p,v: seen.append(v) or v)
    assert result.exit_code == 0 and seen == [{expected}]
    result = invoke({guard.invalid}, {self.guard}={self.boundary}, callback=lambda c,p,v: seen.append(v))
    assert result.exit_code == 2 and len(seen) == 1


def test_legacy():
    result = invoke((3,3,1,3,2), {self.switch}=False, {self.guard}=None)
    assert result.output.strip() == "(3, 3, 1, 3, 2)"
    assert invoke(("bad",), {self.switch}=True).exit_code == 2
    assert invoke((), required=True, {self.switch}=True).exit_code == 2
    cmd = click.Command("batch", params=[make({self.switch}=True)])
    assert CliRunner().invoke(cmd, ["--help"]).exit_code == 0
'''


RECIPES = {
    recipe.task_id: recipe
    for recipe in (Recipe(*parts) for parts in product(TARGETS, TRANSFORMS, GUARDS))
}


def compose_batch(count: int, seed: int) -> list[Recipe]:
    """Rotate through the product, choosing a different validation rule per task."""
    if not 1 <= count <= len(GUARDS):
        raise ValueError("Choose between one and five distinct rule dimensions")
    return [
        Recipe(
            tuple(TARGETS)[(seed + i) % len(TARGETS)],
            tuple(TRANSFORMS)[(seed // 2 + i) % len(TRANSFORMS)],
            tuple(GUARDS)[(seed // 6 + i) % len(GUARDS)],
        )
        for i in range(count)
    ]
