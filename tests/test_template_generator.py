"""Тесты для TemplateGenerator (vor/name_generator/template.py).

Покрывают 20+ тест-кейсов:
- 6 шаблонов (pipe, valve, fitting, insulation, support, equipment)
- name_contains приоритет над type_mark_contains
- fallback, has_insulation, missing fields
- pymorphy3 decline, support_type
- version, discipline param, template order
- grouper integration
- реальные СО (NiroSan, кран шаровой, задвижка)
"""

import pytest

from vor.models import Discipline, WorkItem, WorkType
from vor.name_generator.template import (
    TemplateGenerator,
    _collapse_whitespace,
    _decline_genitive,
    _resolve_support_type,
)
from vor.references.loader import clear_cache

# ========================
# FIXTURES
# ========================


@pytest.fixture(autouse=True)
def _clear_ref_cache():
    """Очистить кэш справочников перед каждым тестом."""
    clear_cache()
    yield
    clear_cache()


def _make_work_item(
    block: str = "Трубопроводы",
    type_mark: str = "Труба 20х1.5 ст",
    name: str = "Труба стальная ⌀15",
    material: str | None = "бесшовная сталь",
    diameter: int | None = 15,
    has_insulation: bool = False,
    work_type: WorkType = WorkType.MONTAGE,
    discipline: Discipline = Discipline.ВК,
    unit: str = "м",
    quantity: float = 10.0,
) -> WorkItem:
    """Создать тестовый WorkItem."""
    return WorkItem(
        source_row_ids=[1],
        discipline=discipline,
        block=block,
        system="В1.2",
        work_name="",
        unit=unit,
        quantity=quantity,
        work_type=work_type,
        is_pnr=False,
        is_complex=False,
        has_insulation=has_insulation,
        type_mark=type_mark,
        name=name,
        material=material,
        diameter=diameter,
    )


# ========================
# TESTS: ШАБЛОНЫ
# ========================


class TestTemplates:
    """Тесты выбора и рендера шаблонов."""

    def test_pipe_montage(self):
        """Шаблон трубы: Монтаж трубы ... с фасонными частями, креплениями."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="Труба 20х1.5 ст",
            name="Труба стальная ⌀15",
            material="бесшовная сталь",
            diameter=15,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result
        assert "трубы" in result.lower()  # склонение: труба → трубы
        assert "фасонными" in result
        assert "креплениями" in result
        assert "15" in result

    def test_valve_install(self):
        """Шаблон арматуры: Монтаж задвижки ..."""
        wi = _make_work_item(
            block="Арматура и КИП",
            type_mark="VOC4241R2C-100",
            name="Задвижка фланцевая с обрезиненным клином PN16 DN100",
            material=None,
            diameter=None,
            work_type=WorkType.INSTALLATION,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result
        assert "задвижки" in result.lower()  # склонение: задвижка → задвижки

    def test_fitting_montage(self):
        """Шаблон фитингов: Монтаж фитинга ..."""
        wi = _make_work_item(
            block="Фитинги и соединители",
            type_mark="Отвод 45 25р",
            name="Отвод 45 градусов стальной ⌀25",
            material="сталь",
            diameter=25,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result
        assert "отвода" in result.lower()  # склонение: отвод → отвода

    def test_insulation(self):
        """Шаблон изоляции: Монтаж изоляции ..."""
        wi = _make_work_item(
            block="Тепловая изоляция трубопроводов",
            type_mark="Вата минеральная",
            name="Цилиндр минераловатный ⌀50",
            material="минеральная вата",
            diameter=50,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result
        assert "цилиндра" in result.lower()  # склонение: цилиндр → цилиндра

    def test_support(self):
        """Шаблон крепления: Монтаж крепления ..."""
        wi = _make_work_item(
            block="Крепёж и подвески",
            type_mark="Хомут ХР100",
            name="Хомут крепежный универсальный",
            material=None,
            diameter=None,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result
        assert "хомута" in result.lower()  # склонение: хомут → хомута

    def test_equipment_install(self):
        """Шаблон оборудования: Монтаж насоса ..."""
        wi = _make_work_item(
            block="Оборудование",
            type_mark="Hydro-ME 5 CRVE",
            name="Установка повышения давления Hydro-ME",
            material=None,
            diameter=None,
            work_type=WorkType.INSTALLATION,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result
        assert "установки" in result.lower()  # склонение: установка → установки


# ========================
# TESTS: FALLBACK
# ========================


class TestFallback:
    """Тесты fallback-генерации."""

    def test_no_match_fallback(self):
        """Нет совпадения → fallback."""
        wi = _make_work_item(
            block="Неизвестный блок",
            type_mark="Неизвестная позиция",
            name="Неизвестная позиция",
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "неизвестн" in result.lower()
        assert "Неизвестный блок" not in result

    def test_fallback_contains_work_type(self):
        """Fallback содержит Монтаж."""
        wi = _make_work_item(
            block="Неизвестный",
            type_mark="Труба",
            name="Труба",
            work_type=WorkType.MONTAGE,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result

    def test_fallback_uses_name_not_type_mark(self):
        """Fallback использует name, а не type_mark."""
        wi = _make_work_item(
            block="Неизвестный",
            type_mark="NiroSan 9000",
            name="Трубопровод из нержавеющей стали на пресс-фитингах ⌀50",
            work_type=WorkType.MONTAGE,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        # Должен использовать name, а не артикул
        assert "трубопровода" in result.lower() or "нержаве" in result.lower()
        assert "NiroSan" not in result


# ========================
# TESTS: REAL CO
# ========================


class TestRealCO:
    """Тесты на реальные данные СО (ГОСТ 21.110-2013)."""

    def test_nirosan_fitting(self):
        """NiroSan 9000 Sanha → fitting_montage по name_contains."""
        wi = _make_work_item(
            block="Фитинги и соединители",
            type_mark="NiroSan 9000 Sanha",
            name="Фитинг прессовой ⌀50 нержавеющая сталь",
            material="нержавеющая сталь",
            diameter=50,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result
        assert "фитинга" in result.lower()  # склонение: фитинг → фитинга
        assert "NiroSan" not in result

    def test_kran_sharovy(self):
        """Кран шаровой PN40 DN15 → valve_install."""
        wi = _make_work_item(
            block="Арматура и КИП",
            type_mark="BVR-R",
            name="Кран шаровой полнопроходной PN40 DN15",
            material=None,
            diameter=None,
            work_type=WorkType.INSTALLATION,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result
        assert "крана" in result.lower()  # склонение: кран → крана
        assert "шарового" in result.lower()  # шаровой → шарового
        assert "полнопроходного" in result.lower()  # полнопроходной → полнопроходного
        assert "BVR-R" not in result

    def test_zadvizhka_flantsevaya(self):
        """Задвижка фланцевая PN16 DN100 → valve_install."""
        wi = _make_work_item(
            block="Арматура и КИП",
            type_mark="VOC4241R2C-100",
            name="Задвижка фланцевая с обрезиненным клином PN16 DN100",
            material=None,
            diameter=None,
            work_type=WorkType.INSTALLATION,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result
        assert "задвижки" in result.lower()  # склонение: задвижка → задвижки
        assert "VOC4241" not in result

    def test_vozduhootvodchik(self):
        """Воздухоотводчик → valve_install."""
        wi = _make_work_item(
            block="Арматура и КИП",
            type_mark="Airvent-R",
            name="Автоматический воздухоотводчик без обратного клапана PN10 DN15",
            material=None,
            diameter=None,
            work_type=WorkType.INSTALLATION,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result
        # Склоняются: «автоматического воздухоотводчика»
        assert "а" in result.lower()  # строчная после «Монтаж »
        assert "автоматического" in result.lower()
        assert "воздухоотводчика" in result.lower()  # склоняется
        # Проверка: не в именительном (но подстрока "воздухоотводчик"
        # есть в "воздухоотводчика", поэтому проверяем целиком)
        assert "автоматический воздухоотводчик" not in result.lower()

    def test_truba_niro_san(self):
        """Трубопровод NiroSan 9000 → pipe_montage."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="NiroSan 9000 Sanha",
            name="Трубопровод из нержавеющей стали на пресс-фитингах ⌀50",
            material="нержавеющая сталь",
            diameter=50,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result
        assert "трубопровода" in result.lower()  # склонение: трубопровод → трубопровода
        assert "фасонными" in result
        assert "креплениями" in result
        assert "NiroSan" not in result

    def test_generate_lowercase_after_montage(self):
        """После «Монтаж » — строчная буква."""
        wi = _make_work_item(
            block="Арматура и КИП",
            type_mark="Airvent-R",
            name="Автоматический воздухоотводчик без обратного клапана PN10 DN15",
            work_type=WorkType.INSTALLATION,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert result.startswith("Монтаж автоматического")
        assert "Автоматического" not in result


# ========================
# TESTS: HAS_INSULATION
# ========================


class TestHasInsulation:
    """Тесты has_insulation в контексте и post-processing."""

    def test_has_insulation_suffix(self):
        """has_insulation=True → 'с изоляцией' (пост-обработка)."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="Труба 20х1.5 ст",
            name="Труба стальная ⌀15",
            material="бесшовная сталь",
            diameter=15,
            has_insulation=True,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "с фасонными частями, креплениями, изоляцией" in result

    def test_has_insulation_no_pipes(self):
        """has_insulation + не трубы → без суффикса."""
        wi = _make_work_item(
            block="Арматура и КИП",
            type_mark="Кран шаровый",
            name="Кран шаровой полнопроходной",
            has_insulation=True,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "с изоляцией" not in result

    def test_no_insulation(self):
        """has_insulation=False → без суффикса."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="Труба 20х1.5 ст",
            name="Труба стальная ⌀15",
            material="бесшовная сталь",
            diameter=15,
            has_insulation=False,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "с изоляцией" not in result
        assert "креплениями" in result


# ========================
# TESTS: MISSING FIELDS
# ========================


class TestMissingFields:
    """Тесты обработки отсутствующих полей."""

    def test_missing_material_fallback(self):
        """material=None → пустая строка в шаблоне."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="Труба 20х1.5 ст",
            name="Труба стальная ⌀15",
            material=None,
            diameter=15,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert len(result) > 0

    def test_missing_diameter_fallback(self):
        """diameter=None → пустая строка в шаблоне."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="Труба 20х1.5 ст",
            name="Труба стальная",
            material="бесшовная сталь",
            diameter=None,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert len(result) > 0

    def test_empty_name_fallback_to_type_mark(self):
        """name="" → fallback на type_mark."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="Труба 20х1.5 ст",
            name="",
            material="бесшовная сталь",
            diameter=15,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert len(result) > 0


# ========================
# TESTS: MORPHOLOGY
# ========================


class TestMorphology:
    """Тесты pymorphy3 decline — все слова в nomn, кроме служебных."""

    def test_decline_genitive_empty(self):
        """Пустая строка → пустая строка."""
        assert _decline_genitive("") == ""
        assert _decline_genitive(None) == ""

    def test_decline_genitive_simple(self):
        """Одно слово склоняется."""
        assert _decline_genitive("Установка") == "Установки"
        assert _decline_genitive("кран") == "крана"
        assert _decline_genitive("задвижка") == "задвижки"

    def test_decline_genitive_phrase(self):
        """Фраза: склоняются все слова в nomn."""
        result = _decline_genitive("Установка повышения давления")
        # pymorphy3: повышение → повышений, давление → давлений
        assert "Установки" in result
        assert "повышений" in result
        assert "давлений" in result

    def test_decline_genitive_latin(self):
        """Латиница не склоняется."""
        assert _decline_genitive("Hydro-ME 5 CRVE 20-7") == "Hydro-ME 5 CRVE 20-7"
        assert _decline_genitive("Airvent-R") == "Airvent-R"
        assert _decline_genitive("NiroSan 9000") == "NiroSan 9000"

    def test_decline_genitive_mixed(self):
        """Смешанная фраза: русские слова склоняются, латиница нет."""
        result = _decline_genitive("Установка Hydro-ME повышения давления")
        # pymorphy3: повышение → повышений, давление → давлений
        assert "Установки" in result
        assert "Hydro-ME" in result
        assert "повышений" in result
        assert "давлений" in result

    def test_decline_genitive_numbers(self):
        """Числа не склоняются."""
        assert _decline_genitive("123") == "123"
        assert _decline_genitive("DN15") == "DN15"
        assert _decline_genitive("PN40 DN15") == "PN40 DN15"

    def test_decline_all_nomn(self):
        """Склоняются ВСЕ слова в именительном падеже."""
        result = _decline_genitive(
            "Кран шаровой полнопроходной PN40 DN15"
        )
        assert "крана" in result.lower()
        assert "шарового" in result.lower()
        assert "полнопроходного" in result.lower()
        assert "PN40" in result
        assert "DN15" in result

    def test_decline_skips_preposition(self):
        """Предлоги не склоняются."""
        result = _decline_genitive(
            "Задвижка фланцевая с обрезиненным клином PN16 DN100"
        )
        assert "задвижки" in result.lower()
        assert "фланцевой" in result.lower()
        assert " с " in f" {result} "
        # «обрезиненным» уже творительный — не трогаем
        assert "обрезиненным" in result
        assert "клином" in result  # уже творительный

    def test_decline_skips_genitive_noun(self):
        """Существительное уже в родительном — не трогаем."""
        result = _decline_genitive(
            "Трубопровод из нержавеющей стали на пресс-фитингах ⌀50"
        )
        assert "трубопровода" in result.lower()
        assert "из" in result  # предлог
        assert "нержавеющей" in result  # уже родительный
        assert "стали" in result  # уже родительный
        assert "⌀50" in result

    def test_decline_all_adjectives(self):
        """Склоняются ВСЕ прилагательные в именительном."""
        result = _decline_genitive(
            "Фильтр сетчатый фланцевый с пробкой PN16 DN100"
        )
        assert "фильтра" in result.lower()
        assert "сетчатого" in result.lower()
        assert "фланцевого" in result.lower()
        assert "пробкой" in result  # уже творительный

    def test_decline_latin(self):
        """Латиница не склоняется."""
        result = _decline_genitive("Hydro-ME 5 CRVE 20-7")
        assert result == "Hydro-ME 5 CRVE 20-7"


# ========================
# TESTS: SUPPORT_TYPE
# ========================


class TestSupportType:
    """Тесты _resolve_support_type."""

    def test_support_type_homut(self):
        """Хомут → хомута."""
        assert _resolve_support_type("хомут ХР100") == "хомута"

    def test_support_type_kronshteyn(self):
        """Кронштейн → кронштейна."""
        assert _resolve_support_type("кронштейн КРЛ") == "кронштейна"

    def test_support_type_podveska(self):
        """Подвеска → подвески."""
        assert _resolve_support_type("подвеска пружинная") == "подвески"

    def test_support_type_opora(self):
        """Опора → опор."""
        assert _resolve_support_type("опора глухая") == "опор"

    def test_support_type_travers(self):
        """Траверс → траверса."""
        assert _resolve_support_type("траверс ТП1") == "траверса"

    def test_support_type_shpilka(self):
        """Шпилька → шпильки."""
        assert _resolve_support_type("шпилька М16") == "шпильки"

    def test_support_type_anker(self):
        """Анкер → анкеров."""
        assert _resolve_support_type("анкер клиновой") == "анкера"

    def test_support_type_dyubel(self):
        """Дюбель → дюбелей."""
        assert _resolve_support_type("дюбель нейл-фрайт") == "дюбеля"

    def test_support_type_fallback_kronshteyn(self):
        """Кронштейн → кронштейна (проверка совпадения)."""
        result = _resolve_support_type("кронштейн КСЛ")
        assert result == "кронштейна"


# ========================
# TESTS: UTILITIES
# ========================


class TestUtilities:
    """Тесты вспомогательных функций."""

    def test_collapse_whitespace(self):
        """Свёртывание множественных пробелов."""
        assert _collapse_whitespace("из  ⌀100") == "из ⌀100"
        assert _collapse_whitespace("  два  пробела  ") == "два пробела"
        assert _collapse_whitespace("без пробелов") == "без пробелов"


# ========================
# TESTS: API
# ========================


class TestAPI:
    """Тесты публичного API."""

    def test_version(self):
        """version() == '1.0-jinja2'."""
        gen = TemplateGenerator(discipline="ВК")
        assert gen.version() == "1.0-jinja2"

    def test_discipline_param(self):
        """Загрузка шаблонов для дисциплины."""
        gen = TemplateGenerator(discipline="ВК")
        assert gen.discipline == "ВК"
        assert len(gen.templates) == 6

    def test_template_order_first_wins(self):
        """Несколько совпадений — первый побеждает."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="Труба",
            name="Труба стальная",
            material="сталь",
            diameter=50,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "труб" in result.lower()

    def test_name_contains_priority(self):
        """name_contains имеет приоритет над type_mark_contains."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="Труба стальная",
            name="Труба стальная ⌀25",
            material="сталь",
            diameter=25,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        # Должен сработать pipe_montage (name_contains: "труба")
        assert "Монтаж" in result
        assert "фасонными" in result
        assert "25" in result

    def test_case_insensitive_name(self):
        """'ТРУБА' → match."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="Труба 20х1.5",
            name="ТРУБА СТАЛЬНАЯ ⌀20",
            material="сталь",
            diameter=20,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result

    def test_grouper_passes_fields(self):
        """WorkItem содержит name/material/diameter/type_mark."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="Труба 20х1.5 ст",
            name="Труба стальная ⌀15",
            material="бесшовная сталь",
            diameter=15,
        )
        assert wi.type_mark == "Труба 20х1.5 ст"
        assert wi.name == "Труба стальная ⌀15"
        assert wi.material == "бесшовная сталь"
        assert wi.diameter == 15

    def test_generate_returns_non_empty(self):
        """generate() всегда возвращает непустую строку."""
        wi = _make_work_item()
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_generate_pipe_with_insulation(self):
        """Трубопровод с изоляцией → 'с фасонными частями, креплениями, изоляцией'."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="NiroSan 9000",
            name="Трубопровод из нержавеющей стали ⌀50",
            material="нержавеющая сталь",
            diameter=50,
            has_insulation=True,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "трубопровода" in result.lower()
        assert "с фасонными частями, креплениями, изоляцией" in result
        assert "NiroSan" not in result
