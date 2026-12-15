"""Build the Rust kernel and drop it next to the Python package.

Usage:  python scripts/build_native.py
Requires a working Rust toolchain (cargo on PATH).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CRATE = ROOT / "rust" / "animalens_core"
PACKAGE = ROOT / "animalens"


def target_name() -> str:
    if sys.platform == "win32":
        return "animalens_core.dll"
    if sys.platform == "darwin":
        return "libanimalens_core.dylib"
    return "libanimalens_core.so"


def destination_suffix() -> str:
    if sys.platform == "win32":
        return ".pyd"
    return ".so"


def main() -> int:
    print(f"building {CRATE}")
    result = subprocess.run(["cargo", "build", "--release"], cwd=CRATE)
    if result.returncode != 0:
        print("cargo build failed", file=sys.stderr)
        return result.returncode
    artifact = CRATE / "target" / "release" / target_name()
    if not artifact.exists():
        print(f"artifact missing: {artifact}", file=sys.stderr)
        return 1
    destination = PACKAGE / ("animalens_core" + destination_suffix())
    shutil.copy2(artifact, destination)
    print(f"installed {destination.relative_to(ROOT)} ({destination.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
