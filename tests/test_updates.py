import json
import urllib.error

from animalens import __version__, updates


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._body = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *_exc) -> None:
        return None


def test_parse_version_handles_tags():
    assert updates.parse_version("v1.4.2") == (1, 4, 2)
    assert updates.parse_version("2.0.0-beta") == (2, 0, 0)
    assert updates.parse_version("garbage") == (0,)


def test_release_newer_than_current():
    release = updates.ReleaseInfo(version="99.0.0", url="https://example.invalid")
    assert release.is_newer()


def test_current_release_is_not_newer():
    release = updates.ReleaseInfo(version=__version__, url="https://example.invalid")
    assert not release.is_newer()


def test_fetch_returns_release(monkeypatch):
    monkeypatch.setattr(
        updates.urllib.request,
        "urlopen",
        lambda *_a, **_k: _FakeResponse({"tag_name": "v3.1.0", "html_url": "https://example.invalid/r"}),
    )
    release = updates.fetch_latest_release()
    assert release is not None
    assert release.version == "3.1.0"
    assert release.is_newer()


def test_fetch_returns_none_when_offline(monkeypatch):
    def boom(*_a, **_k):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(updates.urllib.request, "urlopen", boom)
    assert updates.fetch_latest_release() is None


def test_fetch_ignores_missing_tag(monkeypatch):
    monkeypatch.setattr(updates.urllib.request, "urlopen", lambda *_a, **_k: _FakeResponse({"html_url": "x"}))
    assert updates.fetch_latest_release() is None
