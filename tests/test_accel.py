import os

import pytest

from animalens import accel


def test_backend_is_reported():
    info = accel.engine_info()
    assert info["backend"] in {"rust+rayon", "python"}
    assert isinstance(info["native"], bool)


def test_optimal_grid_matches_reference_for_common_cases():
    for count in (1, 2, 5, 12, 24, 30):
        native = accel.optimal_grid(count, 64, 64)
        reference = accel._py_optimal_grid(count, 64, 64)
        assert native == reference


def test_optimal_grid_no_empty_cells():
    columns, rows = accel.optimal_grid(12, 64, 64)
    assert columns * rows == 12


def test_pack_offsets_cover_all_frames():
    offsets = accel.pack_offsets(4, 3, 12, 64, 64)
    assert len(offsets) == 12
    assert offsets[5] == (64, 64)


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


@pytest.mark.skipif(os.environ.get("ANIMALENS_REQUIRE_NATIVE") != "1", reason="native build optional")
def test_native_available_when_required():
    assert accel.USING_NATIVE
