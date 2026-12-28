"""Run genuine upstream tests from isolated full candidate tree, including CLI subprocess."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys, shutil, subprocess
ROOT=Path(__file__).resolve().parent
variant=sys.argv[1]
if variant not in ("python","native"):raise SystemExit("Use python or native")
with TemporaryDirectory(prefix="exposure-upstream-") as work:
    target=Path(work)/"case"
    shutil.copytree(ROOT.parents[1],target,ignore=shutil.ignore_patterns(".git","experiments","__pycache__",".venv","node_modules"))
    shutil.copy2(ROOT/("engine_"+variant+".py"), target/"engine.py")
    shutil.copy2(ROOT/"selector.py", target/"selector.py")
    if variant=="native":
        name="exposure_selector.dll" if sys.platform=="win32" else "libexposure_selector.so"
        p=target/"native/target/release"; p.mkdir(parents=True)
        shutil.copy2(ROOT/"native/target/release"/name,p/name)
    raise SystemExit(subprocess.call([sys.executable,"-m","unittest","discover","-v"],cwd=target))

