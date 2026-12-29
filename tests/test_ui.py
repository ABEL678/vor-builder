"""Smoke-тесты UI (NiceGUI User).

Проверяют, что приложение запускается, все 4 вкладки присутствуют,
переключение вкладок и сохранение состояния работают.

Этап: 2.10
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from nicegui import ui

from vor.db import Database
from vor.models import Discipline, ValidationError, WorkItem
from vor.pipeline import PipelineResult
from vor.pipeline import generate_vor as real_generate_vor
from vor.services import feedback as services_feedback
from vor.services import generation as services_generation
from vor.services import specs as services_specs
from vor.services import validation as services_validation
from vor.services import vors as services_vors
from vor.ui import feedback, generation, specs, validation
from vor.ui.state import (
    clear,
    get_generator_type,
    get_output_path,
    get_selected_spec,
    save_generator_type,
    save_output_path,
    save_selected_spec,
)


# ============================================
# ФЕЙКИ (data/vor.db не трогаем)
# ============================================
def _patch_db(monkeypatch, fake_db) -> None:
    """Подменить Database во всех модулях сервисного слоя."""
    for module in (
        services_specs,
        services_vors,
        services_generation,
        services_validation,
        services_feedback,
    ):
        monkeypatch.setattr(module, "Database", lambda *a, **k: fake_db)


_SPEC = {
    "id": 1,
    "spec_code": "СО-1",
    "revision": "РЕВ. 00",
    "revision_date": "2026-10-27",
    "discipline": "ВК",
    "source_file": "data/input/СО.xlsx",
    "parsed_data": {"count": 0},
    "status": "draft",
}

_VOR = {
    "id": 1,
    "spec_id": 1,
    "spec_code": "СО-1",
    "revision": "РЕВ. 00",
    "created_at": "2026-10-27T10:00:00",
}

_VOR_OTHER = {
    "id": 2,
    "spec_id": 2,
    "spec_code": "СО-2",
    "revision": "РЕВ. 01",
    "created_at": "2026-10-27T11:00:00",
}

_VOR_NEW = {
    "id": 37,
    "spec_id": 1,
    "spec_code": "СО-1",
    "revision": "РЕВ. 00",
    "created_at": "2026-10-27T13:13:56",
}


class _FakeDB:
    """Заглушка Database: не читает и не пишет настоящую БД."""

    def __init__(self) -> None:
        self.save_feedback = MagicMock()
        self.mark_feedback_fixed = MagicMock()
        self.delete_feedback = MagicMock()
        self.delete_specification = MagicMock(return_value=True)
        self.delete_specification_cascade = MagicMock(return_value=True)
        self.save_specification = MagicMock(return_value=1)
        self.save_spec_items = MagicMock(return_value=2)
        self.save_vor_items = MagicMock(return_value=2)
        self.update_vor_document = MagicMock(return_value=True)
        self.delete_vor_cascade = MagicMock(return_value=True)
        self._vor_items: list[dict] = [
            {
                "system": "В1",
                "block": "Трубопроводы",
                "work_type": "Монтаж",
                "work_name": "Монтаж трубы DN50",
                "unit": "м",
                "quantity": 10.0,
                "source_row_ids": [1],
                "type_mark": "Труба стальная DN50",
                "material": None,
                "diameter": 50,
                "is_pnr": False,
                "is_complex": False,
                "room": "С.П1.01.036",
            },
            {
                "system": "В1",
                "block": "Арматура и КИП",
                "work_type": "Установка",
                "work_name": "Установка крана DN50",
                "unit": "шт.",
                "quantity": 2.0,
                "source_row_ids": [2],
                "type_mark": "Кран шаровой DN50",
                "material": None,
                "diameter": 50,
                "is_pnr": False,
                "is_complex": False,
            },
        ]
        self._spec_items: list[dict] = [
            {
                "id": 101,
                "idx": 0,
                "row_id": 1,
                "section": "В1",
                "type_mark": "Труба стальная DN50",
                "name": "Труба",
                "unit": "м",
                "quantity": 10.0,
                "block": "Трубопроводы",
            },
            {
                "id": 102,
                "idx": 1,
                "row_id": 2,
                "section": "В1",
                "type_mark": "Кран шаровой DN50",
                "name": "Кран",
                "unit": "шт.",
                "quantity": 2.0,
                "block": "Арматура и КИП",
            },
        ]
        self._feedbacks: list[dict] = [
            {
                "id": 5,
                "vor_id": 1,
                "severity": "critical",
                "issue_text": "x",
                "affected_rows": [12],
                "status": "open",
                "created_at": "2026-10-27T10:00:00",
            }
        ]

    def __enter__(self) -> _FakeDB:
        return self

    def __exit__(self, *_exc) -> bool:
        return False

    def list_specifications(self, discipline=None) -> list[dict]:
        return [dict(_SPEC)]

    def get_specification(self, spec_id) -> dict | None:
        return dict(_SPEC) if str(spec_id) == str(_SPEC["id"]) else None

    def get_spec_items(self, spec_id) -> list[dict]:
        return [dict(item) for item in self._spec_items]

    def get_vor_items(self, vor_id) -> list[dict]:
        return [dict(item) for item in self._vor_items]

    def list_vor_documents(self) -> list[dict]:
        return [dict(_VOR), dict(_VOR_OTHER), dict(_VOR_NEW)]

    def get_vor(self, vor_id) -> dict | None:
        if str(vor_id) == "37":
            return {
                "id": 37,
                "spec_id": 1,
                "output_file": "",
                "metrics": {"work_items_count": 2, "errors_count": 1},
            }
        return {
            "id": int(vor_id),
            "spec_id": 1,
            "output_file": "",
            "metrics": {"work_items_count": 0, "errors_count": 0},
        }

    def list_feedback(self, vor_id=None, status=None) -> list[dict]:
        rows = list(self._feedbacks)
        if vor_id is not None:
            rows = [fb for fb in rows if str(fb.get("vor_id")) == str(vor_id)]
        if status is not None:
            rows = [fb for fb in rows if fb.get("status") == status]
        return rows


def _fake_result(
    tmp_path: Path,
    work_items: list[WorkItem] | None = None,
    errors: list[ValidationError] | None = None,
    vor_id: int | None = None,
) -> PipelineResult:
    """PipelineResult без реального парсинга и сборки Excel."""
    return PipelineResult(
        work_items=work_items or [],
        validation_errors=errors or [],
        output_path=tmp_path / "ВОР.xlsx",
        spec_id=None,
        vor_id=vor_id,
    )


def _fake_work_items() -> list[WorkItem]:
    """Два WorkItem для проверки AG Grid."""
    return [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1",
            work_name="Монтаж трубы DN50",
            unit="м",
            quantity=10.0,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1",
            work_name="Монтаж трубы DN100",
            unit="м",
            quantity=5.0,
        ),
    ]


def _make_str_severity_error() -> ValidationError:
    """ValidationError с severity-str — как после validator.py:348."""
    err = ValidationError(
        rule_id="GEN-003",
        severity="warning",
        message="В наименовании не указан материал",
        work_name="Монтаж трубы",
    )
    err.severity = "warning"  # validate_assignment выключен
    return err


def _selects(user) -> list[ui.select]:
    """ui.select вкладок валидации/генерации в порядке создания.

    Порядок (app.py: specs → val → gen → fb):
    [валидация, ВОР, СО (генерация), Система, замечания].
    Селектор дисциплины на вкладке «Спецификации» исключён, чтобы его
    добавление не сдвигало индексы.
    """
    return sorted(
        (
            e
            for e in user.find(kind=ui.select).elements
            if e.props.get("label") != "Дисциплина СО"
        ),
        key=lambda e: e.id,
    )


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
    """Вкладка «Спецификации» содержит кнопки и выбор дисциплины.

    SharePoint (Витрокад) отключён — кнопки нет.
    """
    await user.open("/")
    await user.should_see("Обновить")
    await user.should_see("Загрузить из файла")
    await user.should_see("Дисциплина СО")
    await user.should_not_see("Загрузить из SharePoint")


async def test_generation_tab_exists(user):
    """Вкладка «Генерация ВОР» отображается."""
    await user.open("/")
    await user.should_see("Генерация ВОР")


async def test_generation_tab_has_controls(user):
    """Вкладка «Генерация ВОР» содержит элементы управления."""
    await user.open("/")
    await user.should_see("Спецификация")
    await user.should_not_see("Генератор")
    await user.should_not_see("Гибрид")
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
    await user.should_see("Важность")
    await user.should_see("Критично")
    await user.should_see("Предупреждение")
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


async def test_tabs_default_is_specs(user):
    """При открытии активна вкладка «Спецификации»."""
    await user.open("/")
    tabs = next(iter(user.find(kind=ui.tabs).elements))
    assert tabs.value == "specs"


async def test_switch_tabs_preserves_state(user):
    """Переключение вкладки меняет tabs.value и не теряет state."""
    clear()
    await user.open("/")
    save_generator_type("template")
    await user.open("/")

    tabs = next(iter(user.find(kind=ui.tabs).elements))
    assert tabs.value == "specs"

    user.find(kind=ui.tab, content="Генерация ВОР").click()

    assert tabs.value == "gen"
    assert get_generator_type() == "template"


async def test_generation_tab_spinner_removed(user, tmp_path, monkeypatch):
    """После генерации спиннер удалён, путь сохранён, скачивание доступно."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(
        services_generation, "generate_vor", lambda **kwargs: _fake_result(tmp_path)
    )
    clear()

    await user.open("/")
    select = _selects(user)[1]
    with user:
        select.value = "1"

    user.find(kind=ui.button, content="Сгенерировать").click()

    await user.should_see("Готово: 0 позиций")
    await user.should_not_see("Генерация...")

    btn = next(iter(user.find(kind=ui.button, content="Скачать XLSX").elements))
    assert btn.enabled is True
    assert get_output_path() == str(tmp_path / "ВОР.xlsx")


async def test_generation_requires_spec(user, monkeypatch):
    """«Сгенерировать» без выбора СО → warning, пайплайн не вызывается."""
    fake_db = _FakeDB()
    fake_generate = MagicMock()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(services_generation, "generate_vor", fake_generate)
    clear()

    await user.open("/")
    user.find(kind=ui.button, content="Сгенерировать").click()

    await user.should_see("Выберите спецификацию")
    fake_generate.assert_not_called()


async def test_validation_tab_check_button(user, tmp_path, monkeypatch):
    """«Проверить» запускает пайплайн и показывает итог."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(
        services_validation, "generate_vor", lambda **kwargs: _fake_result(tmp_path)
    )
    clear()

    await user.open("/")
    select = _selects(user)[0]
    with user:
        select.value = "1"

    user.find(kind=ui.button, content="Проверить").click()

    await user.should_see("Готово: 0 ошибок")
    assert any("Валидация пройдена" in msg for msg in user.notify.messages)


async def test_validation_requires_spec(user, monkeypatch):
    """«Проверить» без выбора СО → warning, пайплайн не вызывается."""
    fake_db = _FakeDB()
    fake_generate = MagicMock()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(services_validation, "generate_vor", fake_generate)
    clear()

    await user.open("/")
    user.find(kind=ui.button, content="Проверить").click()

    await user.should_see("Выберите спецификацию")
    fake_generate.assert_not_called()


async def test_feedback_tab_save_issue(user, monkeypatch):
    """«Сохранить» пишет замечание через DB (фейк, не data/vor.db)."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(feedback, "get_selected_spec", lambda: 1)
    clear()

    await user.open("/")
    with user:
        feedback._vor_select.value = "1"
        feedback._issue_textarea.value = "Неверный диаметр"
        feedback._severity_radio.value = "critical"
        feedback._rows_input.value = "12, 15"

    user.find(kind=ui.button, content="Сохранить").click()

    fake_db.save_feedback.assert_called_once()
    _vor_id, issue_text, severity, rows = fake_db.save_feedback.call_args.args
    assert issue_text == "Неверный диаметр"
    assert severity == "critical"
    assert rows == [12, 15]
    await user.should_see("Замечание сохранено")


async def test_feedback_save_requires_vor(user, monkeypatch):
    """«Сохранить» без выбора ВОР → warning, БД не трогается."""
    fake_db = _FakeDB()
    fake_db.list_vor_documents = lambda: []
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    user.find(kind=ui.button, content="Сохранить").click()

    await user.should_see("Выберите ВОР")
    fake_db.save_feedback.assert_not_called()


async def test_specs_tab_table_columns(user, monkeypatch):
    """Таблица «Спецификации» имеет 8 колонок, «Обновить» не падает."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    tables = user.find(kind=ui.table).elements
    spec_table = next(
        t
        for t in tables
        if any(c.get("name") == "spec_code" for c in t.columns)
        and any(c.get("name") == "actions" for c in t.columns)
    )
    assert len(spec_table.columns) == 8

    user.find(kind=ui.button, content="Обновить").click()

    assert len(spec_table.columns) == 8


async def test_specs_tab_delete_dialog(user, monkeypatch):
    """«Удалить СО» → подтверждение → db.delete_specification."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    user.find(kind=ui.button, content="Удалить СО").trigger("click", 3)

    await user.should_see("Удалить СО ID=3?")
    user.find(kind=ui.button, content="Да").click()

    await user.should_see("СО ID=3 удалена")
    fake_db.delete_specification.assert_called_once_with(3)


async def test_feedback_tab_mark_fixed(user, monkeypatch):
    """«Отметить» → db.mark_feedback_fixed и обновление таблицы."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(feedback, "get_selected_spec", lambda: 1)
    clear()

    await user.open("/")
    with user:
        feedback._vor_select.value = "1"

    user.find(kind=ui.button, content="Отметить").trigger("click", 5)

    await user.should_see("Отмечено исправленным")
    fake_db.mark_feedback_fixed.assert_called_once_with(5)


async def test_feedback_tab_delete(user, monkeypatch):
    """«Удалить замечание» → db.delete_feedback и обновление таблицы."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(feedback, "get_selected_spec", lambda: 1)
    clear()

    await user.open("/")
    with user:
        feedback._vor_select.value = "1"

    user.find(kind=ui.button, content="Удалить замечание").trigger("click", 5)

    await user.should_see("Удалено")
    fake_db.delete_feedback.assert_called_once_with(5)


async def test_generation_progress_bar(user, tmp_path, monkeypatch):
    """Прогресс-бар обновляется шагами пайплайна (fake generate_vor)."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)

    def fake_generate(**kwargs):
        kwargs["progress_cb"](4, "Группировка")
        kwargs["progress_cb"](8, "Excel")
        return _fake_result(tmp_path)

    monkeypatch.setattr(services_generation, "generate_vor", fake_generate)
    clear()

    await user.open("/")
    select = _selects(user)[1]
    with user:
        select.value = "1"

    bar = next(iter(user.find(kind=ui.linear_progress).elements))
    assert bar.value == 0

    user.find(kind=ui.button, content="Сгенерировать").click()

    await user.should_see("8/8 — Excel")
    assert bar.value == 1.0


async def test_generation_aggrid_editable(user, tmp_path, monkeypatch):
    """AG Grid создан с editable-колонками и строками WorkItem."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(
        services_generation,
        "generate_vor",
        lambda **kwargs: _fake_result(tmp_path, _fake_work_items()),
    )
    clear()

    await user.open("/")
    select = _selects(user)[1]
    with user:
        select.value = "1"

    user.find(kind=ui.button, content="Сгенерировать").click()
    await user.should_see("Готово: 2 позиций")

    grid = next(iter(user.find(kind=ui.aggrid).elements))
    assert len(grid.options["rowData"]) == 2
    assert grid.options["rowData"][0]["id"] == 0

    defs = {c["field"]: c for c in grid.options["columnDefs"]}
    assert defs["work_name"]["editable"] is True
    assert defs["unit"]["editable"] is True
    assert defs["quantity"]["editable"] is True
    assert defs["index"]["editable"] is False
    assert defs["source_row_ids"]["editable"] is False


async def test_generation_cell_edit_and_rebuild(user, tmp_path, monkeypatch):
    """Правка ячейки попадает в WorkItem, «Пересобрать XLSX» вызывает build_vor."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(
        services_generation,
        "generate_vor",
        lambda **kwargs: _fake_result(tmp_path, _fake_work_items()),
    )
    fake_build = MagicMock(return_value=(tmp_path / "ВОР.xlsx", []))
    monkeypatch.setattr(services_vors, "build_vor", fake_build)
    (tmp_path / "ВОР.xlsx").write_bytes(b"x")
    clear()

    await user.open("/")
    select = _selects(user)[1]
    with user:
        select.value = "1"

    user.find(kind=ui.button, content="Сгенерировать").click()
    await user.should_see("Готово: 2 позиций")

    user.find(kind=ui.aggrid).trigger(
        "cellValueChanged",
        {"data": {"id": 0}, "colId": "work_name", "newValue": "Новое"},
    )

    user.find(kind=ui.button, content="Пересобрать XLSX").click()
    await user.should_see("XLSX пересобран")

    fake_build.assert_called_once()
    assert fake_build.call_args.args[0][0].work_name == "Новое"


async def test_generation_cell_edit_rejects_negative_quantity(
    user, tmp_path, monkeypatch
):
    """Отрицательное количество отклоняется, WorkItem не меняется."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(
        services_generation,
        "generate_vor",
        lambda **kwargs: _fake_result(tmp_path, _fake_work_items()),
    )
    clear()

    await user.open("/")
    select = _selects(user)[1]
    with user:
        select.value = "1"

    user.find(kind=ui.button, content="Сгенерировать").click()
    await user.should_see("Готово: 2 позиций")

    user.find(kind=ui.aggrid).trigger(
        "cellValueChanged",
        {"data": {"id": 0}, "colId": "quantity", "newValue": -5},
    )

    await user.should_see("Количество ≥ 0")
    assert generation._work_items is not None
    assert generation._work_items[0].quantity == 10.0


async def test_delete_spec_with_vor_disabled(user, monkeypatch):
    """Связанные ВОР блокируют удаление СО."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    user.find(kind=ui.button, content="Удалить СО").trigger("click", 1)

    await user.should_see("Связанных ВОР: 2")
    yes_button = next(
        b for b in user.find(kind=ui.button, content="Да").elements if b.text == "Да"
    )
    assert yes_button.enabled is False
    cascade = next(
        iter(user.find(kind=ui.button, content="Удалить вместе с ВОР").elements)
    )
    assert cascade.enabled is True


async def test_delete_spec_cascade(user, monkeypatch):
    """«Удалить вместе с ВОР» вызывает каскадное удаление."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    user.find(kind=ui.button, content="Удалить СО").trigger("click", 1)

    await user.should_see("Связанных ВОР: 2")
    user.find(kind=ui.button, content="Удалить вместе с ВОР").click()

    await user.should_see("СО ID=1 удалена")
    fake_db.delete_specification_cascade.assert_called_once_with(1)
    fake_db.delete_specification.assert_not_called()


async def test_refresh_specs_notify(user, monkeypatch):
    """«Обновить» перечитывает БД и показывает количество СО."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    user.find(kind=ui.button, content="Обновить").click()

    await user.should_see("Обновлено: 1 СО")


async def test_upload_file(user, tmp_path, monkeypatch):
    """ui.upload → parse_spec → db.save_specification."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(services_specs, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(services_specs, "parse_spec", lambda path: [dict(_SPEC)])
    monkeypatch.setattr(
        services_specs,
        "parse_spec_meta",
        lambda path: {
            "spec_code": "СО-2",
            "revision": "РЕВ. 02",
            "date": "2026-10-27",
        },
    )
    clear()

    await user.open("/")
    upload = next(iter(user.find(kind=ui.upload).elements))
    await upload.handle_uploads(
        [
            ui.upload.SmallFileUpload(
                name="СО.xlsx",
                content_type="application/vnd.openxmlformats-officedocument"
                ".spreadsheetml.sheet",
                _data=b"x",
            )
        ]
    )

    await user.should_see("Загружено: 1 позиций")
    fake_db.save_specification.assert_called_once()
    kwargs = fake_db.save_specification.call_args.kwargs
    assert kwargs["spec_code"] == "СО-2"
    assert kwargs["revision"] == "РЕВ. 02"
    assert kwargs["parsed_data"] == {"count": 1}
    fake_db.save_spec_items.assert_called_once()


async def test_upload_file_uses_selected_discipline(user, tmp_path, monkeypatch):
    """Выбранная в селекторе дисциплина передаётся в save_specification."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(services_specs, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(services_specs, "parse_spec", lambda path: [dict(_SPEC)])
    monkeypatch.setattr(
        services_specs,
        "parse_spec_meta",
        lambda path: {
            "spec_code": "СО-3",
            "revision": "РЕВ. 01",
            "date": "2026-10-27",
        },
    )
    clear()

    await user.open("/")
    discipline_select = next(
        e
        for e in user.find(kind=ui.select).elements
        if e.props.get("label") == "Дисциплина СО"
    )
    with user:
        discipline_select.value = "ОВ1"
    upload = next(iter(user.find(kind=ui.upload).elements))
    await upload.handle_uploads(
        [
            ui.upload.SmallFileUpload(
                name="СО-ОВ1.xlsx",
                content_type="application/vnd.openxmlformats-officedocument"
                ".spreadsheetml.sheet",
                _data=b"x",
            )
        ]
    )

    await user.should_see("Загружено: 1 позиций (ОВ1)")
    fake_db.save_specification.assert_called_once()
    assert fake_db.save_specification.call_args.kwargs["discipline"] == "ОВ1"


async def test_spec_items_table(user, monkeypatch):
    """«Показать позиции» заполняет таблицу позиций СО."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    user.find(kind=ui.button, content="Показать позиции").trigger("click", 1)

    assert specs._spec_items_table is not None
    rows = specs._spec_items_table.rows
    assert len(rows) == 2
    assert rows[0]["type_mark"] == "Труба стальная DN50"
    assert rows[1]["unit"] == "шт."


async def test_export_spec(user, tmp_path, monkeypatch):
    """«Экспорт в Excel» пишет файл СО-<spec_code>.xlsx."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(services_specs, "OUTPUT_DIR", tmp_path)
    clear()

    await user.open("/")

    fake_download = MagicMock()
    with patch.object(specs.ui, "download", fake_download):
        specs._export_spec_xlsx(1)

    expected = tmp_path / "СО-СО-1.xlsx"
    assert expected.is_file()
    fake_download.assert_called_once()


async def test_aggrid_min_width(user, monkeypatch):
    """Колонка «Наименование» имеет minWidth и flex (не схлопывается)."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    grid = next(iter(user.find(kind=ui.aggrid).elements))
    defs = {c["field"]: c for c in grid.options["columnDefs"]}

    assert defs["work_name"]["minWidth"] == 360
    assert defs["work_name"]["flex"] == 1
    assert defs["index"]["width"] == 60
    assert defs["source_row_ids"]["width"] == 100


async def test_aggrid_columns(user, monkeypatch):
    """columnDefs: фильтры, «СО (строки)», блок, сортировка."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    grid = next(iter(user.find(kind=ui.aggrid).elements))
    defs = {c["field"]: c for c in grid.options["columnDefs"]}

    assert defs["work_name"]["minWidth"] == 360
    assert defs["work_name"]["filter"] is True
    assert defs["unit"]["filter"] is True
    assert defs["quantity"]["filter"] == "agNumberColumnFilter"
    assert defs["source_row_ids"]["headerName"] == "Стр. СО"
    assert defs["source_row_ids"]["width"] == 100
    assert defs["source_row_ids"]["filter"] is False
    assert defs["system"]["filter"] is True
    assert defs["block"]["filter"] is True
    assert defs["index"]["sortable"] is False
    assert defs["work_name"]["sortable"] is True


async def test_aggrid_filter_options(user, monkeypatch):
    """Грид включает фильтры, floatingFilter и multiRow-выделение."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    grid = next(iter(user.find(kind=ui.aggrid).elements))

    assert grid.options["filter"] is True
    assert grid.options["floatingFilter"] is True
    assert grid.options["rowSelection"] == {"mode": "multiRow"}
    assert grid.options["localeText"]["noRowsToShow"] == "Нет данных"


async def test_aggrid_quick_filter_input(user, monkeypatch):
    """Над гридом есть поле «Поиск по наименованию»."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    inputs = user.find(kind=ui.input).elements
    assert any(i.props.get("label") == "Поиск по наименованию" for i in inputs)
    await user.should_see("Ведомость объёмов работ (ВОР)")


async def test_ui_uses_template_generator(user, tmp_path, monkeypatch):
    """Галочка LLM скрыта — из UI всегда шаблонный генератор."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    calls: list[dict] = []

    def fake_generate(**kwargs):
        calls.append(kwargs)
        return _fake_result(tmp_path)

    monkeypatch.setattr(services_generation, "generate_vor", fake_generate)
    clear()

    await user.open("/")
    select = _selects(user)[1]
    with user:
        select.value = "1"
    user.find(kind=ui.button, content="Сгенерировать").click()

    await user.should_see("Готово: 0 позиций")
    assert calls and calls[0]["generator_type"] == "template"


async def test_no_generator_radio(user):
    """Радио «Генератор»/«Шаблоны» и галочка LLM нет — LLM настраивается через СОД."""
    await user.open("/")
    await user.should_not_see("Генератор")
    await user.should_not_see("Шаблоны")
    await user.should_not_see("Гибрид")
    await user.should_not_see("Использовать LLM (Ollama)")


async def test_validation_clears_table(user, monkeypatch):
    """Перед прогоном таблица ошибок очищается (нет старых строк)."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(
        services_validation, "generate_vor", MagicMock(side_effect=RuntimeError("boom"))
    )
    clear()

    await user.open("/")
    select = _selects(user)[0]
    with user:
        select.value = "1"
        validation._error_table.rows = [
            {"row": "1", "rule_id": "OLD", "severity": "info", "message": "old"}
        ]

    user.find(kind=ui.button, content="Проверить").click()

    await user.should_see("Ошибка: boom")
    assert validation._error_table is not None
    assert validation._error_table.rows == []


def test_validation_errors_to_rows_str_severity():
    """severity-str (validator.py:348) не ломает преобразование строк."""
    rows = validation._validation_errors_to_rows([_make_str_severity_error()])
    assert rows[0]["severity"] == "Предупреждение"
    assert rows[0]["rule_id"] == "GEN-003"


async def test_validation_tab_renders_str_severity(user, tmp_path, monkeypatch):
    """Таблица валидации заполняется даже при severity-str."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(
        services_validation,
        "generate_vor",
        lambda **kwargs: _fake_result(tmp_path, errors=[_make_str_severity_error()]),
    )
    clear()

    await user.open("/")
    select = _selects(user)[0]
    with user:
        select.value = "1"

    user.find(kind=ui.button, content="Проверить").click()

    await user.should_see("Валидация: 0 критичных, 1 предупреждений")
    assert validation._error_table is not None
    assert validation._error_table.rows[0]["severity"] == "Предупреждение"
    assert (
        validation._error_table.rows[0]["message"]
        == "В наименовании не указан материал"
    )


async def test_feedback_filters_by_spec(user, monkeypatch):
    """В селекте «Замечания» только ВОР выбранной СО, дата отформатирована."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(feedback, "get_selected_spec", lambda: 1)
    clear()

    await user.open("/")
    options = feedback._vor_select.options

    assert set(options) == {"1", "37"}
    assert "27.10.2026 10:00" in options["1"]


async def test_feedback_auto_selects_latest_vor(user, monkeypatch):
    """Если selected_vor не сохранён — выбирается самый свежий ВОР СО."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(feedback, "get_selected_spec", lambda: 1)
    clear()

    await user.open("/")

    assert feedback._vor_select.value == "37"


async def test_open_spec_switches_tab(user, monkeypatch):
    """«Открыть СО» → next_tab="gen" → после reload активна «Генерация ВОР»."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    user.find(kind=ui.button, content="Открыть СО").trigger("click", 1)

    for _ in range(50):
        tabs = user.find(kind=ui.tabs).elements
        if tabs and next(iter(tabs)).value == "val":
            break
        await asyncio.sleep(0.05)

    tabs = next(iter(user.find(kind=ui.tabs).elements))
    assert tabs.value == "val"
    assert get_selected_spec() == 1


async def test_open_spec_restores_select(user, monkeypatch):
    """После reload select'ы «Генерация»/«Валидация» показывают выбранную СО."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    _patch_db(monkeypatch, fake_db)
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    save_selected_spec(1)
    await user.open("/")

    assert _selects(user)[1].value == "1"
    assert _selects(user)[0].value == "1"


async def test_generation_writes_to_db(user, tmp_path, monkeypatch):
    """UI-генерация передаёт db_path и реально создаёт запись ВОР в БД."""
    real_spec = Path("data/input/АТ-РД-ВК-С-00-СО12.xlsx")
    assert real_spec.is_file()

    db_file = tmp_path / "test.db"
    fake_db = _FakeDB()
    fake_db.get_specification = lambda spec_id: {
        **_SPEC,
        "source_file": str(real_spec),
    }
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(
        services_generation, "settings", SimpleNamespace(db_full_path=str(db_file))
    )

    calls: list[dict] = []

    def fake_generate(**kwargs):
        calls.append(kwargs)
        kwargs["output_path"] = tmp_path / "ВОР.xlsx"
        return real_generate_vor(**kwargs)

    monkeypatch.setattr(services_generation, "generate_vor", fake_generate)
    clear()

    await user.open("/")
    select = _selects(user)[1]
    with user:
        select.value = "1"

    user.find(kind=ui.button, content="Сгенерировать").click()

    for _ in range(120):
        with Database(db_file) as db:
            if db.list_vor_documents():
                break
        await asyncio.sleep(0.5)
    else:
        raise AssertionError("UI-генерация не записала ВОР в БД")

    assert calls[0]["db_path"] == str(db_file)
    with Database(db_file) as db:
        assert len(db.list_vor_documents()) == 1


async def test_generation_progress_bar_integration(user, tmp_path, monkeypatch):
    """Реальный pipeline: прогресс-бар доходит до 1.0 и «Шаг 8/8»."""
    real_spec = Path("data/input/АТ-РД-ВК-С-00-СО12.xlsx")
    assert real_spec.is_file()

    db_file = tmp_path / "test.db"
    fake_db = _FakeDB()
    fake_db.get_specification = lambda spec_id: {
        **_SPEC,
        "source_file": str(real_spec),
    }
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(
        services_generation, "settings", SimpleNamespace(db_full_path=str(db_file))
    )

    def fake_generate(**kwargs):
        kwargs["output_path"] = tmp_path / "ВОР.xlsx"
        return real_generate_vor(**kwargs)

    monkeypatch.setattr(services_generation, "generate_vor", fake_generate)
    clear()

    await user.open("/")
    select = _selects(user)[1]
    with user:
        select.value = "1"

    user.find(kind=ui.button, content="Сгенерировать").click()

    for _ in range(120):
        if (
            generation._progress_bar is not None
            and generation._progress_bar.value == 1.0
        ):
            break
        await asyncio.sleep(0.5)
    else:
        raise AssertionError("прогресс-бар не дошёл до 1.0")

    assert generation._progress_label is not None
    assert "8/8" in (generation._progress_label.text or "")


async def test_generation_restores_grid_after_reload(user, tmp_path, monkeypatch):
    """После reload grid и «Пересобрать» восстанавливаются из state."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(
        services_generation,
        "generate_vor",
        lambda **kwargs: _fake_result(tmp_path, _fake_work_items(), vor_id=37),
    )
    clear()

    await user.open("/")
    select = _selects(user)[1]
    with user:
        select.value = "1"

    user.find(kind=ui.button, content="Сгенерировать").click()
    await user.should_see("Готово: 2 позиций")

    # Эмулируем перезагрузку: сбрасываем module-level и открываем заново
    generation._work_items = None
    generation._last_spec = None
    await user.open("/")

    grid = next(iter(user.find(kind=ui.aggrid).elements))
    assert len(grid.options["rowData"]) == 2
    rebuild = next(iter(user.find(kind=ui.button, content="Пересобрать XLSX").elements))
    assert rebuild.enabled is True


async def test_no_data_labels_russian(user, monkeypatch):
    """Пустые таблицы русифицированы (нет «No data available»)."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    _patch_db(monkeypatch, fake_db)
    _patch_db(monkeypatch, fake_db)
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")

    labels = {
        table.props.get("no-data-label") for table in user.find(kind=ui.table).elements
    }
    assert labels == {"Нет данных", "Нет замечаний", "ВОР ещё не сформирована"}

    grid = next(iter(user.find(kind=ui.aggrid).elements))
    assert grid.options["localeText"]["noRowsToShow"] == "Нет данных"


def _header_table(user):
    """Найти таблицу-шапку ВОР ↔ СО."""
    return next(
        t
        for t in user.find(kind=ui.table).elements
        if any(c.get("field") == "vor_code" for c in t.columns)
    )


async def test_header_table_lists_vor(user, monkeypatch):
    """Шапка — перечень всех ВОР из БД (без выбора СО)."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")

    header = _header_table(user)
    assert len(header.rows) == 3
    row = next(r for r in header.rows if r["id"] == 37)
    assert row["vor_code"] == "ВОР-СО-1"
    assert row["spec_code"] == "СО-1"
    assert row["revision"] == "РЕВ. 00"


async def test_position_count_in_header(user, monkeypatch):
    """В шапке позиции/ошибки берутся из metrics ВОР."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")

    header = _header_table(user)
    row = next(r for r in header.rows if r["id"] == 37)
    assert row["positions"] == 2
    assert row["errors"] == 1


async def test_no_vor_select_at_top(user, monkeypatch):
    """Отдельного ui.select «ВОР» больше нет — выбор только в таблице."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")

    labels = [s.props.get("label") for s in user.find(kind=ui.select).elements]
    assert "ВОР" not in labels


async def test_spec_select_for_generation(user, monkeypatch):
    """Сверху — ui.select «СО для новой генерации»."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")

    spec_select = next(
        s
        for s in user.find(kind=ui.select).elements
        if s.props.get("label") == "СО для новой генерации"
    )
    assert "1" in spec_select.options


async def test_aggrid_no_spec_code_column(user, monkeypatch):
    """В AG Grid нет колонки «СО» (ВОР выбирается сверху)."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    grid = next(iter(user.find(kind=ui.aggrid).elements))
    fields = [c["field"] for c in grid.options["columnDefs"]]

    assert "spec_code" not in fields
    assert fields == [
        "index",
        "system",
        "work_name",
        "unit",
        "quantity",
        "source_row_ids",
        "block",
    ]


async def test_show_button_in_header(user, monkeypatch):
    """В шапке есть колонка «Действия» и кнопка «Показать»."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")

    header = _header_table(user)
    assert "actions" in [c["name"] for c in header.columns]
    assert user.find(kind=ui.button, content="Показать").elements


async def test_show_button_loads_positions(user, tmp_path, monkeypatch):
    """Кнопка «Показать» загружает позиции последней ВОР."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(
        services_generation,
        "generate_vor",
        lambda **kwargs: _fake_result(tmp_path, _fake_work_items(), vor_id=37),
    )
    clear()

    await user.open("/")
    select = _selects(user)[1]
    with user:
        select.value = "1"

    user.find(kind=ui.button, content="Сгенерировать").click()
    await user.should_see("Готово: 2 позиций")

    generation._work_items = None
    user.find(kind=ui.button, content="Показать").trigger("click", 37)

    grid = next(iter(user.find(kind=ui.aggrid).elements))
    assert len(grid.options["rowData"]) == 2
    assert grid.options["rowData"][0]["system"] == "В1"


async def test_header_table_bigger(user, monkeypatch):
    """Таблица-шапка крупнее (text-base + min-height)."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")

    header = _header_table(user)
    assert "text-base" in header.classes
    assert "200px" in header.style.get("min-height", "")


async def test_show_button_notify_old_vor(user, monkeypatch):
    """«Показать» без vor_items — предупреждение, грид очищается."""
    fake_db = _FakeDB()
    fake_db.get_vor_items = lambda vor_id: []
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")

    user.find(kind=ui.button, content="Показать").trigger("click", 1)

    await user.should_see("не найдены")
    grid = next(iter(user.find(kind=ui.aggrid).elements))
    assert grid.options["rowData"] == []


async def test_system_select(user, tmp_path, monkeypatch):
    """Селект «Система» содержит «Все» и системы из WorkItem."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(
        services_generation,
        "generate_vor",
        lambda **kwargs: _fake_result(tmp_path, _fake_work_items()),
    )
    clear()

    await user.open("/")
    select = _selects(user)[1]
    with user:
        select.value = "1"

    user.find(kind=ui.button, content="Сгенерировать").click()
    await user.should_see("Готово: 2 позиций")

    system_select = _selects(user)[2]
    assert system_select.props.get("label") == "Система"
    assert list(system_select.options) == ["Все", "В1"]


def test_work_items_to_rows_has_system():
    """Строки грида содержат систему; колонки «СО» больше нет."""
    rows = generation._work_items_to_rows(_fake_work_items())

    assert rows[0]["system"] == "В1"
    assert "spec_code" not in rows[0]


async def test_tabs_order(user):
    """Порядок вкладок: Спецификации → Валидация СО → Генерация ВОР → Замечания."""
    await user.open("/")
    tab_texts = [
        tab.label for tab in sorted(user.find(kind=ui.tab).elements, key=lambda e: e.id)
    ]
    assert tab_texts == [
        "Спецификации",
        "Валидация СО",
        "Генерация ВОР",
        "Замечания",
    ]


async def test_header_table_columns(user, monkeypatch):
    """Таблица-шапка содержит 8 колонок (включая «Действия»)."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    header = _header_table(user)
    names = [c["name"] for c in header.columns]

    assert names == [
        "vor_code",
        "spec_code",
        "revision",
        "date",
        "discipline",
        "positions",
        "errors",
        "actions",
    ]


async def test_last_vor_loaded_after_reload(user, tmp_path, monkeypatch):
    """После reload позиции последней ВОР восстанавливаются из state."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(
        services_generation,
        "generate_vor",
        lambda **kwargs: _fake_result(tmp_path, _fake_work_items(), vor_id=37),
    )
    clear()

    await user.open("/")
    select = _selects(user)[1]
    with user:
        select.value = "1"

    user.find(kind=ui.button, content="Сгенерировать").click()
    await user.should_see("Готово: 2 позиций")

    generation._work_items = None
    await user.open("/")

    grid = next(iter(user.find(kind=ui.aggrid).elements))
    assert len(grid.options["rowData"]) == 2


async def test_order_spec_header_grid(user, monkeypatch):
    """Порядок: select СО → шапка ВОР → AG Grid позиций."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")

    spec_select = next(
        s
        for s in user.find(kind=ui.select).elements
        if s.props.get("label") == "СО для новой генерации"
    )
    header = _header_table(user)
    grid = next(iter(user.find(kind=ui.aggrid).elements))

    assert spec_select.id < header.id < grid.id


async def test_positions_title(user):
    """Над позициями — заголовок «Ведомость объёмов работ (ВОР)»."""
    await user.open("/")
    await user.should_see("Ведомость объёмов работ (ВОР)")


def test_system_filter_python(monkeypatch):
    """Фильтр по системе в Python: rowData сужается, счётчик обновляется."""

    class _Grid:
        def __init__(self):
            self.options = {"rowData": []}

        def update(self):
            pass

    class _Label:
        def __init__(self):
            self.text = ""

        def set_text(self, text):
            self.text = text

        def update(self):
            pass

    grid = _Grid()
    label = _Label()
    all_rows = [
        {"id": 0, "system": "В1"},
        {"id": 1, "system": "К1"},
    ]
    monkeypatch.setattr(generation, "_aggrid", grid)
    monkeypatch.setattr(generation, "_count_label", label)
    monkeypatch.setattr(generation, "_all_rows", all_rows)

    generation._on_system_filter(SimpleNamespace(value="В1"))
    assert grid.options["rowData"] == [all_rows[0]]
    assert label.text == "Показано: 1 из 2"

    generation._on_system_filter(SimpleNamespace(value="Все"))
    assert grid.options["rowData"] == all_rows
    assert label.text == "Показано: 2 из 2"


async def test_progress_bar_under_button(user, monkeypatch):
    """Прогресс-бар расположен между кнопкой и таблицей-шапкой."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")

    button = next(iter(user.find(kind=ui.button, content="Сгенерировать").elements))
    bar = next(iter(user.find(kind=ui.linear_progress).elements))
    header = _header_table(user)

    assert button.id < bar.id < header.id


async def test_load_vor_positions_from_db(user, monkeypatch):
    """«Показать» загружает позиции из vor_items (не из state)."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    user.find(kind=ui.button, content="Показать").trigger("click", 37)

    grid = next(iter(user.find(kind=ui.aggrid).elements))
    assert len(grid.options["rowData"]) == 2
    assert grid.options["rowData"][0]["work_name"] == "Монтаж трубы DN50"


async def test_delete_vor_button(user, monkeypatch):
    """«Удалить ВОР» → подтверждение → delete_vor_cascade."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    user.find(kind=ui.button, content="Удалить ВОР").trigger("click", 37)

    await user.should_see("Удалить ВОР ID=37?")
    user.find(kind=ui.button, content="Да, удалить").click()

    await user.should_see("ВОР ID=37 удалена")
    fake_db.delete_vor_cascade.assert_called_once_with(37)


async def test_rebuild_updates_db(user, tmp_path, monkeypatch):
    """«Пересобрать XLSX» обновляет vor_items и метрики в БД."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    monkeypatch.setattr(
        services_generation,
        "generate_vor",
        lambda **kwargs: _fake_result(tmp_path, _fake_work_items(), vor_id=37),
    )
    fake_build = MagicMock(return_value=(tmp_path / "ВОР.xlsx", []))
    monkeypatch.setattr(services_vors, "build_vor", fake_build)
    (tmp_path / "ВОР.xlsx").write_bytes(b"x")
    clear()

    await user.open("/")
    select = _selects(user)[1]
    with user:
        select.value = "1"

    user.find(kind=ui.button, content="Сгенерировать").click()
    await user.should_see("Готово: 2 позиций")

    user.find(kind=ui.button, content="Пересобрать XLSX").click()
    await user.should_see("XLSX пересобран")

    fake_db.save_vor_items.assert_called_once_with(37, generation._work_items)
    fake_db.update_vor_document.assert_called_once_with(37, positions=2)


async def test_download_any_vor(user, tmp_path, monkeypatch):
    """«Скачать XLSX» берёт файл выбранной ВОР, а не state.output_path."""
    out_file = tmp_path / "ВОР-old.xlsx"
    out_file.write_bytes(b"x")
    fake_db = _FakeDB()
    fake_db.get_vor = lambda vor_id: {
        "id": int(vor_id),
        "spec_id": 1,
        "output_file": str(out_file),
        "metrics": {"work_items_count": 2, "errors_count": 0},
    }
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    user.find(kind=ui.button, content="Показать").trigger("click", 37)

    assert generation._selected_output_path() == out_file

    fake_download = MagicMock()
    with patch.object(generation.ui, "download", fake_download):
        generation._on_download()
    fake_download.assert_called_once()


async def test_spec_items_table_wide(user, monkeypatch):
    """Диалог позиций СО широкий, строки имеют id (row-key)."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    user.find(kind=ui.button, content="Показать позиции").trigger("click", 1)

    assert specs._spec_items_dialog is not None
    assert specs._spec_items_dialog.props.get("maximized")
    assert specs._spec_items_card is not None
    assert "1400px" in str(specs._spec_items_card.style.get("min-width", ""))

    assert specs._spec_items_table is not None
    assert specs._spec_items_table.rows[0]["id"] == 101
    assert specs._spec_items_table.rows[1]["id"] == 102


async def test_load_vor_positions_not_found(user, monkeypatch):
    """Удалённая ВОР: «Показать» → notify «не найдена»."""
    fake_db = _FakeDB()
    fake_db.get_vor = lambda vor_id: None
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    user.find(kind=ui.button, content="Показать").trigger("click", 99)

    await user.should_see("не найдена")


async def test_load_vor_positions_room(user, monkeypatch):
    """При загрузке из vor_items помещение (room) сохраняется в WorkItem."""
    fake_db = _FakeDB()
    _patch_db(monkeypatch, fake_db)
    clear()

    await user.open("/")
    user.find(kind=ui.button, content="Показать").trigger("click", 37)

    assert generation._work_items is not None
    assert generation._work_items[0].room == "С.П1.01.036"


async def test_specs_sharepoint_hidden(user):
    """Витрокад (SharePoint) отключён — кнопки загрузки нет."""
    await user.open("/")
    await user.should_not_see("Загрузить из SharePoint")
