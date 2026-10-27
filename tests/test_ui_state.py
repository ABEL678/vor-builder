"""Юнит-тесты для vor/ui/state.py.

Проверяют работу обёртки над app.storage.user:
- roundtrip save → get
- default значения
- clear
- fallback при недоступном storage

Этап: 2.6
"""

import pytest

from vor.models import Discipline, WorkItem
from vor.ui import state as state_mod
from vor.ui.state import (
    KEY_GENERATOR_TYPE,
    KEY_LAST_SPEC_ID,
    KEY_LAST_VOR_ID,
    KEY_OUTPUT_PATH,
    KEY_SELECTED_SPEC,
    KEY_SELECTED_VOR,
    KEY_WORK_ITEMS,
    clear,
    get_generator_type,
    get_last_spec_id,
    get_last_vor_id,
    get_output_path,
    get_selected_spec,
    get_selected_vor,
    get_work_items,
    is_restoring,
    safe_set,
    save_generator_type,
    save_last_spec_id,
    save_last_vor_id,
    save_output_path,
    save_selected_spec,
    save_selected_vor,
    save_work_items,
)


@pytest.fixture(autouse=True)
def _clear_state():
    """Очистить state до и после каждого теста."""
    clear()
    yield
    clear()


def test_set_get_roundtrip():
    """save_selected_spec(42) → get_selected_spec() == 42."""
    save_selected_spec(42)
    assert get_selected_spec() == 42


def test_selected_spec_default_none():
    """get_selected_spec() без сохранения возвращает None."""
    assert get_selected_spec() is None


def test_generator_type_default_template():
    """get_generator_type() без сохранения возвращает 'template'."""
    assert get_generator_type() == "template"


def test_save_selected_spec_none():
    """save_selected_spec(None) → get_selected_spec() is None."""
    save_selected_spec(42)
    save_selected_spec(None)
    assert get_selected_spec() is None


def test_generator_type_hybrid_normalized_to_template():
    """Старый state "hybrid" читается как "template" (этап 6 не реализован)."""
    save_generator_type("hybrid")
    assert get_generator_type() == "template"


def test_clear_resets_to_default():
    """clear() сбрасывает все значения к default."""
    save_selected_spec(99)
    save_selected_vor(7)
    save_generator_type("hybrid")
    save_output_path("data/output/x.xlsx")
    clear()
    assert get_selected_spec() is None
    assert get_selected_vor() is None
    assert get_generator_type() == "template"
    assert get_output_path() is None


def test_selected_vor_roundtrip():
    """save_selected_vor(7) → get_selected_vor() == 7."""
    save_selected_vor(7)
    assert get_selected_vor() == 7


def test_output_path_roundtrip():
    """save_output_path → get_output_path возвращает ту же строку."""
    save_output_path("data/output/ВОР-Х.xlsx")
    assert get_output_path() == "data/output/ВОР-Х.xlsx"


def test_output_path_clear():
    """save_output_path(None) сбрасывает сохранённый путь."""
    save_output_path("data/output/ВОР-Х.xlsx")
    save_output_path(None)
    assert get_output_path() is None


def _make_work_item() -> WorkItem:
    """Создать WorkItem для тестов state."""
    return WorkItem(
        source_row_ids=[1, 2],
        discipline=Discipline.ВК,
        block="Трубопроводы",
        system="В1",
        work_name="Монтаж трубы DN50",
        unit="м",
        quantity=10.0,
    )


def test_work_items_roundtrip():
    """save_work_items → get_work_items возвращает JSON-словари."""
    save_work_items([_make_work_item()])
    items = get_work_items()
    assert items is not None
    assert len(items) == 1
    assert items[0]["discipline"] == "ВК"
    assert items[0]["work_name"] == "Монтаж трубы DN50"


def test_work_items_clear():
    """save_work_items(None) сбрасывает сохранённые позиции."""
    save_work_items([_make_work_item()])
    save_work_items(None)
    assert get_work_items() is None


def test_fallback_stores_values_when_storage_unavailable(monkeypatch):
    """_fallback реально хранит значения, когда storage недоступен.

    Monkeypatchит app.storage.user на заглушку, которая бросает
    RuntimeError, проверяет что save/get работают через _fallback.
    """

    class _BrokenStorage:
        """Заглушка, которая бросает RuntimeError на любом действии."""

        @staticmethod
        def get(*_args, **_kwargs):
            raise RuntimeError("unavailable")

        @staticmethod
        def __setitem__(*_args, **_kwargs):
            raise RuntimeError("unavailable")

        @staticmethod
        def clear(*_args, **_kwargs):
            raise RuntimeError("unavailable")

    monkeypatch.setattr(
        state_mod.app,
        "storage",
        type("S", (), {"user": _BrokenStorage()})(),
    )

    save_selected_spec(42)
    assert get_selected_spec() == 42

    save_selected_vor(7)
    assert get_selected_vor() == 7

    save_generator_type("hybrid")
    assert get_generator_type() == "template"

    save_output_path("data/output/x.xlsx")
    assert get_output_path() == "data/output/x.xlsx"


def test_safe_set_suppresses_on_change():
    """safe_set выставляет is_restoring() на время set_value."""
    calls: list[tuple[bool, object]] = []

    class _Element:
        def __init__(self):
            self.value = None

        def set_value(self, value):
            calls.append((is_restoring(), value))
            self.value = value

        def update(self):
            pass

    element = _Element()
    assert is_restoring() is False

    safe_set(element, "hybrid")

    assert element.value == "hybrid"
    assert calls == [(True, "hybrid")]
    assert is_restoring() is False


def test_last_spec_id_roundtrip():
    """save_last_spec_id/get_last_spec_id: int ↔ str."""
    save_last_spec_id(32)
    assert get_last_spec_id() == 32
    save_last_spec_id(None)
    assert get_last_spec_id() is None


def test_last_vor_id_roundtrip():
    """save_last_vor_id/get_last_vor_id: int ↔ str."""
    save_last_vor_id(39)
    assert get_last_vor_id() == 39
    save_last_vor_id(None)
    assert get_last_vor_id() is None


def test_keys_are_constants():
    """Константы KEY_* определены и не пустые."""
    assert KEY_SELECTED_SPEC
    assert KEY_SELECTED_VOR
    assert KEY_GENERATOR_TYPE
    assert KEY_OUTPUT_PATH == "output_path"
    assert KEY_WORK_ITEMS == "work_items"
    assert KEY_LAST_SPEC_ID == "last_spec_id"
    assert KEY_LAST_VOR_ID == "last_vor_id"
