"""Tiny translation helper with RU/EN dictionaries.

Strings live next to the code that uses them; unknown keys fall back to the
key itself and ``{placeholders}`` are formatted at call time.
"""

from __future__ import annotations

from collections.abc import Mapping

DEFAULT_LANGUAGE = "ru"
LANGUAGES = {"ru": "Русский", "en": "English"}

_STRINGS: dict[str, dict[str, str]] = {
    "app.title": {"ru": "AnimaLean — конвертер анимаций", "en": "AnimaLean — animation converter"},
    "menu.add_files": {"ru": "Добавить файлы", "en": "Add files"},
    "menu.add_folder": {"ru": "Добавить папку", "en": "Add folder"},
    "menu.clear": {"ru": "Очистить", "en": "Clear"},
    "menu.browse": {"ru": "Обзор", "en": "Browse"},
    "tab.queue": {"ru": "Очередь", "en": "Queue"},
    "tab.preview": {"ru": "Превью", "en": "Preview"},
    "tab.logs": {"ru": "Логи", "en": "Logs"},
    "tab.frames": {"ru": "Кадры", "en": "Frames"},
    "field.frame_size": {"ru": "Размер кадра", "en": "Frame size"},
    "field.frames": {"ru": "Кадров", "en": "Frames"},
    "field.delay": {"ru": "Задержка, мс", "en": "Delay, ms"},
    "field.quality": {"ru": "Качество", "en": "Quality"},
    "field.format": {"ru": "Формат", "en": "Format"},
    "field.name": {"ru": "Имя", "en": "Name"},
    "field.output": {"ru": "Папка вывода", "en": "Output folder"},
    "field.theme": {"ru": "Тема", "en": "Theme"},
    "field.language": {"ru": "Язык", "en": "Language"},
    "action.convert": {"ru": "Конвертировать", "en": "Convert"},
    "action.converting": {"ru": "Конвертация…", "en": "Converting…"},
    "action.zip": {"ru": "ZIP", "en": "ZIP"},
    "action.open_folder": {"ru": "Открыть папку", "en": "Open folder"},
    "status.ready": {"ru": "Готов", "en": "Ready"},
    "status.empty": {"ru": "Сначала добавьте файлы", "en": "Add files first"},
    "status.no_file": {"ru": "Файл не выбран", "en": "No file selected"},
    "status.done": {
        "ru": "Готово за {seconds:.1f} с · {files} файлов · {size}",
        "en": "Done in {seconds:.1f}s · {files} files · {size}",
    },
    "status.errors": {"ru": "Готово с ошибками: {count}. {first}", "en": "Done with errors: {count}. {first}"},
    "status.added": {"ru": "Добавлено файлов: {count}", "en": "Added files: {count}"},
    "status.cleared": {"ru": "Очередь очищена", "en": "Queue cleared"},
    "status.compatible": {"ru": "Формат поддерживается", "en": "Format supported"},
    "status.incompatible": {"ru": "Формат не поддерживается", "en": "Format not supported"},
    "preview.placeholder": {"ru": "Превью появится здесь", "en": "Preview will appear here"},
    "preview.failed": {"ru": "Не удалось прочитать превью", "en": "Could not read preview"},
    "log.title": {"ru": "Логи", "en": "Logs"},
    "log.copy": {"ru": "Копировать", "en": "Copy"},
    "log.clear": {"ru": "Очистить", "en": "Clear"},
    "log.started": {"ru": "AnimaLean запущен", "en": "AnimaLean started"},
    "log.backend": {"ru": "Движок: {backend}", "en": "Engine: {backend}"},
    "prop.type": {"ru": "Тип", "en": "Type"},
    "prop.resolution": {"ru": "Разрешение", "en": "Resolution"},
    "prop.frames": {"ru": "Кадры", "en": "Frames"},
    "prop.fps": {"ru": "FPS", "en": "FPS"},
    "prop.duration": {"ru": "Длительность", "en": "Duration"},
    "prop.alpha": {"ru": "Альфа", "en": "Alpha"},
    "prop.size": {"ru": "Размер", "en": "Size"},
    "prop.file": {"ru": "Файл", "en": "File"},
    "yes": {"ru": "да", "en": "yes"},
    "no": {"ru": "нет", "en": "no"},
    "about.python": {"ru": "Python", "en": "Python"},
    "about.rust": {"ru": "Rust", "en": "Rust"},
    "queue.count": {"ru": "Файлов: {count}", "en": "Files: {count}"},
    "label.preset": {"ru": "Пресет", "en": "Preset"},
    "action.reset": {"ru": "Сбросить", "en": "Reset"},
    "preset.none": {"ru": "— без пресета —", "en": "— no preset —"},
    "preset.applied": {
        "ru": "{label}: {width}×{height}, не больше {size}",
        "en": "{label}: {width}×{height}, up to {size}",
    },
    "log.settings_reset": {"ru": "Настройки сброшены", "en": "Settings reset"},
    "status.read_failed": {"ru": "Не удалось прочитать файл: {error}", "en": "Could not read the file: {error}"},
    "dialog.add_files": {"ru": "Добавить файлы", "en": "Add files"},
    "log.profile_error": {"ru": "Профиль: {error}", "en": "Profile: {error}"},
    "log.selected": {"ru": "Выбран {name}", "en": "Selected {name}"},
    "status.nothing_to_zip": {
        "ru": "Нечего упаковывать — сначала конвертируйте",
        "en": "Nothing to pack — convert first",
    },
    "status.zip_failed": {"ru": "Не удалось создать архив: {error}", "en": "Could not create the archive: {error}"},
    "status.zip_done": {"ru": "Архив создан: {size}", "en": "Archive created: {size}"},
    "status.no_output": {"ru": "Папка вывода ещё не создана", "en": "The output folder does not exist yet"},
    "field.notify": {"ru": "Звук", "en": "Sound"},
    "field.fit": {"ru": "Вписывание", "en": "Fit"},
    "field.background": {"ru": "Фон (#цвет / файл)", "en": "Background (#colour / file)"},
    "action.crop": {"ru": "Кадрировать по содержимому", "en": "Crop to content"},
    "crop.done": {
        "ru": "Рамка: {left},{top} — {right},{bottom}",
        "en": "Crop box: {left},{top} — {right},{bottom}",
    },
    "crop.nothing": {"ru": "Кадрировать нечего: прозрачный фон", "en": "Nothing to crop: transparent frame"},
    "dnd.unavailable": {
        "ru": "Перетаскивание недоступно: установите tkinterdnd2",
        "en": "Drag and drop is unavailable: install tkinterdnd2",
    },
    "dnd.ready": {"ru": "Перетаскивание файлов включено", "en": "Drag and drop is enabled"},
    "update.offline": {"ru": "Обновления: нет связи с GitHub", "en": "Updates: no connection to GitHub"},
    "update.latest": {
        "ru": "Обновления: у вас последняя версия ({version})",
        "en": "Updates: you are on the latest version ({version})",
    },
    "update.available": {"ru": "Доступна новая версия {version}", "en": "Version {version} is available"},
    "update.banner": {
        "ru": "Вышла версия {version} — открыть страницу релиза",
        "en": "Version {version} is out — open the release page",
    },
    "status.shortcuts": {
        "ru": "Ctrl+O файлы · Ctrl+Enter старт · Ctrl+S ZIP · Ctrl+Z сброс · F5 превью",
        "en": "Ctrl+O files · Ctrl+Enter start · Ctrl+S ZIP · Ctrl+Z reset · F5 preview",
    },
}


class Translator:
    def __init__(self, language: str = DEFAULT_LANGUAGE) -> None:
        self._language = language if language in LANGUAGES else DEFAULT_LANGUAGE

    @property
    def language(self) -> str:
        return self._language

    def set_language(self, language: str) -> None:
        if language in LANGUAGES:
            self._language = language

    def __call__(self, key: str, **kwargs: object) -> str:
        entry = _STRINGS.get(key)
        template = entry.get(self._language) if entry else key
        if not template:
            template = key
        if kwargs:
            try:
                return template.format(**kwargs)
            except (KeyError, ValueError, IndexError):
                return template
        return template

    @staticmethod
    def has(key: str) -> bool:
        return key in _STRINGS

    def missing_keys(self) -> list[str]:
        return [key for key, values in _STRINGS.items() if len(values) != len(LANGUAGES)]


_default = Translator()


def tr(key: str, **kwargs: object) -> str:
    return _default(key, **kwargs)


def translator() -> Translator:
    return _default


def all_strings() -> Mapping[str, dict[str, str]]:
    return _STRINGS
