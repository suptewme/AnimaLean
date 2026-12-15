"""Smart sprite-sheet layout and deterministic frame shuffling."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GridLayout:
    """A (columns, rows) arrangement for ``frame_count`` cells."""

    columns: int
    rows: int
    frame_count: int
    frame_width: int
    frame_height: int

    @property
    def empty_cells(self) -> int:
        return self.columns * self.rows - self.frame_count

    @property
    def sheet_size(self) -> tuple[int, int]:
        return self.columns * self.frame_width, self.rows * self.frame_height

    @property
    def aspect_ratio(self) -> float:
        w, h = self.sheet_size
        return w / h if h else 0.0

    def offsets(self) -> list[tuple[int, int]]:
        return [
            ((i % self.columns) * self.frame_width, (i // self.columns) * self.frame_height)
            for i in range(self.frame_count)
        ]


def _score(layout: GridLayout) -> tuple[int, float]:
    # Prefer the fewest empty cells, then the most square aspect ratio.
    return layout.empty_cells, abs(math.log(layout.aspect_ratio))


def optimal_grid(
    frame_count: int,
    frame_width: int = 1,
    frame_height: int = 1,
    *,
    max_columns: int = 64,
) -> GridLayout:
    """Return the ``(cols, rows)`` pair minimising empty cells and aspect skew.

    The search is exhaustive over ``cols`` in ``1..min(frame_count, max_columns)``
    which is cheap even for a few hundred frames and removes the classic
    "square-root only" bias that leaves whole rows empty.
    """
    if frame_count <= 0:
        raise ValueError("frame_count must be positive")
    if frame_width <= 0 or frame_height <= 0:
        raise ValueError("frame dimensions must be positive")

    best: GridLayout | None = None
    for cols in range(1, min(frame_count, max_columns) + 1):
        rows = math.ceil(frame_count / cols)
        candidate = GridLayout(cols, rows, frame_count, frame_width, frame_height)
        if best is None or _score(candidate) < _score(best):
            best = candidate
    assert best is not None
    return best


def validate_grid(
    columns: int,
    rows: int,
    frame_count: int,
    frame_width: int,
    frame_height: int,
) -> GridLayout:
    if columns < 1 or rows < 1:
        raise ValueError("columns and rows must be positive")
    if columns * rows < frame_count:
        raise ValueError("grid is too small for the requested frame count")
    return GridLayout(columns, rows, frame_count, frame_width, frame_height)


def shuffle_order(frame_count: int, seed: int | None = None) -> list[int]:
    """Deterministic permutation keyed by ``seed``; ``None`` gives a random one."""
    order = list(range(frame_count))
    if seed is None:
        random.shuffle(order)
    else:
        random.Random(seed).shuffle(order)
    return order
