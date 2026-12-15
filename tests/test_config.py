from animalens.config import SettingsStore


def test_save_and_load_roundtrip(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    store.save({"frame_size": 128, "quality": "minimal"})
    assert store.load() == {"frame_size": 128, "quality": "minimal"}


def test_load_missing_returns_empty(tmp_path):
    assert SettingsStore(tmp_path / "none.json").load() == {}


def test_load_corrupt_returns_empty(tmp_path):
    path = tmp_path / "broken.json"
    path.write_text("{not json", encoding="utf-8")
    assert SettingsStore(path).load() == {}


def test_save_is_atomic_no_tmp(tmp_path):
    store = SettingsStore(tmp_path / "s.json")
    store.save({"a": 1})
    assert not (tmp_path / "s.json.tmp").exists()


def test_save_is_unicode_safe(tmp_path):
    store = SettingsStore(tmp_path / "s.json")
    store.save({"name": "анимация"})
    assert store.load()["name"] == "анимация"
