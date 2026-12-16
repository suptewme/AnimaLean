"""Timeline trimming and canvas crop tests (native and Python paths)."""

from __future__ import annotations

import numpy as np

from animalens import accel
from animalens.domain import AnimaLeanError
from animalens.media.timeline import clamp_span, content_box, crop_frames, square_crop, trim_frames


def _frame(width, height, alpha_box=None, colour=(255, 0, 0)):
    frame = np.zeros((height, width, 4), dtype=np.uint8)
    if alpha_box is not None:
        left, top, right, bottom = alpha_box
        frame[top:bottom, left:right] = (*colour, 255)
    return frame


def test_clamp_span_keeps_bounds():
    assert clamp_span(-5, 999, 10) == (0, 10)
    assert clamp_span(4, 4, 10) == (4, 5)
    assert clamp_span(0, 3, 0) == (0, 0)


def test_trim_frames_slices_and_rejects_empty():
    frames = [_frame(4, 4) for _ in range(6)]
    assert len(trim_frames(frames, 1, 4)) == 3
    try:
        trim_frames([], 0, 1)
    except AnimaLeanError:
        pass
    else:  # pragma: no cover
        raise AssertionError("empty clips must be rejected")


def test_content_box_is_union_of_frames():
    frames = [_frame(20, 20, (2, 3, 6, 8)), _frame(20, 20, (10, 12, 18, 19))]
    assert content_box(frames) == (2, 3, 18, 19)


def test_content_box_ignores_transparent_clip():
    assert content_box([_frame(8, 8)]) == (0, 0, 0, 0)


def test_content_box_threshold_drops_faint_pixels():
    frame = _frame(10, 10, (1, 1, 3, 3))
    frame[8:9, 8:9] = (0, 0, 0, 40)
    assert content_box([frame])[2] == 9
    assert content_box([frame], threshold=128)[2] == 3


def test_square_crop_expands_into_square():
    left, top, right, bottom = square_crop((2, 4, 6, 6), 20, 20)
    assert right - left == bottom - top
    assert 0 <= left and right <= 20 and 0 <= top and bottom <= 20


def test_square_crop_full_transparency_keeps_canvas():
    assert square_crop((0, 0, 0, 0), 16, 16) == (0, 0, 16, 16)


def test_crop_frames_cuts_every_frame():
    frames = [_frame(10, 10, (2, 2, 8, 8)) for _ in range(3)]
    cropped = crop_frames(frames, (2, 2, 8, 8))
    assert all(frame.shape == (6, 6, 4) for frame in cropped)


def test_accel_resize_matches_expected_pixels():
    source = np.zeros((2, 2, 4), dtype=np.uint8)
    source[0, 0] = (10, 20, 30, 255)
    source[1, 1] = (40, 50, 60, 255)
    out = accel.resize_rgba(source.tobytes(), 2, 2, 4, 4)
    grid = np.frombuffer(out, dtype=np.uint8).reshape(4, 4, 4)
    assert tuple(grid[0, 0]) == (10, 20, 30, 255)
    assert tuple(grid[3, 3]) == (40, 50, 60, 255)
    assert tuple(grid[1, 1]) == (10, 20, 30, 255)
    assert tuple(grid[2, 2]) == (40, 50, 60, 255)


def test_accel_montage_places_frames_in_grid():
    red = np.full((2, 2, 4), (255, 0, 0, 255), dtype=np.uint8)
    blue = np.full((2, 2, 4), (0, 0, 255, 255), dtype=np.uint8)
    data, width, height = accel.montage_rgba([red.tobytes(), blue.tobytes()], 2, 2, 2, 1)
    assert (width, height) == (4, 2)
    canvas = np.frombuffer(data, dtype=np.uint8).reshape(2, 4, 4)
    assert tuple(canvas[0, 0, :3]) == (255, 0, 0)
    assert tuple(canvas[0, 3, :3]) == (0, 0, 255)


def test_accel_image_helpers_reject_bad_buffers():
    for call in (
        lambda: accel.resize_rgba(b"\x00", 2, 2, 1, 1),
        lambda: accel.montage_rgba([], 2, 2, 1, 1),
        lambda: accel.alpha_bounds([b"\x00"], 2, 2),
    ):
        try:
            call()
        except ValueError:
            continue
        raise AssertionError("invalid buffers must raise ValueError")


def test_alpha_bounds_matches_between_engines():
    frames = [_frame(9, 7, (1, 2, 5, 6)), _frame(9, 7, (4, 1, 8, 7))]
    payload = [frame.tobytes() for frame in frames]
    native = accel.alpha_bounds(payload, 9, 7)
    saved = accel._core
    accel._core = None
    try:
        fallback = accel.alpha_bounds(payload, 9, 7)
    finally:
        accel._core = saved
    assert native == fallback == (1, 1, 8, 7)
