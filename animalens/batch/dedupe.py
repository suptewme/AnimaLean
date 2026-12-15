"""Content-hash based duplicate detection for the file queue."""

from __future__ import annotations

import hashlib
import os

from ..domain import AnimaLeanError

CHUNK = 1 << 20


def hash_file(path: str, algorithm: str = "sha256") -> str:
    try:
        digest = hashlib.new(algorithm)
    except ValueError as exc:
        raise AnimaLeanError(f"unsupported hash algorithm: {algorithm}") from exc
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def find_duplicates(paths: list[str]) -> dict[str, list[str]]:
    """Map hash → paths, returning only entries that occur more than once."""
    seen: dict[str, list[str]] = {}
    for path in paths:
        if not os.path.isfile(path):
            continue
        try:
            key = hash_file(path)
        except OSError:
            continue
        seen.setdefault(key, []).append(path)
    return {key: group for key, group in seen.items() if len(group) > 1}
