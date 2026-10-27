"""Вкладка «Спецификации» для NiceGUI-приложения.

Отображает таблицу загруженных СО из БД с кнопками управления.

Этап: 2.2
"""

import asyncio
import hashlib
import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Any

from nicegui import app, ui
from openpyxl import Workbook

from vor.config import PROJECT_ROOT
from vor.db import Database
from vor.spec_parser import parse_spec, parse_spec_meta
from vor.ui.state import save_selected_spec

# Каталог для загруженных через UI файлов СО
UPLOAD_DIR = PROJECT_ROOT / "data" / "input"
# Каталог экспорта
OUTPUT_DIR = PROJECT_ROOT / "data" / "output"

# ============================================
# КОЛОНКИ ТАБЛИЦЫ
# ============================================

TABLE_COLUMNS: list[dict[str, Any]] = [
    {"name": "id", "label": "ID", "field": "id", "sortable": True},
    {"name": "spec_code", "label": "Шифр", "field": "spec_code", "sortable": True},
    {"name": "revision", "label": "Ревизия", "field": "revision"},
    {"name": "revision_date", "label": "Дата", "field": "revision_date"},
    {"name": "discipline", "label": "Дисциплина", "field": "discipline"},
    {"name": "position_count", "label": "Позиций", "field": "position_count"},
    {"name": "status", "label": "Статус", "field": "status"},
    {"name": "actions", "label": "Действия", "field": "actions", "align": "center"},
]


# ============================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================


def _format_date(value: Any) -> str:
    """Форматировать дату из БД в DD.MM.YYYY.

    Args:
        value: Значение даты из БД (строка или date).

    Returns:
        Отформатированная дата или пустая строка.
    """
    if not value:
        return ""
    try:
        dt = datetime.fromisoformat(str(value))
        return dt.strftime("%d.%m.%Y")
    except (ValueError, TypeError):
        return str(value)


def _specs_to_rows(specs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Преобразовать спецификации из БД в строки таблицы.

    Args:
        specs: Список спецификаций из db.list_specifications().

    Returns:
        Список словарей для ui.table.
    """
    rows: list[dict[str, Any]] = []
    for spec in specs:
        # Количество позиций: pipeline пишет {"count": N}
        position_count = 0
        parsed = spec.get("parsed_data")
        if isinstance(parsed, dict):
            if "count" in parsed:
                position_count = int(parsed.get("count") or 0)
            else:
                items = parsed.get("items", [])
                if isinstance(items, list):
                    position_count = len(items)

        rows.append(
            {
                "id": spec["id"],
                "spec_code": spec["spec_code"],
                "revision": spec["revision"],
                "revision_date": _format_date(spec["revision_date"]),
                "discipline": spec["discipline"],
                "position_count": position_count,
                "status": spec["status"],
                "actions": "",
            }
        )
    return rows


# ============================================
# МОДУЛЬНЫЕ ПЕРЕМЕННЫЕ
# ============================================

_specs_table: ui.table | None = None
_spec_items_dialog: ui.dialog | None = None
_spec_items_card: ui.card | None = None
_spec_items_table: ui.table | None = None

SPEC_ITEM_COLUMNS: list[dict[str, Any]] = [
    {"name": "index", "label": "№", "field": "index", "align": "right"},
    {"name": "type_mark", "label": "Тип/марка", "field": "type_mark"},
    {"name": "name", "label": "Наименование", "field": "name"},
    {"name": "unit", "label": "Ед.", "field": "unit"},
    {"name": "quantity", "label": "Кол-во", "field": "quantity", "align": "right"},
    {"name": "block", "label": "Блок", "field": "block"},
    {"name": "section", "label": "Система", "field": "section"},
]


# ============================================
# ДЕЙСТВИЯ
# ============================================


def _open_spec(spec_id: int) -> None:
    """Выбрать спецификацию и открыть вкладку «Генерация ВОР».

    Args:
        spec_id: ID спецификации.
    """
    save_selected_spec(spec_id)
    app.storage.user["next_tab"] = "val"
    ui.navigate.reload()


async def _confirm_delete(
    spec_id: int,
    table: ui.table,
    dialog: ui.dialog,
    label: ui.label,
    yes_button: ui.button,
    cascade_button: ui.button,
) -> None:
    """Удалить спецификацию после подтверждения.

    Если у СО есть связанные ВОР, обычное удаление невозможно (FK без
    каскада): показываем их количество, блокируем «Да» и предлагаем
    «Удалить вместе с ВОР» (каскад в транзакции).

    Args:
        spec_id: ID спецификации.
        table: Таблица спецификаций для обновления.
        dialog: Диалог подтверждения (создан один раз при построении вкладки).
        label: Текст вопроса в диалоге.
        yes_button: Кнопка «Да» (блокируется при связанных ВОР).
        cascade_button: Кнопка «Удалить вместе с ВОР».
    """
    with Database() as db:
        vors = [v for v in db.list_vor_documents() if v["spec_id"] == spec_id]

    label.set_text(f"Удалить СО ID={spec_id}? Связанных ВОР: {len(vors)}")
    yes_button.enabled = not vors
    cascade_button.enabled = bool(vors)
    dialog.open()

    result = await dialog
    if not result:
        return

    try:
        with Database() as db:
            if result == "cascade":
                db.delete_specification_cascade(spec_id)
            else:
                db.delete_specification(spec_id)
    except sqlite3.IntegrityError:
        ui.notify("Нельзя удалить: есть связанные ВОР", type="warning")
        return

    _refresh_specs(table)
    ui.notify(f"СО ID={spec_id} удалена", type="info")


def _load_spec_items(spec_id: int) -> None:
    """Показать позиции СО в диалоге.

    Args:
        spec_id: ID спецификации.
    """
    if _spec_items_table is None or _spec_items_dialog is None:
        return

    with Database() as db:
        items = db.get_spec_items(spec_id)

    if not items:
        ui.notify("Позиции не сохранены (старая СО)", type="warning")
        return

    _spec_items_table.rows = [
        {
            "id": item.get("id"),
            "index": idx,
            "type_mark": item.get("type_mark", ""),
            "name": item.get("name", ""),
            "unit": item.get("unit", ""),
            "quantity": item.get("quantity", 0),
            "block": item.get("block", ""),
            "section": item.get("section", ""),
        }
        for idx, item in enumerate(items, start=1)
    ]
    _spec_items_table.update()
    _spec_items_dialog.open()


def _export_spec_xlsx(spec_id: int) -> None:
    """Экспортировать позиции СО в Excel и скачать.

    Args:
        spec_id: ID спецификации.
    """
    with Database() as db:
        items = db.get_spec_items(spec_id)
        spec = db.get_specification(spec_id)

    if spec is None:
        return
    if not items:
        ui.notify("Позиции не сохранены (старая СО)", type="warning")
        return

    wb = Workbook()
    ws = wb.active
    ws.title = "СО"
    ws.append(["№", "Тип/марка", "Наименование", "Ед.", "Кол-во", "Блок", "Система"])
    for idx, item in enumerate(items, start=1):
        ws.append(
            [
                idx,
                item.get("type_mark", ""),
                item.get("name", ""),
                item.get("unit", ""),
                item.get("quantity", 0),
                item.get("block", ""),
                item.get("section", ""),
            ]
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / f"СО-{spec['spec_code']}.xlsx"
    wb.save(path)
    ui.download(str(path), filename=path.name)


async def _on_upload_file(e) -> None:
    """Загрузить xlsx-файл СО, распарсить и сохранить в БД.

    Args:
        e: Событие ui.upload (e.file — UploadFile с name/save()).
    """
    upload = e.file
    suffix = Path(upload.name).suffix.lower()
    if suffix not in {".xlsx", ".xlsm"}:
        ui.notify("Поддерживаются только .xlsx/.xlsm", type="warning")
        return

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    dest = UPLOAD_DIR / upload.name
    await upload.save(dest)

    try:
        items = await asyncio.to_thread(parse_spec, dest)
        meta = await asyncio.to_thread(parse_spec_meta, dest)
    except Exception as exc:
        ui.notify(f"Ошибка разбора СО: {exc}", type="negative")
        return

    discipline = app.storage.user.get("selected_discipline", "ВК")
    spec_code = meta.get("spec_code") or dest.stem
    revision = meta.get("revision") or "РЕВ. 00"
    try:
        revision_date = date.fromisoformat(meta.get("date") or "")
    except ValueError:
        revision_date = date.today()

    source_hash = hashlib.sha256(dest.read_bytes()).hexdigest()
    with Database() as db:
        spec_id = db.save_specification(
            spec_code=spec_code,
            revision=revision,
            revision_date=revision_date,
            discipline=discipline,
            source_file=str(dest),
            source_hash=source_hash,
            parsed_data={"count": len(items)},
        )
        db.save_spec_items(spec_id, items)

    if _specs_table is not None:
        _refresh_specs(_specs_table)
    ui.notify(f"Загружено: {len(items)} позиций", type="positive")


# ============================================
# ПУБЛИЧНЫЙ ИНТЕРФЕЙС
# ============================================


def create_specs_tab() -> None:
    """Создать элементы вкладки «Спецификации».

    Создаёт заголовок, панель кнопок, таблицу загруженных СО
    и кнопки действий в строках («Открыть СО», «Удалить СО»)
    внутри текущего ui.tab_panel.

    «Открыть СО» сохраняет выбор в state (selected_spec), ставит
    next_tab="gen" и перезагружает страницу — открывается «Генерация ВОР».
    «Удалить СО» спрашивает подтверждение и блокируется, если у СО
    есть связанные ВОР.

    «Загрузить из файла» — ui.upload (.xlsx/.xlsm). «Загрузить из
    SharePoint» скрыта до этапа 3.
    """
    # Таблица (глобальная переменная для обновления)
    global _specs_table
    global _spec_items_dialog, _spec_items_card, _spec_items_table
    table: ui.table = ui.table(columns=[], rows=[]).props('no-data-label="Нет данных"')
    _specs_table = table

    # Диалог подтверждения (один раз, вне слота таблицы)
    with ui.dialog() as dialog, ui.card():
        label = ui.label()
        with ui.row():
            yes_button = ui.button("Да", on_click=lambda: dialog.submit(True))
            cascade_button = ui.button(
                "Удалить вместе с ВОР",
                color="negative",
                on_click=lambda: dialog.submit("cascade"),
            )
            ui.button("Отмена", on_click=lambda: dialog.submit(False))

    # Диалог позиций СО (один раз, широкая таблица)
    with (
        ui.dialog() as items_dialog,
        ui.card().style("min-width: 1400px; max-width: 95vw") as items_card,
    ):
        ui.label("Позиции СО").classes("text-subtitle1")
        _spec_items_table = (
            ui.table(columns=SPEC_ITEM_COLUMNS, rows=[])
            .props('flat bordered dense wrap-cells no-data-label="Нет данных"')
            .classes("w-full")
        )
    items_dialog.props("maximized")
    _spec_items_dialog = items_dialog
    _spec_items_card = items_card

    # Кнопки действий в строках таблицы (id строки приходит из JS)
    with table.add_slot("body-cell-actions"), table.cell("actions"):
        ui.button("Открыть СО").props("flat dense").on(
            "click",
            js_handler="() => emit(props.row.id)",
            handler=lambda e: _open_spec(int(e.args)),
        )
        ui.button("Показать позиции").props("flat dense").on(
            "click",
            js_handler="() => emit(props.row.id)",
            handler=lambda e: _load_spec_items(int(e.args)),
        )
        ui.button("Экспорт в Excel").props("flat dense").on(
            "click",
            js_handler="() => emit(props.row.id)",
            handler=lambda e: _export_spec_xlsx(int(e.args)),
        )
        ui.button("Удалить СО", color="negative").props("flat dense").on(
            "click",
            js_handler="() => emit(props.row.id)",
            handler=lambda e: _confirm_delete(
                int(e.args), table, dialog, label, yes_button, cascade_button
            ),
        )

    # Заголовок
    ui.label("Спецификации").classes("text-h5 mt-4")

    # Панель кнопок
    with ui.row():
        ui.button("Обновить", on_click=lambda: _refresh_specs(table, notify=True))
        ui.upload(
            label="Загрузить из файла",
            on_upload=_on_upload_file,
            auto_upload=True,
            max_file_size=50_000_000,
        ).props("accept=.xlsx,.xlsm")

    # Загрузить данные
    _refresh_specs(table)


def _refresh_specs(table: ui.table, *, notify: bool = False) -> None:
    """Обновить таблицу спецификаций из БД.

    Args:
        table: Элемент ui.table для обновления.
        notify: Показать уведомление о количестве СО.
    """
    with Database() as db:
        specs = db.list_specifications()

    rows = _specs_to_rows(specs)
    table.columns = TABLE_COLUMNS
    table.rows = rows
    table.update()

    if notify:
        ui.notify(f"Обновлено: {len(rows)} СО", type="info")
