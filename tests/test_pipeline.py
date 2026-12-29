"""Тесты для pipeline.py — оркестратора генерации ВОР.

Проверяют:
- Полный поток от парсинга до Excel (mock spec_parser).
- Пустой список → пустой Excel.
- FileNotFoundError → VorBuilderError.
- ClassificationError при отсутствии блоков.
- Сохранение spec + vor + traceability в БД.
- Без db_path → spec_id/vor_id = None.
- generator_type="template" → TemplateGenerator.
- Возврат list[ValidationError].
- Fallback spec_code из имени файла.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from openpyxl import load_workbook

from vor.exceptions import SpecParseError
from vor.models import (
    Discipline,
    Severity,
    SpecItem,
    ValidationError,
    WorkItem,
    WorkType,
)
from vor.name_generator import TemplateGenerator
from vor.pipeline import (
    PipelineResult,
    _extract_spec_code,
    _get_generator,
    generate_vor,
)

# ====================================================================
# FIXTURES
# ====================================================================


@pytest.fixture
def mock_items():
    """Mock SpecItem для парсера."""
    items = []
    for i in range(1, 5):
        item = MagicMock()
        item.row_id = i
        item.section = f"В{i // 2 + 1}"
        item.code = ""
        item.type_mark = f"Труба DN{i * 10}"
        item.name = f"Труба {i * 10}мм"
        item.unit = "м.п."
        item.quantity = float(i * 10)
        item.note = None
        item.source_sheet = "Лист1"
        item.block = "Трубопроводы"
        item.material = "Сталь 20"
        item.diameter = i * 10
        items.append(item)
    return items


@pytest.fixture
def mock_work_items():
    """Mock WorkItem для pipeline."""
    return [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1",
            work_name="Монтаж трубы DN10",
            unit="м.п.",
            quantity=10.0,
            material="сталь",
            diameter=10,
            work_type=WorkType.MONTAGE,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1",
            work_name="Монтаж трубы DN20",
            unit="м.п.",
            quantity=20.0,
            material="сталь",
            diameter=20,
            work_type=WorkType.MONTAGE,
        ),
    ]


# ====================================================================
# ТЕСТЫ
# ====================================================================


def test_pipeline_full_flow(tmp_path: Path, mock_work_items: list[WorkItem]) -> None:
    """Полный поток от парсинга до Excel (mock spec_parser)."""
    mock_spec_file = tmp_path / "СО_ВК.xlsx"
    mock_spec_file.touch()

    with (
        patch("vor.pipeline.parse_spec") as mock_parse,
        patch("vor.pipeline.normalize_items", side_effect=lambda x: x),
        patch("vor.pipeline.classify_items", side_effect=lambda x, d: x),
        patch("vor.pipeline.group_items", side_effect=lambda x, d: mock_work_items),
        patch("vor.pipeline.validate", return_value=[]),
        patch("vor.pipeline.enrich_items", side_effect=lambda x, d: x),
    ):
        mock_parse.return_value = [MagicMock() for _ in range(4)]

        result = generate_vor(
            spec_path=mock_spec_file,
            discipline="ВК",
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            output_path=tmp_path / "ВОР.xlsx",
            db_path=None,
        )

    assert isinstance(result, PipelineResult)
    assert len(result.work_items) == 2
    assert result.validation_errors == []
    assert result.output_path is not None
    assert result.output_path.exists()
    assert result.spec_id is None  # db_path=None
    assert result.vor_id is None
    assert "parsed_count" in result.metrics


def test_pipeline_sheet_name_by_discipline(
    tmp_path: Path, mock_work_items: list[WorkItem]
) -> None:
    """Лист ВОР называется по дисциплине, есть сопроводительная записка."""
    mock_spec_file = tmp_path / "СО_ВК.xlsx"
    mock_spec_file.touch()

    with (
        patch("vor.pipeline.parse_spec", return_value=[MagicMock()]),
        patch("vor.pipeline.normalize_items", side_effect=lambda x: x),
        patch("vor.pipeline.classify_items", side_effect=lambda x, d: x),
        patch("vor.pipeline.group_items", side_effect=lambda x, d: mock_work_items),
        patch("vor.pipeline.validate", return_value=[]),
        patch("vor.pipeline.enrich_items", side_effect=lambda x, d: x),
    ):
        result = generate_vor(
            spec_path=mock_spec_file,
            discipline="ВК",
            spec_code="CODE",
            revision="REV",
            output_path=tmp_path / "ВОР_ВК.xlsx",
            db_path=None,
        )

    assert result.output_path is not None
    assert result.output_path.exists()

    wb = load_workbook(result.output_path)
    assert wb.sheetnames == ["ВК", "Сопроводительная записка"]


def test_output_filename_from_spec_code(
    tmp_path: Path, mock_work_items: list[WorkItem], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Без output_path имя файла = ВОР-<spec_code>.xlsx."""
    monkeypatch.chdir(tmp_path)
    mock_spec_file = tmp_path / "АТ-РД-ВК-С-00-СО12.xlsx"
    mock_spec_file.touch()

    with (
        patch("vor.pipeline.parse_spec", return_value=[MagicMock()]),
        patch("vor.pipeline.normalize_items", side_effect=lambda x: x),
        patch("vor.pipeline.classify_items", side_effect=lambda x, d: x),
        patch("vor.pipeline.group_items", side_effect=lambda x, d: mock_work_items),
        patch("vor.pipeline.validate", return_value=[]),
        patch("vor.pipeline.enrich_items", side_effect=lambda x, d: x),
    ):
        result = generate_vor(
            spec_path=mock_spec_file,
            discipline="ВК",
            output_path=None,
            db_path=None,
        )

    assert result.output_path is not None
    assert result.output_path.name == "ВОР-АТ-РД-ВК-С-00-СО12.xlsx"
    assert result.output_path.exists()


def test_pipeline_empty_items(tmp_path: Path) -> None:
    """Пустой список → пустой Excel."""
    mock_spec_file = tmp_path / "СО_ВК.xlsx"
    mock_spec_file.touch()

    with (
        patch("vor.pipeline.parse_spec", return_value=[]),
        patch("vor.pipeline.normalize_items", side_effect=lambda x: x),
        patch("vor.pipeline.classify_items", side_effect=lambda x, d: x),
        patch("vor.pipeline.group_items", side_effect=lambda x, d: []),
        patch("vor.pipeline.validate", return_value=[]),
        patch("vor.pipeline.enrich_items", side_effect=lambda x, d: x),
    ):
        result = generate_vor(
            spec_path=mock_spec_file,
            discipline="ВК",
            spec_code="CODE",
            revision="REV",
            output_path=tmp_path / "ВОР.xlsx",
            db_path=None,
        )

    assert len(result.work_items) == 0
    assert result.output_path is not None
    assert result.output_path.exists()


def test_generate_vor_progress_cb(tmp_path: Path) -> None:
    """progress_cb вызывается 9 раз: шаги 0..8."""
    mock_spec_file = tmp_path / "СО_ВК.xlsx"
    mock_spec_file.touch()
    calls: list[tuple[int, str]] = []

    with (
        patch("vor.pipeline.parse_spec", return_value=[]),
        patch("vor.pipeline.normalize_items", side_effect=lambda x: x),
        patch("vor.pipeline.classify_items", side_effect=lambda x, d: x),
        patch("vor.pipeline.group_items", side_effect=lambda x, d: []),
        patch("vor.pipeline.validate", return_value=[]),
        patch("vor.pipeline.enrich_items", side_effect=lambda x, d: x),
    ):
        result = generate_vor(
            spec_path=mock_spec_file,
            discipline="ВК",
            spec_code="CODE",
            revision="REV",
            output_path=tmp_path / "ВОР.xlsx",
            db_path=None,
            progress_cb=lambda step, message: calls.append((step, message)),
        )

    assert result.output_path is not None
    assert [step for step, _ in calls] == [0, 1, 2, 3, 4, 5, 6, 7, 8]
    assert all(message for _, message in calls)


def test_pipeline_parse_error(tmp_path: Path) -> None:
    """FileNotFoundError → VorBuilderError."""
    missing_file = tmp_path / "missing.xlsx"

    with patch("vor.pipeline.parse_spec") as mock_parse:
        mock_parse.side_effect = FileNotFoundError("Файл не найден")

        with pytest.raises(FileNotFoundError):
            generate_vor(
                spec_path=missing_file,
                discipline="ВК",
                db_path=None,
            )


def test_pipeline_classification_error(tmp_path: Path) -> None:
    """ClassificationError при отсутствии блоков."""
    mock_spec_file = tmp_path / "СО_ВК.xlsx"
    mock_spec_file.touch()

    with (
        patch(
            "vor.pipeline.parse_spec",
            side_effect=SpecParseError("Файл повреждён"),
        ),
        pytest.raises(SpecParseError),
    ):
        generate_vor(
            spec_path=mock_spec_file,
            discipline="ВК",
            db_path=None,
        )


def _spec_item(row_id: int = 1) -> SpecItem:
    """Минимальная SpecItem для тестов сохранения в БД."""
    return SpecItem(
        row_id=row_id,
        section="В1",
        type_mark="Труба стальная DN50",
        name="Труба",
        unit="м",
        quantity=10.0,
        block="Трубопроводы",
    )


def test_pipeline_db_save(tmp_path: Path, mock_work_items: list[WorkItem]) -> None:
    """Сохранение spec + vor + traceability в БД."""
    mock_spec_file = tmp_path / "СО_ВК.xlsx"
    mock_spec_file.touch()
    db_file = tmp_path / "vor.db"

    with (
        patch("vor.pipeline.parse_spec", return_value=[_spec_item()]),
        patch("vor.pipeline.normalize_items", side_effect=lambda x: x),
        patch("vor.pipeline.classify_items", side_effect=lambda x, d: x),
        patch("vor.pipeline.group_items", side_effect=lambda x, d: mock_work_items),
        patch("vor.pipeline.validate", return_value=[]),
        patch("vor.pipeline.enrich_items", side_effect=lambda x, d: x),
    ):
        result = generate_vor(
            spec_path=mock_spec_file,
            discipline="ВК",
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            output_path=tmp_path / "ВОР.xlsx",
            db_path=db_file,
        )

    assert result.spec_id is not None
    assert result.vor_id is not None
    assert result.spec_id > 0
    assert result.vor_id > 0

    # Проверяем, что данные сохранились в БД
    from vor.db import Database

    with Database(db_file) as db:
        spec = db.get_specification(result.spec_id)
        assert spec is not None
        assert spec["spec_code"] == "АТ-РД-ВК-С-00"

        vor = db.get_vor(result.vor_id)
        assert vor is not None
        assert vor["vor_code"] == "АТ-РД-ВК-С-00"

        trace = db.get_traceability(result.vor_id)
        assert len(trace) == 2  # 2 WorkItem с source_row_ids


def test_pipeline_regeneration_replaces_previous_vor(
    tmp_path: Path, mock_work_items: list[WorkItem]
) -> None:
    """Повторная генерация той же СО заменяет прежнюю ВОР, а не плодит строки."""
    mock_spec_file = tmp_path / "СО_ВК.xlsx"
    mock_spec_file.touch()
    db_file = tmp_path / "vor.db"

    def _run() -> object:
        with (
            patch("vor.pipeline.parse_spec", return_value=[_spec_item()]),
            patch("vor.pipeline.normalize_items", side_effect=lambda x: x),
            patch("vor.pipeline.classify_items", side_effect=lambda x, d: x),
            patch(
                "vor.pipeline.group_items",
                side_effect=lambda x, d: mock_work_items,
            ),
            patch("vor.pipeline.validate", return_value=[]),
            patch("vor.pipeline.enrich_items", side_effect=lambda x, d: x),
        ):
            return generate_vor(
                spec_path=mock_spec_file,
                discipline="ВК",
                spec_code="АТ-РД-ВК-С-00",
                revision="РЕВ. 01",
                output_path=tmp_path / "ВОР.xlsx",
                db_path=db_file,
            )

    first = _run()
    second = _run()

    from vor.db import Database

    with Database(db_file) as db:
        vors = db.list_vor_documents()
        assert len(vors) == 1
        assert vors[0]["id"] == second.vor_id
        # у новой ВОР есть позиции и прослеживаемость
        assert db.get_vor_items(second.vor_id)
        assert len(db.get_traceability(second.vor_id)) == 2
        # прежней ВОР и её данных больше нет
        if first.vor_id != second.vor_id:
            assert db.get_vor(first.vor_id) is None
            assert db.get_vor_items(first.vor_id) == []
            assert db.get_traceability(first.vor_id) == []


def test_pipeline_db_save_two_specs_not_replaced(
    tmp_path: Path, mock_work_items: list[WorkItem]
) -> None:
    """Разные СО не затирают ВОР друг друга."""
    spec_a = tmp_path / "СО_А.xlsx"
    spec_b = tmp_path / "СО_Б.xlsx"
    spec_a.touch()
    spec_b.touch()
    db_file = tmp_path / "vor.db"

    def _run(spec: Path, code: str) -> object:
        with (
            patch("vor.pipeline.parse_spec", return_value=[_spec_item()]),
            patch("vor.pipeline.normalize_items", side_effect=lambda x: x),
            patch("vor.pipeline.classify_items", side_effect=lambda x, d: x),
            patch(
                "vor.pipeline.group_items",
                side_effect=lambda x, d: mock_work_items,
            ),
            patch("vor.pipeline.validate", return_value=[]),
            patch("vor.pipeline.enrich_items", side_effect=lambda x, d: x),
        ):
            return generate_vor(
                spec_path=spec,
                discipline="ВК",
                spec_code=code,
                revision="РЕВ. 01",
                output_path=tmp_path / f"ВОР-{code}.xlsx",
                db_path=db_file,
            )

    _run(spec_a, "АТ-РД-ВК-С-01")
    _run(spec_b, "АТ-РД-ВК-С-02")

    from vor.db import Database

    with Database(db_file) as db:
        specs = {s["spec_code"] for s in db.list_specifications()}
        assert {"АТ-РД-ВК-С-01", "АТ-РД-ВК-С-02"} <= specs
        vors = db.list_vor_documents()
        assert len(vors) == 2
        assert {v["spec_code"] for v in vors} == {
            "АТ-РД-ВК-С-01",
            "АТ-РД-ВК-С-02",
        }


def test_generate_vor_saves_spec_items(
    tmp_path: Path, mock_work_items: list[WorkItem]
) -> None:
    """generate_vor сохраняет позиции СО в spec_items."""
    mock_spec_file = tmp_path / "СО_ВК.xlsx"
    mock_spec_file.touch()
    db_file = tmp_path / "vor.db"

    with (
        patch("vor.pipeline.parse_spec", return_value=[_spec_item(1), _spec_item(2)]),
        patch("vor.pipeline.normalize_items", side_effect=lambda x: x),
        patch("vor.pipeline.classify_items", side_effect=lambda x, d: x),
        patch("vor.pipeline.group_items", side_effect=lambda x, d: mock_work_items),
        patch("vor.pipeline.validate", return_value=[]),
        patch("vor.pipeline.enrich_items", side_effect=lambda x, d: x),
    ):
        result = generate_vor(
            spec_path=mock_spec_file,
            discipline="ВК",
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            output_path=tmp_path / "ВОР.xlsx",
            db_path=db_file,
        )

    from vor.db import Database

    assert result.spec_id is not None
    with Database(db_file) as db:
        items = db.get_spec_items(result.spec_id)
    assert len(items) == 2
    assert items[0]["row_id"] == 1


def test_generate_vor_saves_vor_items(
    tmp_path: Path, mock_work_items: list[WorkItem]
) -> None:
    """generate_vor сохраняет позиции ВОР в vor_items."""
    mock_spec_file = tmp_path / "СО_ВК.xlsx"
    mock_spec_file.touch()
    db_file = tmp_path / "vor.db"

    with (
        patch("vor.pipeline.parse_spec", return_value=[_spec_item()]),
        patch("vor.pipeline.normalize_items", side_effect=lambda x: x),
        patch("vor.pipeline.classify_items", side_effect=lambda x, d: x),
        patch("vor.pipeline.group_items", side_effect=lambda x, d: mock_work_items),
        patch("vor.pipeline.validate", return_value=[]),
        patch("vor.pipeline.enrich_items", side_effect=lambda x, d: x),
    ):
        result = generate_vor(
            spec_path=mock_spec_file,
            discipline="ВК",
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            output_path=tmp_path / "ВОР.xlsx",
            db_path=db_file,
        )

    from vor.db import Database

    assert result.vor_id is not None
    with Database(db_file) as db:
        items = db.get_vor_items(result.vor_id)
    assert len(items) == len(mock_work_items)
    assert items[0]["work_name"] == mock_work_items[0].work_name


def test_pipeline_no_db(tmp_path: Path, mock_work_items: list[WorkItem]) -> None:
    """Без db_path → spec_id/vor_id = None."""
    mock_spec_file = tmp_path / "СО_ВК.xlsx"
    mock_spec_file.touch()

    with (
        patch("vor.pipeline.parse_spec", return_value=[MagicMock()]),
        patch("vor.pipeline.normalize_items", side_effect=lambda x: x),
        patch("vor.pipeline.classify_items", side_effect=lambda x, d: x),
        patch("vor.pipeline.group_items", side_effect=lambda x, d: mock_work_items),
        patch("vor.pipeline.validate", return_value=[]),
        patch("vor.pipeline.enrich_items", side_effect=lambda x, d: x),
    ):
        result = generate_vor(
            spec_path=mock_spec_file,
            discipline="ВК",
            spec_code="CODE",
            revision="REV",
            output_path=tmp_path / "ВОР.xlsx",
            db_path=None,
        )

    assert result.spec_id is None
    assert result.vor_id is None


def test_pipeline_generator_selection() -> None:
    """generator_type="template" → TemplateGenerator."""
    gen = _get_generator("ВК", "template")
    assert isinstance(gen, TemplateGenerator)
    assert gen.discipline == "ВК"


def test_pipeline_validation_errors(
    tmp_path: Path, mock_work_items: list[WorkItem]
) -> None:
    """Возврат list[ValidationError]."""
    mock_spec_file = tmp_path / "СО_ВК.xlsx"
    mock_spec_file.touch()

    mock_error = ValidationError(
        rule_id="TEST-001",
        severity=Severity.WARNING,
        message="Тестовая ошибка",
        work_name="Монтаж трубы DN10",
        source_row_ids=[1],
    )

    with (
        patch("vor.pipeline.parse_spec", return_value=[MagicMock()]),
        patch("vor.pipeline.normalize_items", side_effect=lambda x: x),
        patch("vor.pipeline.classify_items", side_effect=lambda x, d: x),
        patch("vor.pipeline.group_items", side_effect=lambda x, d: mock_work_items),
        patch("vor.pipeline.validate", return_value=[mock_error]),
        patch("vor.pipeline.enrich_items", side_effect=lambda x, d: x),
    ):
        result = generate_vor(
            spec_path=mock_spec_file,
            discipline="ВК",
            spec_code="CODE",
            revision="REV",
            output_path=tmp_path / "ВОР.xlsx",
            db_path=None,
        )

    assert len(result.validation_errors) == 1
    assert result.validation_errors[0].rule_id == "TEST-001"
    assert result.validation_errors[0].message == "Тестовая ошибка"


def test_pipeline_extract_spec_code() -> None:
    """Fallback spec_code из имени файла."""
    # Полный путь
    path = Path("data/input/АТ-РД-ВК-С-00-СО12.xlsx")
    assert _extract_spec_code(path) == "АТ-РД-ВК-С-00-СО12"

    # Без расширения
    path = Path("СО_ВК.xlsx")
    assert _extract_spec_code(path) == "СО_ВК"

    # С путями
    path = Path("/long/path/to/АТ-РД-ОВ1-С-01-СО05.xlsx")
    assert _extract_spec_code(path) == "АТ-РД-ОВ1-С-01-СО05"


def _wi(
    row_id: int,
    name: str,
    block: str = "Санитарные приборы",
    system: str = "В1",
    unit: str = "компл.",
    quantity: float = 1.0,
    has_insulation: bool = False,
) -> WorkItem:
    return WorkItem(
        source_row_ids=[row_id],
        discipline=Discipline.ВК,
        block=block,
        system=system,
        work_name=name,
        unit=unit,
        quantity=quantity,
        has_insulation=has_insulation,
    )


def test_deduplicate_sanitary_types() -> None:
    """Санприборы не дедуплицируются: 205 сегментов → 205 WorkItem."""
    from vor.pipeline import _deduplicate

    items = []
    for idx in range(205):
        name = f"Установка типа {idx % 3}"
        items.append(_wi(idx + 1, name))

    result = _deduplicate(items)

    assert len(result) == 205
    assert sum(w.quantity for w in result) == 205.0


def test_deduplicate_flanges() -> None:
    """Два сегмента фланцев DN100 → 1 WorkItem, quantity=16."""
    from vor.pipeline import _deduplicate

    items = [
        _wi(
            1,
            "Установка фланца DN100",
            block="Арматура и КИП",
            unit="шт.",
            quantity=8.0,
        ),
        _wi(
            2,
            "Установка фланца DN100",
            block="Арматура и КИП",
            unit="шт.",
            quantity=8.0,
        ),
    ]

    result = _deduplicate(items)

    assert len(result) == 1
    assert result[0].quantity == 16.0
    assert result[0].source_row_ids == [1, 2]


def test_deduplicate_ord_preserved() -> None:
    """После дедупликации порядок по min(source_row_ids) не нарушается.

    Примечание: ORD-001 в validator.py сравнивает prev_max/curr_min;
    объединение несмежных сегментов даёт overlap, поэтому проверяем
    именно порядок min (как заявлено в правиле).
    """
    from vor.pipeline import _deduplicate

    items = [
        _wi(1, "A", block="Арматура и КИП", unit="шт."),
        _wi(2, "B", block="Арматура и КИП", unit="шт."),
        _wi(3, "A", block="Арматура и КИП", unit="шт."),
    ]

    result = _deduplicate(items)

    assert [w.work_name for w in result] == ["A", "B"]
    assert result[0].source_row_ids == [1, 3]
    mins = [min(w.source_row_ids) for w in result]
    assert mins == sorted(mins)


def test_deduplicate_pipes_pe_xa() -> None:
    """PE-Xa с изоляцией и без — одна строка по (material, diameter)."""
    from vor.pipeline import _deduplicate

    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.1",
            work_name="Монтаж трубопровода из сшитого полиэтилена ⌀16, с изоляцией",
            unit="м.п.",
            quantity=276.9,
            material="сшитый полиэтилен",
            diameter=16,
            has_insulation=True,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.1",
            work_name="Монтаж трубопровода из сшитого полиэтилена ⌀16",
            unit="м.п.",
            quantity=1.2,
            material="сшитый полиэтилен",
            diameter=16,
            has_insulation=False,
        ),
    ]

    result = _deduplicate(items)

    assert len(result) == 1
    assert result[0].quantity == 278.1
    assert result[0].has_insulation is True


def test_insulation_separate() -> None:
    """Изоляция м.п. — отдельная строка, не сливается с трубой."""
    from vor.pipeline import _deduplicate

    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.1",
            work_name="Монтаж трубопровода ⌀16",
            unit="м.п.",
            quantity=10.0,
            material="сшитый полиэтилен",
            diameter=16,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline=Discipline.ВК,
            block="Тепловая изоляция трубопроводов",
            system="В1.1",
            work_name="Устройство тепловой изоляции ⌀16",
            unit="м.п.",
            quantity=10.0,
        ),
    ]

    result = _deduplicate(items)

    assert len(result) == 2
