"""Queue items with independent export settings and mirrored folder trees."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from ..domain import ExportSettings


@dataclass(slots=True)
class QueueItem:
    path: str
    settings: ExportSettings = field(default_factory=ExportSettings)
    target: str = "tgs"
    relative_subdir: str = ""
    username: str | None = None

    @property
    def display_name(self) -> str:
        return os.path.basename(self.path)


def build_output_path(item: QueueItem, output_root: str, filename: str | None = None) -> str:
    safe_subdir = _clean_relative(item.relative_subdir)
    directory = os.path.join(output_root, safe_subdir) if safe_subdir else output_root
    return os.path.join(directory, filename or item.display_name)


def _clean_relative(path: str) -> str:
    parts = [p for p in path.replace("\\", "/").split("/") if p and p not in {".", ".."}]
    return "/".join(parts)


def maybe_add(existing: list[QueueItem], item: QueueItem) -> bool:
    if any(other.path == item.path for other in existing):
        return False
    existing.append(item)
    return True
