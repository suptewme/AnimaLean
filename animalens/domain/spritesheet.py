"""Smart sprite-sheet layout and deterministic frame shuffling."""

from __future__ import annotations

import random
from dataclasses import dataclass

from .. import accel

MAX_COLUMNS = 64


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
        return accel.tile_offsets(self.frame_count, self.columns, self.frame_width, self.frame_height)


def optimal_grid(
    frame_count: int,
    frame_width: int = 1,
    frame_height: int = 1,
    *,
    max_columns: int = MAX_COLUMNS,
) -> GridLayout:
    """Layout with the fewest empty cells, then the squarest sheet.

    The exhaustive search runs in the kernel, so a few hundred frames cost
    nothing measurable.
    """
    columns, rows = accel.plan_grid(frame_count, frame_width, frame_height, max_columns)
    return GridLayout(columns, rows, frame_count, frame_width, frame_height)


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
