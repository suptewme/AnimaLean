"""Bounded frame cache for the preview player.

Holding every decoded frame of a 4K clip is what previously caused the app to
balloon and crash.  ``FrameRing`` keeps at most ``capacity`` frames and reports
evictions so callers can drop their PIL/Tk copies too.
"""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Iterator

import numpy as np


class FrameRing:
    def __init__(self, capacity: int = 48) -> None:
        if capacity < 1:
            raise ValueError("capacity must be positive")
        self._capacity = capacity
        self._frames: OrderedDict[int, np.ndarray] = OrderedDict()

    @property
    def capacity(self) -> int:
        return self._capacity

    def __len__(self) -> int:
        return len(self._frames)

    def __contains__(self, index: object) -> bool:
        return index in self._frames

    def get(self, index: int) -> np.ndarray | None:
        frame = self._frames.get(index)
        if frame is not None:
            self._frames.move_to_end(index)
        return frame

    def put(self, index: int, frame: np.ndarray) -> int | None:
        evicted: int | None = None
        if index in self._frames:
            self._frames.move_to_end(index)
            self._frames[index] = frame
            return None
        if len(self._frames) >= self._capacity:
            evicted, _ = self._frames.popitem(last=False)
        self._frames[index] = frame
        return evicted

    def clear(self) -> None:
        self._frames.clear()

    def __iter__(self) -> Iterator[tuple[int, np.ndarray]]:
        return iter(self._frames.items())
