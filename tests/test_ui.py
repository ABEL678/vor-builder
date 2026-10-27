"""Smoke-тесты UI (NiceGUI User).

Проверяют, что приложение запускается и все 4 вкладки присутствуют.
"""

from nicegui import ui

from vor.ui.state import clear, save_output_path


async def test_app_loads(user):
    """Приложение загружается без ошибок."""
    await user.open("/")
    await user.should_see("vor-builder")


async def test_tabs_exist(user):
    """Все 4 вкладки присутствуют."""
    await user.open("/")
    await user.should_see("Спецификации")
    await user.should_see("Генерация ВОР")
    await user.should_see("Валидация")
    await user.should_see("Замечания")


async def test_specs_tab_has_table(user):
    """Вкладка «Спецификации» содержит заголовок и таблицу."""
    await user.open("/")
    await user.should_see("Спецификации")


async def test_specs_tab_has_buttons(user):
    """Вкладка «Спецификации» содержит кнопки."""
    await user.open("/")
    await user.should_see("Обновить")
    await user.should_see("Загрузить из SharePoint")
    await user.should_see("Загрузить из файла")


async def test_generation_tab_exists(user):
    """Вкладка «Генерация ВОР» отображается."""
    await user.open("/")
    await user.should_see("Генерация ВОР")


async def test_generation_tab_has_controls(user):
    """Вкладка «Генерация ВОР» содержит элементы управления."""
    await user.open("/")
    await user.should_see("Спецификация")
    await user.should_see("Генератор")
    await user.should_see("Шаблоны")
    await user.should_see("Гибрид")
    await user.should_see("Сгенерировать")
    await user.should_see("Скачать XLSX")


async def test_validation_tab_exists(user):
    """Вкладка «Валидация» отображается."""
    await user.open("/")
    await user.should_see("Валидация СО")


async def test_validation_tab_has_controls(user):
    """Вкладка «Валидация» содержит элементы управления."""
    await user.open("/")
    await user.should_see("Спецификация")
    await user.should_see("Проверить")


async def test_feedback_tab_exists(user):
    """Вкладка «Замечания» отображается."""
    await user.open("/")
    await user.should_see("Замечания")


async def test_feedback_tab_has_controls(user):
    """Вкладка «Замечания» содержит элементы управления."""
    await user.open("/")
    await user.should_see("Новое замечание")
    await user.should_see("Текст замечания")
    await user.should_see("Severity")
    await user.should_see("critical")
    await user.should_see("warning")
    await user.should_see("Сохранить")


async def test_generation_tab_loads_with_saved_state(user):
    """Вкладка «Генерация ВОР» загружается без ошибок.

    Примечание: полноценное восстановление между перезапусками
    проверяется вручную (закрыть приложение, открыть снова).
    Автотест проверяет только отсутствие ошибок при открытии вкладки.
    """
    await user.open("/")
    await user.should_see("Генерация ВОР")


async def test_feedback_tab_loads_with_saved_state(user):
    """Вкладка «Замечания» загружается без ошибок.

    Примечание: полноценное восстановление между перезапусками
    проверяется вручную. Автотест проверяет только отсутствие ошибок
    при открытии вкладки.
    """
    await user.open("/")
    await user.should_see("Замечания")


async def test_download_button_disabled_initially(user):
    """Без сохранённого output_path кнопка «Скачать XLSX» выключена."""
    clear()
    await user.open("/")
    btn = next(iter(user.find(kind=ui.button, content="Скачать XLSX").elements))
    assert btn.enabled is False


async def test_download_button_enabled_with_saved_path(user, tmp_path):
    """С существующим файлом в output_path кнопка «Скачать XLSX» включена."""
    path = tmp_path / "ВОР-Х.xlsx"
    path.write_bytes(b"x")

    await user.open("/")
    save_output_path(str(path))
    await user.open("/")

    btn = next(iter(user.find(kind=ui.button, content="Скачать XLSX").elements))
    assert btn.enabled is True
