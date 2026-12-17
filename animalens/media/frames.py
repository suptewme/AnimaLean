"""Uniform frame extraction for every supported source type."""

from __future__ import annotations

import io
import os
from collections.abc import Iterator
from dataclasses import dataclass, field

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

from .. import accel
from ..domain import DecodeError, MediaProfile, SourceType
from .base64_extract import extract_first_image
from .sniff import read_head, sniff

MAX_PIXELS = 4096 * 4096


def _safe_open(path: str) -> Image.Image:
    image = Image.open(path)
    if image.width * image.height > MAX_PIXELS:
        image.close()
        raise DecodeError(f"image is too large to decode safely ({image.width}×{image.height})")
    return image


def describe(path: str) -> MediaProfile:
    """Build a ``MediaProfile`` for ``path`` without decoding every frame."""
    if not os.path.isfile(path):
        raise DecodeError(f"file not found: {path}")

    kind = sniff(read_head(path)).kind
    ext = os.path.splitext(path)[1].lower()

    if kind in {"json", "gzip"} or ext in {".json", ".tgs"}:
        return MediaProfile(SourceType.JSON, extensions=frozenset({ext}))
    if kind == "svg" or ext == ".svg":
        return MediaProfile(SourceType.VECTOR, is_vector=True, has_alpha=False, extensions=frozenset({ext}))
    if kind in {"png", "jpeg", "gif", "webp", "bmp", "tiff", "avif", "heif"}:
        return _describe_image(path, kind)
    if kind in {"isobmff", "avi", "webm", "mpegts", "flv", "ogg"} or ext in _VIDEO_EXTS:
        return _describe_video(path, kind)
    if kind == "truncated":
        raise DecodeError(f"file appears to be empty or truncated: {path}")
    raise DecodeError(f"unsupported source format ({kind}) for {path}")


_VIDEO_EXTS = frozenset({".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm", ".ts", ".flv", ".3gp", ".ogv"})


def _describe_image(path: str, kind: str) -> MediaProfile:
    try:
        with _safe_open(path) as image:
            frames = getattr(image, "n_frames", 1)
            is_animated = bool(getattr(image, "is_animated", False)) or frames > 1
            return MediaProfile(
                SourceType.ANIMATED_IMAGE if is_animated else SourceType.STATIC_IMAGE,
                width=image.width,
                height=image.height,
                frame_count=max(1, frames),
                is_animated=is_animated,
                has_alpha=image.mode in {"RGBA", "LA", "PA"} or "transparency" in image.info,
                fps=0.0,
                duration=0.0,
                extensions=frozenset({os.path.splitext(path)[1].lower()}),
            )
    except UnidentifiedImageError as exc:
        raise DecodeError(f"cannot open image {path}: {exc}") from exc


def _describe_video(path: str, kind: str) -> MediaProfile:
    capture = cv2.VideoCapture(path)
    try:
        if not capture.isOpened():
            raise DecodeError(f"cannot open video {path}")
        fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
        frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    finally:
        capture.release()
    if width <= 0 or height <= 0:
        raise DecodeError(f"video reports empty dimensions: {path}")
    duration = frames / fps if fps > 0 else 0.0
    return MediaProfile(
        SourceType.VIDEO,
        width=width,
        height=height,
        fps=fps,
        frame_count=frames,
        duration=duration,
        extensions=frozenset({os.path.splitext(path)[1].lower()}),
    )


@dataclass(slots=True)
class Frames:
    """A decoded frame sequence plus its timing."""

    frames: list[np.ndarray] = field(default_factory=list)
    delay_ms: int = 50
    has_alpha: bool = False
    source_type: SourceType = SourceType.UNKNOWN

    def __len__(self) -> int:
        return len(self.frames)

    def __iter__(self) -> Iterator[np.ndarray]:
        return iter(self.frames)

    @property
    def empty(self) -> bool:
        return not self.frames


def _video_frames(path: str, max_frames: int) -> Frames:
    profile = _describe_video(path, "video")
    capture = cv2.VideoCapture(path)
    frames: list[np.ndarray] = []
    delays: list[int] = []
    try:
        if not capture.isOpened():
            raise DecodeError(f"cannot open video {path}")
        step = accel.sample_step(profile.frame_count, max_frames)
        index = 0
        while len(frames) < max_frames:
            ok, frame = capture.read()
            if not ok or frame is None:
                break
            if index % step == 0:
                frames.append(frame)
                delays.append(accel.delay_for_fps(profile.fps, 50))
            index += 1
    finally:
        capture.release()
    if not frames:
        raise DecodeError(f"no decodable frames in {path}")
    delay = accel.median_delay(delays, 50)
    return Frames(frames=frames, delay_ms=delay, source_type=SourceType.VIDEO)


def _image_frames(path: str, max_frames: int) -> Frames:
    frames: list[np.ndarray] = []
    delays: list[int] = []
    with _safe_open(path) as image:
        n = getattr(image, "n_frames", 1)
        for i in range(min(n, max_frames)):
            image.seek(i)
            delays.append(int(image.info.get("duration", 50)))
            rgb = image.convert("RGBA").tobytes()
            arr = np.frombuffer(rgb, dtype=np.uint8).reshape(image.height, image.width, 4)
            frames.append(cv2.cvtColor(arr, cv2.COLOR_RGBA2BGRA))
    if not frames:
        raise DecodeError(f"image has no decodable frames: {path}")
    return Frames(
        frames=frames,
        delay_ms=accel.median_delay(delays, 50),
        has_alpha=True,
        source_type=SourceType.ANIMATED_IMAGE if len(frames) > 1 else SourceType.STATIC_IMAGE,
    )


def _json_frames(path: str) -> Frames:
    extracted = extract_first_image(path)
    if extracted is None:
        raise DecodeError(f"no base64 image found inside {path}")
    image = Image.open(io.BytesIO(extracted.data))
    image.load()
    arr = np.array(image.convert("RGBA"))
    frame = cv2.cvtColor(arr, cv2.COLOR_RGBA2BGRA)
    return Frames(frames=[frame], delay_ms=50, has_alpha=True, source_type=SourceType.JSON)


def decode_frames(path: str, max_frames: int = 60) -> Frames:
    """Decode at most ``max_frames`` frames with the right strategy for the source."""
    if max_frames < 1:
        raise DecodeError("max_frames must be positive")
    profile = describe(path)
    if profile.source_type is SourceType.VIDEO:
        return _video_frames(path, max_frames)
    if profile.source_type is SourceType.JSON:
        return _json_frames(path)
    if profile.source_type is SourceType.VECTOR:
        raise DecodeError("SVG sources need rasterisation before frame extraction")
    return _image_frames(path, max_frames)
