"""Stream every produced file into a single archive without duplicating on disk."""

from __future__ import annotations

import os
import zipfile
from collections.abc import Iterable


def build_zip(paths: Iterable[str], archive_path: str, base_dir: str | None = None) -> str:
    """Write ``paths`` into ``archive_path`` preserving relative names.

    Files are streamed straight into the archive, so no temporary copies are
    created and the peak disk usage stays at roughly the final archive size.
    """
    archive_path = os.path.abspath(archive_path)
    os.makedirs(os.path.dirname(archive_path) or ".", exist_ok=True)
    root = os.path.abspath(base_dir) if base_dir else None

    tmp_path = archive_path + ".part"
    try:
        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in paths:
                if not os.path.isfile(path):
                    continue
                if root and os.path.commonpath([root, os.path.abspath(path)]) == root:
                    arcname = os.path.relpath(path, root)
                else:
                    arcname = os.path.basename(path)
                archive.write(path, arcname.replace(os.sep, "/"))
        os.replace(tmp_path, archive_path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
    return archive_path
