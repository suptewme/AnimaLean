import base64
import json

from animalens import accel
from animalens.media.base64_extract import extract_images
from animalens.media.sniff import sniff

PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32).decode("ascii")


def test_sniff_png():
    assert sniff(b"\x89PNG\r\n\x1a\n0000").kind == "png"


def test_sniff_jpeg():
    assert sniff(b"\xff\xd8\xff\xe0....").kind == "jpeg"


def test_sniff_short_input():
    assert sniff(b"ab").kind == "truncated"


def test_sniff_webp():
    assert sniff(b"RIFF\x00\x00\x00\x00WEBPVP8 ").kind == "webp"


def test_sniff_json():
    assert sniff(b'{   "a": 1').kind == "json"


def test_extract_data_uri_and_raw(tmp_path):
    doc = {
        "embedded": f"data:image/png;base64,{PNG}",
        "raw": PNG,
    }
    path = tmp_path / "doc.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    images = extract_images(str(path))
    assert images
    assert all(img.kind == "png" for img in images)


def test_extract_ignores_garbage(tmp_path):
    path = tmp_path / "empty.json"
    path.write_text("{}", encoding="utf-8")
    assert extract_images(str(path)) == []


def test_extract_first_image_from_lottie(tmp_path):
    doc = {"assets": [{"p": f"data:image/png;base64,{PNG}"}]}
    path = tmp_path / "lottie.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    found = accel.extract_first_base64_image(path.read_bytes())
    assert found is not None and found[0] == "png"


def test_extract_missing_file(tmp_path):
    assert extract_images(str(tmp_path / "nope.json")) == []
