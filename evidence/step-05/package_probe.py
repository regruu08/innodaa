from pathlib import Path
import hashlib, shutil, sys, tempfile
root=Path.cwd()
sys.path.insert(0,str(root))
from factory.harbor_runner import check_static_package
pkg=Path(sys.argv[1]).resolve()
for required in ("solution/feature.patch","tests/score_results.py"):
    with tempfile.TemporaryDirectory() as td:
        copy=Path(td)/pkg.name
        # Construct a disposable incomplete package by omitting precisely one file.
        for source in pkg.rglob("*"):
            rel=source.relative_to(pkg)
            if source.is_file() and rel.as_posix()!=required:
                (copy/rel).parent.mkdir(exist_ok=True,parents=True)
                shutil.copyfile(source,copy/rel)
        try: check_static_package(copy)
        except ValueError as exc: print(required,"rejected",exc)
        else: print(required,"accepted")
