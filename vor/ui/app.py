"""Экспорт NiceGUI ui для импорта из vor.ui.app.

Позволяет другим модулям UI импортировать ui из единого места:
    from vor.ui.app import ui
"""

from nicegui import ui as _ui

__all__ = ["ui"]
ui = _ui
