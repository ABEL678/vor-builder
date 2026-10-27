"""Вкладка «Замечания» для NiceGUI-приложения.

Позволяет выбрать ВОР, добавить замечание, отметить исправленным, удалить.

Этап: 2.5
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from nicegui import ui

from vor.db import Database
from vor.ui.state import (
    get_selected_spec,
    get_selected_vor,
    is_restoring,
    safe_set,
    save_selected_vor,
)

# ============================================
# ОБРАБОТЧИК on_change
# ============================================


def _on_vor_change(e) -> None:
    """Сохранить selected_vor при изменении ui.select.

    Args:
        e: Событие изменения select.
    """
    if is_restoring():
        return
    if e.value is not None:
        save_selected_vor(int(e.value))


# ============================================
# КОЛОНКИ ТАБЛИЦЫ ЗАМЕЧАНИЙ
# ============================================

SEVERITY_LABELS: dict[str, str] = {
    "critical": "Критично",
    "warning": "Предупреждение",
    "info": "Инфо",
}

STATUS_LABELS: dict[str, str] = {
    "open": "Открыто",
    "fixed": "Исправлено",
}

FEEDBACK_COLUMNS: list[dict[str, Any]] = [
    {"name": "id", "label": "ID", "field": "id", "sortable": True},
    {"name": "severity", "label": "Важность", "field": "severity", "sortable": True},
    {"name": "issue_text", "label": "Текст", "field": "issue_text"},
    {"name": "affected_rows", "label": "Строки", "field": "affected_rows"},
    {"name": "status", "label": "Статус", "field": "status", "sortable": True},
    {"name": "created_at", "label": "Дата", "field": "created_at"},
    {"name": "actions", "label": "Действия", "field": "actions"},
]

# ============================================
# МОДУЛЬНЫЕ ПЕРЕМЕННЫЕ (для доступа из callback-функций)
# ============================================

_feedback_table: ui.table | None = None
_status_label: ui.label | None = None
_vor_select: ui.select | None = None
_vor_hint: ui.label | None = None
_issue_textarea: ui.textarea | None = None
_severity_radio: ui.radio | None = None
_rows_input: ui.input | None = None


# ============================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================


def _format_created_at(value: Any) -> str:
    """Форматировать created_at ВОР в «DD.MM.YYYY HH:MM».

    Args:
        value: Значение из БД (ISO-строка или datetime).

    Returns:
        Отформатированная дата или исходное значение.
    """
    if not value:
        return ""
    try:
        dt = datetime.fromisoformat(str(value))
        return dt.strftime("%d.%m.%Y %H:%M")
    except (ValueError, TypeError):
        return str(value)


def _vor_to_select_options(vors: list[dict[str, Any]]) -> dict[str, str]:
    """Преобразовать ВОР в опции для ui.select.

    Args:
        vors: Список ВОР из db.list_vor_documents().

    Returns:
        Словарь {vor_id: "spec_code (revision, DD.MM.YYYY HH:MM)"}.
    """
    options: dict[str, str] = {}
    for vor in vors:
        stamp = _format_created_at(vor.get("created_at"))
        label = f"{vor['spec_code']} ({vor['revision']}, {stamp})"
        options[str(vor["id"])] = label
    return options


def _feedback_to_rows(feedbacks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Преобразовать замечания из БД в строки таблицы.

    Args:
        feedbacks: Список замечаний из db.list_feedback().

    Returns:
        Список словарей для ui.table.
    """
    rows: list[dict[str, Any]] = []
    for fb in feedbacks:
        # affected_rows: JSON → строка (через запятую)
        affected = fb.get("affected_rows")
        if isinstance(affected, list):
            affected_str = ", ".join(str(r) for r in affected)
        elif isinstance(affected, str):
            affected_str = affected
        else:
            affected_str = "—"

        # created_at: ISO → DD.MM.YYYY
        created_at = fb.get("created_at") or ""
        try:
            dt = datetime.fromisoformat(str(created_at))
            created_at = dt.strftime("%d.%m.%Y")
        except (ValueError, TypeError):
            created_at = str(created_at) if created_at else "—"

        rows.append(
            {
                "id": fb["id"],
                "severity": SEVERITY_LABELS.get(
                    str(fb.get("severity", "")), str(fb.get("severity", ""))
                ),
                "issue_text": fb.get("issue_text", ""),
                "affected_rows": affected_str,
                "status": STATUS_LABELS.get(
                    str(fb.get("status", "open")), str(fb.get("status", "open"))
                ),
                "created_at": created_at,
            }
        )
    return rows


def _refresh_vor_select(select: ui.select) -> None:
    """Обновить опции выбора ВОР из БД.

    Показывает только ВОР выбранной СО (selected_spec).
    Восстанавливает selected_vor из state после загрузки опций.

    Args:
        select: Элемент ui.select для обновления.
    """
    selected_spec = get_selected_spec()

    with Database() as db:
        vors = db.list_vor_documents()

    if selected_spec is None:
        filtered: list[dict[str, Any]] = []
        hint = "Выберите СО на вкладке «Спецификации»"
    else:
        filtered = [v for v in vors if v["spec_id"] == selected_spec]
        hint = "" if filtered else "Для выбранной СО ВОР ещё не сгенерированы"

    options = _vor_to_select_options(filtered)
    select.options = options
    select.update()

    if _vor_hint is not None:
        _vor_hint.set_text(hint)
        _vor_hint.update()

    if not options:
        safe_set(select, None)
        return

    # Восстановить selected_vor из state
    saved_vor = get_selected_vor()
    if saved_vor is not None and str(saved_vor) in select.options:
        safe_set(select, str(saved_vor))
        return

    # Иначе — последний ВОР выбранной СО (самый свежий created_at)
    latest = max(filtered, key=lambda v: str(v.get("created_at") or ""))
    safe_set(select, str(latest["id"]))


def refresh() -> None:
    """Обновить селект ВОР и таблицу замечаний (при активации вкладки)."""
    if _vor_select is not None:
        _refresh_vor_select(_vor_select)
    _refresh_feedback_table()


def _refresh_feedback_table() -> None:
    """Обновить таблицу замечаний для выбранного vor_id."""
    global _feedback_table, _status_label

    if _feedback_table is None:
        return

    if _vor_select is None or _vor_select.value is None:
        _feedback_table.rows = []
        _feedback_table.update()
        if _status_label is not None:
            _status_label.set_text("Выберите ВОР")
            _status_label.update()
        return

    vor_id = _vor_select.value
    with Database() as db:
        feedbacks = db.list_feedback(vor_id=vor_id)

    rows = _feedback_to_rows(feedbacks)
    _feedback_table.rows = rows
    _feedback_table.update()

    if _status_label is not None:
        _status_label.set_text(f"Найдено: {len(feedbacks)} замечаний")
        _status_label.update()


def _save_feedback() -> None:
    """Сохранить новое замечание."""
    global _issue_textarea, _severity_radio, _rows_input

    if _vor_select is None or _vor_select.value is None:
        ui.notify("Выберите ВОР", type="warning")
        return

    vor_id = _vor_select.value
    issue_text = _issue_textarea.value or ""

    if not issue_text.strip():
        ui.notify("Введите текст замечания", type="warning")
        return

    severity = _severity_radio.value
    rows_str = _rows_input.value or ""

    affected_rows = None
    if rows_str.strip():
        try:
            affected_rows = [int(r.strip()) for r in rows_str.split(",") if r.strip()]
        except ValueError:
            ui.notify("Строки: введите числа через запятую", type="warning")
            return

    with Database() as db:
        db.save_feedback(vor_id, issue_text, severity, affected_rows)

    ui.notify("Замечание сохранено", type="positive")
    _refresh_feedback_table()


def _mark_fixed(feedback_id: int) -> None:
    """Отметить замечание исправленным."""
    with Database() as db:
        db.mark_feedback_fixed(feedback_id)
    ui.notify("Отмечено исправленным", type="positive")
    _refresh_feedback_table()


def _delete_feedback(feedback_id: int) -> None:
    """Удалить замечание."""
    with Database() as db:
        db.delete_feedback(feedback_id)
    ui.notify("Удалено", type="info")
    _refresh_feedback_table()


# ============================================
# ПУБЛИЧНЫЙ ИНТЕРФЕЙС
# ============================================


def create_feedback_tab() -> None:
    """Создать элементы вкладки «Замечания».

    Создаёт заголовок, выбор ВОР, форму внесения замечания
    и таблицу замечаний внутри текущего ui.tab_panel.

    Восстанавливает selected_vor из state.

    Форма содержит:
    - Текст замечания (textarea).
    - Severity (radio: critical / warning / info).
    - Затронутые строки (input, через запятую).
    - Кнопки «Сохранить» и «Обновить список».

    Таблица показывает:
    - ID, Severity, Текст, Строки, Статус, Дата.
    - Кнопки «Исправлено» и «Удалить» для каждого замечания.
    """
    global _feedback_table, _status_label, _vor_select
    global _issue_textarea, _severity_radio, _rows_input
    global _vor_hint

    # Заголовок
    ui.label("Замечания").classes("text-h5 mt-4")

    # Выбор ВОР
    ui.label("ВОР")
    _vor_select = ui.select(options={}).classes("w-1/2")
    _vor_hint = ui.label().classes("text-caption")

    # Обработчик события
    _vor_select.on_value_change(_on_vor_change)

    # Разделитель
    ui.separator()

    # Форма внесения замечания
    ui.label("Новое замечание").classes("text-subtitle1 mt-4")

    ui.label("Текст замечания")
    _issue_textarea = ui.textarea(placeholder="Опишите замечание...").classes("w-1/2")

    ui.label("Важность")
    _severity_radio = ui.radio(
        options=SEVERITY_LABELS,
        value="warning",
    ).classes("w-1/2")

    ui.label("Затронутые строки (через запятую)")
    _rows_input = ui.input(placeholder="12, 15, 18").classes("w-1/2")

    with ui.row():
        ui.button("Сохранить", on_click=_save_feedback)
        ui.button("Обновить список", on_click=_refresh_feedback_table)

    # Статус
    _status_label = ui.label()

    # Таблица замечаний
    _feedback_table = ui.table(columns=FEEDBACK_COLUMNS, rows=[]).props(
        'no-data-label="Нет замечаний"'
    )

    # Кнопки действий в строках таблицы (id строки приходит из JS)
    with _feedback_table.add_slot("body-cell-actions"), _feedback_table.cell("actions"):
        ui.button("Отметить").props("flat dense").on(
            "click",
            js_handler="() => emit(props.row.id)",
            handler=lambda e: _mark_fixed(int(e.args)),
        )
        ui.button("Удалить замечание", color="negative").props("flat dense").on(
            "click",
            js_handler="() => emit(props.row.id)",
            handler=lambda e: _delete_feedback(int(e.args)),
        )

    # Загрузить опции при инициализации и показать замечания
    refresh()
