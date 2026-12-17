"""Background compositing: keep transparency or flatten onto a colour/image."""

from __future__ import annotations

import os

import cv2
import numpy as np

from ..domain import AnimaLeanError

TRANSPARENT = "transparent"
COLOUR = "colour"
IMAGE = "image"


def parse_colour(value: str) -> tuple[int, int, int]:
    """``#rrggbb`` or ``#rgb`` to a BGR tuple."""
    text = value.strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6:
        raise AnimaLeanError(f"bad colour: {value!r}")
    try:
        red, green, blue = (int(text[i : i + 2], 16) for i in (0, 2, 4))
    except ValueError as exc:
        raise AnimaLeanError(f"bad colour: {value!r}") from exc
    return (blue, green, red)


def _blank(height: int, width: int, background: str) -> np.ndarray:
    canvas = np.zeros((height, width, 4), dtype=np.uint8)
    if background.startswith("#"):
        canvas[:, :, :3] = parse_colour(background)
        canvas[:, :, 3] = 255
    elif background not in {"", TRANSPARENT, None} and os.path.isfile(background):
        picture = cv2.imread(background, cv2.IMREAD_UNCHANGED)
        if picture is None:
            raise AnimaLeanError(f"cannot read background image: {background}")
        if picture.ndim == 2:
            picture = cv2.cvtColor(picture, cv2.COLOR_GRAY2BGRA)
        elif picture.shape[2] == 3:
            picture = cv2.cvtColor(picture, cv2.COLOR_BGR2BGRA)
        resized = cv2.resize(picture, (width, height), interpolation=cv2.INTER_AREA)
        canvas = resized
    return canvas


def apply_background(frames: list[np.ndarray], background: str | None) -> list[np.ndarray]:
    """Composite transparent frames over ``background`` (colour, file or none)."""
    if not background or background in {TRANSPARENT, ""}:
        return frames
    if not frames:
        return frames
    height, width = frames[0].shape[:2]
    plate = _blank(height, width, background)
    if not plate.any():
        raise AnimaLeanError(f"unsupported background: {background}")
    output = []
    for frame in frames:
        if frame.ndim == 2:
            frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGRA)
        elif frame.shape[2] == 3:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2BGRA)
        alpha = frame[:, :, 3:4].astype(np.float32) / 255.0
        merged = frame[:, :, :3].astype(np.float32) * alpha + plate[:, :, :3].astype(np.float32) * (1 - alpha)
        output.append(np.dstack([merged.astype(np.uint8), np.full((height, width, 1), 255, np.uint8)]))
    return output
