import pytest

from animalens.domain.profiles import MediaProfile, SourceType
from animalens.domain.spritesheet import optimal_grid, shuffle_order, validate_grid


def test_empty_cells_minimised():
    for n in (1, 5, 7, 12, 24, 30, 100):
        grid = optimal_grid(n, 10, 10)
        assert grid.empty_cells == 0
        assert grid.columns * grid.rows == n


def test_wide_frames_favour_landscape():
    square = optimal_grid(8, 32, 32)
    wide = optimal_grid(8, 64, 32)
    assert abs(wide.aspect_ratio - 1.0) <= abs(square.aspect_ratio - 1.0)


def test_offsets_cover_every_frame():
    grid = optimal_grid(6, 32, 32)
    assert len(grid.offsets()) == 6
    assert grid.sheet_size == (grid.columns * 32, grid.rows * 32)


def test_validate_grid_rejects_tiny():
    with pytest.raises(ValueError):
        validate_grid(1, 1, 4, 32, 32)


def test_validate_grid_ok():
    grid = validate_grid(3, 2, 5, 16, 16)
    assert grid.empty_cells == 1


def test_shuffle_is_deterministic_with_seed():
    first = shuffle_order(20, seed=7)
    second = shuffle_order(20, seed=7)
    assert first == second
    assert sorted(first) == list(range(20))


def test_shuffle_differs_without_seed_usually():
    a = shuffle_order(50, seed=1)
    b = shuffle_order(50, seed=2)
    assert a != b


def test_zero_frames_rejected():
    with pytest.raises(ValueError):
        optimal_grid(0)


def test_media_profile_flags():
    vector = MediaProfile(SourceType.VECTOR, is_vector=True, is_animated=True)
    assert vector.is_image_like
    still = MediaProfile(SourceType.STATIC_IMAGE)
    assert still.is_still
