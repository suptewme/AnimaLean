"""Content-hash based duplicate detection for the file queue."""

from __future__ import annotations

import os

from .. import accel
from ..domain import AnimaLeanError

CHUNK = 1 << 20
NATIVE_ALGORITHMS = frozenset({"blake3", "auto"})


def hash_file(path: str, algorithm: str = "blake3") -> str:
    """Hash a file's content; ``blake3`` goes through the kernel."""
    if algorithm in NATIVE_ALGORITHMS:
        return accel.content_hash(path)
    raise AnimaLeanError(f"unsupported hash algorithm: {algorithm}")


def find_duplicates(paths: list[str]) -> dict[str, list[str]]:
    """Map hash → paths, returning only entries that occur more than once."""
    existing = [path for path in paths if os.path.isfile(path)]
    seen: dict[str, list[str]] = {}
    for path, digest in zip(existing, accel.content_hashes(existing), strict=False):
        if digest is not None:
            seen.setdefault(digest, []).append(path)
    return {digest: group for digest, group in seen.items() if len(group) > 1}
