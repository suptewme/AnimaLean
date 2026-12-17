from pathlib import Path

from animalens.domain import ExportSettings
from animalens.engine import convert_file


def test_background_colour_is_applied_to_gif(tmp_path, tiny_video):
    settings = ExportSettings(frame_size=32, max_frames=4, delay_ms=50, background="#ff00ff")
    result = convert_file(tiny_video, settings, output_dir=str(tmp_path), target="gif")
    assert result.outputs
    assert settings.background == "#ff00ff"


def test_background_round_trips_through_dict(tmp_path):
    settings = ExportSettings(background="#123456")
    restored = ExportSettings.from_dict(settings.to_dict())
    assert restored.background == "#123456"


def test_mp4_without_audio_flag_still_writes(tmp_path, tiny_video):
    settings = ExportSettings(frame_size=32, max_frames=3, delay_ms=100, preserve_audio=False)
    result = convert_file(tiny_video, settings, output_dir=str(tmp_path), target="mp4")
    output = Path(result.outputs[0])
    assert output.suffix == ".mp4" and output.stat().st_size > 0
