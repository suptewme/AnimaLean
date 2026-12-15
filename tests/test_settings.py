import math

import pytest

from animalens.domain import ExportSettings, Quality
from animalens.domain.errors import AnimaLeanError, UnsupportedFormatError
from animalens.domain.presets import PRESETS, get_preset, suggest_compression
from animalens.domain.profiles import MediaProfile, SourceType
from animalens.domain.settings import ExportSettings as S


def test_settings_rejects_out_of_range_values():
    with pytest.raises(AnimaLeanError):
        ExportSettings(frame_size=4)
    with pytest.raises(AnimaLeanError):
        ExportSettings(delay_ms=5000)


def test_settings_accepts_string_quality():
    settings = ExportSettings(quality="balanced")
    assert settings.quality is Quality.BALANCED
    assert settings.effective_palette_size == 128


def test_settings_roundtrip_dict():
    settings = ExportSettings(frame_size=256, max_frames=40, delay_ms=33, quality="high")
    restored = S.from_dict(settings.to_dict())
    assert restored == settings


def test_settings_copy_does_not_mutate():
    original = ExportSettings(frame_size=64)
    clone = original.copy(frame_size=128)
    assert original.frame_size == 64
    assert clone.frame_size == 128


def test_profile_describe():
    profile = MediaProfile(SourceType.VIDEO, width=1920, height=1080, fps=30, frame_count=90, duration=3.0)
    assert "1920×1080" in profile.describe()
    assert "30 fps" in profile.describe()
    assert not profile.is_still


def test_presets_fit_preserves_aspect():
    preset = get_preset("telegram_tgs")
    assert preset.fit(1920, 1080) == (512, 288)
    assert preset.fit(64, 64) == (64, 64)


def test_preset_validation_messages():
    preset = get_preset("telegram_tgs")
    ok, reason = preset.validate_bytes(1024)
    assert ok and reason == ""
    ok, reason = preset.validate_bytes(200_000)
    assert not ok and "exceed" in reason


def test_preset_suggest_compression_shrinks():
    preset = get_preset("telegram_tgs")
    suggestion = suggest_compression(preset, size_bytes=500_000)
    assert suggestion.frame_size <= preset.settings.frame_size


def test_unknown_preset_raises():
    with pytest.raises(AnimaLeanError):
        get_preset("nope")


def test_unsupported_format_error_message():
    err = UnsupportedFormatError("gif", ("needs animation",))
    assert "gif" in str(err)
    assert "needs animation" in str(err)


def test_comfortable_grid_math_is_square():
    from animalens.domain.spritesheet import optimal_grid

    layout = optimal_grid(16, 64, 64)
    assert layout.empty_cells == 0
    assert math.isclose(layout.aspect_ratio, 1.0)


def test_preset_registry_contains_main_platforms():
    assert {"telegram_tgs", "discord_emoji", "whatsapp_sticker"} <= set(PRESETS)
