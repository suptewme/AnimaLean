"""Code generators for the sprite-sheet engine targets."""

from __future__ import annotations

import pytest

from animalens.formats import (
    AnimationMeta,
    build_angular,
    build_css,
    build_godot,
    build_html,
    build_react,
    build_svelte,
    build_unity,
    build_vue,
)


def _meta() -> AnimationMeta:
    return AnimationMeta(name="wave", frame_count=8, width=64, height=64, delay_ms=40, columns=4, rows=2)


@pytest.mark.parametrize(
    "builder",
    [build_html, build_vue, build_svelte, build_react],
)
def test_web_builders_use_columns_and_frames(builder):
    code = builder(_meta(), "wave_sprite.png")
    assert "wave_sprite.png" in code
    assert "8" in code


def test_html_is_a_full_document():
    page = build_html(_meta())
    assert page.startswith("<!doctype html>")
    assert "steps(8)" in page
    assert "background-size: 256px 128px" in page


def test_css_keeps_its_class_name():
    assert ".wave-sprite" in build_css(_meta())


def test_angular_component_declares_selector():
    code = build_angular(_meta())
    assert "app-sprite-animation" in code
    assert "clearInterval" in code


def test_godot_script_has_ready_hook():
    code = build_godot(_meta())
    assert "extends Sprite2D" in code
    assert "func _ready()" in code
    assert "hframes = COLUMNS" in code
    assert "0.0400" in code


def test_unity_script_slices_the_sheet():
    code = build_unity(_meta())
    assert "MonoBehaviour" in code
    assert "Sprite.Create" in code
    assert "frameHeight" in code


def test_unity_class_name_is_capitalised():
    code = build_unity(AnimationMeta(name="loop", frame_count=2, width=8, height=8, delay_ms=100, columns=2, rows=1))
    assert "class LoopAnimator" in code
