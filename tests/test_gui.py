"""Headless smoke tests for the CustomTkinter window.

These run only when a display is available; CI skips them on bare containers.
"""

from __future__ import annotations

import os

import pytest

customtkinter = pytest.importorskip("customtkinter")
pytest.importorskip("cv2")

if not os.environ.get("DISPLAY") and os.name != "nt":
    pytest.skip("no display available", allow_module_level=True)

from animalens.ui.app import AnimaLeanApp  # noqa: E402


@pytest.fixture
def app():
    import tkinter

    try:
        instance = AnimaLeanApp()
    except tkinter.TclError as exc:  # pragma: no cover - no display
        pytest.skip(f"no display available: {exc}")
    instance.update_idletasks()
    yield instance
    instance.destroy()


def test_window_builds(app):
    assert app.title().startswith("AnimaLean")
    assert app.queue == []


def test_queue_adds_and_selects(app, tiny_video):
    app._enqueue([tiny_video], base=os.path.dirname(tiny_video))
    assert len(app.queue) == 1
    app.select_index(0)
    assert app.profile is not None
    assert "64×64" in app.profile_label.cget("text")


def test_shortcut_bindings_exist(app):
    assert app.bind("<Control-o>")
    assert app.bind("<Delete>")


def test_settings_collected_with_sane_defaults(app):
    settings = app._collect_settings()
    assert 16 <= settings.frame_size <= 512
    assert settings.delay_ms >= 10
