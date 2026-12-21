"""Тесты оставшихся дисциплин: СКС, АК, АСУД, АСУЭ, ЭК, ЭГ, ЭО,
ГПТ, ППА, СОУЭ, ВК1, ВК2, ТМ, ХЦ.

Проверяют загрузку справочников, классификацию и полный пайплайн
на синтетических СО без изменения кода ядра.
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
    "ЭК": (6, 6, 5),
    "ЭГ": (6, 6, 5),
    "ЭО": (6, 6, 5),
    "ГПТ": (8, 8, 7),
    "ППА": (6, 6, 5),
    "СОУЭ": (5, 5, 5),
    "СКС": (5, 5, 5),
    "АК": (6, 6, 5),
    "АСУД": (6, 6, 5),
    "АСУЭ": (6, 6, 5),
    "ВК1": (6, 6, 7),
    "ВК2": (6, 6, 7),
    "ТМ": (6, 6, 7),
    "ХЦ": (7, 7, 7),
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
# ЗАГРУЗКА СПРАВОЧНИКОВ И МОДЕЛИ
# ============================================


@pytest.mark.parametrize("discipline", sorted(_DISCIPLINE_FILES))
def test_references_loaded(discipline: str) -> None:
    """Справочники загружаются, все блоки разрешены в VAL-001."""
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

    # Дисциплина есть в enum модели
    assert getattr(Discipline, discipline).value == discipline


# ============================================
# КЛАССИФИКАЦИЯ
# ============================================


@pytest.mark.parametrize(
    ("discipline", "type_mark", "item_name", "expected_block"),
    [
        ("СОУЭ", "Оповещатель", "Оповещатель светозвуковой", "Оповещатели"),
        ("СОУЭ", "Громкоговоритель", "Громкоговоритель потолочный", "Оповещатели"),
        ("СОУЭ", "Прибор", "Прибор управления оповещением", "Приборы и шкафы"),
        ("СОУЭ", "Кабель", "Кабель КПСЭнг 2x1.5", "Кабельные линии"),
        ("СОУЭ", "Огнезащитный состав", "Огнезащитный состав", "Огнезащита"),
        ("СКС", "Кабель", "Кабель UTP cat 5e", "Кабельные линии"),
        ("СКС", "Патч-панель", "Патч-панель 24 порта", "Приборы и шкафы"),
        ("СКС", "Коммутатор", "Коммутатор управляемый", "Приборы и шкафы"),
        ("СКС", "Розетка", "Розетка RJ45", "Электроустановочные изделия"),
        ("СКС", "Огнезащитный состав", "Огнезащитный состав", "Огнезащита"),
        ("АК", "Датчик давления", "Датчик давления", "Датчики и КИП"),
        ("АК", "Клапан", "Клапан регулирующий", "Арматура и КИП"),
        ("АК", "Контроллер", "Контроллер программируемый", "Приборы и шкафы"),
        ("АК", "Кабель", "Кабель контрольный", "Кабельные линии"),
        ("АК", "Насос", "Насос циркуляционный", "Оборудование"),
        ("АСУД", "Датчик", "Датчик температуры", "Датчики и КИП"),
        ("АСУЭ", "Контроллер", "Контроллер шкафа", "Приборы и шкафы"),
        ("ЭК", "Светильник", "Светильник светодиодный", "Осветительные приборы"),
        ("ЭГ", "Трансформатор", "Трансформатор силовой", "Электрооборудование"),
        ("ЭО", "Щит", "Щит освещения", "Щиты и шкафы"),
        ("ГПТ", "Модуль", "Модуль газового пожаротушения", "Оборудование"),
        ("ППА", "Извещатель", "Извещатель дымовой", "Извещатели"),
        ("ВК1", "Унитаз", "Унитаз с бачком", "Санитарные приборы"),
        ("ВК2", "Труба", "Труба стальная ⌀50", "Трубопроводы"),
        ("ТМ", "Радиатор", "Радиатор алюминиевый", "Отопительные приборы"),
        ("ХЦ", "Кондиционер", "Кондиционер полупромышленный", "Оборудование"),
    ],
)
def test_classify(discipline, type_mark, item_name, expected_block) -> None:
    """Классификатор новых дисциплин определяет блок."""
    item = _item(type_mark=type_mark, name=item_name)
    result = classify_items([item], discipline)
    assert result[0].block == expected_block


# ============================================
# ПОЛНЫЙ ПАЙПЛАЙН (новые наборы блоков)
# ============================================

_PIPELINE_CASES = [
    (
        "СКС",
        "spec_sks.xlsx",
        "СКС.1 - Слаботочные системы",
        [
            ("Кабель", "Кабель UTP cat 5e", "м", 200.0),
            ("Патч-панель", "Патч-панель 24 порта", "шт.", 2.0),
            ("Коммутатор", "Коммутатор управляемый", "шт.", 1.0),
            ("Розетка", "Розетка RJ45", "шт.", 20.0),
            ("Огнезащитный состав", "Огнезащитный состав для кабеля", "кг", 3.0),
        ],
        {
            "Кабельные линии",
            "Приборы и шкафы",
            "Электроустановочные изделия",
            "Огнезащита",
        },
    ),
    (
        "СОУЭ",
        "spec_soue.xlsx",
        "СОУЭ.1 - Оповещение",
        [
            ("Оповещатель", "Оповещатель светозвуковой", "шт.", 4.0),
            ("Громкоговоритель", "Громкоговоритель потолочный", "шт.", 6.0),
            ("Прибор", "Прибор управления оповещением", "шт.", 1.0),
            ("Кабель", "Кабель КПСЭнг 2x1.5", "м", 50.0),
            ("Огнезащитный состав", "Огнезащитный состав", "кг", 2.0),
        ],
        {
            "Оповещатели",
            "Приборы и шкафы",
            "Кабельные линии",
            "Огнезащита",
        },
    ),
    (
        "АК",
        "spec_ak.xlsx",
        "АК.1 - Автоматика",
        [
            ("Датчик давления", "Датчик давления", "шт.", 4.0),
            ("Клапан", "Клапан регулирующий", "шт.", 2.0),
            ("Контроллер", "Контроллер программируемый", "шт.", 1.0),
            ("Кабель", "Кабель контрольный", "м", 80.0),
            ("Насос", "Насос циркуляционный", "шт.", 1.0),
            ("Огнезащитный состав", "Огнезащитный состав", "кг", 1.0),
        ],
        {
            "Датчики и КИП",
            "Арматура и КИП",
            "Приборы и шкафы",
            "Кабельные линии",
            "Оборудование",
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
    """Полный пайплайн по синтетической СО новой дисциплины."""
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
