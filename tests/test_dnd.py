"""Parsing of drop payloads coming from the shell drag target."""

from __future__ import annotations

import sys

from animalens.ui import dnd


def test_strip_url_handles_plain_and_file_paths():
    assert dnd.strip_url("C:\\tmp\\a.png") == "C:\\tmp\\a.png"
    if sys.platform == "win32":
        assert dnd.strip_url("file:///C:/tmp/a%20b.png") == "C:\\tmp\\a%20b.png"
    else:
        assert dnd.strip_url("file:///tmp/a%20b.png") == "/tmp/a%20b.png"


def test_parse_drop_braced_paths_with_spaces(tmp_path):
    spaced = tmp_path / "my clip.avi"
    spaced.write_bytes(b"x")
    other = tmp_path / "b.gif"
    other.write_bytes(b"y")
    payload = "{" + str(spaced) + "} " + str(other)
    assert sorted(dnd.parse_drop(payload)) == sorted([str(spaced), str(other)])


def test_parse_drop_deduplicates_and_ignores_missing(tmp_path):
    first = tmp_path / "one.png"
    first.write_bytes(b"z")
    payload = [str(first), str(first), str(tmp_path / "ghost.png")]
    assert dnd.parse_drop(payload) == [str(first)]


def test_parse_drop_handles_none_and_empty():
    assert dnd.parse_drop(None) == []
    assert dnd.parse_drop("") == []
    assert dnd.parse_drop("   ") == []


def test_parse_drop_keeps_single_path_with_spaces(tmp_path):
    spaced = tmp_path / "a b.gif"
    spaced.write_bytes(b"1")
    assert dnd.parse_drop([str(spaced)]) == [str(spaced)]


def test_register_reports_unsupported_platform(monkeypatch):
    monkeypatch.setattr(dnd.sys, "platform", "linux")

    class Fake:
        def __getattr__(self, name):
            raise AttributeError(name)

    assert dnd.register(Fake(), lambda _paths: None) is False
