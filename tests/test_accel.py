import os

import pytest

from animalens import accel


def test_backend_is_reported():
    info = accel.engine_info()
    assert info["backend"] == "rust+rayon"
    assert info["native"] is True


def test_optimal_grid_prefers_full_grids():
    for count in (1, 2, 5, 12, 24, 30):
        columns, rows = accel.optimal_grid(count, 64, 64)
        empties = columns * rows - count
        assert empties <= (0 if count <= 64 else columns * rows)
        assert columns <= accel.MAX_COLUMNS


def test_optimal_grid_no_empty_cells():
    columns, rows = accel.optimal_grid(12, 64, 64)
    assert columns * rows == 12


def test_plan_grid_balances_wide_frames():
    columns, rows = accel.plan_grid(8, 64, 32, accel.MAX_COLUMNS)
    assert columns * rows == 8
    aspect = (columns * 64) / (rows * 32)
    assert abs(aspect - 1.0) <= abs(2.0 - 1.0)


def test_pack_offsets_cover_all_frames():
    offsets = accel.pack_offsets(3, 4, 12, 64, 64)
    assert len(offsets) == 12
    assert offsets[5] == (128, 64)


def test_tile_offsets_walk_the_grid():
    offsets = accel.tile_offsets(5, 2, 10, 20)
    assert offsets == [(0, 0), (10, 0), (0, 20), (10, 20), (0, 40)]


def test_quantise_reduces_palette():
    rgb = bytes([255, 0, 0] * 10 + [0, 255, 0] * 6 + [0, 0, 255] * 4)
    result = accel.quantise_rgb(rgb, 8)
    assert len(result.indices) == 20
    assert len(result.palette) <= 8 * 3
    assert len(result.palette) % 3 == 0


def test_quantise_rejects_bad_input():
    with pytest.raises(ValueError):
        accel.quantise_rgb(b"abcde", 8)
    with pytest.raises(ValueError):
        accel.quantise_rgb(b"abc", 1)


def test_content_hash_is_deterministic(tmp_path):
    path = tmp_path / "a.bin"
    path.write_bytes(b"payload")
    assert accel.content_hash(str(path)) == accel.content_hash(str(path))
    other = tmp_path / "b.bin"
    other.write_bytes(b"payload!")
    assert accel.content_hash(str(path)) != accel.content_hash(str(other))


def test_content_hashes_handles_missing(tmp_path):
    results = accel.content_hashes([str(tmp_path / "missing"), str(tmp_path)])
    assert results[0] is None


def test_sniffer_and_versions_come_from_kernel():
    assert accel.sniff_bytes(b"\x89PNG\r\n\x1a\n0000") == "png"
    assert accel.parse_version("v1.4.2-beta") == (1, 4, 2)
    assert accel.version_is_newer("1.10.0", "1.9.9")


def test_sizing_helpers():
    assert accel.fit_inside(2000, 1000, 512, 512) == (512, 256)
    assert accel.fit_size(100, 50, 64) == (64, 32)
    assert accel.parse_colour("#0f0") == (0, 255, 0)
    assert accel.parse_colour("nope") is None


@pytest.mark.skipif(os.environ.get("ANIMALENS_REQUIRE_NATIVE") != "1", reason="native build optional")
def test_native_available_when_required():
    assert accel.USING_NATIVE
