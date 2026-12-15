from animalens.batch.dedupe import find_duplicates, hash_file
from animalens.batch.queue import QueueItem, build_output_path, maybe_add


def test_hash_is_stable(tmp_path):
    path = tmp_path / "a.bin"
    path.write_bytes(b"hello world")
    first = hash_file(str(path))
    assert len(first) == 64
    assert first == hash_file(str(path))
    path.write_bytes(b"hello world!")
    assert hash_file(str(path)) != first


def test_duplicates_detected(tmp_path):
    a = tmp_path / "one.txt"
    b = tmp_path / "two.txt"
    c = tmp_path / "other.txt"
    a.write_text("same", encoding="utf-8")
    b.write_text("same", encoding="utf-8")
    c.write_text("different", encoding="utf-8")
    groups = find_duplicates([str(a), str(b), str(c)])
    assert len(groups) == 1
    only = next(iter(groups.values()))
    assert set(only) == {str(a), str(b)}


def test_queue_rejects_duplicate_paths(tmp_path):
    items = []
    assert maybe_add(items, QueueItem(str(tmp_path / "x.png")))
    assert not maybe_add(items, QueueItem(str(tmp_path / "x.png")))


def test_build_output_path_strips_traversal(tmp_path):
    item = QueueItem("input.mp4", relative_subdir="../../etc")
    result = build_output_path(item, str(tmp_path))
    assert str(tmp_path) in result
    assert ".." not in result
