from animalens.i18n import LANGUAGES, Translator, all_strings, tr


def test_default_is_russian():
    assert tr("menu.add_files") == "Добавить файлы"


def test_switch_language():
    t = Translator("en")
    assert t("menu.add_files") == "Add files"
    t.set_language("ru")
    assert t("menu.add_files") == "Добавить файлы"


def test_unknown_language_falls_back():
    t = Translator("fr")
    assert t.language == "ru"


def test_unknown_key_returns_key():
    assert tr("does.not.exist") == "does.not.exist"


def test_formatting():
    t = Translator("en")
    assert t("status.added", count=5) == "Added files: 5"


def test_missing_format_placeholders_are_safe():
    assert "{seconds" in tr("status.done")


def test_every_key_has_both_languages():
    for key, values in all_strings().items():
        assert set(values) == set(LANGUAGES), key


def test_has_key():
    assert Translator.has("menu.clear")
    assert not Translator.has("nope")


def test_placeholders_match_between_languages():
    import re

    for key, values in all_strings().items():
        ru = set(re.findall(r"\{(\w+)", values["ru"]))
        en = set(re.findall(r"\{(\w+)", values["en"]))
        assert ru == en, key
