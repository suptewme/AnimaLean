"""Check GitHub releases for a newer AnimaLean build."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass

from . import __version__, accel

RELEASES_URL = "https://api.github.com/repos/suptewme/AnimaLean/releases/latest"
TIMEOUT_SECONDS = 6.0
USER_AGENT = f"AnimaLean/{__version__}"


@dataclass(frozen=True)
class ReleaseInfo:
    version: str
    url: str

    def is_newer(self) -> bool:
        return accel.version_is_newer(self.version, __version__)


def parse_version(text: str) -> tuple[int, ...]:
    """Turn ``v1.4.2`` into ``(1, 4, 2)``; junk suffixes are ignored."""
    return accel.parse_version(text)


def fetch_latest_release(timeout: float = TIMEOUT_SECONDS) -> ReleaseInfo | None:
    """Return the newest published release, or ``None`` when offline."""
    request = urllib.request.Request(  # noqa: S310 - fixed https endpoint
        RELEASES_URL,
        headers={"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None
    tag = str(payload.get("tag_name", "")).strip()
    if not tag:
        return None
    return ReleaseInfo(version=tag.lstrip("vV"), url=str(payload.get("html_url", "")))
