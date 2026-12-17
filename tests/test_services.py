"""Юнит-тесты сервисного слоя ``vor.services``.

Проверяют обёртки над БД/пайплайном: спецификации, ВОР, генерацию,
валидацию, замечания и исключения сервисного слоя.
"""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from vor.exceptions import VorBuilderError
from vor.models import ValidationError, WorkItem
from vor.services import feedback as feedback_service
from vor.services import generation as generation_service
from vor.services import specs as specs_service
from vor.services import validation as validation_service
from vor.services import vors as vors_service
from vor.services.errors import (
    ServiceError,
    SpecificationInUseError,
    SpecNotFoundError,
    SpecSourceMissingError,
)


class _FakeDB:
    """Контекстный менеджер-заглушка Database.

    Методы передаются через ``overrides`` (MagicMock / функции);
    неописанные вызовы просто записываются в ``calls``.
    """

    def __init__(self, **overrides):
        self._overrides = overrides
        self.calls: list[tuple[str, tuple, dict]] = []

    def __enter__(self) -> _FakeDB:
        return self

    def __exit__(self, *_exc) -> bool:
        return False

    def __getattr__(self, name: str):
        if name.startswith("_"):
            raise AttributeError(name)
        if name in self._overrides:
            return self._overrides[name]

        def _record(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            return MagicMock(name=name)

        return _record


def _work_item_dict(**overrides) -> dict:
    data = {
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
    }
    data.update(overrides)
    return data


# ============================================
# ИСКЛЮЧЕНИЯ
# ============================================


def test_service_errors_hierarchy():
    """Исключения сервисов наследуют ServiceError → VorBuilderError."""
    assert issubclass(ServiceError, VorBuilderError)
    assert issubclass(SpecNotFoundError, ServiceError)
    assert issubclass(SpecSourceMissingError, ServiceError)
    assert issubclass(SpecificationInUseError, ServiceError)


# ============================================
# СЕРВИС СПЕЦИФИКАЦИЙ
# ============================================


def test_specs_list_and_get(monkeypatch):
    fake = _FakeDB(
        list_specifications=MagicMock(return_value=[{"id": 1}]),
        get_specification=MagicMock(return_value={"id": 1}),
    )
    monkeypatch.setattr(specs_service, "Database", lambda *a, **k: fake)

    assert specs_service.list_specifications() == [{"id": 1}]
    fake.list_specifications.assert_called_once_with(None)
    assert specs_service.get_specification(1) == {"id": 1}
    fake.get_specification.assert_called_once_with(1)


def test_specs_list_vors_for_spec(monkeypatch):
    fake = _FakeDB(
        list_vor_documents=MagicMock(
            return_value=[
                {"id": 1, "spec_id": 1},
                {"id": 2, "spec_id": 2},
                {"id": 3, "spec_id": 1},
            ]
        )
    )
    monkeypatch.setattr(specs_service, "Database", lambda *a, **k: fake)

    vors = specs_service.list_vors_for_spec(1)
    assert [v["id"] for v in vors] == [1, 3]


def test_specs_delete_normal_and_cascade(monkeypatch):
    fake = _FakeDB(
        delete_specification=MagicMock(return_value=True),
        delete_specification_cascade=MagicMock(return_value=True),
    )
    monkeypatch.setattr(specs_service, "Database", lambda *a, **k: fake)

    specs_service.delete_specification(1)
    fake.delete_specification.assert_called_once_with(1)
    fake.delete_specification_cascade.assert_not_called()

    specs_service.delete_specification(1, cascade=True)
    fake.delete_specification_cascade.assert_called_once_with(1)


def test_specs_delete_in_use_raises(monkeypatch):
    fake = _FakeDB(
        delete_specification=MagicMock(side_effect=sqlite3.IntegrityError("FK failed"))
    )
    monkeypatch.setattr(specs_service, "Database", lambda *a, **k: fake)

    with pytest.raises(SpecificationInUseError):
        specs_service.delete_specification(1)


def test_specs_get_items(monkeypatch):
    fake = _FakeDB(get_spec_items=MagicMock(return_value=[{"id": 1}]))
    monkeypatch.setattr(specs_service, "Database", lambda *a, **k: fake)

    assert specs_service.get_spec_items(5) == [{"id": 1}]
    fake.get_spec_items.assert_called_once_with(5)


def test_specs_export_xlsx(monkeypatch, tmp_path):
    items = [
        {
            "type_mark": "Труба DN50",
            "name": "Труба",
            "unit": "м",
            "quantity": 10,
            "block": "Трубопроводы",
            "section": "В1",
        }
    ]
    fake = _FakeDB(
        get_spec_items=MagicMock(return_value=items),
        get_specification=MagicMock(return_value={"spec_code": "СО-1"}),
    )
    monkeypatch.setattr(specs_service, "Database", lambda *a, **k: fake)
    monkeypatch.setattr(specs_service, "OUTPUT_DIR", tmp_path)

    path = specs_service.export_spec_xlsx(1)

    assert path == tmp_path / "СО-СО-1.xlsx"
    assert path.is_file()


def test_specs_export_xlsx_none_when_no_items(monkeypatch, tmp_path):
    fake = _FakeDB(
        get_spec_items=MagicMock(return_value=[]),
        get_specification=MagicMock(return_value={"spec_code": "СО-1"}),
    )
    monkeypatch.setattr(specs_service, "Database", lambda *a, **k: fake)
    monkeypatch.setattr(specs_service, "OUTPUT_DIR", tmp_path)

    assert specs_service.export_spec_xlsx(1) is None


def test_import_spec_file_success(monkeypatch, tmp_path):
    items = [{"a": 1}, {"b": 2}]
    monkeypatch.setattr(specs_service, "parse_spec", lambda path: items)
    monkeypatch.setattr(
        specs_service,
        "parse_spec_meta",
        lambda path: {
            "spec_code": "СО-2",
            "revision": "РЕВ. 02",
            "date": "2026-10-27",
        },
    )
    fake = _FakeDB(
        save_specification=MagicMock(return_value=7),
        save_spec_items=MagicMock(return_value=2),
    )
    monkeypatch.setattr(specs_service, "Database", lambda *a, **k: fake)

    file_path = tmp_path / "СО.xlsx"
    file_path.write_bytes(b"data")
    result = specs_service.import_spec_file(file_path, discipline="ВК")

    assert result.spec_id == 7
    assert result.items_count == 2
    assert result.spec_code == "СО-2"
    assert result.revision == "РЕВ. 02"
    assert result.revision_date == date(2026, 10, 27)

    kwargs = fake.save_specification.call_args.kwargs
    assert kwargs["spec_code"] == "СО-2"
    assert kwargs["revision"] == "РЕВ. 02"
    assert kwargs["revision_date"] == date(2026, 10, 27)
    assert kwargs["discipline"] == "ВК"
    assert kwargs["source_file"] == str(file_path)
    assert kwargs["source_hash"] == hashlib.sha256(b"data").hexdigest()
    assert kwargs["parsed_data"] == {"count": 2}
    fake.save_spec_items.assert_called_once_with(7, items)


def test_import_spec_file_fallback_meta(monkeypatch, tmp_path):
    monkeypatch.setattr(specs_service, "parse_spec", lambda path: [])
    monkeypatch.setattr(specs_service, "parse_spec_meta", lambda path: {})
    fake = _FakeDB(
        save_specification=MagicMock(return_value=1),
        save_spec_items=MagicMock(return_value=0),
    )
    monkeypatch.setattr(specs_service, "Database", lambda *a, **k: fake)

    file_path = tmp_path / "СО_ВК.xlsx"
    file_path.write_bytes(b"x")
    result = specs_service.import_spec_file(file_path)

    assert result.spec_code == "СО_ВК"
    assert result.revision == "РЕВ. 00"
    assert result.revision_date == date.today()


def test_import_spec_file_invalid_date_fallback(monkeypatch, tmp_path):
    monkeypatch.setattr(specs_service, "parse_spec", lambda path: [])
    monkeypatch.setattr(
        specs_service, "parse_spec_meta", lambda path: {"date": "не-дата"}
    )
    fake = _FakeDB(
        save_specification=MagicMock(return_value=1),
        save_spec_items=MagicMock(return_value=0),
    )
    monkeypatch.setattr(specs_service, "Database", lambda *a, **k: fake)

    file_path = tmp_path / "СО.xlsx"
    file_path.write_bytes(b"x")
    result = specs_service.import_spec_file(file_path)

    assert result.revision_date == date.today()


# ============================================
# СЕРВИС ВОР
# ============================================


def test_vors_list_overview(monkeypatch):
    fake = _FakeDB(
        list_vor_documents=MagicMock(
            return_value=[
                {
                    "id": 1,
                    "spec_id": 1,
                    "spec_code": "СО-1",
                    "revision": "РЕВ. 00",
                    "created_at": "2026-10-27T10:00:00",
                }
            ]
        ),
        list_specifications=MagicMock(return_value=[{"id": 1, "discipline": "ВК"}]),
        get_vor=MagicMock(
            return_value={"metrics": {"work_items_count": 5, "errors_count": 2}}
        ),
    )
    monkeypatch.setattr(vors_service, "Database", lambda *a, **k: fake)

    rows = vors_service.list_vor_overview()

    assert rows == [
        {
            "id": 1,
            "vor_code": "ВОР-СО-1",
            "spec_code": "СО-1",
            "revision": "РЕВ. 00",
            "date": "2026-10-27",
            "discipline": "ВК",
            "positions": 5,
            "errors": 2,
        }
    ]


def test_vors_list_overview_bad_metrics(monkeypatch):
    fake = _FakeDB(
        list_vor_documents=MagicMock(
            return_value=[
                {
                    "id": 1,
                    "spec_id": 9,
                    "spec_code": "СО-1",
                    "revision": "РЕВ. 00",
                    "created_at": "",
                }
            ]
        ),
        list_specifications=MagicMock(return_value=[]),
        get_vor=MagicMock(return_value={"metrics": "broken"}),
    )
    monkeypatch.setattr(vors_service, "Database", lambda *a, **k: fake)

    row = vors_service.list_vor_overview()[0]
    assert row["discipline"] == "—"
    assert row["positions"] == "—"
    assert row["errors"] == "—"


def test_vors_get_vor_positions(monkeypatch):
    rows = [
        _work_item_dict(),
        {"system": "В1"},  # невалидная строка — пропускается
    ]
    fake = _FakeDB(
        get_vor=MagicMock(return_value={"id": 1, "spec_id": 1}),
        get_vor_items=MagicMock(return_value=rows),
        get_specification=MagicMock(return_value={"discipline": "ВК"}),
    )
    monkeypatch.setattr(vors_service, "Database", lambda *a, **k: fake)

    content = vors_service.get_vor_positions(1)

    assert content.vor == {"id": 1, "spec_id": 1}
    assert len(content.items) == 1
    assert isinstance(content.items[0], WorkItem)
    assert content.items[0].work_name == "Монтаж трубы DN50"
    assert content.items[0].discipline.value == "ВК"


def test_vors_get_vor_positions_not_found(monkeypatch):
    fake = _FakeDB(get_vor=MagicMock(return_value=None))
    monkeypatch.setattr(vors_service, "Database", lambda *a, **k: fake)

    content = vors_service.get_vor_positions(99)
    assert content.vor is None
    assert content.items == []


def test_vors_delete_cascade(monkeypatch):
    fake = _FakeDB(delete_vor_cascade=MagicMock(return_value=True))
    monkeypatch.setattr(vors_service, "Database", lambda *a, **k: fake)

    vors_service.delete_vor_cascade(5)
    fake.delete_vor_cascade.assert_called_once_with(5)


def test_vors_resolve_path(monkeypatch, tmp_path):
    monkeypatch.setattr(vors_service, "PROJECT_ROOT", tmp_path)
    file = tmp_path / "out.xlsx"
    file.write_bytes(b"x")

    assert vors_service.resolve_path(str(file)) == file
    assert vors_service.resolve_path("out.xlsx") == file
    assert vors_service.resolve_path("missing.xlsx") is None
    assert vors_service.resolve_path(None) is None
    assert vors_service.resolve_path("") is None


def test_vors_get_vor_output_path(monkeypatch, tmp_path):
    file = tmp_path / "out.xlsx"
    file.write_bytes(b"x")
    fake = _FakeDB(get_vor=MagicMock(return_value={"output_file": str(file)}))
    monkeypatch.setattr(vors_service, "Database", lambda *a, **k: fake)

    assert vors_service.get_vor_output_path(1) == file

    fake.get_vor = MagicMock(return_value={"output_file": ""})
    assert vors_service.get_vor_output_path(1) is None

    fake.get_vor = MagicMock(return_value=None)
    assert vors_service.get_vor_output_path(1) is None


def test_vors_rebuild_vor_xlsx(monkeypatch, tmp_path):
    out = tmp_path / "ВОР.xlsx"
    build = MagicMock(return_value=(out, []))
    monkeypatch.setattr(vors_service, "build_vor", build)
    items = [WorkItem(**_work_item_dict(discipline="ВК"))]
    spec = {
        "spec_code": "СО-1",
        "revision": "РЕВ. 00",
        "revision_date": "2026-10-27",
        "discipline": "ВК",
        "source_file": "СО.xlsx",
    }
    errors = [
        ValidationError(
            rule_id="GEN-003",
            severity="warning",
            message="m",
            work_name="w",
        )
    ]

    path = vors_service.rebuild_vor_xlsx(items, spec, out, errors=errors)

    assert path == out
    build.assert_called_once()
    args, kwargs = build.call_args
    assert args[0] is items
    assert args[1] == "СО-1"
    assert args[2] == "РЕВ. 00"
    assert args[3] == "2026-10-27"
    assert args[4] == out
    assert kwargs["discipline"] == "ВК"
    assert kwargs["spec_path"] == "СО.xlsx"
    assert kwargs["errors"] == errors
    assert kwargs["templates_version"] is None


def test_vors_save_edits(monkeypatch):
    fake = _FakeDB(
        save_vor_items=MagicMock(return_value=2),
        update_vor_document=MagicMock(return_value=True),
    )
    monkeypatch.setattr(vors_service, "Database", lambda *a, **k: fake)
    items = [
        WorkItem(**_work_item_dict(discipline="ВК")),
        WorkItem(**_work_item_dict(discipline="ВК")),
    ]

    vors_service.save_vor_edits(3, items)

    fake.save_vor_items.assert_called_once_with(3, items)
    fake.update_vor_document.assert_called_once_with(3, positions=2)


# ============================================
# СЕРВИС ГЕНЕРАЦИИ
# ============================================


def test_generation_for_spec(monkeypatch):
    spec = {
        "spec_code": "СО-1",
        "revision": "РЕВ. 00",
        "discipline": "ВК",
        "source_file": "СО.xlsx",
    }
    fake = _FakeDB(get_specification=MagicMock(return_value=spec))
    monkeypatch.setattr(generation_service, "Database", lambda *a, **k: fake)
    monkeypatch.setattr(
        generation_service,
        "settings",
        SimpleNamespace(db_full_path="db.sqlite"),
    )
    generate = MagicMock(return_value="RESULT")
    monkeypatch.setattr(generation_service, "generate_vor", generate)
    cb = MagicMock()

    assert (
        generation_service.generate_for_spec(
            1, generator_type="template", progress_cb=cb
        )
        == "RESULT"
    )
    generate.assert_called_once_with(
        spec_path="СО.xlsx",
        discipline="ВК",
        spec_code="СО-1",
        revision="РЕВ. 00",
        generator_type="template",
        db_path="db.sqlite",
        progress_cb=cb,
    )


def test_generation_not_found(monkeypatch):
    fake = _FakeDB(get_specification=MagicMock(return_value=None))
    monkeypatch.setattr(generation_service, "Database", lambda *a, **k: fake)
    generate = MagicMock()
    monkeypatch.setattr(generation_service, "generate_vor", generate)

    with pytest.raises(SpecNotFoundError):
        generation_service.generate_for_spec(1)
    generate.assert_not_called()


def test_generation_no_source_file(monkeypatch):
    fake = _FakeDB(
        get_specification=MagicMock(
            return_value={"spec_code": "СО-1", "discipline": "ВК"}
        )
    )
    monkeypatch.setattr(generation_service, "Database", lambda *a, **k: fake)
    generate = MagicMock()
    monkeypatch.setattr(generation_service, "generate_vor", generate)

    with pytest.raises(SpecSourceMissingError):
        generation_service.generate_for_spec(1)
    generate.assert_not_called()


# ============================================
# СЕРВИС ВАЛИДАЦИИ
# ============================================


def test_validation_for_spec(monkeypatch, tmp_path):
    spec = {
        "spec_code": "СО-1",
        "revision": "РЕВ. 00",
        "discipline": "ВК",
        "source_file": "СО.xlsx",
    }
    fake = _FakeDB(get_specification=MagicMock(return_value=spec))
    monkeypatch.setattr(validation_service, "Database", lambda *a, **k: fake)
    monkeypatch.setattr(validation_service, "OUTPUT_DIR", tmp_path)
    generate = MagicMock(return_value="RESULT")
    monkeypatch.setattr(validation_service, "generate_vor", generate)

    assert validation_service.validate_for_spec(1) == "RESULT"
    kwargs = generate.call_args.kwargs
    assert kwargs["db_path"] is None
    assert kwargs["output_path"] == tmp_path / "_validation_1.xlsx"
    assert kwargs["spec_path"] == "СО.xlsx"


def test_validation_not_found(monkeypatch):
    fake = _FakeDB(get_specification=MagicMock(return_value=None))
    monkeypatch.setattr(validation_service, "Database", lambda *a, **k: fake)
    generate = MagicMock()
    monkeypatch.setattr(validation_service, "generate_vor", generate)

    with pytest.raises(SpecNotFoundError):
        validation_service.validate_for_spec(1)
    generate.assert_not_called()


def test_validation_no_source_file(monkeypatch):
    fake = _FakeDB(
        get_specification=MagicMock(
            return_value={"spec_code": "СО-1", "discipline": "ВК"}
        )
    )
    monkeypatch.setattr(validation_service, "Database", lambda *a, **k: fake)
    generate = MagicMock()
    monkeypatch.setattr(validation_service, "generate_vor", generate)

    with pytest.raises(SpecSourceMissingError):
        validation_service.validate_for_spec(1)
    generate.assert_not_called()


# ============================================
# СЕРВИС ЗАМЕЧАНИЙ
# ============================================


def test_feedback_service(monkeypatch):
    fake = _FakeDB(
        list_vor_documents=MagicMock(return_value=[{"id": 1}]),
        list_feedback=MagicMock(return_value=[{"id": 5}]),
        save_feedback=MagicMock(return_value=10),
        mark_feedback_fixed=MagicMock(return_value=True),
        delete_feedback=MagicMock(return_value=True),
    )
    monkeypatch.setattr(feedback_service, "Database", lambda *a, **k: fake)

    assert feedback_service.list_vor_documents() == [{"id": 1}]
    assert feedback_service.list_feedback(1) == [{"id": 5}]
    fake.list_feedback.assert_called_once_with(vor_id=1)

    assert feedback_service.save_feedback(1, "текст", "critical", [12]) == 10
    fake.save_feedback.assert_called_once_with(1, "текст", "critical", [12])

    feedback_service.mark_fixed(5)
    fake.mark_feedback_fixed.assert_called_once_with(5)

    feedback_service.delete_feedback(5)
    fake.delete_feedback.assert_called_once_with(5)
