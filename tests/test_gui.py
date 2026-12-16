"""Headless smoke tests for the CustomTkinter window.

These run only when a display is available; CI skips them on bare containers.
"""

from __future__ import annotations

import os
import time

import pytest

customtkinter = pytest.importorskip("customtkinter")
pytest.importorskip("cv2")

if not os.environ.get("DISPLAY") and os.name != "nt":
    pytest.skip("no display available", allow_module_level=True)

from animalens.ui.app import AnimaLeanApp  # noqa: E402
from animalens.ui.preview import load_thumbnail  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    import tkinter

    from animalens.config import SettingsStore
    from animalens.ui import app as app_module

    monkeypatch.setattr(app_module, "SettingsStore", lambda: SettingsStore(tmp_path / "settings.json"))
    try:
        instance = AnimaLeanApp()
    except tkinter.TclError as exc:  # pragma: no cover - no display
        pytest.skip(f"no display available: {exc}")
    instance.update_idletasks()
    yield instance
    try:
        instance._on_close()
    except Exception:  # noqa: BLE001 - a test may have closed the window already
        pass


def test_language_and_theme_survive_restart(tmp_path, app):
    app._on_language_change("en")
    app._on_theme_change("light")
    app._on_close()

    from animalens.config import SettingsStore

    saved = SettingsStore(tmp_path / "settings.json").load()
    assert saved["language"] == "en"
    assert saved["theme"] == "light"


def _pump(window, predicate, timeout=20.0):
    deadline = time.time() + timeout
    while not predicate() and time.time() < deadline:
        window.update()
        time.sleep(0.02)
    return predicate()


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
    assert app.bind("<Control-Return>")
    assert app.bind("<Control-s>")
    assert app.bind("<Control-z>")
    assert app.bind("<F5>")


def test_selected_preset_fills_settings(app):
    from animalens.domain.presets import PRESETS

    key = next(iter(PRESETS))
    app._on_preset_change(key)
    assert app.vars["quality"].get() in {"minimal", "balanced", "strict"}
    assert app.vars["target"].get()


def test_language_switch_updates_labels(app):
    app._on_language_change("en")
    assert app.i18n.language == "en"
    assert "Add files" in app.t("menu.add_files")
    app._show_shortcuts()
    assert "Ctrl+O" in app.status_label.cget("text")
    app._on_language_change("ru")
    assert app.i18n.language == "ru"


def test_reset_restores_defaults(app):
    app._on_language_change("en")
    app.vars["frame_size"].set(512)
    app._reset_all()
    assert app.vars["frame_size"].get() == 128
    assert app.vars["language"].get() == "ru"
    assert app.vars["theme"].get() == "system"


def test_settings_collected_with_sane_defaults(app):
    settings = app._collect_settings()
    assert 16 <= settings.frame_size <= 512
    assert settings.delay_ms >= 10


def test_conversion_fires_completion_feedback(app, tiny_video, tmp_path, monkeypatch):
    from animalens.ui import notify

    calls = []
    monkeypatch.setattr(notify, "play_alert", lambda enabled: calls.append(("sound", enabled)))
    monkeypatch.setattr(notify, "flash_window", lambda window: calls.append(("flash", window)))

    app._enqueue([tiny_video], base=None)
    app.select_index(0)
    app.vars["output"].set(str(tmp_path))
    app.target_menu.set("gif")
    app.start_conversion()
    assert _pump(app, lambda: not app.busy)
    assert ("sound", True) in calls
    assert any(kind == "flash" for kind, _ in calls)

    app.vars["notify"].set("off")
    calls.clear()
    app.start_conversion()
    assert _pump(app, lambda: not app.busy)
    assert ("sound", True) not in calls


def test_notify_toggle_round_trips(app):
    app.notify_widget.deselect()
    app._on_notify_toggle()
    assert app.vars["notify"].get() == "off"
    app.notify_widget.select()
    app._on_notify_toggle()
    assert app.vars["notify"].get() == "on"


def test_accept_external_adds_files_and_folders(app, tiny_video, tmp_path):
    nested = tmp_path / "nested"
    nested.mkdir()
    copy = nested / "copy.gif"
    copy.write_bytes(b"GIF89a")
    app.clear_queue()
    app._accept_external([tiny_video, str(nested), str(tmp_path / "missing.png")])
    by_name = {os.path.basename(item.path): item.relative_subdir for item in app.queue}
    assert sorted(by_name) == ["copy.gif", "tiny.avi"]


def test_enable_dnd_reports_result_in_log(app, monkeypatch):
    from animalens.ui import dnd

    monkeypatch.setattr(dnd, "register", lambda root, handler: True)
    assert app.enable_dnd() is True
    assert "Перетаскивание файлов включено" in app.log_view.text.get("1.0", "end")
    monkeypatch.setattr(dnd, "register", lambda root, handler: False)
    assert app.enable_dnd() is False
    assert "tkinterdnd2" in app.log_view.text.get("1.0", "end")


def test_filmstrip_loads_and_clamps_span(app, tiny_video):
    app._enqueue([tiny_video], base=None)
    app.select_index(0)
    assert _pump(app, lambda: app.filmstrip.total > 0)
    total = app.filmstrip.total
    app.filmstrip.set_span(1, total)
    assert app.filmstrip.span[0] == 1
    app.filmstrip.set_span(total + 5, total + 9)
    start, end = app.filmstrip.span
    assert start < end


def test_trim_span_is_passed_to_settings(app):
    app._sync_trim(1, 4)
    assert app.vars["trim_start"].get() == 1
    assert app.vars["trim_end"].get() == 4


def test_fit_menu_changes_settings(app):
    app._on_fit_change("cover")
    settings = app._collect_settings()
    assert settings.fit.value == "cover"


def test_auto_crop_logs_an_outcome(app, tiny_video):
    app._enqueue([tiny_video], base=None)
    app.select_index(0)
    assert _pump(app, lambda: app.filmstrip.total > 0)
    app._auto_crop()
    texts = []
    for _ in range(400):
        app.update()
        time.sleep(0.02)
        texts = app.log_view.text.get("1.0", "end")
        if "Рамка" in texts or "нечего" in texts:
            break
    assert "Рамка" in texts or "нечего" in texts


def test_frame_to_image_accepts_gray_and_bgr():
    import numpy as np

    from animalens.ui.preview import frame_to_image

    gray = frame_to_image(np.zeros((10, 8), dtype=np.uint8))
    colour = frame_to_image(np.zeros((4, 6, 3), dtype=np.uint8))
    assert gray.mode == colour.mode == "RGBA"
    assert gray.size == (8, 10)
    assert colour.size == (6, 4)


def test_conversion_completes_without_thread_errors(app, tiny_video, tmp_path):
    app._enqueue([tiny_video], base=None)
    app.select_index(0)
    app.vars["output"].set(str(tmp_path))
    app.target_menu.set("gif")
    app.start_conversion()
    assert _pump(app, lambda: not app.busy)
    assert app._result, "conversion produced no files"
    assert all(os.path.exists(path) for path in app._result)


def test_preview_thumbnail_is_small(tiny_video):
    image = load_thumbnail(tiny_video)
    assert image is not None
    assert max(image.size) <= 260


def test_log_panel_records_entries(app):
    app._log("info", "hello from test")
    assert "hello from test" in app.log_view.text.get("1.0", "end")
