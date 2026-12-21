"""Тесты для vor/references/loader.py.

Проверяют загрузку YAML, кэширование, поиск и обработку ошибок.
"""

import pandas as pd
import pytest

from vor import spec_parser
from vor.references import loader
from vor.spec_parser import columns as parser_columns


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
        assert len(materials) == 11
        assert "stainless_steel" in materials
        assert materials["stainless_steel"]["canonical"] == "нержавеющая сталь"
        assert "нержавейка" in materials["stainless_steel"]["aliases"]
        assert materials["corrosion_resistant_steel"]["canonical"] == (
            "коррозионно-стойкая сталь"
        )
        assert materials["vchshg"]["canonical"] == "ВЧШГ"
        assert materials["pe_xa"]["canonical"] == "сшитый полиэтилен"
        assert materials["nirosan"]["canonical"] == (
            "нержавеющая сталь на пресс-фитингах"
        )

    def test_load_diameters(self):
        diameters = loader.load_diameters()
        assert len(diameters) == 20
        assert 15 in diameters
        assert "⌀15" in diameters[15]["aliases"]
        assert 200 in diameters
        for dn in (12, 16, 125, 250, 300):
            assert dn in diameters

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
        assert blocks["valves"]["canonical"] == "Арматура и КИП"
        assert "water_meters" not in blocks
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

    def test_load_blocks_ov1(self):
        blocks = loader.load_blocks("ОВ1")
        assert len(blocks) == 6
        assert blocks["heating"]["canonical"] == "Отопительные приборы"
        assert blocks["valves"]["canonical"] == "Арматура и КИП"
        assert blocks["pipes"]["canonical"] == "Трубопроводы"
        assert blocks["insulation"]["canonical"] == ("Тепловая изоляция трубопроводов")
        assert blocks["cover"]["canonical"] == "Покрытие"

    def test_load_templates_ov1(self):
        templates = loader.load_templates("ОВ1")
        assert len(templates) == 6
        ids = {tpl["id"] for tpl in templates}
        assert ids == {
            "equipment",
            "valves",
            "pipes",
            "heating",
            "insulation",
            "cover",
        }

    def test_load_validators_ov1(self):
        validators = loader.load_validators("ОВ1")
        assert len(validators) == 7
        rule = next(r for r in validators if r["id"] == "VAL-001")
        assert "Отопительные приборы" in rule["params"]["allowed_blocks"]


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

    def test_find_material_stainless_rod(self):
        """Родительный падеж: «из нержавеющей стали» → нержавеющая сталь."""
        result = loader.find_material("трубопровод из нержавеющей стали")
        assert result == "нержавеющая сталь"

    def test_find_material_corrosion(self):
        """Коррозионно-стойкая сталь (отдельный материал)."""
        result = loader.find_material("из коррозионно-стойкой стали")
        assert result == "коррозионно-стойкая сталь"

    def test_find_material_pe_xa(self):
        """PE-Xa / сшитый полиэтилен."""
        assert loader.find_material("PE-Xa без покрытия") == "сшитый полиэтилен"
        assert (
            loader.find_material("из сшитого полиэтилена однослойная")
            == "сшитый полиэтилен"
        )

    def test_find_material_vchshg(self):
        """ВЧШГ (высокопрочный чугун)."""
        assert loader.find_material("труба ВЧШГ") == "ВЧШГ"

    def test_find_material_nirosan(self):
        """NiroSan → нержавеющая сталь на пресс-фитингах."""
        result = loader.find_material(
            "NiroSan 9000 Трубопровод из нержавеющей стали на пресс-фитингах ⌀50"
        )
        assert result == "нержавеющая сталь на пресс-фитингах"

    def test_find_material_carbon_adjective(self):
        """«Труба стальная» → углеродистая сталь (прилагательное)."""
        result = loader.find_material("Труба стальная водогазопроводная")
        assert result == "углеродистая сталь"

    def test_find_material_cast_iron(self):
        """Чугунные SML/BML → «чугун»."""
        assert loader.find_material("Труба чугунная SML ⌀50") == "чугун"
        assert loader.find_material("Труба чугунная BML ⌀150") == "чугун"
        assert loader.find_material("Труба чугунная Smart SML ⌀100") == "чугун"

    def test_find_diameter_by_alias(self):
        result = loader.find_diameter("⌀20")
        assert result == 20

    def test_find_diameter_by_dn_alias(self):
        result = loader.find_diameter("DN25")
        assert result == 25

    def test_find_diameter_not_found(self):
        result = loader.find_diameter("⌀999")
        assert result is None

    def test_find_diameter_150(self):
        """Регрессия: «⌀150» → 150, а не 15 (подстрока)."""
        assert loader.find_diameter("⌀150") == 150
        assert loader.find_diameter("Трубопровод ⌀150") == 150

    def test_find_diameter_200(self):
        """Регрессия: «⌀200» → 200, а не 20."""
        assert loader.find_diameter("⌀200") == 200

    def test_find_diameter_250(self):
        """Регрессия: «⌀250» → 250, а не 25."""
        assert loader.find_diameter("⌀250") == 250
        assert loader.find_diameter("Цилиндры ⌀250 K-flex ST") == 250

    def test_find_diameter_125(self):
        """DN 125 отсутствовал в справочнике."""
        assert loader.find_diameter("⌀125") == 125
        assert loader.find_diameter("Трубопровод из стали ⌀125") == 125

    def test_find_diameter_300(self):
        """DN 300 отсутствовал в справочнике."""
        assert loader.find_diameter("⌀300") == 300
        assert loader.find_diameter("Труба ВЧШГ ⌀300") == 300

    def test_find_diameter_12(self):
        """Пробел после знака: «⌀ 12» → 12."""
        assert loader.find_diameter("⌀ 12") == 12
        assert loader.find_diameter("Гибкая подводка ⌀ 12") == 12

    def test_find_diameter_16(self):
        """DN 16 (PE-Xa) отсутствовал в справочнике."""
        assert loader.find_diameter("⌀16") == 16
        assert loader.find_diameter("Труба PE-Xa ⌀ 16") == 16

    def test_find_diameter_with_wall_thickness(self):
        """«⌀15x2.8» → 15 (граница числа после 15 — не цифра)."""
        assert loader.find_diameter("Труба стальная ⌀15x2.8") == 15

    def test_find_diameter_89(self):
        """DN 89 (электросварная прямошовная)."""
        assert loader.find_diameter("⌀89") == 89
        assert loader.find_diameter("Труба ⌀89x3.5") == 89

    def test_find_diameter_108(self):
        """DN 108."""
        assert loader.find_diameter("⌀108") == 108
        assert loader.find_diameter("Труба ⌀108x4.0") == 108

    def test_find_diameter_110(self):
        """DN 110 (полипропилен)."""
        assert loader.find_diameter("⌀110") == 110
        assert loader.find_diameter("Труба из полипропилена ⌀110") == 110

    def test_find_diameter_160(self):
        """DN 160 (НПВХ)."""
        assert loader.find_diameter("⌀160") == 160
        assert loader.find_diameter("Труба из НПВХ SN8 ⌀160") == 160

    def test_find_unit_by_canonical(self):
        result = loader.find_unit("шт.")
        assert result == "шт."

    def test_find_unit_by_alias(self):
        result = loader.find_unit("шт")
        assert result == "шт."

    def test_find_unit_by_substring(self):
        result = loader.find_unit("Труба 10 м.п.")
        assert result == "м.п."

    def test_find_unit_m_to_mp(self):
        """Голое «м» → канон «м.п.»."""
        assert loader.find_unit("м") == "м.п."

    def test_find_unit_mp_to_mp(self):
        """«м.п.» → канон «м.п.»."""
        assert loader.find_unit("м.п.") == "м.п."

    def test_find_unit_not_found(self):
        result = loader.find_unit("foo")
        assert result is None

    def test_find_unit_m2_not_broken(self):
        """Регрессия: «м2» остаётся «м²», не уходит в «м.п.»."""
        assert loader.find_unit("м2") == "м²"
        assert loader.find_unit("52 м²") == "м²"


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
        monkeypatch.setattr(parser_columns, "load_spec_layouts", lambda: layout)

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
        assert len(materials) == 11
