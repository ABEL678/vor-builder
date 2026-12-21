"""Тесты дисциплин ОВ2 (вентиляция), ОВ3 (кондиционирование) и
ОВ4 (противодымная вентиляция).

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
        "section": "ОВ",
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

_DISCIPLINE_FILES = {
    "ОВ2": (6, 6, 7),
    "ОВ3": (7, 7, 7),
    "ОВ4": (7, 7, 7),
}


@pytest.mark.parametrize("discipline", ["ОВ2", "ОВ3", "ОВ4"])
def test_ov_references_loaded(discipline: str, monkeypatch) -> None:
    """Справочники дисциплины загружаются и имеют ожидаемый объём."""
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
        ("ОВ2", "Воздуховод стальной", "Воздуховод 500х300", "Воздуховоды"),
        ("ОВ2", "Диффузор", "Диффузор приточный", "Воздухораспределители"),
        ("ОВ2", "Клапан противопожарный", "Клапан противопожарный", "Арматура и КИП"),
        ("ОВ2", "Вентилятор канальный", "Вентилятор канальный", "Оборудование"),
        ("ОВ2", "Изоляция", "Изоляция воздуховода", "Тепловая изоляция воздуховодов"),
        ("ОВ2", "Оцинкованный лист", "Оцинкованный лист для окожушивания", "Покрытие"),
        ("ОВ3", "Труба медная", "Труба медная ⌀16", "Трубопроводы"),
        ("ОВ3", "Внутренний блок", "Внутренний блок настенный", "Оборудование"),
        ("ОВ3", "Наружный блок", "Наружный блок", "Оборудование"),
        ("ОВ3", "Кран шаровый", "Кран шаровый DN15", "Арматура и КИП"),
        (
            "ОВ3",
            "Решётка вентиляционная",
            "Решётка вентиляционная",
            "Воздухораспределители",
        ),
        (
            "ОВ3",
            "Изоляция",
            "Изоляция трубопровода K-flex",
            "Тепловая изоляция трубопроводов",
        ),
        ("ОВ4", "Воздуховод дымоудаления", "Воздуховод дымоудаления", "Воздуховоды"),
        ("ОВ4", "Клапан дымоудаления", "Клапан дымоудаления", "Арматура и КИП"),
        ("ОВ4", "Вентилятор дымоудаления", "Вентилятор дымоудаления", "Оборудование"),
        (
            "ОВ4",
            "Решётка дымоудаления",
            "Решётка дымоудаления",
            "Воздухораспределители",
        ),
        ("ОВ4", "Изоляция", "Изоляция воздуховода", "Тепловая изоляция воздуховодов"),
        ("ОВ4", "Огнезащитный состав", "Огнезащитный состав", "Огнезащита"),
        ("ОВ4", "Оцинкованный лист", "Оцинкованный лист для окожушивания", "Покрытие"),
    ],
)
def test_classify_ov(discipline, type_mark, item_name, expected_block) -> None:
    """Классификатор дисциплин ОВ2–ОВ4 определяет блок по паттернам."""
    item = _item(type_mark=type_mark, name=item_name)
    result = classify_items([item], discipline)
    assert result[0].block == expected_block


# ============================================
# ПОЛНЫЙ ПАЙПЛАЙН
# ============================================

_PIPELINE_CASES = [
    (
        "ОВ2",
        "spec_ov2.xlsx",
        "ОВ2.1 - Вентиляция",
        [
            ("Воздуховод", "Воздуховод из углеродистой стали 500х300", "м", 10.0),
            ("Диффузор", "Диффузор приточный", "шт.", 4.0),
            ("Клапан противопожарный", "Клапан противопожарный", "шт.", 2.0),
            ("Вентилятор канальный", "Вентилятор канальный", "шт.", 1.0),
            ("Изоляция", "Изоляция воздуховода", "м²", 6.0),
            ("Оцинкованный лист", "Оцинкованный лист для окожушивания", "м²", 3.0),
        ],
        {
            "Оборудование",
            "Арматура и КИП",
            "Воздуховоды",
            "Воздухораспределители",
            "Тепловая изоляция воздуховодов",
            "Покрытие",
        },
    ),
    (
        "ОВ3",
        "spec_ov3.xlsx",
        "ОВ3.1 - Кондиционирование",
        [
            ("Труба медная", "Труба медная ⌀16", "м", 12.0),
            ("Внутренний блок", "Внутренний блок настенный", "шт.", 3.0),
            ("Наружный блок", "Наружный блок", "шт.", 1.0),
            ("Кран шаровый", "Кран шаровый DN15", "шт.", 2.0),
            ("Решётка вентиляционная", "Решётка вентиляционная", "шт.", 2.0),
            ("Изоляция", "Изоляция трубопровода K-flex", "м.п.", 10.0),
            ("Оцинкованный лист", "Оцинкованный лист для окожушивания", "м²", 2.0),
        ],
        {
            "Оборудование",
            "Арматура и КИП",
            "Трубопроводы",
            "Воздухораспределители",
            "Тепловая изоляция трубопроводов",
            "Покрытие",
        },
    ),
    (
        "ОВ4",
        "spec_ov4.xlsx",
        "ОВ4.1 - Дымоудаление",
        [
            ("Воздуховод дымоудаления", "Воздуховод дымоудаления", "м", 15.0),
            ("Клапан дымоудаления", "Клапан дымоудаления", "шт.", 2.0),
            ("Вентилятор дымоудаления", "Вентилятор дымоудаления", "шт.", 1.0),
            ("Решётка дымоудаления", "Решётка дымоудаления", "шт.", 2.0),
            ("Изоляция", "Изоляция воздуховода", "м²", 4.0),
            ("Огнезащитный состав", "Огнезащитный состав", "кг", 5.0),
            ("Оцинкованный лист", "Оцинкованный лист для окожушивания", "м²", 2.0),
        ],
        {
            "Оборудование",
            "Арматура и КИП",
            "Воздуховоды",
            "Воздухораспределители",
            "Тепловая изоляция воздуховодов",
            "Покрытие",
            "Огнезащита",
        },
    ),
]


@pytest.mark.parametrize(
    ("discipline", "filename", "section", "rows", "expected_blocks"),
    _PIPELINE_CASES,
)
def test_ov_pipeline(
    tmp_path: Path,
    discipline: str,
    filename: str,
    section: str,
    rows: list[tuple],
    expected_blocks: set[str],
) -> None:
    """Полный пайплайн по синтетической СО дисциплины ОВ2–ОВ4."""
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
