"""Тесты верификации ВОР по docs/context/verification.yaml.

Проверяют соответствие результата пайплайна эталону заказчика
(VER-000…VER-009). Не runtime-валидатор — тесты перед показом ВОР.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from vor.pipeline import generate_vor
from vor.spec_parser import parse_spec

VERIFICATION_YAML = Path("docs/context/verification.yaml")
SPEC = Path("data/input/АТ-РД-ВК-С-00-СО12.xlsx")


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    """Один прогон пайплайна на реальной СО (временный xlsx)."""
    output = tmp_path_factory.mktemp("verification") / "test_verification.xlsx"
    return generate_vor(SPEC, "ВК", output_path=output, db_path=None)


@pytest.fixture(scope="module")
def rules():
    """Правила из verification.yaml."""
    data = yaml.safe_load(VERIFICATION_YAML.read_text(encoding="utf-8"))
    return {rule["id"]: rule for rule in data["rules"]}


def _contains(text: str, pattern: str) -> bool:
    """Вхождение паттерна с границей слова слева.

    Не даёт «отвод» совпасть с «воздухоотводчик», но сохраняет
    стемы («задвижк» → «задвижка», «противопожарн» → «противопожарная»).
    """
    pattern = pattern.lower()
    return re.search(rf"(?<![а-яёa-z]){re.escape(pattern)}", text) is not None


def _matches(text: str, patterns: list[str]) -> bool:
    """Есть ли в тексте хотя бы один паттерн."""
    return any(_contains(text, pattern) for pattern in patterns)


def test_ver_000_insulation_absorbed(result, rules) -> None:
    """Изоляция-цилиндры поглощена; остаются только площадные (м²)."""
    rule = rules["VER-000"]
    assert rule["type"] == "manual_override"

    insulation = [
        item for item in result.work_items if item.block == "Тепловая изоляция трубопроводов"
    ]
    cylinders = [item for item in insulation if "цилиндр" in item.work_name.lower()]
    assert not cylinders, f"Цилиндры отдельными строками: {len(cylinders)}"
    assert all(
        item.unit == "м²" for item in insulation
    ), "Изоляция м.п. осталась отдельными строками"


def test_ver_001_flanges(result, rules) -> None:
    """Фланцев в «Оборудовании» не больше allowed_count (3)."""
    rule = rules["VER-001"]
    flanges = [
        item
        for item in result.work_items
        if item.block == rule["block"] and _contains(item.work_name.lower(), "фланц")
    ]
    assert (
        len(flanges) <= rule["allowed_count"]
    ), f"Фланцев в «Оборудовании»: {len(flanges)}"


def test_ver_002_fittings(result, rules) -> None:
    """Фасонные изделия не отдельными строками (кроме исключений)."""
    rule = rules["VER-002"]
    excludes = rule.get("exclude_patterns", [])
    bad = [
        item.work_name
        for item in result.work_items
        if _matches(item.work_name.lower(), rule["patterns"])
        and not _matches(item.work_name.lower(), excludes)
    ]
    assert not bad, f"Фасонные изделия отдельно: {bad[:5]}"


def test_ver_003_valves_only(result, rules) -> None:
    """В «Арматуре» только арматура и КИП."""
    rule = rules["VER-003"]
    allowed = rule["patterns"]
    bad = [
        item.work_name
        for item in result.work_items
        if item.block == rule["block"] and not _matches(item.work_name.lower(), allowed)
    ]
    assert not bad, f"Не-арматура в «Арматуре» ({len(bad)}): {bad[:5]}"


def test_ver_004_no_7_percent(result, rules) -> None:
    """Труба ⌀100 KS-сталь системы В1 = 9.7 (без 7%)."""
    rule = rules["VER-004"]
    assert rule["coefficient"] == 1.0

    pipes = [
        item
        for item in result.work_items
        if item.block == rule["block"]
        and "коррозионно-стойкой стали" in item.work_name.lower()
        and "⌀100" in item.work_name
        and item.system.startswith("В1 - Водопровод хозяйственно-питьевой")
    ]
    assert len(pipes) == 1, f"Ожидалась одна строка ⌀100 В1, найдено {len(pipes)}"
    assert pipes[0].quantity == pytest.approx(
        9.7
    ), f"⌀100 В1 = {pipes[0].quantity}, эталон 9.7"


def test_ver_005_prochee(result, rules) -> None:
    """«Прочее» не больше max_count."""
    rule = rules["VER-005"]
    prochee = [item for item in result.work_items if item.block == rule["block"]]
    assert (
        len(prochee) <= rule["max_count"]
    ), f"«Прочее»: {len(prochee)}, допустимо {rule['max_count']}"


def test_ver_006_traps(result, rules) -> None:
    """Трапы не в «Санитарных приборах»."""
    rule = rules["VER-006"]
    bad = [
        item
        for item in result.work_items
        if item.block == rule["block"]
        and _matches(item.work_name.lower(), rule["patterns"])
    ]
    assert len(bad) <= rule["allowed_count"], f"Трапы в «Санитарных»: {len(bad)}"


def test_ver_007_category_mapping(rules) -> None:
    """Все категории СО — из известного набора."""
    rule = rules["VER-007"]
    known = set(rule["mappings"].values())

    items = parse_spec(SPEC)
    assert items

    bad = [
        item
        for item in items
        if item.category is not None and item.category not in known
    ]
    unknown = {item.category for item in bad}
    assert not bad, f"Неизвестные category: {unknown}"


def test_ver_008_water_meters(result) -> None:
    """Счётчики/водомеры — в «Арматура и КИП», отдельного блока нет."""
    assert not [
        item for item in result.work_items if item.block == "Водомерные узлы"
    ]
    meters = [
        item
        for item in result.work_items
        if item.block == "Арматура и КИП"
        and any(
            pattern in f"{item.type_mark} {item.name}".lower()
            for pattern in ("пульсар", "водомер", "счётчик", "счетчик")
        )
    ]
    assert meters, "Водомеры не попали в «Арматура и КИП»"


def test_ver_009_fittings_to_pipes(result, rules) -> None:
    """Отводы/тройники не остаются в «Арматуре»."""
    rule = rules["VER-009"]
    excludes = rule["exclude_patterns"]
    bad = [
        item.work_name
        for item in result.work_items
        if item.block == rule["source_category"]
        and _matches(item.work_name.lower(), rule["patterns"])
        and not _matches(item.work_name.lower(), excludes)
    ]
    assert not bad, f"Фасонные изделия в «Арматуре»: {bad[:5]}"
