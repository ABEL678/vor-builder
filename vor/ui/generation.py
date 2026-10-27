"""Вкладка «Генерация ВОР» для NiceGUI-приложения.

Позволяет выбрать спецификацию из БД, выбрать тип генератора
и запустить генерацию ВОР через pipeline.

Этап: 2.3
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from loguru import logger
from nicegui import ui

from vor.config import PROJECT_ROOT, settings
from vor.db import Database
from vor.excel_builder import build_vor
from vor.models import WorkItem
from vor.pipeline import generate_vor
from vor.ui.state import (
    get_last_spec_id,
    get_last_vor_id,
    get_output_path,
    get_selected_spec,
    get_work_items,
    is_restoring,
    safe_set,
    save_last_spec_id,
    save_last_vor_id,
    save_output_path,
    save_selected_spec,
    save_work_items,
)

# ============================================
# ОБРАБОТЧИКИ on_change (вынесены для замыканий)
# ============================================


def _on_spec_change(e) -> None:
    """Сохранить selected_spec при изменении ui.select.

    Args:
        e: Событие изменения select.
    """
    if is_restoring():
        return
    if e.value is not None:
        save_selected_spec(int(e.value))


# ============================================
# КОЛОНКИ ТАБЛИЦЫ РЕЗУЛЬТАТОВ
# ============================================

AGGRID_COLUMN_DEFS: list[dict[str, Any]] = [
    {
        "field": "index",
        "headerName": "№",
        "editable": False,
        "width": 60,
        "minWidth": 60,
        "sortable": False,
        "filter": False,
    },
    {
        "field": "system",
        "headerName": "Система",
        "editable": False,
        "width": 120,
        "minWidth": 100,
        "sortable": True,
        "filter": True,
    },
    {
        "field": "work_name",
        "headerName": "Наименование",
        "editable": True,
        "flex": 1,
        "minWidth": 360,
        "sortable": True,
        "filter": True,
    },
    {
        "field": "unit",
        "headerName": "Ед.",
        "editable": True,
        "width": 80,
        "minWidth": 80,
        "sortable": True,
        "filter": True,
    },
    {
        "field": "quantity",
        "headerName": "Кол-во",
        "editable": True,
        "cellDataType": "number",
        "width": 100,
        "minWidth": 100,
        "sortable": True,
        "filter": "agNumberColumnFilter",
    },
    {
        "field": "source_row_ids",
        "headerName": "Стр. СО",
        "editable": False,
        "width": 100,
        "minWidth": 90,
        "sortable": False,
        "filter": False,
    },
    {
        "field": "block",
        "headerName": "Блок",
        "editable": False,
        "width": 180,
        "minWidth": 140,
        "sortable": True,
        "filter": True,
    },
]


# ============================================
# МОДУЛЬНЫЕ ПЕРЕМЕННЫЕ (для доступа из async-функций)
# ============================================

_aggrid: ui.aggrid | None = None
_status_label: ui.label | None = None
_spec_select: ui.select | None = None
_header_table: ui.table | None = None
_system_select: ui.select | None = None
_count_label: ui.label | None = None
_download_button: ui.button | None = None
_generate_button: ui.button | None = None
_rebuild_button: ui.button | None = None
_progress_bar: ui.linear_progress | None = None
_progress_label: ui.label | None = None
_work_items: list[WorkItem] | None = None
_all_rows: list[dict[str, Any]] | None = None
_last_spec: dict[str, Any] | None = None
_last_errors: list[Any] = []
_dirty: bool = False
_selected_vor_id: int | None = None
_delete_vor_dialog: ui.dialog | None = None
_delete_vor_label: ui.label | None = None


# ============================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================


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


def _refresh_vor_list(selected_id: Any = None) -> None:
    """Обновить select ВОР и таблицу-шапку из БД.

    Args:
        selected_id: ID ВОР для выбора после обновления (или None).
    """
    if _header_table is None:
        return

    with Database() as db:
        vors = db.list_vor_documents()
        specs = {s["id"]: s for s in db.list_specifications()}
        rows: list[dict[str, Any]] = []
        for vor in vors:
            full = db.get_vor(vor["id"]) or {}
            metrics = full.get("metrics") or {}
            if not isinstance(metrics, dict):
                metrics = {}
            spec = specs.get(vor["spec_id"], {})
            created = str(vor.get("created_at") or "")[:10]
            rows.append(
                {
                    "id": vor["id"],
                    "vor_code": f"ВОР-{vor['spec_code']}",
                    "spec_code": vor["spec_code"],
                    "revision": vor["revision"],
                    "date": created,
                    "discipline": spec.get("discipline", "—"),
                    "positions": metrics.get("work_items_count", "—"),
                    "errors": metrics.get("errors_count", "—"),
                }
            )

    _header_table.rows = rows
    _header_table.update()

    if selected_id is None:
        selected_id = get_last_vor_id()

    if selected_id is not None:
        row = next((r for r in rows if r["id"] == selected_id), None)
        if row is not None:
            _load_vor_positions(selected_id, notify_missing=False)


def _load_vor_positions(vor_id: Any, *, notify_missing: bool = True) -> None:
    """Загрузить позиции ВОР в AG Grid (из vor_items, fallback state).

    Args:
        vor_id: ID ВОР.
        notify_missing: Показывать уведомление, если позиций нет.
    """
    global _work_items, _last_errors, _all_rows, _selected_vor_id

    if _aggrid is None or vor_id in (None, ""):
        return

    with Database() as db:
        vor = db.get_vor(int(vor_id))
        db_rows = db.get_vor_items(int(vor_id))
        spec_id = (vor or {}).get("spec_id")
        spec = db.get_specification(spec_id) if spec_id else None

    if vor is None:
        if notify_missing:
            ui.notify(
                f"ВОР ID={vor_id} не найдена (обновите список)",
                type="warning",
            )
        return

    discipline = (spec or {}).get("discipline", "ВК")
    items: list[WorkItem] = []
    for row in db_rows:
        data = {
            key: value
            for key, value in row.items()
            if key not in {"id", "vor_id", "idx"}
        }
        data["discipline"] = discipline
        try:
            items.append(WorkItem.model_validate(data))
        except Exception as exc:
            logger.warning("vor_items: пропущена строка: {}", exc)

    if not items and get_last_vor_id() == int(vor_id):
        saved = get_work_items()
        if saved:
            items = [WorkItem.model_validate(item) for item in saved]

    _work_items = items or None
    _last_errors = []
    _all_rows = _work_items_to_rows(_work_items or [])
    _aggrid.options["rowData"] = list(_all_rows)
    _aggrid.update()
    _set_count(len(_all_rows), len(_all_rows))
    _update_system_options()

    _selected_vor_id = int(vor_id)
    if _download_button is not None:
        _download_button.enabled = bool(vor.get("output_file"))
    is_last = get_last_vor_id() == int(vor_id)
    if _rebuild_button is not None:
        _rebuild_button.enabled = bool(_work_items) and is_last
    if not _work_items and notify_missing:
        ui.notify(f"Позиции для ВОР ID={vor_id} не найдены", type="warning")


async def _confirm_delete_vor(
    vor_id: int,
    dialog: ui.dialog,
    label: ui.label,
) -> None:
    """Удалить ВОР с позициями, трассировкой и замечаниями.

    Args:
        vor_id: ID ВОР.
        dialog: Диалог подтверждения.
        label: Текст вопроса в диалоге.
    """
    global _work_items, _all_rows, _selected_vor_id

    label.set_text(f"Удалить ВОР ID={vor_id}?")
    dialog.open()
    if not await dialog:
        return

    with Database() as db:
        db.delete_vor_cascade(int(vor_id))

    _work_items = None
    _all_rows = []
    _selected_vor_id = None
    if _aggrid is not None:
        _aggrid.options["rowData"] = []
        _aggrid.update()
    _set_count(0, 0)
    _update_system_options()
    if _rebuild_button is not None:
        _rebuild_button.enabled = False
    if _download_button is not None:
        _download_button.enabled = False

    _refresh_vor_list()
    ui.notify(f"ВОР ID={vor_id} удалена", type="info")


def _on_system_filter(e) -> None:
    """Отфильтровать ведомость по системе (Python, без JS).

    Args:
        e: Событие ui.select (e.value — выбранная система или «Все»).
    """
    if _aggrid is None:
        return

    value = e.value
    all_rows = _all_rows or []
    if value in (None, "Все"):
        rows = list(all_rows)
    else:
        rows = [row for row in all_rows if row.get("system") == value]

    _aggrid.options["rowData"] = rows
    _aggrid.update()
    _set_count(len(rows), len(all_rows))


def _update_system_options() -> None:
    """Обновить список систем по текущим WorkItem."""
    if _system_select is None:
        return
    systems = sorted({item.system for item in (_work_items or []) if item.system})
    _system_select.options = ["Все", *systems]
    _system_select.value = "Все"
    _system_select.update()


def _set_count(shown: int, total: int | None = None) -> None:
    """Показать количество строк в ведомости.

    Args:
        shown: Строк после фильтра.
        total: Всего строк (None — равно shown).
    """
    if _count_label is not None:
        total = shown if total is None else total
        _count_label.set_text(f"Показано: {shown} из {total}")
        _count_label.update()


async def _update_count() -> None:
    """Обновить счётчик после изменения фильтра (JS getDisplayedRowCount)."""
    if _aggrid is None or _count_label is None:
        return
    total = len(_work_items or [])
    try:
        shown = await _aggrid.run_grid_method("getDisplayedRowCount")
    except Exception:
        shown = total
    _count_label.set_text(f"Показано: {shown} из {total}")
    _count_label.update()


def _on_quick_filter(e) -> None:
    """Применить быстрый поиск по наименованию.

    Args:
        e: Событие ui.input (e.value — строка поиска).
    """
    if _aggrid is None:
        return
    _aggrid.run_grid_method("setGridOption", "quickFilterText", e.value or "")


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
                "id": i,
                "index": i + 1,
                "work_name": item.work_name,
                "unit": item.unit,
                "quantity": item.quantity,
                "source_row_ids": ", ".join(str(r) for r in item.source_row_ids),
                "system": item.system or "",
                "block": item.block,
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


def _selected_output_path() -> Path | None:
    """Путь к xlsx выбранной ВОР (или последней генерации)."""
    if _selected_vor_id is not None:
        with Database() as db:
            vor = db.get_vor(_selected_vor_id)
        if vor and vor.get("output_file"):
            path = Path(str(vor["output_file"]))
            if not path.is_absolute():
                path = PROJECT_ROOT / path
            if path.is_file():
                return path
    return _resolve_output_path()


def _on_download() -> None:
    """Скачать xlsx выбранной ВОР через браузер."""
    path = _selected_output_path()
    if path is None:
        ui.notify("Сначала сгенерируйте ВОР", type="warning")
        return
    ui.download(str(path), filename=path.name)


def _sync_row(row_id: int, col: str, value: Any) -> None:
    """Обновить значение ячейки в полном и отфильтрованном наборах строк.

    Args:
        row_id: Скрытый id строки (индекс WorkItem).
        col: Имя колонки.
        value: Новое значение.
    """
    if _all_rows is not None:
        for row in _all_rows:
            if row.get("id") == row_id:
                row[col] = value
    if _aggrid is not None:
        for row in _aggrid.options["rowData"]:
            if row.get("id") == row_id:
                row[col] = value


def _revert_cell(row_id: int, col: str, value: Any) -> None:
    """Вернуть в грид прежнее значение ячейки.

    Args:
        row_id: Индекс строки (скрытое поле id).
        col: Имя колонки.
        value: Прежнее значение.
    """
    if _aggrid is None:
        return
    _sync_row(row_id, col, value)
    _aggrid.update()


def _on_cell_changed(e) -> None:
    """Обновить WorkItem после редактирования ячейки AG Grid.

    Строка определяется по скрытому стабильному id (rowIndex
    зависит от сортировки/фильтрации на клиенте).

    Args:
        e: Событие AG Grid (args: data, colId, newValue).
    """
    global _dirty

    if _aggrid is None or not _work_items:
        return

    args = e.args or {}
    data = args.get("data") or {}
    col = args.get("colId")
    row_id = int(data.get("id", -1))
    value = args.get("newValue")

    if col not in {"work_name", "unit", "quantity"}:
        return
    if not (0 <= row_id < len(_work_items)):
        return

    if col == "quantity":
        try:
            value = float(value)
        except (TypeError, ValueError):
            ui.notify("Количество: число", type="warning")
            _revert_cell(row_id, col, _work_items[row_id].quantity)
            return
        if value < 0:
            ui.notify("Количество ≥ 0", type="warning")
            _revert_cell(row_id, col, _work_items[row_id].quantity)
            return

    if col == "unit" and not str(value).strip():
        ui.notify("Ед. изм. пустая", type="warning")
        _revert_cell(row_id, col, _work_items[row_id].unit)
        return

    _work_items[row_id] = _work_items[row_id].model_copy(update={col: value})
    _sync_row(row_id, col, value)
    _dirty = True


async def _rebuild_xlsx() -> None:
    """Пересобрать xlsx из отредактированных WorkItem."""
    global _last_spec

    if not _work_items or _last_spec is None:
        spec_id = get_last_spec_id()
        if spec_id is not None:
            with Database() as db:
                _last_spec = db.get_specification(spec_id)

    if not _work_items or _last_spec is None:
        ui.notify("Сначала сгенерируйте ВОР", type="warning")
        return

    path = _resolve_output_path()
    if path is None:
        ui.notify("Сначала сгенерируйте ВОР", type="warning")
        return

    try:
        await asyncio.to_thread(
            build_vor,
            _work_items,
            _last_spec["spec_code"],
            _last_spec["revision"],
            _last_spec.get("revision_date"),
            path,
            discipline=_last_spec["discipline"],
            spec_path=_last_spec.get("source_file"),
            errors=_last_errors,
            templates_version=None,
        )
    except PermissionError:
        ui.notify("Файл открыт в Excel — закройте и повторите", type="negative")
        return
    except OSError as e:
        ui.notify(f"Ошибка записи: {e}", type="negative")
        return

    save_output_path(path)
    save_work_items(_work_items)

    vor_id = get_last_vor_id()
    if vor_id is not None:
        with Database() as db:
            db.save_vor_items(vor_id, _work_items)
            db.update_vor_document(vor_id, positions=len(_work_items))
        _refresh_vor_list(vor_id)

    ui.notify("XLSX пересобран", type="positive")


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
    global _aggrid, _status_label, _download_button, _rebuild_button
    global _progress_bar, _progress_label, _generate_button
    global _spec_select, _work_items
    global _header_table, _system_select, _last_spec
    global _delete_vor_dialog, _delete_vor_label
    # Заголовок
    ui.label("Генерация ВОР").classes("text-h5 mt-4")

    # Выбор СО для новой генерации
    spec_select = ui.select(
        options={},
        label="СО для новой генерации",
    ).classes("w-1/2")
    _spec_select = spec_select
    spec_select.on_value_change(_on_spec_change)

    _generate_button = ui.button(
        "Сгенерировать",
        on_click=lambda: _generate_vor(spec_select.value, "template"),
    )

    # Прогресс-бар — сразу под кнопкой
    _progress_bar = ui.linear_progress(value=0, show_value=True).classes("w-full")
    _progress_label = ui.label("—").classes("text-caption")

    # Таблица-шапка — перечень ВОР (кнопка «Показать»)
    _header_table = ui.table(
        columns=[
            {"name": "vor_code", "label": "Шифр ВОР", "field": "vor_code"},
            {"name": "spec_code", "label": "СО", "field": "spec_code"},
            {"name": "revision", "label": "Ревизия", "field": "revision"},
            {"name": "date", "label": "Дата", "field": "date"},
            {"name": "discipline", "label": "Дисциплина", "field": "discipline"},
            {
                "name": "positions",
                "label": "Позиций",
                "field": "positions",
                "align": "right",
            },
            {
                "name": "errors",
                "label": "Ошибок",
                "field": "errors",
                "align": "right",
            },
            {
                "name": "actions",
                "label": "Действия",
                "field": "actions",
                "align": "center",
            },
        ],
        rows=[],
    ).props('flat bordered dense no-data-label="ВОР ещё не сформирована"')
    _header_table.classes("text-base").style("min-height: 200px;")

    with _header_table.add_slot("body-cell-actions"), _header_table.cell("actions"):
        ui.button("Показать").props("flat dense").on(
            "click",
            js_handler="() => emit(props.row.id)",
            handler=lambda e: _load_vor_positions(int(e.args)),
        )
        ui.button("Удалить ВОР", color="negative").props("flat dense").on(
            "click",
            js_handler="() => emit(props.row.id)",
            handler=lambda e: _confirm_delete_vor(
                int(e.args), delete_vor_dialog, delete_vor_label
            ),
        )

    with ui.dialog() as delete_vor_dialog, ui.card():
        delete_vor_label = ui.label()
        with ui.row():
            ui.button(
                "Да, удалить",
                color="negative",
                on_click=lambda: delete_vor_dialog.submit(True),
            )
            ui.button("Отмена", on_click=lambda: delete_vor_dialog.submit(False))
    _delete_vor_dialog = delete_vor_dialog
    _delete_vor_label = delete_vor_label

    # Статус
    _status_label = ui.label()

    # Заголовок ведомости + поиск
    ui.label("Ведомость объёмов работ (ВОР)").classes("text-subtitle1 mt-4")
    ui.input(
        "Поиск по наименованию",
        on_change=_on_quick_filter,
    ).classes("w-1/2")

    _system_select = ui.select(
        ["Все"],
        value="Все",
        label="Система",
        on_change=_on_system_filter,
    ).classes("w-1/4")

    # Таблица результатов (AG Grid, редактируемая)
    _aggrid = (
        ui.aggrid(
            {
                "columnDefs": AGGRID_COLUMN_DEFS,
                "rowData": [],
                "stopEditingWhenCellsLoseFocus": True,
                "filter": True,
                "floatingFilter": True,
                "rowSelection": {"mode": "multiRow"},
                "localeText": {"noRowsToShow": "Нет данных"},
                ":getRowId": "params => String(params.data.id)",
            }
        )
        .classes("w-full")
        .style("min-width: 1400px; font-size: 14px; height: 600px;")
    )
    _aggrid.on("cellValueChanged", _on_cell_changed)
    _aggrid.on("filterChanged", _update_count)

    _count_label = ui.label("Показано: 0 из 0").classes("text-caption")

    # Кнопки «Скачать XLSX» / «Пересобрать XLSX»
    with ui.row():
        _download_button = ui.button("Скачать XLSX", on_click=_on_download)
        _download_button.enabled = _resolve_output_path() is not None

        _rebuild_button = ui.button("Пересобрать XLSX", on_click=_rebuild_xlsx)
        _rebuild_button.enabled = False

    # Загрузить опции при инициализации
    _refresh_spec_select(spec_select)

    # Перечень ВОР + восстановление последней ведомости
    _refresh_vor_list()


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
        safe_set(select, str(saved_spec))


async def _generate_vor(spec_id: int | None, generator_type: str) -> None:
    """Сгенерировать ВОР по выбранной спецификации.

    Вызывает pipeline.generate_vor() через asyncio.to_thread,
    чтобы не блокировать UI.

    Args:
        spec_id: ID выбранной спецификации.
        generator_type: Тип генератора ("template" | "hybrid").
    """
    global _aggrid, _status_label
    global _progress_bar, _progress_label
    global _work_items, _last_spec, _last_errors, _rebuild_button, _all_rows

    if generator_type == "hybrid":
        ui.notify("Гибрид пока не реализован (этап 6)", type="warning")
        return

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
            _progress_label.set_text(f"Шаг {step}/8 — {message}")

    def _progress_cb(step: int, message: str) -> None:
        """Колбэк pipeline из worker-потока → event loop."""
        loop.call_soon_threadsafe(_apply_progress, step, message)

    # Сброс перед прогоном
    if _progress_bar is not None:
        _progress_bar.set_value(0)
    if _progress_label is not None:
        _progress_label.set_text("Шаг 0/8 — Старт")

    # Показать индикатор загрузки
    with ui.card().classes("w-full mt-4") as card:
        ui.markdown("**Генерация...**").classes("text-subtitle2")
        ui.spinner()

    if _generate_button is not None:
        _generate_button.enabled = False

    try:
        result = await asyncio.to_thread(
            generate_vor,
            spec_path=spec["source_file"],
            discipline=spec["discipline"],
            spec_code=spec["spec_code"],
            revision=spec["revision"],
            generator_type=generator_type,
            db_path=settings.db_full_path,
            progress_cb=_progress_cb,
        )
    except Exception as e:
        loop.call_soon_threadsafe(_apply_progress, 0, "Ошибка")
        ui.notify(f"Ошибка: {e}", type="negative")
        return
    finally:
        card.delete()
        if _generate_button is not None:
            _generate_button.enabled = True

    # Сохранить путь к файлу и активировать скачивание
    save_output_path(result.output_path)
    save_last_spec_id(int(spec_id))
    save_last_vor_id(result.vor_id)
    if _download_button is not None:
        _download_button.enabled = True

    # Обновить таблицу результатов
    _work_items = result.work_items
    _last_spec = spec
    _last_errors = result.validation_errors
    save_work_items(_work_items)
    _all_rows = _work_items_to_rows(_work_items)
    if _aggrid is not None:
        _aggrid.options["rowData"] = list(_all_rows)
        _aggrid.update()
        _set_count(len(_all_rows), len(_all_rows))
    _update_system_options()
    _refresh_vor_list(result.vor_id)
    if _rebuild_button is not None:
        _rebuild_button.enabled = True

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
