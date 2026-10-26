"""Тесты для валидатора (validator.py).

Проверяют 9 правил валидации:
- GEN-001: must_contain_any
- GEN-002: block_not_empty
- GEN-003: material_present
- GEN-004: diameter_present
- GEN-005: quantity_positive
- INS-001: insulation_separate_line
- VAL-001: block_is_valves
- VAL-002: no_water_meter_block
- ORD-001: order_preserved
"""

import pytest

from vor.models import WorkItem, WorkType
from vor.references.loader import clear_cache
from vor.validator import _CHECKS, _CHECKS_LIST, validate

# ========================
# FIXTURES
# ========================


@pytest.fixture(autouse=True)
def _clear_cache():
    """Очистка кэша справочников перед каждым тестом."""
    clear_cache()
    yield
    clear_cache()


@pytest.fixture
def valid_work_item():
    """Рабочая WorkItem без ошибок."""
    return WorkItem(
        source_row_ids=[1],
        discipline="ВК",
        block="Трубопроводы",
        system="В1.2",
        work_name="Монтаж трубы",
        unit="м.п.",
        quantity=10.0,
        work_type=WorkType.MONTAGE,
        type_mark="труба стальная",
        material="нержавеющая сталь",
        diameter=50,
    )


@pytest.fixture
def work_items_ordered():
    """Список WorkItem с правильным порядком."""
    return [
        WorkItem(
            source_row_ids=[1],
            discipline="ВК",
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
            type_mark="труба",
            material="сталь",
            diameter=50,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline="ВК",
            block="Арматура и КИП",
            system="В1.2",
            work_name="Монтаж крана",
            unit="шт.",
            quantity=5.0,
            work_type=WorkType.MONTAGE,
            type_mark="кран",
            material="сталь",
            diameter=25,
        ),
        WorkItem(
            source_row_ids=[3, 4],
            discipline="ВК",
            block="Трубопроводы",
            system="В1.3",
            work_name="Монтаж патрубка",
            unit="м.п.",
            quantity=3.0,
            work_type=WorkType.MONTAGE,
            type_mark="патрубок",
            material="сталь",
            diameter=100,
        ),
    ]


# ========================
# ЗАГРУЗКА И РЕЕСТР
# ========================


def test_load_rules_returns_list():
    """Правила валидации загружаются как список."""
    from vor.references.loader import load_validators

    result = load_validators("ВК")
    assert isinstance(result, list)
    assert len(result) > 0


def test_all_checks_registered():
    """Все 8 item-level check-функций в _CHECKS."""
    expected = {
        "must_contain_any",
        "block_not_empty",
        "material_present",
        "diameter_present",
        "quantity_positive",
        "insulation_separate_line",
        "block_is_valves",
        "no_water_meter_block",
    }
    assert set(_CHECKS.keys()) == expected


def test_order_preserved_registered():
    """order_preserved в отдельном реестре _CHECKS_LIST."""
    assert "order_preserved" in _CHECKS_LIST


def test_unknown_check_logged():
    """Неизвестный check логирует ошибку и пропускается."""
    # Создаём временный YAML с неизвестным check
    from pathlib import Path

    import yaml

    validator_dir = Path(__file__).parent.parent / "vor" / "references" / "validators"
    test_yaml = validator_dir / "ВК_test.yaml"

    try:
        with test_yaml.open("w", encoding="utf-8") as f:
            yaml.dump(
                {
                    "rules": [
                        {
                            "id": "TEST-001",
                            "severity": "critical",
                            "check": "nonexistent_check",
                            "message": "Test",
                        }
                    ]
                },
                f,
            )

        from vor.references.loader import load_validators

        load_validators.cache_clear()
        rules = load_validators("ВК_test")
        assert len(rules) == 1
        assert rules[0]["check"] == "nonexistent_check"
    finally:
        if test_yaml.exists():
            test_yaml.unlink()
        load_validators.cache_clear()


# ========================
# GEN-001: must_contain_any
# ========================


def test_must_contain_any_pass_montage(valid_work_item):
    """work_name содержит «Монтаж» — ошибок нет."""
    valid_work_item.work_name = "Монтаж трубы"
    errors = _CHECKS["must_contain_any"](
        valid_work_item, {"words": ["Монтаж", "Установка"]}
    )
    assert errors == []


def test_must_contain_any_pass_installation(valid_work_item):
    """work_name содержит «Установка» — ошибок нет."""
    valid_work_item.work_name = "Установка насоса"
    errors = _CHECKS["must_contain_any"](
        valid_work_item, {"words": ["Монтаж", "Установка"]}
    )
    assert errors == []


def test_must_contain_any_fail(valid_work_item):
    """work_name не содержит «Монтаж» или «Установка» — ошибка."""
    valid_work_item.work_name = "ПНР насоса"
    errors = _CHECKS["must_contain_any"](
        valid_work_item, {"words": ["Монтаж", "Установка"]}
    )
    assert len(errors) == 1
    assert errors[0].severity == "critical"


# ========================
# GEN-002: block_not_empty
# ========================


def test_block_not_empty_pass(valid_work_item):
    """Блок заполнен — ошибок нет."""
    valid_work_item.block = "Трубопроводы"
    errors = _CHECKS["block_not_empty"](valid_work_item, {})
    assert errors == []


def test_block_not_empty_fail(valid_work_item):
    """Блок пустой — ошибка."""
    valid_work_item.block = ""
    errors = _CHECKS["block_not_empty"](valid_work_item, {})
    assert len(errors) == 1
    assert errors[0].severity == "critical"


# ========================
# GEN-003: material_present
# ========================


def test_material_present_pass(valid_work_item):
    """Материал указан — ошибок нет."""
    valid_work_item.material = "нержавеющая сталь"
    errors = _CHECKS["material_present"](valid_work_item, {})
    assert errors == []


def test_material_present_fail(valid_work_item):
    """Материал не указан — ошибка."""
    valid_work_item.material = None
    errors = _CHECKS["material_present"](valid_work_item, {})
    assert len(errors) == 1
    assert errors[0].severity == "warning"


# ========================
# GEN-004: diameter_present
# ========================


def test_diameter_present_pass(valid_work_item):
    """Диаметр указан — ошибок нет."""
    valid_work_item.diameter = 50
    errors = _CHECKS["diameter_present"](valid_work_item, {})
    assert errors == []


def test_diameter_present_fail(valid_work_item):
    """Диаметр не указан — ошибка."""
    valid_work_item.diameter = None
    errors = _CHECKS["diameter_present"](valid_work_item, {})
    assert len(errors) == 1
    assert errors[0].severity == "warning"


# ========================
# GEN-005: quantity_positive
# ========================


def test_quantity_positive_pass(valid_work_item):
    """Количество > 0 — ошибок нет."""
    valid_work_item.quantity = 10.0
    errors = _CHECKS["quantity_positive"](valid_work_item, {})
    assert errors == []


def test_quantity_zero_fail(valid_work_item):
    """Количество = 0 — ошибка."""
    valid_work_item.quantity = 0.0
    errors = _CHECKS["quantity_positive"](valid_work_item, {})
    assert len(errors) == 1


def test_quantity_negative_fail(valid_work_item):
    """Количество < 0 — ошибка."""
    valid_work_item.quantity = -5.0
    errors = _CHECKS["quantity_positive"](valid_work_item, {})
    assert len(errors) == 1


# ========================
# INS-001: insulation_separate_line
# ========================


def test_insulation_separate_pass_not_insulation_block(valid_work_item):
    """Блок не содержит паттерн изоляции — ошибок нет."""
    valid_work_item.block = "Трубопроводы"
    errors = _CHECKS["insulation_separate_line"](
        valid_work_item, {"block_pattern": "Тепловая изоляция"}
    )
    assert errors == []


def test_insulation_separate_fail_block_contains_pattern(valid_work_item):
    """Блок содержит «Тепловая изоляция» — warning (не поглощена)."""
    valid_work_item.block = "Тепловая изоляция трубопроводов"
    errors = _CHECKS["insulation_separate_line"](
        valid_work_item, {"block_pattern": "Тепловая изоляция"}
    )
    assert len(errors) == 1
    assert errors[0].severity == "warning"
    assert (
        errors[0].message
        == "Изоляция не поглощена трубой (осталась отдельной строкой)"
    )


# ========================
# VAL-001: block_is_valves
# ========================


def test_block_is_valves_pass(valid_work_item):
    """Блок не запрещён — ошибок нет."""
    valid_work_item.block = "Арматура и КИП"
    errors = _CHECKS["block_is_valves"](
        valid_work_item, {"forbidden_blocks": ["Трубопроводная арматура"]}
    )
    assert errors == []


def test_block_is_valves_fail(valid_work_item):
    """Блок запрещён — ошибка."""
    valid_work_item.block = "Трубопроводная арматура"
    errors = _CHECKS["block_is_valves"](
        valid_work_item, {"forbidden_blocks": ["Трубопроводная арматура"]}
    )
    assert len(errors) == 1
    assert errors[0].severity == "critical"


# ========================
# VAL-002: no_water_meter_block
# ========================


def test_no_water_meter_pass(valid_work_item):
    """Блок не «Водомерные узлы» — ошибок нет."""
    valid_work_item.block = "Трубопроводы"
    errors = _CHECKS["no_water_meter_block"](
        valid_work_item, {"forbidden_blocks": ["Водомерные узлы"]}
    )
    assert errors == []


def test_no_water_meter_fail(valid_work_item):
    """Блок «Водомерные узлы» — ошибка."""
    valid_work_item.block = "Водомерные узлы"
    errors = _CHECKS["no_water_meter_block"](
        valid_work_item, {"forbidden_blocks": ["Водомерные узлы"]}
    )
    assert len(errors) == 1
    assert errors[0].severity == "critical"


# ========================
# ORD-001: order_preserved
# ========================


def test_order_preserved_pass(work_items_ordered):
    """Порядок сохранён (строгий >) — ошибок нет."""
    errors = _CHECKS_LIST["order_preserved"](work_items_ordered, {})
    assert errors == []


def test_order_preserved_fail_reversed():
    """Порядок нарушен (обратный) — ошибка."""
    items = [
        WorkItem(
            source_row_ids=[3],
            discipline="ВК",
            block="Арматура",
            system="В1.2",
            work_name="Монтаж крана",
            unit="шт.",
            quantity=5.0,
            work_type=WorkType.MONTAGE,
            type_mark="кран",
            material="сталь",
            diameter=25,
        ),
        WorkItem(
            source_row_ids=[1],
            discipline="ВК",
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
            type_mark="труба",
            material="сталь",
            diameter=50,
        ),
    ]
    errors = _CHECKS_LIST["order_preserved"](items, {})
    assert len(errors) == 1


def test_order_preserved_single():
    """Один WorkItem — ошибок нет."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline="ВК",
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
            type_mark="труба",
            material="сталь",
            diameter=50,
        )
    ]
    errors = _CHECKS_LIST["order_preserved"](items, {})
    assert errors == []


def test_order_preserved_empty():
    """Пустой список — ошибок нет."""
    errors = _CHECKS_LIST["order_preserved"]([], {})
    assert errors == []


def test_order_preserved_equal_boundary():
    """Граница == (пересечение) — ошибка, нужен строгий >."""
    items = [
        WorkItem(
            source_row_ids=[1, 3],
            discipline="ВК",
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
            type_mark="труба",
            material="сталь",
            diameter=50,
        ),
        WorkItem(
            source_row_ids=[3],
            discipline="ВК",
            block="Арматура",
            system="В1.2",
            work_name="Монтаж крана",
            unit="шт.",
            quantity=5.0,
            work_type=WorkType.MONTAGE,
            type_mark="кран",
            material="сталь",
            diameter=25,
        ),
    ]
    errors = _CHECKS_LIST["order_preserved"](items, {})
    # max([1,3]) = 3, min([3]) = 3, 3 <= 3 → ошибка
    assert len(errors) == 1


def test_order_preserved_skips_pnr():
    """ПНР и участие пропускаются при проверке порядка."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline="ВК",
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
            type_mark="труба",
            material="сталь",
            diameter=50,
        ),
        # ПНР — те же source_row_ids, но пропускается
        WorkItem(
            source_row_ids=[1],
            discipline="ВК",
            block="Пусконаладочные работы",
            system="В1.2",
            work_name='ПНР на индивидуальные испытания системы "В1.2"',
            unit="компл.",
            quantity=1,
            work_type=WorkType.PNR,
            is_pnr=True,
        ),
        # Участие — те же source_row_ids, но пропускается
        WorkItem(
            source_row_ids=[1],
            discipline="ВК",
            block="Комплексное опробование",
            system="В1.2",
            work_name='Участие в комплексном (совместном) опробовании системы "В1.2"',
            unit="компл.",
            quantity=1,
            work_type=WorkType.COMPLEX_TEST,
            is_complex=True,
        ),
        # Следующая WorkItem с новым row_id — порядок должен быть OK
        WorkItem(
            source_row_ids=[2],
            discipline="ВК",
            block="Арматура и КИП",
            system="В1.2",
            work_name="Монтаж крана",
            unit="шт.",
            quantity=5.0,
            work_type=WorkType.MONTAGE,
            type_mark="кран",
            material="сталь",
            diameter=25,
        ),
    ]
    errors = _CHECKS_LIST["order_preserved"](items, {})
    # ПНР и участие пропускаются, проверяем только [1] → [2]
    # max([1]) = 1, min([2]) = 2, 2 > 1 → OK
    assert errors == []


def test_order_preserved_only_pnr_and_complex():
    """Только ПНР и участие (без обычных) — ошибок нет."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline="ВК",
            block="Пусконаладочные работы",
            system="В1.2",
            work_name='ПНР на индивидуальные испытания системы "В1.2"',
            unit="компл.",
            quantity=1,
            work_type=WorkType.PNR,
            is_pnr=True,
        ),
        WorkItem(
            source_row_ids=[1],
            discipline="ВК",
            block="Комплексное опробование",
            system="В1.2",
            work_name='Участие в комплексном (совместном) опробовании системы "В1.2"',
            unit="компл.",
            quantity=1,
            work_type=WorkType.COMPLEX_TEST,
            is_complex=True,
        ),
    ]
    errors = _CHECKS_LIST["order_preserved"](items, {})
    # Нет обычных WorkItem → нет проверки
    assert errors == []


# ========================
# INTEGRATION: validate()
# ========================


def test_validate_empty_list():
    """Пустой список → пустой список ошибок."""
    errors = validate([], "ВК")
    assert errors == []


def test_validate_all_pass():
    """Все проверки проходят → пустой список ошибок."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline="ВК",
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
            type_mark="труба",
            material="сталь",
            diameter=50,
        ),
    ]
    errors = validate(items, "ВК")
    # GEN-001 pass, GEN-002 pass, GEN-003 pass, GEN-004 pass,
    # GEN-005 pass, INS-001 pass, VAL-001 pass, VAL-002 pass,
    # ORD-001 pass (1 item)
    assert errors == []


def test_validate_multiple_errors():
    """Несколько ошибок → все возвращены."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline="ВК",
            block="Трубопроводы",
            system="В1.2",
            work_name="ПНР насоса",
            unit="шт.",
            quantity=0.0,
            work_type=WorkType.COMPLEX_TEST,
            type_mark="насос",
            material=None,
            diameter=None,
        ),
    ]
    errors = validate(items, "ВК")
    # GEN-001 fail (нет Монтаж/Установка)
    # GEN-003 fail (нет материала)
    # GEN-004 fail (нет диаметра)
    # GEN-005 fail (quantity = 0)
    critical_count = sum(1 for e in errors if e.severity == "critical")
    warning_count = sum(1 for e in errors if e.severity == "warning")
    assert critical_count >= 2
    assert warning_count >= 2
