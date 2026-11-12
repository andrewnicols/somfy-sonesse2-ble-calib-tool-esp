#!/usr/bin/env python3
"""Build a single-file `somfy-ble` executable for the current OS with PyInstaller.

    python -m pip install pyinstaller bleak
    python packaging/build_standalone.py

Output: dist/somfy-ble (macOS/Linux) or dist\\somfy-ble.exe (Windows).
PyInstaller does not cross-compile: build on each OS you want a binary for.
"""

import importlib.util
import os
import platform
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    if importlib.util.find_spec("PyInstaller") is None:
        print("PyInstaller not installed: python -m pip install pyinstaller", file=sys.stderr)
        return 1
    build = os.path.join(ROOT, "build", "pyinstaller")
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile", "--console", "--noconfirm", "--clean",
        "--name", "somfy-ble",
        "--paths", ROOT,                      # find somfy_ble even without installing it
        "--collect-submodules", "bleak",      # backends are imported dynamically per OS
        "--distpath", os.path.join(ROOT, "dist"),
        "--workpath", build,
        "--specpath", build,
        os.path.join(ROOT, "packaging", "entry.py"),
    ]
    print("+", " ".join(cmd))
    rc = subprocess.call(cmd)
    if rc == 0:
        exe = "somfy-ble.exe" if os.name == "nt" else "somfy-ble"
        print(f"\nBuilt dist/{exe} for {platform.system()} {platform.machine()}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
