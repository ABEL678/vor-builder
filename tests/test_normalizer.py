"""Тесты для vor/normalizer.py.

9 тестов: нормализация текста, единиц, материала, диаметра, полный pipeline.
"""

from __future__ import annotations

import pytest

from vor.models import SpecItem
from vor.normalizer import _normalize_text_fields, normalize_item, normalize_items

# ====================================================================
# FIXTURES
# ====================================================================


@pytest.fixture
def sample_spec_item() -> SpecItem:
    """Создать тестовую позицию с «грязными» данными.

    Возвращает:
        SpecItem с лишними пробелами, неканоническими единицами,
        материалом и диаметром в type_mark/name.
    """
    return SpecItem(
        row_id=1,
        section="  В1.2  ",
        code="",
        type_mark="Труба  ⌀50  нерж.",
        name="Труба из  нержавеющей стали",
        unit="м2",
        quantity=10.5,
        note=None,
        source_sheet="СО-1",
    )


@pytest.fixture
def dirty_spec_item() -> SpecItem:
    """Создать позицию с максимальным «мусором» в полях."""
    return SpecItem(
        row_id=2,
        section="ОВ1.5",
        code="",
        type_mark="  Клапан  ⌀25  ",
        name="Клапан обратный  оцинков.  ",
        unit="шт",
        quantity=3.0,
        note="  Примечание  ",
        source_sheet="СО-2",
    )


# ====================================================================
# TESTS: normalize_item
# ====================================================================


class TestNormalizeItem:
    """Тесты normalize_item — одиночная позиция."""

    def test_normalize_text_fields(self, sample_spec_item: SpecItem) -> None:
        """clean_text() убирает лишние пробелы во всех полях."""
        cleaned = _normalize_text_fields(sample_spec_item)
        assert cleaned["section"] == "В1.2"
        assert cleaned["type_mark"] == "Труба ⌀50 нерж."
        assert cleaned["name"] == "Труба из нержавеющей стали"
        assert cleaned["unit"] == "м2"
        assert cleaned["note"] is None

    def test_normalize_unit_m2_to_m2(self, sample_spec_item: SpecItem) -> None:
        """ "м2" → "м²" (через find_unit)."""
        result = normalize_item(sample_spec_item)
        assert result.unit == "м²"

    def test_normalize_unit_m_to_m(self) -> None:
        """ "м" → "м.п." (каноническая форма длины)."""
        item = SpecItem(
            row_id=1,
            section="В1.2",
            type_mark="Труба",
            name="Труба",
            unit="м",
            quantity=5.0,
            source_sheet="СО-1",
        )
        result = normalize_item(item)
        assert result.unit == "м.п."

    def test_normalize_unit_not_found(self) -> None:
        """Unit, который не найден в справочнике, остаётся без изменений."""
        item = SpecItem(
            row_id=1,
            section="В1.2",
            type_mark="Труба",
            name="Труба",
            unit="fz",  # не в справочнике, clean_text не меняет (нет гомоглифов)
            quantity=5.0,
            source_sheet="СО-1",
        )
        result = normalize_item(item)
        assert result.unit == "fz"

    def test_normalize_material_nерж(self, sample_spec_item: SpecItem) -> None:
        """ "нерж." → material="нержавеющая сталь"."""
        result = normalize_item(sample_spec_item)
        assert result.material == "нержавеющая сталь"

    def test_normalize_material_not_found(self) -> None:
        """ "кекс" → material=None, warning в log."""
        item = SpecItem(
            row_id=1,
            section="В1.2",
            type_mark="Коробка",
            name="Коробка кекс",
            unit="шт",
            quantity=1.0,
            source_sheet="СО-1",
        )
        result = normalize_item(item)
        assert result.material is None

    def test_normalize_item_with_material_in_name(self) -> None:
        """Материал только в name (type_mark — ГОСТ) → извлечён."""
        item = SpecItem(
            row_id=1,
            section="В1",
            type_mark="ГОСТ 9940-81",
            name="Трубопровод из нержавеющей стали ⌀100",
            unit="м",
            quantity=9.7,
            source_sheet="СО-1",
        )
        result = normalize_item(item)
        assert result.material == "нержавеющая сталь"
        assert result.diameter == 100
        assert result.unit == "м.п."

    def test_normalize_item_cast_iron(self) -> None:
        """Чугунная труба SML: материал «чугун», DN из ⌀."""
        item = SpecItem(
            row_id=1,
            section="К1",
            type_mark="SML",
            name="Труба чугунная SML ⌀50",
            unit="м",
            quantity=311.7,
            source_sheet="СО-1",
        )
        result = normalize_item(item)
        assert result.material == "чугун"
        assert result.diameter == 50
        assert result.unit == "м.п."

    def test_normalize_preserves_category(self) -> None:
        """category (раздел СО) не теряется при нормализации."""
        item = SpecItem(
            row_id=1,
            section="В1",
            category="Оборудование",
            type_mark="Фланец стальной",
            name="Фланец стальной плоский приварной DN125 PN10",
            unit="шт.",
            quantity=2.0,
            source_sheet="СО-1",
        )

        result = normalize_item(item)

        assert result.category == "Оборудование"

    def test_normalize_diameter_dn50(self, sample_spec_item: SpecItem) -> None:
        """ "⌀50" → diameter=50."""
        result = normalize_item(sample_spec_item)
        assert result.diameter == 50

    def test_normalize_diameter_not_found(self) -> None:
        """ "без диаметра" → diameter=None."""
        item = SpecItem(
            row_id=1,
            section="В1.2",
            type_mark="Коробка",
            name="Коробка без диаметра",
            unit="шт",
            quantity=1.0,
            source_sheet="СО-1",
        )
        result = normalize_item(item)
        assert result.diameter is None

    def test_normalize_full_pipeline(self, sample_spec_item: SpecItem) -> None:
        """Полный pipeline: все поля сразу."""
        result = normalize_item(sample_spec_item)

        # Текст очищен
        assert result.section == "В1.2"
        assert result.type_mark == "Труба ⌀50 нерж."
        assert result.name == "Труба из нержавеющей стали"

        # Единица нормализована
        assert result.unit == "м²"

        # Материал и диаметр извлечены
        assert result.material == "нержавеющая сталь"
        assert result.diameter == 50

        # Количество и source_sheet без изменений
        assert result.quantity == 10.5
        assert result.source_sheet == "СО-1"

        # row_id не изменился
        assert result.row_id == 1

        # Исходный item не изменён
        assert sample_spec_item.section == "  В1.2  "
        assert sample_spec_item.unit == "м2"


# ====================================================================
# TESTS: normalize_items
# ====================================================================


class TestNormalizeItems:
    """Тесты normalize_items — список позиций."""

    def test_normalize_items_empty(self) -> None:
        """Пустой список → пустой список."""
        result = normalize_items([])
        assert result == []

    def test_normalize_items_multiple(self) -> None:
        """Несколько позиций → все нормализованы."""
        items = [
            SpecItem(
                row_id=1,
                section="  В1.2  ",
                type_mark="Труба  ⌀50  нерж.",
                name="Труба из  нержавеющей стали",
                unit="м2",
                quantity=10.5,
                source_sheet="СО-1",
            ),
            SpecItem(
                row_id=2,
                section="ОВ1.5",
                type_mark="Клапан  ⌀25  ",
                name="Клапан обратный  оцинков.  ",
                unit="шт",
                quantity=3.0,
                source_sheet="СО-1",
            ),
        ]
        result = normalize_items(items)

        assert len(result) == 2

        # Первая позиция
        assert result[0].section == "В1.2"
        assert result[0].material == "нержавеющая сталь"
        assert result[0].diameter == 50
        assert result[0].unit == "м²"

        # Вторая позиция
        assert result[1].section == "ОВ1.5"
        assert (
            result[1].material == "оцинкованная сталь"
        )  # find_material("оцинков.") → "оцинкованная сталь"
        assert result[1].diameter == 25
        assert result[1].unit == "шт."  # find_unit("шт") → "шт." (каноническая форма)

        # Исходные items не изменены
        assert items[0].section == "  В1.2  "
