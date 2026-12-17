"""SVG and AVIF writers."""

from __future__ import annotations

import numpy as np
import pytest

from animalens.domain import ExportError
from animalens.exports import avif_available, build_svg, save_avif, save_svg


def _frame(value: int) -> np.ndarray:
    frame = np.zeros((8, 8, 4), dtype=np.uint8)
    frame[:, :, :3] = value
    frame[:, :, 3] = 255
    return frame


def test_single_frame_svg_has_no_animation():
    svg = build_svg([_frame(10)])
    assert svg.startswith("<?xml")
    assert "<animate" not in svg
    assert "data:image/png;base64," in svg


def test_animated_svg_embeds_every_frame():
    svg = build_svg([_frame(10), _frame(20), _frame(30)], delay_ms=100)
    assert svg.count("<image") == 3
    assert svg.count("<animate") == 3
    assert 'dur="300ms"' in svg


def test_svg_rejects_empty_input():
    with pytest.raises(ExportError):
        build_svg([])


def test_save_svg_writes_utf8_file(tmp_path):
    path = tmp_path / "clip.svg"
    save_svg([_frame(5), _frame(6)], str(path), 40)
    assert "<svg" in path.read_text(encoding="utf-8")


@pytest.mark.skipif(not avif_available(), reason="Pillow built without libavif")
def test_avif_still_and_animation(tmp_path):
    still = save_avif([_frame(1)], str(tmp_path / "one.avif"))
    moving = save_avif([_frame(1), _frame(2)], str(tmp_path / "two.avif"), delay_ms=60)
    assert (tmp_path / "one.avif").stat().st_size > 0
    assert (tmp_path / "two.avif").stat().st_size > 0
    assert still.endswith(".avif") and moving.endswith(".avif")


def test_avif_rejects_empty():
    with pytest.raises(ExportError):
        save_avif([], "x.avif")


def test_avif_reports_missing_plugin(monkeypatch, tmp_path):
    from animalens.exports import avif

    monkeypatch.setattr(avif, "avif_available", lambda: False)
    with pytest.raises(ExportError):
        avif.save_avif([_frame(1)], str(tmp_path / "x.avif"))
