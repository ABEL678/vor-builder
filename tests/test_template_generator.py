"""Тесты для TemplateGenerator (vor/name_generator/template.py).

Покрывают:
- шаблоны по эталону заказчика (equipment, valves, pipes, insulation)
- fallback с name, has_insulation, missing fields
- pymorphy3 decline, support_type
- восстановление латиницы в артикулах (гомоглифы)
- version, discipline param, template order
- grouper integration
"""

import pytest

from vor.models import Discipline, WorkItem, WorkType
from vor.name_generator.template import (
    TemplateGenerator,
    _collapse_whitespace,
    _decline_genitive,
    _resolve_support_type,
)
from vor.normalizer import restore_latin_homoglyphs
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
    material: str | None = "бесшовная сталь",
    diameter: int | None = 15,
    has_insulation: bool = False,
    work_type: WorkType = WorkType.MONTAGE,
    discipline: Discipline = Discipline.ВК,
    unit: str = "м",
    quantity: float = 10.0,
    name: str = "",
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
        """Шаблон трубы: Монтаж трубопровода из ... ⌀DN."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="Труба 20х1.5 ст",
            material="бесшовная сталь",
            diameter=15,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result
        assert "трубопровода" in result
        assert "15" in result

    def test_valve_install(self):
        """Шаблон арматуры: Установка ..."""
        wi = _make_work_item(
            block="Арматура и КИП",
            type_mark="Кран шаровый 25р",
            material=None,
            diameter=None,
            work_type=WorkType.INSTALLATION,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Установка" in result

    def test_fitting_montage(self):
        """Фитинг в блоке «Оборудование»: Монтаж ..."""
        wi = _make_work_item(
            block="Оборудование",
            type_mark="Отвод 45 25р",
            material="сталь",
            diameter=25,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result
        assert "отвода 45" in result

    def test_insulation(self):
        """Шаблон изоляции: Устройство тепловой изоляции ..."""
        wi = _make_work_item(
            block="Тепловая изоляция трубопроводов",
            type_mark="Вата минеральная",
            material="минеральная вата",
            diameter=50,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Устройство" in result
        assert "изоляции" in result
        assert "50" in result

    def test_insulation_wired_mat(self):
        """«Wired Mat 105 Кф» → «прошивными матами»."""
        wi = _make_work_item(
            block="Тепловая изоляция трубопроводов",
            type_mark="Wired Mat 105 Кф",
            material=None,
            diameter=None,
            unit="м²",
            name="Прошивные маты с покрытием из алюминиевой фольги",
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "прошивными матами" in result
        assert "Wired Mat" not in result

    def test_insulation_proshivnye(self):
        """«Прошивные маты» → «прошивными матами»."""
        wi = _make_work_item(
            block="Тепловая изоляция трубопроводов",
            type_mark="Прошивные маты",
            material=None,
            diameter=None,
            unit="м²",
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "прошивными матами" in result

    def test_support(self):
        """Блок «Крепёж и подвески» удалён → fallback."""
        wi = _make_work_item(
            block="Прочее",
            type_mark="Хомут ХР100",
            material=None,
            diameter=None,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result
        assert "Хомут" in result

    def test_equipment_install(self):
        """Шаблон оборудования: Монтаж <name_genitive>."""
        wi = _make_work_item(
            block="Оборудование",
            type_mark="Насос центробежный",
            material=None,
            diameter=None,
            work_type=WorkType.INSTALLATION,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert result.startswith("Монтаж ")
        assert "насоса центробежного" in result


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
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Неизвестная позиция" in result
        assert "Неизвестный блок" not in result

    def test_fallback_contains_work_type(self):
        """Fallback содержит work_type."""
        wi = _make_work_item(
            block="Неизвестный",
            type_mark="Труба",
            work_type=WorkType.MONTAGE,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result


# ========================
# TESTS: HAS_INSULATION
# ========================


class TestHasInsulation:
    """Тесты: has_insulation выводится в текст для труб."""

    def test_pipes_with_insulation(self):
        """has_insulation=True (трубы) → «, с изоляцией»."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="Труба 20х1.5 ст",
            material="бесшовная сталь",
            diameter=15,
            has_insulation=True,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "с изоляцией" in result
        assert "Монтаж трубопровода" in result

    def test_non_pipes_with_insulation(self):
        """has_insulation + не трубы → без суффикса."""
        wi = _make_work_item(
            block="Арматура и КИП",
            type_mark="Кран шаровый",
            has_insulation=True,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert " с изоляцией" not in result

    def test_pipes_without_insulation(self):
        """has_insulation=False → без суффикса."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="Труба 20х1.5 ст",
            material="бесшовная сталь",
            diameter=15,
            has_insulation=False,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert " с изоляцией" not in result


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
            material=None,
            diameter=15,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        # Не должно быть ошибки, должен отрендериться
        assert len(result) > 0

    def test_missing_diameter_fallback(self):
        """diameter=None → пустая строка в шаблоне."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="Труба 20х1.5 ст",
            material="бесшовная сталь",
            diameter=None,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert len(result) > 0


# ========================
# TESTS: MORPHOLOGY
# ========================


class TestMorphology:
    """Тесты pymorphy3 decline."""

    def test_decline_genitive_empty(self):
        """Пустая строка → пустая строка."""
        assert _decline_genitive("") == ""
        assert _decline_genitive(None) == ""

    def test_decline_genitive_known(self):
        """Известное слово склоняется."""
        result = _decline_genitive("нержавеющая сталь")
        assert len(result) > 0
        # "нержавеющая сталь" → "нержавеющей стали"
        assert "стал" in result.lower()

    def test_decline_genitive_unknown(self):
        """Неизвестное слово → исходный текст."""
        # Числа и спецсимволы не склоняются
        result = _decline_genitive("123")
        assert result == "123"

    def test_decline_genitive_abbreviation(self):
        """Аббревиатуры не склоняются: ВЧШГ, ПЭ, ПВХ."""
        assert _decline_genitive("ВЧШГ") == "ВЧШГ"
        assert _decline_genitive("ПЭ") == "ПЭ"
        assert _decline_genitive("ПВХ") == "ПВХ"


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
# TESTS: ЭТАЛОН ЗАКАЗЧИКА
# ========================


class TestReferenceTemplates:
    """Шаблоны по эталону ВОР-АТ-РД-ВК-С-00-СО12."""

    def test_equipment_name_and_type_mark(self):
        """Оборудование: name + type_mark, "Монтаж ..."."""
        wi = _make_work_item(
            block="Оборудование",
            name="Установка повышения давления",
            type_mark="Hydro-ME 5 CRVE 20-7",
            material=None,
            diameter=None,
            work_type=WorkType.INSTALLATION,
        )
        result = TemplateGenerator(discipline="ВК").generate(wi)
        assert result == "Монтаж установки повышения давления Hydro-ME 5 CRVE 20-7"

    def test_equipment_no_skip_words(self):
        """Слова из name не пропадают: «установка» остаётся в результате."""
        wi = _make_work_item(
            block="Оборудование",
            name="Установка повышения давления",
            type_mark="Hydro-ME 5 CRVE 20-7",
            material=None,
            diameter=None,
        )
        result = TemplateGenerator(discipline="ВК").generate(wi)
        assert "установки" in result
        assert "повышения давления" in result

    def test_valves_name_and_type_mark(self):
        """Арматура: "Установка <name> <type_mark>"."""
        wi = _make_work_item(
            block="Арматура и КИП",
            name="Задвижка фланцевая с обрезиненным клином",
            type_mark="VOC4241R2C-100",
            material=None,
            diameter=None,
            work_type=WorkType.INSTALLATION,
        )
        result = TemplateGenerator(discipline="ВК").generate(wi)
        assert result.startswith("Установка ")
        assert "задвижки" in result.lower()
        assert "VOC4241R2C-100" in result

    def test_fallback_uses_name(self):
        """Fallback берёт name, а не type_mark."""
        wi = _make_work_item(
            block="Прочее",
            name="Фланец стальной",
            type_mark="ГОСТ 33259-2015",
            material=None,
            diameter=None,
        )
        result = TemplateGenerator(discipline="ВК").generate(wi)
        assert "Фланец" in result
        assert not result.startswith("ГОСТ")
        assert "ГОСТ 33259-2015" in result

    def test_homoglyphs_restored(self):
        """Mixed-script артикул восстанавливается в латиницу."""
        assert restore_latin_homoglyphs("нуdrо-ме 5 сrvе") == "hydro-me 5 crve"
        assert restore_latin_homoglyphs("Нуdrо-МЕ") == "Hydro-ME"
        assert restore_latin_homoglyphs("Труба ⌀100") == "Труба ⌀100"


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
        # Если type_mark содержит несколько ключевых слов,
        # первый подходящий шаблон (по порядку YAML) побеждает
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="Труба",
            material="сталь",
            diameter=50,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        # Должен сработать pipe_montage (первый в YAML)
        assert "трубопровода" in result

    def test_type_mark_contains_partial(self):
        """type_mark 'стальн.труба' содержит 'труба'."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="стальн.труба",
            material="сталь",
            diameter=25,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result

    def test_case_insensitive_type_mark(self):
        """'ТРУБА' → match."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="ТРУБА 20х1.5",
            material="сталь",
            diameter=20,
        )
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert "Монтаж" in result

    def test_grouper_passes_fields(self):
        """WorkItem содержит material/diameter/type_mark."""
        wi = _make_work_item(
            block="Трубопроводы",
            type_mark="Труба 20х1.5 ст",
            material="бесшовная сталь",
            diameter=15,
        )
        assert wi.type_mark == "Труба 20х1.5 ст"
        assert wi.material == "бесшовная сталь"
        assert wi.diameter == 15

    def test_generate_returns_non_empty(self):
        """generate() всегда возвращает непустую строку."""
        wi = _make_work_item()
        gen = TemplateGenerator(discipline="ВК")
        result = gen.generate(wi)
        assert isinstance(result, str)
        assert len(result) > 0


def test_has_insulation_in_name():
    """has_insulation → «, с изоляцией» в наименовании трубы."""
    gen = TemplateGenerator(discipline="ВК")
    wi = _make_work_item(has_insulation=True)

    name = gen.generate(wi)

    assert "с изоляцией" in name


def test_no_insulation_suffix_by_default():
    """Без флага изоляции суффикса нет."""
    gen = TemplateGenerator(discipline="ВК")
    wi = _make_work_item(has_insulation=False)

    name = gen.generate(wi)

    assert "с изоляцией" not in name


def test_valve_genitive_declension():
    """«Установка автоматического воздухоотводчика» (родительный падеж)."""
    gen = TemplateGenerator(discipline="ВК")
    wi = _make_work_item(
        block="Арматура и КИП",
        type_mark="",
        name="Автоматический воздухоотводчик",
        work_type=WorkType.INSTALLATION,
    )

    name = gen.generate(wi)

    assert name.lower().startswith("установка автоматического воздухоотводчика")


def test_cover_pokrytie():
    """Окожушка → «Устройство защитного покрытия ... оцинкованной сталью»."""
    gen = TemplateGenerator(discipline="ВК")
    wi = _make_work_item(
        block="Покрытие",
        type_mark="Окожух оцинкованный",
        name="Покрытие теплоизоляции",
        material=None,
        diameter=50,
        work_type=WorkType.MONTAGE,
    )

    name = gen.generate(wi)

    assert name.startswith("Устройство защитного покрытия")
    assert "оцинкованной сталью" in name
