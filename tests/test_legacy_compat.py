"""Regression harness for the legacy single-file modules.

The old ``utils.py`` / ``formats.py`` surface must keep working while the new
package is adopted, so a handful of pure helpers are pinned here.
"""

from __future__ import annotations

import importlib

import pytest


@pytest.mark.parametrize("module", ["utils", "formats"])
def test_legacy_modules_import(module):
    importlib.import_module(module)


def test_legacy_formats_css_contains_keyframes():
    from formats import build_css_animation

    css = build_css_animation([None] * 4, 2, 2, 32, 32, 200)
    assert "@keyframes" in css


def test_legacy_lottie_layers_match_frames():
    from formats import build_lottie_json

    doc = build_lottie_json(["a", "b"], 32, 32, 20)
    assert len(doc["layers"]) == 2
    assert len(doc["assets"]) == 2
    assert doc["fr"] == 20


def test_legacy_sprite_json_shape():
    from formats import build_sprite_json

    doc = build_sprite_json([1, 2, 3], 2, 2, 16, 16, 50)
    assert doc["columns"] == 2 and doc["rows"] == 2
    assert doc["frames"][2] == {"x": 0, "y": 16}
