import json
from pathlib import Path

import cv2
import numpy as np
import pytest

FIXTURE_DIR = Path(__file__).parent / "_fixtures"


@pytest.fixture(scope="session")
def fixture_dir(tmp_path_factory):
    directory = tmp_path_factory.mktemp("fixtures")
    return directory


@pytest.fixture(scope="session")
def tiny_video(fixture_dir):
    path = fixture_dir / "tiny.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10, (64, 64))
    assert writer.isOpened()
    for i in range(5):
        frame = np.zeros((64, 64, 3), dtype=np.uint8)
        frame[:, :, i % 3] = 220
        cv2.circle(frame, (32, 32), 8 + i * 2, (255, 255, 255), -1)
        writer.write(frame)
    writer.release()
    return str(path)


@pytest.fixture(scope="session")
def tiny_png(fixture_dir):
    from PIL import Image

    path = fixture_dir / "still.png"
    arr = np.zeros((32, 32, 4), dtype=np.uint8)
    arr[..., 0] = 200
    arr[8:24, 8:24, 3] = 255
    Image.fromarray(arr, "RGBA").save(path)
    return str(path)


@pytest.fixture(scope="session")
def tiny_json(fixture_dir):
    import base64
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGBA", (8, 8), (10, 20, 30, 255)).save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    path = fixture_dir / "payload.json"
    path.write_text(json.dumps({"frames": [{"data": f"data:image/png;base64,{encoded}"}]}), encoding="utf-8")
    return str(path)
