"""Тесты дисциплины ОВ1 (отопление): справочники, классификация, пайплайн.

Проверяют, что новая дисциплина работает без изменений кода ядра —
только за счёт YAML-справочников (архитектура §12.1).
"""

from __future__ import annotations

from pathlib import Path

import openpyxl
import pytest

from vor.classifier import classify_items
from vor.grouper import _BLOCK_TO_WORK_TYPE
from vor.models import Discipline, SpecItem, WorkType
from vor.pipeline import generate_vor


def _create_ov1_spec(tmp_path: Path) -> Path:
    """Создать синтетическую СО ОВ1 (отопление)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Лист1"

    ws["A1"] = "№"
    ws["B1"] = "Раздел"
    ws["C1"] = "Тип"
    ws["D1"] = "Марка"
    ws["E1"] = "Наименование"
    ws["F1"] = "Ед."
    ws["G1"] = "Кол-во"

    rows = [
        ("Труба стальная", "⌀25", "Труба стальная ⌀25", "м", 20.0),
        (
            "Радиатор",
            "",
            "Радиатор алюминиевый секционный",
            "шт.",
            8.0,
        ),
        ("Кран шаровый", "DN25", "Кран шаровый DN25", "шт.", 2.0),
        (
            "Насос циркуляционный",
            "",
            "Насос циркуляционный",
            "шт.",
            1.0,
        ),
        (
            "Термометр",
            "",
            "Термометр биметаллический",
            "шт.",
            2.0,
        ),
        (
            "Изоляция",
            "",
            "Изоляция трубопровода K-flex",
            "м.п.",
            15.0,
        ),
        (
            "Оцинкованный лист",
            "",
            "Оцинкованный лист для окожушивания",
            "м²",
            30.0,
        ),
    ]
    for i, (type_mark, diameter, name, unit, quantity) in enumerate(rows, start=2):
        ws[f"A{i}"] = i - 1
        ws[f"B{i}"] = "ОВ1.1 - Система отопления"
        ws[f"C{i}"] = type_mark
        ws[f"D{i}"] = diameter
        ws[f"E{i}"] = name
        ws[f"F{i}"] = unit
        ws[f"G{i}"] = quantity

    path = tmp_path / "spec_ov1.xlsx"
    wb.save(path)
    return path


def _spec_item(**overrides) -> SpecItem:
    data = {
        "row_id": 1,
        "section": "ОВ1.1",
        "type_mark": "Радиатор алюминиевый",
        "name": "Радиатор алюминиевый",
        "unit": "шт.",
        "quantity": 4.0,
    }
    data.update(overrides)
    return SpecItem(**data)


def test_grouper_heating_work_type() -> None:
    """Блок «Отопительные приборы» → тип работ «Установка»."""
    assert _BLOCK_TO_WORK_TYPE["Отопительные приборы"] == WorkType.INSTALLATION


@pytest.mark.parametrize(
    ("type_mark", "name", "category", "expected_block"),
    [
        ("Радиатор алюминиевый", "Радиатор алюминиевый", None, "Отопительные приборы"),
        ("Конвектор", "Конвектор встраиваемый", None, "Отопительные приборы"),
        ("Кран шаровый", "Кран шаровый DN25", None, "Арматура и КИП"),
        ("Насос циркуляционный", "Насос циркуляционный", None, "Оборудование"),
        ("Труба стальная", "Труба стальная ⌀25", None, "Трубопроводы"),
        ("Изоляция", "Изоляция трубопровода", None, "Тепловая изоляция трубопроводов"),
        ("Оцинкованный лист", "Оцинкованный лист для окожушивания", None, "Покрытие"),
        (
            "Позиция",
            "Позиция нестандартная",
            "Отопительные приборы",
            "Отопительные приборы",
        ),
    ],
)
def test_classify_ov1(type_mark, name, category, expected_block) -> None:
    """Классификатор ОВ1 распределяет позиции по блокам."""
    item = _spec_item(
        type_mark=type_mark,
        name=name,
        category=category,
    )
    result = classify_items([item], "ОВ1")
    assert result[0].block == expected_block


def test_ov1_pipeline(tmp_path: Path) -> None:
    """Полный пайплайн по синтетической СО ОВ1 (без LLM и БД)."""
    spec = _create_ov1_spec(tmp_path)
    output = tmp_path / "ВОР-ОВ1.xlsx"

    result = generate_vor(
        spec_path=spec,
        discipline="ОВ1",
        output_path=output,
        db_path=None,
    )

    assert output.is_file()
    assert result.work_items

    blocks = {item.block for item in result.work_items}
    assert {
        "Оборудование",
        "Арматура и КИП",
        "Трубопроводы",
        "Отопительные приборы",
        "Тепловая изоляция трубопроводов",
        "Покрытие",
    }.issubset(blocks)
    assert "Прочее" not in blocks

    # ПНР и комплексное опробование добавлены обогатителем
    assert any(item.is_pnr for item in result.work_items)
    assert any(item.is_complex for item in result.work_items)

    # Каждая позиция — с ведущим глаголом, критические ошибки отсутствуют
    verbs = ("Монтаж", "Установка", "Устройство", "ПНР", "Участие")
    for item in result.work_items:
        assert item.work_name.startswith(verbs), item.work_name
        assert item.discipline == Discipline.ОВ1

    critical = [e for e in result.validation_errors if e.severity == "critical"]
    assert critical == []

    # Отопительный прибор — «Установка ...», тип работы INSTALLATION
    heating = next(
        item for item in result.work_items if item.block == "Отопительные приборы"
    )
    assert heating.work_name.startswith("Установка")
    assert "Радиатор" in heating.work_name
    assert heating.work_type == WorkType.INSTALLATION

    # Труба сгруппирована и имеет материал в наименовании
    pipes = [item for item in result.work_items if item.block == "Трубопроводы"]
    assert pipes
    assert any("Монтаж трубопровода из" in item.work_name for item in pipes)
