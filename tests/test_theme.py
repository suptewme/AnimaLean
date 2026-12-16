from animalens.ui.theme import ACCENTS, THEMES, Theme, detect_system_theme, resolve_mode


def test_theme_defaults():
    theme = Theme()
    assert theme.mode == "system"
    assert theme.accent == "blue"


def test_theme_rejects_unknown_values():
    theme = Theme(mode="neon", accent="pink")
    assert theme.mode == "system"
    assert theme.accent == "blue"


def test_accent_colour_lookup():
    assert Theme(accent="green").accent_color == ACCENTS["green"]


def test_resolve_explicit_mode():
    assert resolve_mode("light") == "light"
    assert resolve_mode("dark") == "dark"


def test_resolve_system_mode_returns_valid():
    assert resolve_mode("system") in {"light", "dark"}


def test_detect_system_theme_is_valid():
    assert detect_system_theme() in {"light", "dark"}


def test_theme_choices_are_defined():
    assert "system" in THEMES
    assert len(ACCENTS) >= 4
