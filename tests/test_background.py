"""Background compositing tests."""

from __future__ import annotations

import cv2
import numpy as np
import pytest

from animalens.domain import AnimaLeanError
from animalens.media.background import apply_background, parse_colour


def _semi_transparent(width=8, height=8):
    frame = np.zeros((height, width, 4), dtype=np.uint8)
    frame[:, :, :3] = 10
    frame[:, :, 3] = 128
    return frame


def test_parse_colour_short_and_long_forms():
    assert parse_colour("#ff0000") == (0, 0, 255)
    assert parse_colour("#0f0") == (0, 255, 0)


def test_parse_colour_rejects_garbage():
    with pytest.raises(AnimaLeanError):
        parse_colour("zzz")


def test_transparent_background_keeps_frames():
    frame = _semi_transparent()
    assert apply_background([frame], None) == [frame]
    assert apply_background([frame], "transparent") == [frame]


def test_colour_background_flattens_alpha():
    result = apply_background([_semi_transparent()], "#ffffff")[0]
    assert result.shape == (8, 8, 4)
    assert (result[:, :, 3] == 255).all()
    # half-way between 10 and 255 on every channel
    assert 120 <= int(result[0, 0, 0]) <= 135


def test_image_background_is_resized(tmp_path):
    picture = tmp_path / "bg.png"
    cv2.imwrite(str(picture), np.full((20, 30, 3), 200, dtype=np.uint8))
    result = apply_background([_semi_transparent()], str(picture))[0]
    assert result.shape[:2] == (8, 8)


def test_missing_image_background_raises():
    with pytest.raises(AnimaLeanError):
        apply_background([_semi_transparent()], "C:/does/not/exist.png")
