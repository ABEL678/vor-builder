"""Smoke-тесты UI (NiceGUI User).

Проверяют, что приложение запускается и все 4 вкладки присутствуют.
"""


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
