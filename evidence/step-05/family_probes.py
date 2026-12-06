"""Exercise boundary behavior in an isolated copy of the pinned Click sources."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def probe(name):
    import click
    from click.testing import CliRunner

    if name == "click-mutex-option-groups":
        @click.command()
        @click.option("--json", "fmt", flag_value="json", mutex_group="fmt", envvar="FMT_JSON")
        @click.option("--yaml", "fmt", flag_value="yaml", mutex_group="fmt", envvar="FMT_YAML")
        def cli(fmt):
            click.echo(fmt)

        runner = CliRunner()
        for argv, env in (([], {"FMT_JSON": "1"}), (["--yaml"], {"FMT_JSON": "1"}), ([], {"FMT_JSON": "1", "FMT_YAML": "1"})):
            res = runner.invoke(cli, argv, env=env)
            print(argv, env, "exit", res.exit_code, repr(res.output))
        try:
            click.Option(["--bad"], mutex_group="", mutex_required=True)
        except Exception as exc:
            print("empty required group:", type(exc).__name__, str(exc))
    elif name == "click-group-help-sections":
        @click.group()
        def cli():
            pass

        @cli.command("x", section="Short")
        def short():
            """Run short."""

        @cli.command("migration-status", section="Long")
        def long():
            """Run long."""

        res = CliRunner().invoke(cli, ["--help"])
        print(res.output)
        print("description columns (0-based)", [line.index("Run") for line in res.output.splitlines() if "Run " in line])


if __name__ == "__main__":
    if len(sys.argv) == 2:
        probe(sys.argv[1])
    else:
        base = Path(sys.argv[1]).resolve()
        packages = Path(sys.argv[2]).resolve()
        for name in ("click-mutex-option-groups", "click-group-help-sections"):
            with tempfile.TemporaryDirectory() as tmp:
                checkout = Path(tmp)
                shutil.copytree(base / "src", checkout / "src")
                subprocess.run(["git", "apply", "--ignore-space-change", str(packages / name / "solution/feature.patch")],
                               cwd=checkout, check=True)
                print(name, flush=True)
                env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(checkout / "src")}
                subprocess.run([sys.executable, "-B", __file__, name], env=env, check=True)
