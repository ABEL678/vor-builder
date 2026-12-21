"""Тесты гибридного генератора (шаблоны + LLM)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import openpyxl

from vor.models import Discipline, WorkItem, WorkType
from vor.name_generator.hybrid import HybridGenerator
from vor.name_generator.llm_client import LLMError
from vor.pipeline import _get_generator, generate_vor


def _item(**overrides) -> WorkItem:
    data = {
        "source_row_ids": [1],
        "discipline": Discipline.ВК,
        "block": "Прочее",
        "system": "В1",
        "work_name": "",
        "unit": "шт.",
        "quantity": 1.0,
        "work_type": WorkType.MONTAGE,
        "type_mark": "Прибор",
        "name": "Прибор тестовый",
    }
    data.update(overrides)
    return WorkItem(**data)


def _fake_llm(answer: str | None = "Установка тестового прибора") -> MagicMock:
    llm = MagicMock()
    llm.model = "qwen2.5:7b-instruct"
    if isinstance(answer, Exception):
        llm.generate.side_effect = answer
    else:
        llm.generate.return_value = answer
    return llm


def test_hybrid_uses_template_when_available() -> None:
    """Если шаблон есть — LLM не вызывается."""
    llm = _fake_llm()
    gen = HybridGenerator("ВК", llm_client=llm)
    item = _item(
        block="Трубопроводы",
        type_mark="Труба стальная",
        name="Труба стальная ⌀25",
        unit="м",
        material="углеродистая сталь",
        diameter=25,
    )

    name = gen.generate(item)

    assert name.startswith("Монтаж трубопровода")
    llm.generate.assert_not_called()
    assert gen.template_count == 1
    assert gen.llm_count == 0


def test_hybrid_uses_llm_for_uncovered_block() -> None:
    """Для блока без шаблона вызывается LLM с few-shot промптом."""
    llm = _fake_llm("Установка тестового прибора")
    gen = HybridGenerator("ВК", llm_client=llm)
    item = _item(block="Прочее", type_mark="Прибор", name="Прибор тестовый")

    name = gen.generate(item)

    assert name == "Установка тестового прибора"
    assert gen.llm_count == 1
    assert gen.fallback_count == 0
    llm.generate.assert_called_once()
    prompt = llm.generate.call_args.args[0]
    assert "Дисциплина: ВК" in prompt
    assert "Блок: Прочее" in prompt
    assert "Тип/марка: Прибор" in prompt
    assert "Требования заказчика" in prompt


def test_hybrid_adds_verb_to_llm_answer() -> None:
    """Если LLM вернула ответ без глагола — добавляется глагол типа работ."""
    llm = _fake_llm("тестовый прибор")
    gen = HybridGenerator("ВК", llm_client=llm)

    name = gen.generate(_item(work_type=WorkType.MONTAGE))

    assert name.startswith("Монтаж")


def test_hybrid_falls_back_on_llm_error() -> None:
    """LLMError → откат на шаблонный fallback без исключения."""
    llm = _fake_llm(LLMError("Ollama недоступна"))
    gen = HybridGenerator("ВК", llm_client=llm)
    item = _item(block="Прочее", type_mark="Прибор", name="Прибор")

    name = gen.generate(item)

    assert name.startswith("Монтаж")
    assert gen.fallback_count == 1
    assert gen.llm_count == 0


def test_hybrid_version() -> None:
    """Версия содержит модель LLM."""
    gen = HybridGenerator("ВК", llm_client=_fake_llm())
    assert gen.version() == "1.0-hybrid+qwen2.5:7b-instruct"


def test_get_generator_returns_hybrid(tmp_path: Path) -> None:
    """_get_generator(..., "hybrid") возвращает HybridGenerator."""
    gen = _get_generator("ВК", "hybrid", db_path=tmp_path / "cache.db")
    assert isinstance(gen, HybridGenerator)


def _create_spec(tmp_path: Path) -> Path:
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
        ("Труба стальная", "", "Труба стальная ⌀25", "м", 10.0),
        ("Кран шаровый", "", "Кран шаровый DN25", "шт.", 2.0),
        ("Насос циркуляционный", "", "Насос циркуляционный", "шт.", 1.0),
    ]
    for i, (type_mark, diameter, name, unit, quantity) in enumerate(rows, start=2):
        ws[f"A{i}"] = i - 1
        ws[f"B{i}"] = "В1.1 - Водопровод"
        ws[f"C{i}"] = type_mark
        ws[f"D{i}"] = diameter
        ws[f"E{i}"] = name
        ws[f"F{i}"] = unit
        ws[f"G{i}"] = quantity
    path = tmp_path / "spec_hybrid.xlsx"
    wb.save(path)
    return path


def test_pipeline_hybrid_offline_uses_templates(tmp_path: Path) -> None:
    """Пайплайн с hybrid работает без Ollama, если все блоки покрыты шаблонами."""
    spec = _create_spec(tmp_path)
    output = tmp_path / "ВОР-hybrid.xlsx"

    result = generate_vor(
        spec_path=spec,
        discipline="ВК",
        output_path=output,
        generator_type="hybrid",
        db_path=None,
    )

    assert output.is_file()
    assert result.work_items
    assert all(
        item.work_name.startswith(
            ("Монтаж", "Установка", "Устройство", "ПНР", "Участие")
        )
        for item in result.work_items
    )
    critical = [e for e in result.validation_errors if e.severity == "critical"]
    assert critical == []
