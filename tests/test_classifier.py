"""Тесты для классификатора (classifier.py).

Проверяют определение блока для позиций SpecItem:
- 5 блоков ВК (insulation, pipes, valves, sanitary, equipment).
- Неклассифицированные позиции.
- Пустой список.
- Регистронезависимость.
- Порядок YAML (первый совпавший побеждает).
- Сохранение исходных полей.
"""

import pytest

from vor.classifier import classify_items
from vor.exceptions import ClassificationError
from vor.models import SpecItem
from vor.references.loader import clear_cache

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
def sample_items():
    """Набор позиций для тестирования всех блоков."""
    return [
        SpecItem(
            row_id=1,
            section="В1.2",
            code="ТРУ-001",
            type_mark="труба стальная",
            name="Труба трубопроводная",
            unit="м.п.",
            quantity=10.0,
            source_sheet="Лист 1",
        ),
        SpecItem(
            row_id=2,
            section="В1.2",
            code="ФТ-001",
            type_mark="отвод 45",
            name="Отвод стальной",
            unit="шт.",
            quantity=20.0,
            source_sheet="Лист 1",
        ),
        SpecItem(
            row_id=3,
            section="В1.3",
            code="КР-001",
            type_mark="кран шаровой",
            name="Кран шаровой DN50",
            unit="шт.",
            quantity=5.0,
            source_sheet="Лист 1",
        ),
        SpecItem(
            row_id=4,
            section="В1.2",
            code="ИЗ-001",
            type_mark="изоляция минвата",
            name="Скорлупа теплоизоляционная",
            unit="м.п.",
            quantity=10.0,
            source_sheet="Лист 1",
        ),
        SpecItem(
            row_id=5,
            section="В1.3",
            code="ХМ-001",
            type_mark="хомут опорный",
            name="Хомут крепления",
            unit="шт.",
            quantity=40.0,
            source_sheet="Лист 1",
        ),
        SpecItem(
            row_id=6,
            section="В1.2",
            code="НС-001",
            type_mark="насос",
            name="Насос центробежный",
            unit="шт.",
            quantity=2.0,
            source_sheet="Лист 1",
        ),
        SpecItem(
            row_id=7,
            section="В1.4",
            code="???-001",
            type_mark="неизвестный тип",
            name="Какая-то позиция",
            unit="шт.",
            quantity=1.0,
            source_sheet="Лист 1",
        ),
    ]


# ========================
# ТЕСТЫ БЛОКОВ
# ========================


def test_classify_pipes(sample_items):
    """Позиция с type_mark='труба стальная' → блок 'Трубопроводы'."""
    items = classify_items(sample_items, "ВК")
    assert items[0].block == "Трубопроводы"


def test_classify_valves(sample_items):
    """Позиция с type_mark='кран шаровой' → 'Арматура и КИП'."""
    items = classify_items(sample_items, "ВК")
    assert items[2].block == "Арматура и КИП"


def test_classify_fittings():
    """Фасонное изделие (отвод) → «Трубопроводы», не арматура."""
    item = SpecItem(
        row_id=1,
        section="В1.2",
        code="ФТ-001",
        type_mark="отвод 45",
        name="Отвод стальной",
        unit="шт.",
        quantity=20.0,
        source_sheet="Лист 1",
    )
    items = classify_items([item], "ВК")
    assert items[0].block == "Трубопроводы"


def test_classify_insulation(sample_items):
    """Позиция с type_mark='изоляция минвата' → 'Тепловая изоляция трубопроводов'."""
    items = classify_items(sample_items, "ВК")
    assert items[3].block == "Тепловая изоляция трубопроводов"


def test_classify_supports(sample_items):
    """Блок «Крепёж и подвески» удалён → хомут не классифицируется."""
    items = classify_items(sample_items, "ВК")
    assert items[4].block is None


def test_classify_equipment(sample_items):
    """Позиция с type_mark='насос' → блок 'Оборудование'."""
    items = classify_items(sample_items, "ВК")
    assert items[5].block == "Оборудование"


# ========================
# НЕКЛАССИФИЦИРОВАННЫЕ
# ========================


def test_classify_unknown(sample_items, caplog):
    """Позиция без совпадений → block=None, warning в лог."""
    items = classify_items(sample_items, "ВК")
    assert items[6].block is None


def test_classify_empty_items():
    """Пустой список → пустой список."""
    result = classify_items([], "ВК")
    assert result == []


# ========================
# SECTION
# ========================


def test_classify_section_preserved(sample_items):
    """Поле section не меняется при классификации."""
    items = classify_items(sample_items, "ВК")
    for item in items:
        assert item.section in ("В1.2", "В1.3", "В1.4")


# ========================
# РЕГИСТРОНЕЗАВИСИМОСТЬ
# ========================


def test_classify_case_insensitive():
    """'ТРУБА' и 'труба' дают одинаковый результат."""
    items_upper = SpecItem(
        row_id=1,
        section="В1.2",
        code="ТРУ-001",
        type_mark="ТРУБА СТАЛЬНАЯ",
        name="Труба",
        unit="м.п.",
        quantity=10.0,
        source_sheet="Лист 1",
    )
    items_lower = SpecItem(
        row_id=2,
        section="В1.2",
        code="ТРУ-002",
        type_mark="труба стальная",
        name="труба",
        unit="м.п.",
        quantity=10.0,
        source_sheet="Лист 1",
    )
    result = classify_items([items_upper, items_lower], "ВК")
    assert result[0].block == result[1].block == "Трубопроводы"


# ========================
# ПОРЯДОК YAML
# ========================


def test_classify_first_match_wins():
    """Первый совпавший по порядку YAML побеждает."""
    # type_mark='труба' должен совпасть с pipes (первый блок),
    # а не с equipment (если бы там был паттерн 'труба')
    item = SpecItem(
        row_id=1,
        section="В1.2",
        code="ТРУ-001",
        type_mark="труба",
        name="Труба",
        unit="м.п.",
        quantity=10.0,
        source_sheet="Лист 1",
    )
    result = classify_items([item], "ВК")
    # Труба → pipes (первый блок в YAML)
    assert result[0].block == "Трубопроводы"


# ========================
# ПАТТЕРНЫ ВК (2.11k)
# ========================


def _make_item(row_id: int, type_mark: str, name: str) -> SpecItem:
    """Позиция спецификации для проверки классификации."""
    return SpecItem(
        row_id=row_id,
        section="В1",
        code="",
        type_mark=type_mark,
        name=name,
        unit="м",
        quantity=1.0,
        source_sheet="Лист 1",
    )


def test_rwl_to_insulation():
    """RWL/минераловатные цилиндры → «Тепловая изоляция трубопроводов», не трубы."""
    items = [
        _make_item(
            1,
            "RWL 80 Кф1",
            "Цилиндры минераловатные кашированные толщиной 20 mm "
            "для трубопровода ⌀20",
        ),
        _make_item(
            2,
            "RWL 100",
            "Цилиндры минераловатные толщиной 25 mm для трубопровода ⌀65",
        ),
    ]

    result = classify_items(items, "ВК")

    assert result[0].block == "Тепловая изоляция трубопроводов"
    assert result[1].block == "Тепловая изоляция трубопроводов"


def test_mineral_cylinders():
    """«Цилиндры минераловатные» без марки → «Тепловая изоляция трубопроводов»."""
    items = [
        _make_item(
            1,
            "Цилиндры минераловатные",
            "Цилиндры минераловатные кашированные толщиной 20 mm",
        )
    ]

    result = classify_items(items, "ВК")

    assert result[0].block == "Тепловая изоляция трубопроводов"


def test_pipe_for_pipeline_not_misclassified():
    """«Трубопровод из …» остаётся «Трубопроводы»."""
    items = [
        _make_item(
            1,
            "ГОСТ 9940-81",
            "Трубопровод из коррозионно-стойкой стали ⌀100",
        )
    ]

    result = classify_items(items, "ВК")

    assert result[0].block == "Трубопроводы"


def test_flange_to_valves():
    """Фланец → «Арматура и КИП» (не «Оборудование»)."""
    items = [
        _make_item(
            1,
            "ГОСТ 33259-2015",
            "Фланец стальной плоский приварной тип 01 PN16 DN100",
        )
    ]

    result = classify_items(items, "ВК")

    assert result[0].block == "Арматура и КИП"


def test_otvod_to_pipes():
    """Отвод → «Трубопроводы» (не арматура), с пробелом после «отвод»."""
    items = [
        _make_item(
            1,
            "ГОСТ 17375-2001*",
            "Отвод 90° стальной крутоизогнутый бесшовный Ду 250",
        )
    ]

    result = classify_items(items, "ВК")

    assert result[0].block == "Трубопроводы"


def test_troynik_to_pipes():
    """Тройник → «Трубопроводы» (не арматура)."""
    items = [
        _make_item(
            1,
            "ГОСТ 17376-2001*",
            "Тройник стальной переходной Ду=200х150 мм",
        )
    ]

    result = classify_items(items, "ВК")

    assert result[0].block == "Трубопроводы"


def test_kompensator_to_valves():
    """Компенсатор → «Арматура и КИП» (было «Оборудование»)."""
    items = [
        _make_item(
            1,
            "DI7240N-0150",
            "Компенсатор резиновый со скользящими фланцами, ЭПДМ, PN10, DN150",
        )
    ]

    result = classify_items(items, "ВК")

    assert result[0].block == "Арматура и КИП"


def test_classify_new_vk_patterns():
    """Новые паттерны ВК: установка, фланец (арматура), воздухоотводчик."""
    items = [
        SpecItem(
            row_id=1,
            section="В1",
            code="",
            type_mark="Hydro-ME 5 CRVE 20-7",
            name="Установка повышения давления",
            unit="шт.",
            quantity=1.0,
            source_sheet="Лист 1",
        ),
        SpecItem(
            row_id=2,
            section="В1",
            code="",
            type_mark="ГОСТ 33259-2015",
            name="Фланец стальной плоский DN125",
            unit="шт.",
            quantity=2.0,
            source_sheet="Лист 1",
        ),
        SpecItem(
            row_id=3,
            section="В1",
            code="",
            type_mark="Воздухоотводчик автоматический",
            name="Воздухоотводчик",
            unit="шт.",
            quantity=3.0,
            source_sheet="Лист 1",
        ),
    ]

    result = classify_items(items, "ВК")

    assert result[0].block == "Оборудование"
    assert result[1].block == "Арматура и КИП"
    assert result[2].block == "Арматура и КИП"


# ========================
# МОДЕЛЬ
# ========================


def test_spec_item_has_block_field():
    """SpecItem имеет поле block: str | None."""
    item = SpecItem(
        row_id=1,
        section="В1.2",
        code="ТРУ-001",
        type_mark="труба",
        name="Труба",
        unit="м.п.",
        quantity=10.0,
        source_sheet="Лист 1",
    )
    assert item.block is None

    item.block = "Трубопроводы"
    assert item.block == "Трубопроводы"


def test_classify_preserves_original_fields(sample_items):
    """row_id, code, type_mark, name, unit, quantity не меняются."""
    original = sample_items[0]
    result = classify_items(sample_items, "ВК")

    assert result[0].row_id == original.row_id
    assert result[0].code == original.code
    assert result[0].type_mark == original.type_mark
    assert result[0].name == original.name
    assert result[0].unit == original.unit
    assert result[0].quantity == original.quantity
    assert result[0].section == original.section


# ========================
# ОШИБКИ
# ========================


def test_classify_missing_discipline_file():
    """Отсутствие blocks/НД.yaml → ClassificationError."""
    with pytest.raises(ClassificationError, match="blocks/НД.yaml"):
        classify_items(
            [
                SpecItem(
                    row_id=1,
                    section="НД.1",
                    code="???-001",
                    type_mark="что-то",
                    name="Что-то",
                    unit="шт.",
                    quantity=1.0,
                    source_sheet="Лист 1",
                )
            ],
            "НД",
        )


def test_flange_by_category():
    """category СО переопределяет паттерны: фланец остаётся там, где он в СО."""
    equipment = _make_item(
        1,
        "Фланец стальной",
        "Фланец стальной плоский приварной тип 01 PN16 DN100",
    )
    equipment.category = "Оборудование"
    valves = equipment.model_copy(update={"row_id": 2, "category": "Арматура и КИП"})

    result = classify_items([equipment, valves], "ВК")

    assert result[0].block == "Оборудование"
    assert result[1].block == "Арматура и КИП"


def test_patrubok_stays_pipes():
    """Патрубок гофрированный из СО «Трубопроводы» остаётся в трубах.

    Эталон (строки 622-628): патрубки и гофра — в блоке «Трубопроводы».
    """
    item = _make_item(
        1,
        "Патрубок гофрированный для унитаза, L=350 мм ⌀ 100",
        "Патрубок гофрированный для унитаза, L=350 мм ⌀ 100",
    )
    item.category = "Трубопроводы"

    result = classify_items([item], "ВК")

    assert result[0].block == "Трубопроводы"


def _valve_item(row_id: int, name: str):
    item = _make_item(row_id, name, name)
    item.category = "Арматура и КИП"
    return item


def test_pipe_override_pe_xa():
    """PE-Xa из «Соединительных деталей» → «Трубопроводы»."""
    item = _valve_item(
        1,
        "Труба белая PE-Xa без покрытия из сшитого полиэтилена однослойная ⌀16",
    )

    result = classify_items([item], "ВК")

    assert result[0].block == "Трубопроводы"


def test_pipe_override_vodorozetka():
    """Водорозетка → «Трубопроводы» (поглощается)."""
    item = _valve_item(1, "Водорозетка DN16x1/2''BP PR-Press")

    result = classify_items([item], "ВК")

    assert result[0].block == "Трубопроводы"


def test_pipe_override_rapid():
    """Соединитель-хомут Rapid → «Трубопроводы»."""
    item = _valve_item(
        1,
        "Соединитель-хомут с блокирующей затяжкой DN50 Rapid",
    )

    result = classify_items([item], "ВК")

    assert result[0].block == "Трубопроводы"


def test_pipe_override_reduktor_npvh():
    """Редуктор НПВХ → «Трубопроводы» (не путать с клапаном редукционным)."""
    item = _valve_item(1, "Редуктор НПВХ 160/110")

    result = classify_items([item], "ВК")

    assert result[0].block == "Трубопроводы"


def test_equipment_override_gm():
    """Головка соединительная ГМ-40 → «Оборудование» (эталон стр. 910)."""
    item = _valve_item(
        1,
        "Головка соединительная напорная муфтовая Ду=40мм, "
        "Ру=1,6МПа ГМ-40 ГОСТ Р 53279-2009",
    )

    result = classify_items([item], "ВК")

    assert result[0].block == "Оборудование"


def test_equipment_override_hose():
    """Напорный рукав → «Оборудование» (пожарное)."""
    item = _valve_item(1, "Напорный рукав Ду 40 мм, 20 м ГОСТ 34779-2021")

    result = classify_items([item], "ВК")

    assert result[0].block == "Оборудование"


def test_equipment_override_gr():
    """Рукавная напорная головка ГР-40 → «Оборудование»."""
    item = _valve_item(1, "Рукавная напорная головка ГР-40 ГР-40 ГОСТ Р 53279-2009")

    result = classify_items([item], "ВК")

    assert result[0].block == "Оборудование"


def test_no_water_meters_block():
    """Отдельного блока «Водомерные узлы» больше нет."""
    from vor.references.loader import load_blocks

    blocks = load_blocks("ВК")
    assert "water_meters" not in blocks
    assert "Водомерные узлы" not in {b["canonical"] for b in blocks.values()}


def test_water_meters_to_valves():
    """Пульсар/счётчик воды → «Арматура и КИП»."""
    item = _make_item(1, "Пульсар-Т", "Счётчик воды крыльчатый DN15")

    result = classify_items([item], "ВК")

    assert result[0].block == "Арматура и КИП"


def test_cover_block_to_pokrytie():
    """Окожушка/оцинкованное покрытие → отдельный блок «Покрытие»."""
    item = _make_item(1, "Окожух оцинкованный", "Покрытие теплоизоляции")

    result = classify_items([item], "ВК")

    assert result[0].block == "Покрытие"


def test_classify_cover():
    """Окожушка при категории «Тепловая изоляция» → блок «Покрытие»."""
    item = _make_item(1, "Оцинкованный лист для окожушивания", "Покрытие теплоизоляции")
    item.category = "Тепловая изоляция трубопроводов"

    result = classify_items([item], "ВК")

    assert result[0].block == "Покрытие"


def test_bochka_to_equipment():
    """Бочка с оцинкованным хомутом → «Оборудование», не «Покрытие»."""
    item = _make_item(
        1,
        "Бочка пластиковая 20 л, со съёмной крышкой и хомутом из оцинкованной стали",
        "Бочка пластиковая 20 л",
    )
    item.category = "Оборудование"

    result = classify_items([item], "ВК")

    assert result[0].block == "Оборудование"


def test_okozhushka_to_cover():
    """Оцинкованный лист для окожушивания → «Покрытие»."""
    item = _make_item(
        1,
        "Оцинкованный лист для окожушивания толщиной 0,7 мм",
        "Покрытие теплоизоляции",
    )
    item.category = "Тепловая изоляция трубопроводов"

    result = classify_items([item], "ВК")

    assert result[0].block == "Покрытие"
