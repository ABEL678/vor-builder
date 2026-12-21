"""Тесты дисциплин АУПС, АУГПТ и ЭМ.

Проверяют, что дисциплины работают без изменений кода ядра — только
за счёт YAML-справочников (архитектура §12.1).
"""

from __future__ import annotations

from pathlib import Path

import openpyxl
import pytest

from vor.classifier import classify_items
from vor.models import Discipline, SpecItem
from vor.pipeline import generate_vor
from vor.references import loader

_DISCIPLINE_FILES = {
    "АУПС": (6, 6, 5),
    "АУГПТ": (8, 8, 7),
    "ЭМ": (6, 6, 5),
}


def _create_spec(tmp_path: Path, name: str, section: str, rows: list[tuple]) -> Path:
    """Создать синтетическую СО (заголовки + позиции)."""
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

    for i, (type_mark, item_name, unit, quantity) in enumerate(rows, start=2):
        ws[f"A{i}"] = i - 1
        ws[f"B{i}"] = section
        ws[f"C{i}"] = type_mark
        ws[f"D{i}"] = ""
        ws[f"E{i}"] = item_name
        ws[f"F{i}"] = unit
        ws[f"G{i}"] = quantity

    path = tmp_path / name
    wb.save(path)
    return path


def _item(**overrides) -> SpecItem:
    data = {
        "row_id": 1,
        "section": "Секция",
        "type_mark": "Позиция",
        "name": "Позиция",
        "unit": "шт.",
        "quantity": 1.0,
    }
    data.update(overrides)
    return SpecItem(**data)


# ============================================
# ЗАГРУЗКА СПРАВОЧНИКОВ
# ============================================


@pytest.mark.parametrize("discipline", ["АУПС", "АУГПТ", "ЭМ"])
def test_references_loaded(discipline: str) -> None:
    """Справочники загружаются, VAL-001 допускает все блоки."""
    loader.clear_cache()
    blocks_n, templates_n, validators_n = _DISCIPLINE_FILES[discipline]

    blocks = loader.load_blocks(discipline)
    templates = loader.load_templates(discipline)
    validators = loader.load_validators(discipline)

    assert len(blocks) == blocks_n
    assert len(templates) == templates_n
    assert len(validators) == validators_n

    rule = next(r for r in validators if r["id"] == "VAL-001")
    assert set(rule["params"]["allowed_blocks"]) >= {
        block["canonical"] for block in blocks.values()
    }


# ============================================
# КЛАССИФИКАЦИЯ
# ============================================


@pytest.mark.parametrize(
    ("discipline", "type_mark", "item_name", "expected_block"),
    [
        ("АУПС", "Кабель", "Кабель КПСЭнг(А)-FRLS", "Кабельные линии"),
        ("АУПС", "Извещатель", "Извещатель дымовой оптико-электронный", "Извещатели"),
        ("АУПС", "Оповещатель", "Оповещатель светозвуковой", "Оповещатели"),
        ("АУПС", "Прибор", "Прибор приёмно-контрольный", "Приборы и шкафы"),
        ("АУПС", "Шкаф", "Шкаф резервного питания", "Приборы и шкафы"),
        ("АУПС", "Огнезащитный состав", "Огнезащитный состав для кабеля", "Огнезащита"),
        ("АУГПТ", "Труба стальная", "Труба стальная ⌀25", "Трубопроводы"),
        ("АУГПТ", "Клапан", "Клапан выпускной", "Арматура и КИП"),
        ("АУГПТ", "Извещатель", "Извещатель дымовой", "Извещатели"),
        ("АУГПТ", "Оповещатель", "Оповещатель световой", "Оповещатели"),
        ("АУГПТ", "Прибор", "Прибор управления пожаротушением", "Приборы и шкафы"),
        ("АУГПТ", "Модуль", "Модуль газового пожаротушения", "Оборудование"),
        ("АУГПТ", "Кабель", "Кабель силовой", "Кабельные линии"),
        ("ЭМ", "Кабель", "Кабель ВВГнг-LS 3x2.5", "Кабельные линии"),
        ("ЭМ", "Лоток", "Лоток перфорированный", "Кабельные линии"),
        ("ЭМ", "Светильник", "Светильник светодиодный", "Осветительные приборы"),
        ("ЭМ", "Щит", "Щит освещения", "Щиты и шкафы"),
        (
            "ЭМ",
            "Автоматический выключатель",
            "Автоматический выключатель 16А",
            "Электрооборудование",
        ),
        ("ЭМ", "Розетка", "Розетка скрытой установки", "Электроустановочные изделия"),
        (
            "ЭМ",
            "Выключатель",
            "Выключатель одноклавишный",
            "Электроустановочные изделия",
        ),
        ("ЭМ", "Огнезащитный состав", "Огнезащитный состав для кабеля", "Огнезащита"),
    ],
)
def test_classify(discipline, type_mark, item_name, expected_block) -> None:
    """Классификатор АУПС/АУГПТ/ЭМ определяет блок по паттернам."""
    item = _item(type_mark=type_mark, name=item_name)
    result = classify_items([item], discipline)
    assert result[0].block == expected_block


# ============================================
# ПОЛНЫЙ ПАЙПЛАЙН
# ============================================

_PIPELINE_CASES = [
    (
        "АУПС",
        "spec_aups.xlsx",
        "АУПС.1 - Пожарная сигнализация",
        [
            ("Кабель", "Кабель КПСЭнг(А)-FRLS 1x2x0.5", "м", 100.0),
            ("Извещатель", "Извещатель дымовой оптико-электронный", "шт.", 10.0),
            ("Оповещатель", "Оповещатель светозвуковой", "шт.", 2.0),
            ("Прибор", "Прибор приёмно-контрольный", "шт.", 1.0),
            ("Шкаф", "Шкаф резервного питания", "шт.", 1.0),
            ("Огнезащитный состав", "Огнезащитный состав для кабеля", "кг", 5.0),
        ],
        {
            "Кабельные линии",
            "Извещатели",
            "Оповещатели",
            "Приборы и шкафы",
            "Огнезащита",
        },
    ),
    (
        "АУГПТ",
        "spec_augpt.xlsx",
        "АУГПТ.1 - Газовое пожаротушение",
        [
            ("Труба стальная", "Труба стальная ⌀25", "м", 20.0),
            ("Клапан", "Клапан выпускной", "шт.", 2.0),
            ("Извещатель", "Извещатель дымовой", "шт.", 4.0),
            ("Оповещатель", "Оповещатель световой", "шт.", 2.0),
            ("Прибор", "Прибор управления пожаротушением", "шт.", 1.0),
            ("Модуль", "Модуль газового пожаротушения", "шт.", 2.0),
            ("Кабель", "Кабель силовой", "м", 30.0),
        ],
        {
            "Трубопроводы",
            "Арматура и КИП",
            "Извещатели",
            "Оповещатели",
            "Приборы и шкафы",
            "Оборудование",
            "Кабельные линии",
        },
    ),
    (
        "ЭМ",
        "spec_em.xlsx",
        "ЭМ.1 - Электроосвещение",
        [
            ("Кабель", "Кабель ВВГнг-LS 3x2.5", "м", 150.0),
            ("Лоток", "Лоток перфорированный", "м", 40.0),
            ("Светильник", "Светильник светодиодный", "шт.", 12.0),
            ("Щит", "Щит освещения", "шт.", 1.0),
            (
                "Автоматический выключатель",
                "Автоматический выключатель 16А",
                "шт.",
                8.0,
            ),
            ("Розетка", "Розетка скрытой установки", "шт.", 6.0),
            ("Выключатель", "Выключатель одноклавишный", "шт.", 4.0),
            ("Огнезащитный состав", "Огнезащитный состав для кабеля", "кг", 3.0),
        ],
        {
            "Кабельные линии",
            "Осветительные приборы",
            "Щиты и шкафы",
            "Электрооборудование",
            "Электроустановочные изделия",
            "Огнезащита",
        },
    ),
]


@pytest.mark.parametrize(
    ("discipline", "filename", "section", "rows", "expected_blocks"),
    _PIPELINE_CASES,
)
def test_pipeline(
    tmp_path: Path,
    discipline: str,
    filename: str,
    section: str,
    rows: list[tuple],
    expected_blocks: set[str],
) -> None:
    """Полный пайплайн по синтетической СО АУПС/АУГПТ/ЭМ."""
    loader.clear_cache()
    spec = _create_spec(tmp_path, filename, section, rows)
    output = tmp_path / f"ВОР-{discipline}.xlsx"

    result = generate_vor(
        spec_path=spec,
        discipline=discipline,
        output_path=output,
        db_path=None,
    )

    assert output.is_file()
    assert result.work_items

    blocks = {item.block for item in result.work_items}
    assert expected_blocks.issubset(blocks), expected_blocks - blocks
    assert "Прочее" not in blocks

    assert any(item.is_pnr for item in result.work_items)
    assert any(item.is_complex for item in result.work_items)

    verbs = ("Монтаж", "Установка", "Устройство", "ПНР", "Участие")
    expected_discipline = getattr(Discipline, discipline)
    for item in result.work_items:
        assert item.work_name.startswith(verbs), item.work_name
        assert item.discipline == expected_discipline

    critical = [e for e in result.validation_errors if e.severity == "critical"]
    assert critical == []
