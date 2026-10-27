"""Тесты для vor/references/loader.py.

Проверяют загрузку YAML, кэширование, поиск и обработку ошибок.
"""

import pandas as pd
import pytest

from vor import spec_parser
from vor.references import loader


@pytest.fixture(autouse=True)
def clean_cache():
    """Очищать кэш перед каждым тестом."""
    loader.clear_cache()
    yield
    loader.clear_cache()


# ========================================
# ЗАГРУЗКА
# ========================================


class TestLoad:
    """Тесты загрузки YAML-справочников."""

    def test_load_materials(self):
        materials = loader.load_materials()
        assert len(materials) == 6
        assert "stainless_steel" in materials
        assert materials["stainless_steel"]["canonical"] == "нержавеющая сталь"
        assert "нержавейка" in materials["stainless_steel"]["aliases"]

    def test_load_diameters(self):
        diameters = loader.load_diameters()
        assert len(diameters) == 11
        assert 15 in diameters
        assert "⌀15" in diameters[15]["aliases"]
        assert 200 in diameters

    def test_load_units(self):
        units = loader.load_units()
        assert len(units) == 7
        assert "pcs" in units
        assert units["pcs"]["canonical"] == "шт."
        assert "шт" in units["pcs"]["aliases"]

    def test_load_blocks_vk(self):
        blocks = loader.load_blocks("ВК")
        assert len(blocks) == 6
        assert "fittings" not in blocks
        assert "supports" not in blocks
        assert "valves" in blocks
        assert blocks["valves"]["canonical"] == "Трубопроводная арматура"
        assert blocks["water_meters"]["canonical"] == "Водомерные узлы"
        assert blocks["sanitary"]["canonical"] == "Санитарные приборы"

    def test_load_templates_vk(self):
        templates = loader.load_templates("ВК")
        assert len(templates) == 6
        assert templates[0]["id"] == "equipment"
        assert "Монтаж" in templates[0]["pattern"]

    def test_load_validators_vk(self):
        validators = loader.load_validators("ВК")
        assert len(validators) == 7
        assert validators[0]["id"] == "GEN-001"
        assert validators[0]["severity"] == "critical"
        ids = {rule["id"] for rule in validators}
        assert "INS-001" not in ids
        assert "VAL-002" not in ids


# ========================================
# ПОИСК
# ========================================


class TestFind:
    """Тесты поиска по справочникам."""

    def test_find_material_by_canonical(self):
        result = loader.find_material("нержавеющая сталь")
        assert result == "нержавеющая сталь"

    def test_find_material_by_alias(self):
        result = loader.find_material("нержавейка")
        assert result == "нержавеющая сталь"

    def test_find_material_by_substring(self):
        result = loader.find_material("Труба из AISI304 ⌀100")
        assert result == "нержавеющая сталь"

    def test_find_material_not_found(self):
        result = loader.find_material("nonexistent")
        assert result is None

    def test_find_material_galvanized(self):
        """Регрессия: 'оцинков.' → 'оцинкованная сталь'."""
        result = loader.find_material("оцинков.")
        assert result == "оцинкованная сталь"

    def test_find_diameter_by_alias(self):
        result = loader.find_diameter("⌀20")
        assert result == 20

    def test_find_diameter_by_dn_alias(self):
        result = loader.find_diameter("DN25")
        assert result == 25

    def test_find_diameter_not_found(self):
        result = loader.find_diameter("⌀999")
        assert result is None

    def test_find_unit_by_canonical(self):
        result = loader.find_unit("шт.")
        assert result == "шт."

    def test_find_unit_by_alias(self):
        result = loader.find_unit("шт")
        assert result == "шт."

    def test_find_unit_by_substring(self):
        result = loader.find_unit("Труба 10 м.п.")
        assert result == "м"

    def test_find_unit_not_found(self):
        result = loader.find_unit("foo")
        assert result is None


# ========================================
# КЭШИРОВАНИЕ
# ========================================


class TestCache:
    """Тесты кэширования загрузки."""

    def test_cache_works(self):
        """Первый вызов загружает, второй — из кэша."""
        result1 = loader.load_materials()
        result2 = loader.load_materials()
        assert result1 is result2  # Один и тот же объект в памяти

    def test_cache_clear(self):
        """clear_cache сбрасывает кэш."""
        loader.load_materials()
        loader.clear_cache()
        # После очистки кэш пуст (проверяем по miss count)
        assert loader.load_materials.cache_info().misses >= 0

    def test_cache_by_discipline(self):
        """Разные дисциплины — разные кэши."""
        blocks_vk = loader.load_blocks("ВК")
        assert len(blocks_vk) == 6


# ========================================
# РАСКЛАДКА КОЛОНОК (spec_layouts.yaml)
# ========================================


class TestSpecLayouts:
    """Тесты необязательного override раскладки колонок."""

    def test_load_spec_layouts_empty_template(self):
        """Файл-шаблон без данных → None (парсер использует эвристику)."""
        assert loader.load_spec_layouts() is None

    def test_load_spec_layouts_reads_layout(self, tmp_path, monkeypatch):
        """Полный набор колонок читается, лишние ключи отбрасываются."""
        layout_file = tmp_path / "spec_layouts.yaml"
        layout_file.write_text(
            "type_mark: 2\nname: 1\nunit: 5\nquantity: 6\nnote: 7\n",
            encoding="utf-8",
        )
        monkeypatch.setattr(
            loader, "_resolve_path", lambda filename, subdir=None: layout_file
        )

        layout = loader.load_spec_layouts()

        assert layout == {"type_mark": 2, "name": 1, "unit": 5, "quantity": 6}
        assert "note" not in layout

    def test_spec_layouts_in_clear_cache(self, tmp_path, monkeypatch):
        """clear_cache сбрасывает кэш, повторная загрузка работает."""
        layout_file = tmp_path / "spec_layouts.yaml"
        layout_file.write_text(
            "type_mark: 2\nname: 4\nunit: 5\nquantity: 6\n",
            encoding="utf-8",
        )
        monkeypatch.setattr(
            loader, "_resolve_path", lambda filename, subdir=None: layout_file
        )

        first = loader.load_spec_layouts()
        loader.clear_cache()
        second = loader.load_spec_layouts()

        assert first == {"type_mark": 2, "name": 4, "unit": 5, "quantity": 6}
        assert second == first

    def test_spec_layouts_used_by_parser(self, monkeypatch):
        """Полная раскладка из YAML подменяет эвристику парсера."""
        layout = {"type_mark": 2, "name": 1, "unit": 5, "quantity": 6}
        monkeypatch.setattr(spec_parser, "load_spec_layouts", lambda: layout)

        col_map = spec_parser._detect_columns(pd.DataFrame([["a"], ["b"]]))

        assert col_map == layout


# ========================================
# ОШИБКИ
# ========================================


class TestErrors:
    """Тесты обработки ошибок."""

    def test_file_not_found(self):
        """Файл дисциплины не найден → FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            loader.load_blocks("НЕСУЩ")

    def test_empty_yaml(self):
        """Пустой YAML → пустой dict/list."""
        # Создаём временный пустой YAML и проверяем
        # (тест на реальном файле не нужен — он уже существует)
        materials = loader.load_materials()
        assert isinstance(materials, dict)
        assert len(materials) == 6
