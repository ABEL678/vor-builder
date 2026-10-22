"""Конфигурация pytest.

Подключает плагин nicegui.testing.user_plugin для доступа к User fixture.
"""

pytest_plugins = ["nicegui.testing.user_plugin"]
