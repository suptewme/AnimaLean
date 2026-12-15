import gzip
import json

import pytest

from animalens.domain.errors import AnimaLeanError
from animalens.domain.presets import PRESETS, StickerCheck, get_preset, suggest_compression, validate_tgs


def _write_tgs(path, width=512, height=512, layers=1):
    doc = {"v": "5.7.4", "w": width, "h": height, "fr": 20, "layers": [{"ty": 2}] * layers, "assets": []}
    raw = json.dumps(doc).encode("utf-8")
    path.write_bytes(gzip.compress(raw, compresslevel=9))
    return path


def test_valid_tgs_passes(tmp_path):
    path = _write_tgs(tmp_path / "ok.tgs")
    result = validate_tgs(str(path))
    assert isinstance(result, StickerCheck)
    assert result.ok
    assert result.width == 512 and result.height == 512


def test_tgs_too_large_canvas(tmp_path):
    path = _write_tgs(tmp_path / "big.tgs", width=1024, height=1024)
    result = validate_tgs(str(path))
    assert not result.ok
    assert any("canvas" in reason for reason in result.reasons)


def test_tgs_missing_file(tmp_path):
    result = validate_tgs(str(tmp_path / "none.tgs"))
    assert not result.ok
    assert result.reasons


def test_suggest_compression_never_grows():
    preset = get_preset("telegram_tgs")
    oversized = 10_000_000
    suggestion = suggest_compression(preset, oversized)
    assert suggestion.frame_size <= preset.settings.frame_size


def test_all_presets_have_consistent_limits():
    for preset in PRESETS.values():
        assert preset.max_bytes > 0
        assert preset.max_width > 0 and preset.max_height > 0
        assert preset.target_format


def test_preset_fit_handles_landscape_and_portrait():
    preset = get_preset("discord_emoji")
    w, h = preset.fit(512, 256)
    assert w == 128 and h == 64
    w, h = preset.fit(256, 512)
    assert w == 64 and h == 128


def test_unknown_preset_raises_again():
    with pytest.raises(AnimaLeanError):
        get_preset("missing")
