"""Builds the single exe: dist/eTebligatTakibi.exe

Usage:  python exe_derle.py [--version-file FILE]
        (--version-file: product name / version resource made by tools/version_info.py)
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
EXE_NAME = "eTebligatTakibi"
# demo and app are imported lazily by etebligat.py
HIDDEN_IMPORTS = ("app", "demo", "win32crypt")


def main() -> int:
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--console",
           "--name", EXE_NAME, "--add-data", f"{HERE / 'static'};static"]
    for module in HIDDEN_IMPORTS:
        cmd += ["--hidden-import", module]
    if "--version-file" in sys.argv[1:]:
        cmd += ["--version-file", str(Path(sys.argv[sys.argv.index("--version-file") + 1]).resolve())]
    cmd.append("etebligat.py")
    result = subprocess.run(cmd, cwd=HERE)
    if result.returncode == 0:
        print(f"\nReady: {HERE / 'dist' / (EXE_NAME + '.exe')}")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
