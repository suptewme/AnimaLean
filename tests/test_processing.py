from __future__ import annotations

import numpy as np

import cv2

from animalens.media.processing import fit_frame, letterbox


def _frame(height=5, width=9):
    frame = np.zeros((height, width, 4), dtype=np.uint8)
    frame[:, :] = (30, 20, 10, 255)
    return frame


def test_letterbox_keeps_aspect_and_centres():
    for height, width in ((48, 48), (13, 7), (64, 64), (40, 9), (9, 40)):
        out = letterbox(_frame(30, 54), width, height)
        assert out.shape == (height, width, 4), (out.shape, width, height)
        rows, columns = np.nonzero(out[:, :, 3])
        inner = out[rows.min() : rows.max() + 1, columns.min() : columns.max() + 1]
        assert (inner == (30, 20, 10, 255)).all()
        assert abs((height - inner.shape[0]) / 2 - rows.min()) <= 1
        assert abs((width - inner.shape[1]) / 2 - columns.min()) <= 1


def test_letterbox_downsamples_without_halos():
    out = letterbox(_frame(40, 40), 10, 10)
    assert (out == (30, 20, 10, 255)).all()


def test_letterbox_matches_cv2_resize_for_exact_scale():
    source = _frame(5, 9)
    expected = cv2.resize(source, (27, 15), interpolation=cv2.INTER_AREA)
    assert (letterbox(source, 27, 15) == expected).all()


def test_fit_modes_produce_requested_canvas():
    frame = _frame(30, 20)
    for mode in ("contain", "cover", "stretch"):
        out = fit_frame(frame, 16, 16, mode)
        assert out.shape == (16, 16, 4)
        assert out.dtype == np.uint8


def test_cover_fills_every_pixel():
    out = fit_frame(_frame(30, 20), 10, 10, "cover")
    assert (out[:, :, 3] == 255).all()


def test_stretch_scales_both_axes():
    out = fit_frame(_frame(2, 4), 8, 4, "stretch")
    assert out.shape == (4, 8, 4)
    assert (out[:, :, 3] > 0).all()


def test_empty_frame_gives_transparent_canvas():
    empty = np.zeros((0, 0, 4), dtype=np.uint8)
    assert (letterbox(empty, 8, 8) == 0).all()


def test_gray_frames_are_promoted_to_bgra():
    out = fit_frame(np.full((4, 4), 128, dtype=np.uint8), 8, 8)
    assert out.shape == (8, 8, 4)
