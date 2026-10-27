"""Вкладка «Генерация ВОР» для NiceGUI-приложения.

Позволяет выбрать спецификацию из БД, выбрать тип генератора
и запустить генерацию ВОР через pipeline.

Этап: 2.3
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from nicegui import ui

from vor.config import PROJECT_ROOT
from vor.db import Database
from vor.models import WorkItem
from vor.pipeline import generate_vor
from vor.ui.state import (
    get_generator_type,
    get_output_path,
    get_selected_spec,
    is_restoring,
    safe_set,
    save_generator_type,
    save_output_path,
    save_selected_spec,
)

# ============================================
# ОБРАБОТЧИКИ on_change (вынесены для замыканий)
# ============================================


def _on_spec_change(e) -> None:
    """Сохранить selected_spec при изменении ui.select.

    Args:
        e: Событие изменения значения select.
    """
    if is_restoring():
        return
    if e.value is not None:
        save_selected_spec(int(e.value))


def _on_generator_change(e) -> None:
    """Сохранить generator_type при изменении ui.radio.

    Args:
        e: Событие изменения radio.
    """
    if is_restoring():
        return
    if e.value is not None:
        save_generator_type(_map_radio_to_generator(e.value))


# ============================================
# КОЛОНКИ ТАБЛИЦЫ РЕЗУЛЬТАТОВ
# ============================================

RESULT_COLUMNS: list[dict[str, Any]] = [
    {"name": "index", "label": "№", "field": "index", "sortable": True},
    {"name": "work_name", "label": "Наименование", "field": "work_name"},
    {"name": "unit", "label": "Ед.", "field": "unit"},
    {"name": "quantity", "label": "Кол-во", "field": "quantity"},
    {"name": "source_ids", "label": "Источник", "field": "source_row_ids"},
]


# ============================================
# МОДУЛЬНЫЕ ПЕРЕМЕННЫЕ (для доступа из async-функций)
# ============================================

_result_table: ui.table | None = None
_status_label: ui.label | None = None
_download_button: ui.button | None = None
_progress_bar: ui.linear_progress | None = None
_progress_label: ui.label | None = None


# ============================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================


def _map_radio_to_generator(radio_value: str) -> str:
    """Преобразовать значение radio в тип генератора.

    Args:
        radio_value: Значение radio ("Шаблоны" | "Гибрид").

    Returns:
        Тип генератора ("template" | "hybrid").
    """
    if radio_value == "Шаблоны":
        return "template"
    return "hybrid"


def _specs_to_select_options(specs: list[dict[str, Any]]) -> dict[str, str]:
    """Преобразовать спецификации в опции для ui.select.

    Args:
        specs: Список спецификаций из db.list_specifications().

    Returns:
        Словарь {spec_id: "spec_code (revision, discipline)"}.
    """
    options: dict[str, str] = {}
    for spec in specs:
        label = f"{spec['spec_code']} ({spec['revision']}, {spec['discipline']})"
        options[str(spec["id"])] = label
    return options


def _work_items_to_rows(items: list[WorkItem]) -> list[dict[str, Any]]:
    """Преобразовать WorkItem в строки таблицы.

    Args:
        items: Список WorkItem из pipeline.

    Returns:
        Список словарей для ui.table.
    """
    rows: list[dict[str, Any]] = []
    for i, item in enumerate(items):
        rows.append(
            {
                "index": i + 1,
                "work_name": item.work_name,
                "unit": item.unit,
                "quantity": item.quantity,
                "source_row_ids": ", ".join(str(r) for r in item.source_row_ids),
            }
        )
    return rows


def _resolve_output_path() -> Path | None:
    """Вернуть путь к существующему xlsx из state.

    Относительный путь разрешается от корня проекта, чтобы не зависеть
    от рабочего каталога процесса.

    Returns:
        Path к существующему файлу или None.
    """
    raw = get_output_path()
    if not raw:
        return None
    path = Path(raw)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path if path.is_file() else None


def _on_download() -> None:
    """Скачать сгенерированный xlsx через браузер."""
    path = _resolve_output_path()
    if path is None:
        ui.notify("Сначала сгенерируйте ВОР", type="warning")
        return
    ui.download(str(path), filename=path.name)


# ============================================
# ПУБЛИЧНЫЙ ИНТЕРФЕЙС
# ============================================


def create_generation_tab() -> None:
    """Создать элементы вкладки «Генерация ВОР».

    Создаёт заголовок, выбор спецификации, выбор генератора,
    кнопку генерации, таблицу результатов и кнопку скачивания
    внутри текущего ui.tab_panel.

    Восстанавливает selected_spec и generator_type из state.
    Кнопка «Скачать XLSX» активна, если в state есть существующий файл.
    """
    global _result_table, _status_label, _download_button
    global _progress_bar, _progress_label

    # Заголовок
    ui.label("Генерация ВОР").classes("text-h5 mt-4")

    # Выбор спецификации
    ui.label("Спецификация")
    spec_select = ui.select(
        options={},
    ).classes("w-1/2")

    # Выбор генератора
    ui.label("Генератор")
    generator_radio = ui.radio(
        options=["Шаблоны", "Гибрид"],
        value="Шаблоны",
    ).classes("w-1/2")

    # Восстановить generator_type из state
    saved_gen = get_generator_type()
    safe_set(generator_radio, "Шаблоны" if saved_gen == "template" else "Гибрид")

    # Обработчики событий
    spec_select.on_value_change(_on_spec_change)
    generator_radio.on_value_change(_on_generator_change)

    # Кнопка «Сгенерировать»
    ui.button(
        "Сгенерировать",
        on_click=lambda: _generate_vor(
            spec_select.value, _map_radio_to_generator(generator_radio.value)
        ),
    )

    # Прогресс-бар (постоянный: не удаляется вместе с карточкой)
    _progress_bar = ui.linear_progress(value=0, show_value=False).classes("w-full")
    _progress_label = ui.label("—").classes("text-caption")

    # Статус
    _status_label = ui.label()

    # Таблица результатов
    _result_table = ui.table(columns=RESULT_COLUMNS, rows=[])

    # Кнопка «Скачать XLSX»
    _download_button = ui.button("Скачать XLSX", on_click=_on_download)
    _download_button.enabled = _resolve_output_path() is not None

    # Загрузить опции при инициализации
    _refresh_spec_select(spec_select)


def _refresh_spec_select(select: ui.select) -> None:
    """Обновить опции выбора спецификации из БД.

    Восстанавливает selected_spec из state после загрузки опций.

    Args:
        select: Элемент ui.select для обновления.
    """
    with Database() as db:
        specs = db.list_specifications()

    options = _specs_to_select_options(specs)
    select.options = options
    select.update()

    # Восстановить selected_spec из state
    saved_spec = get_selected_spec()
    if saved_spec is not None and str(saved_spec) in options:
        safe_set(select, saved_spec)


async def _generate_vor(spec_id: int | None, generator_type: str) -> None:
    """Сгенерировать ВОР по выбранной спецификации.

    Вызывает pipeline.generate_vor() через asyncio.to_thread,
    чтобы не блокировать UI.

    Args:
        spec_id: ID выбранной спецификации.
        generator_type: Тип генератора ("template" | "hybrid").
    """
    global _result_table, _status_label
    global _progress_bar, _progress_label

    if spec_id is None:
        ui.notify("Выберите спецификацию", type="warning")
        return

    # Получить данные спецификации
    with Database() as db:
        spec = db.get_specification(spec_id)

    if spec is None:
        ui.notify(f"Спецификация ID={spec_id} не найдена", type="negative")
        return

    if not spec.get("source_file"):
        ui.notify("СО не имеет source_file (этап 3)", type="warning")
        return

    loop = asyncio.get_running_loop()

    def _apply_progress(step: int, message: str) -> None:
        """Обновить прогресс-бар (вызывается в event loop)."""
        if _progress_bar is not None:
            _progress_bar.set_value(step / 8)
        if _progress_label is not None:
            _progress_label.set_text(f"{step}/8 — {message}")

    def _progress_cb(step: int, message: str) -> None:
        """Колбэк pipeline из worker-потока → event loop."""
        loop.call_soon_threadsafe(_apply_progress, step, message)

    # Сброс перед прогоном
    if _progress_bar is not None:
        _progress_bar.set_value(0)
    if _progress_label is not None:
        _progress_label.set_text("0/8 — Старт")

    # Показать индикатор загрузки
    with ui.card().classes("w-full mt-4") as card:
        ui.markdown("**Генерация...**").classes("text-subtitle2")
        ui.spinner()

    try:
        result = await asyncio.to_thread(
            generate_vor,
            spec_path=spec["source_file"],
            discipline=spec["discipline"],
            spec_code=spec["spec_code"],
            revision=spec["revision"],
            generator_type=generator_type,
            db_path=None,
            progress_cb=_progress_cb,
        )
    except Exception as e:
        loop.call_soon_threadsafe(_apply_progress, 0, "Ошибка")
        ui.notify(f"Ошибка: {e}", type="negative")
        return
    finally:
        card.delete()

    # Сохранить путь к файлу и активировать скачивание
    save_output_path(result.output_path)
    if _download_button is not None:
        _download_button.enabled = True

    # Обновить таблицу результатов
    if _result_table is not None:
        rows = _work_items_to_rows(result.work_items)
        _result_table.rows = rows
        _result_table.update()

    # Показать статус
    if _status_label is not None:
        _status_label.set_text(
            f"Готово: {len(result.work_items)} позиций, "
            f"{len(result.validation_errors)} ошибок валидации"
        )
        _status_label.update()

    # Уведомление о валидации
    if result.validation_errors:
        critical = sum(1 for e in result.validation_errors if e.severity == "critical")
        warnings = sum(1 for e in result.validation_errors if e.severity == "warning")
        ui.notify(
            f"Валидация: {critical} critical, {warnings} warning",
            type="warning" if critical else "info",
        )
    else:
        ui.notify("ВОР успешно сгенерирована", type="positive")
