from animalens.media.ring import FrameRing


def test_ring_evicts_oldest():
    ring = FrameRing(capacity=3)
    for index in range(5):
        ring.put(index, index)
    assert len(ring) == 3
    assert 0 not in ring and 1 not in ring
    assert 4 in ring


def test_ring_returns_evicted_key():
    ring = FrameRing(capacity=2)
    ring.put(0, "a")
    ring.put(1, "b")
    assert ring.put(2, "c") == 0


def test_ring_update_existing_does_not_evict():
    ring = FrameRing(capacity=2)
    ring.put(0, "a")
    ring.put(1, "b")
    assert ring.put(0, "a2") is None
    assert len(ring) == 2


def test_ring_get_is_lru_touch():
    ring = FrameRing(capacity=2)
    ring.put(0, "a")
    ring.put(1, "b")
    ring.get(0)
    assert ring.put(2, "c") == 1


def test_ring_rejects_bad_capacity():
    import pytest

    with pytest.raises(ValueError):
        FrameRing(capacity=0)
