import os

import pytest

from animalens.domain import DecodeError, ExportSettings
from animalens.engine import convert_file


def test_convert_all_targets(tiny_video, tmp_path):
    settings = ExportSettings(frame_size=32, max_frames=5)
    for target in (
        "tgs",
        "lottie",
        "spritesheet",
        "css",
        "react",
        "webp",
        "json_base64",
        "gif",
        "apng",
        "mp4",
    ):
        result = convert_file(tiny_video, settings, output_dir=str(tmp_path / target), target=target)
        assert result.ok, f"{target} produced nothing"
        assert all(os.path.exists(p) for p in result.outputs)


def test_alpha_preserved_in_webp(tiny_png, tmp_path):
    from PIL import Image

    result = convert_file(tiny_png, ExportSettings(frame_size=32), output_dir=str(tmp_path), target="webp")
    assert result.ok
    with Image.open(result.outputs[0]) as img:
        assert "A" in img.getbands()


def test_unknown_target_raises(tiny_video, tmp_path):
    from animalens.domain import UnsupportedFormatError

    with pytest.raises(UnsupportedFormatError):
        convert_file(tiny_video, ExportSettings(), output_dir=str(tmp_path), target="bogus")


def test_missing_source_raises(tmp_path):
    with pytest.raises(DecodeError):
        convert_file(str(tmp_path / "missing.mp4"), ExportSettings(), output_dir=str(tmp_path), target="gif")
