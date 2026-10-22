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
