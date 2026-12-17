"""Output writers for every supported target."""

from __future__ import annotations

import os

import cv2
import numpy as np
from PIL import Image

from ..domain import DecodeError, ExportError


def _to_pil_rgba(frame: np.ndarray) -> Image.Image:
    """Convert a BGR/BGRA/grey numpy frame into a PIL RGBA image."""
    if frame.ndim == 2:
        frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGRA)
    elif frame.shape[2] == 3:
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2BGRA)
    elif frame.shape[2] != 4:
        raise DecodeError(f"unsupported channel count: {frame.shape[2]}")
    rgba = cv2.cvtColor(frame, cv2.COLOR_BGRA2RGBA)
    return Image.fromarray(rgba, "RGBA")


def _ensure_parent(path: str) -> str:
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    return path


def save_gif(frames: list[np.ndarray], path: str, delay_ms: int) -> str:
    if not frames:
        raise ExportError("cannot write an empty GIF")
    images = [_to_pil_rgba(frame).convert("P", palette=Image.Palette.ADAPTIVE, colors=255) for frame in frames]
    _ensure_parent(path)
    images[0].save(
        path,
        save_all=True,
        append_images=images[1:],
        duration=delay_ms,
        loop=0,
        disposal=2,
        optimize=True,
    )
    return path


def save_apng(frames: list[np.ndarray], path: str, delay_ms: int) -> str:
    if not frames:
        raise ExportError("cannot write an empty APNG")
    images = [_to_pil_rgba(frame) for frame in frames]
    _ensure_parent(path)
    images[0].save(
        path,
        format="PNG",
        save_all=True,
        append_images=images[1:],
        duration=delay_ms,
        loop=0,
        optimize=True,
    )
    return path


def save_webp(frames: list[np.ndarray], path: str, delay_ms: int, quality: int = 80) -> str:
    if not frames:
        raise ExportError("cannot write an empty WebP")
    images = [_to_pil_rgba(frame) for frame in frames]
    _ensure_parent(path)
    images[0].save(
        path,
        format="WEBP",
        save_all=True,
        append_images=images[1:],
        duration=delay_ms,
        loop=0,
        quality=quality,
        method=6,
    )
    return path


def save_video(frames: list[np.ndarray], path: str, fps: float, audio_from: str | None = None) -> str:
    if not frames:
        raise ExportError("cannot write an empty video")
    height, width = frames[0].shape[:2]
    _ensure_parent(path)
    writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
    if not writer.isOpened():
        raise ExportError(f"OpenCV lacks an MP4 encoder for {path}")
    try:
        for frame in frames:
            if frame.ndim == 3 and frame.shape[2] == 4:
                frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
            writer.write(frame)
    finally:
        writer.release()
    if audio_from:
        _copy_audio(audio_from, path)
    return path


def _copy_audio(source: str, target: str) -> None:
    """Best-effort remux of ``source`` audio into ``target`` when ffmpeg exists."""
    try:
        import imageio_ffmpeg
    except ImportError:
        return
    import subprocess

    temporary = target + ".mux.mp4"
    try:
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        subprocess.run(  # noqa: S603 - fixed binary, validated paths
            [ffmpeg, "-y", "-i", target, "-i", source, "-c:v", "copy", "-c:a", "aac", "-shortest", temporary],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=600,
        )
        os.replace(temporary, target)
    except Exception:  # noqa: BLE001 - audio is optional
        if os.path.exists(temporary):
            os.remove(temporary)
