#!/usr/bin/env python3
"""Точка входа vor-builder (NiceGUI).

Запуск:
    python app.py

NiceGUI откроет браузер на http://localhost:8080.
"""

from loguru import logger
from nicegui import app

from vor.api_rest import register_api
from vor.config import settings
from vor.ui import feedback
from vor.ui.app import ui
from vor.ui.feedback import create_feedback_tab
from vor.ui.generation import create_generation_tab
from vor.ui.specs import create_specs_tab
from vor.ui.validation import create_validation_tab

# REST API-слой (интеграция с СОД): /api/v1/health, /api/v1/generations
register_api(app)


def _on_tab_change(e) -> None:
    """Обновить вкладку «Замечания» при её активации.

    Args:
        e: Событие смены вкладки (e.value — имя вкладки).
    """
    if e.value == "fb":
        feedback.refresh()


# Логировать необработанные исключения UI в loguru (stderr)
app.on_exception(lambda e: logger.exception(e))

# Файловый sink (однократно на процесс: app.py может исполняться повторно)
if not getattr(logger, "_vor_builder_file_sink", False):
    logger.add(
        settings.log_full_path,
        rotation="1 MB",
        retention=5,
        level="INFO",
    )
    logger._vor_builder_file_sink = True


@ui.page("/")
def index():
    """Главная страница с 4 вкладками-заглушками.

    Инициализирует долгоживущее состояние (app.storage.user)
    и создаёт каркас навигации.
    """
    # Инициализация storage при первом открытии
    if "selected_discipline" not in app.storage.user:
        app.storage.user["selected_discipline"] = "ВК"
    if "generator_type" not in app.storage.user:
        app.storage.user["generator_type"] = "template"

    # Верхняя панель
    with ui.header(elevated=True).style("box-shadow: 0 2px 4px rgba(0,0,0,0.1)"):
        ui.label("vor-builder").classes("text-h5")
        ui.space()
        ui.label("\U0001f7e2 Подключено").classes("text-green-500")

    # Вкладки (правильный синтаксис NiceGUI 2.x)
    with ui.tabs() as tabs:
        ui.tab("specs", label="Спецификации")
        ui.tab("val", label="Валидация СО")
        ui.tab("gen", label="Генерация ВОР")
        ui.tab("fb", label="Замечания")

    with ui.tab_panels(tabs, value=app.storage.user.pop("next_tab", "specs")):
        with ui.tab_panel("specs"):
            create_specs_tab()
        with ui.tab_panel("val"):
            create_validation_tab()
        with ui.tab_panel("gen"):
            create_generation_tab()
        with ui.tab_panel("fb"):
            create_feedback_tab()

    tabs.on_value_change(_on_tab_change)


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(
        host=settings.app_host,
        port=settings.app_port,
        title="vor-builder",
        storage_secret=settings.storage_secret,
        reload=False,
    )
