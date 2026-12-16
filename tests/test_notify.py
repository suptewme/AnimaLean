"""Offline tests for completion feedback helpers."""

from __future__ import annotations

import sys

from animalens.ui import notify


def test_play_alert_disabled_does_nothing(monkeypatch):
    calls = []
    monkeypatch.setattr(notify.subprocess, "Popen", lambda *a, **k: calls.append(a))
    monkeypatch.setitem(sys.modules, "winsound", None)
    notify.play_alert(False)
    assert calls == []


def test_play_alert_swallows_broken_audio(monkeypatch):
    if sys.platform == "win32":
        monkeypatch.setattr(notify, "SOUND_FILES", ())
    else:
        monkeypatch.setattr(notify, "SOUND_FILES", ("/nonexistent.ogg",))
    notify.play_alert(True)


def test_flash_window_survives_broken_display():
    class Window:
        def attributes(self, *_a):
            raise RuntimeError("no window manager")

    notify.flash_window(Window())
