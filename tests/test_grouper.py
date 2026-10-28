"""Тесты для группировщика (grouper.py).

Проверяют объединение SpecItem в WorkItem:
- Группировка по ключу (block, section, type_mark, material, diameter, unit).
- Коэффициент 7% для воздуховодов, без коэффициента для труб и арматуры.
- Поглощение изоляции в трубы.
- Окожушка не поглощается.
- Сохранение порядка позиций.
- Пустой список.
"""

import pytest

from vor.grouper import (
    QUANTITY_COEFF,
    group_items,
)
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
def sample_pipe_items():
    """Трубы с одинаковым материалом и диаметром."""
    return [
        SpecItem(
            row_id=1,
            section="В1.2",
            code="ТРУ-001",
            type_mark="труба стальная",
            name="Труба стальная",
            unit="м.п.",
            quantity=10.0,
            material="нержавеющая сталь",
            diameter=50,
            source_sheet="Лист 1",
        ),
        SpecItem(
            row_id=2,
            section="В1.2",
            code="ТРУ-002",
            type_mark="труба стальная",
            name="Труба стальная",
            unit="м.п.",
            quantity=15.0,
            material="нержавеющая сталь",
            diameter=50,
            source_sheet="Лист 1",
        ),
    ]


@pytest.fixture
def sample_valve_items():
    """Краны с одинаковым type_mark."""
    return [
        SpecItem(
            row_id=3,
            section="В1.3",
            code="КР-001",
            type_mark="кран шаровой",
            name="Кран шаровой DN25",
            unit="шт.",
            quantity=5.0,
            source_sheet="Лист 1",
        ),
        SpecItem(
            row_id=4,
            section="В1.3",
            code="КР-002",
            type_mark="кран шаровой",
            name="Кран шаровой DN25",
            unit="шт.",
            quantity=3.0,
            source_sheet="Лист 1",
        ),
    ]


# ========================
# ТЕСТЫ ГРУППИРОВКИ
# ========================


def test_group_pipes(sample_pipe_items):
    """Трубы с одинаковым материалом+диаметром → 1 WorkItem."""
    items = sample_pipe_items
    items[0].block = "Трубопроводы"
    items[1].block = "Трубопроводы"
    result = group_items(items, "ВК")
    assert len(result) == 1


def test_group_valves(sample_valve_items):
    """Краны с одинаковым type_mark → 1 WorkItem."""
    items = sample_valve_items
    items[0].block = "Арматура и КИП"
    items[1].block = "Арматура и КИП"
    result = group_items(items, "ВК")
    assert len(result) == 1


def test_group_different_sections():
    """Разные секции → разные WorkItem."""
    items = [
        SpecItem(
            row_id=1,
            section="В1.2",
            code="ТРУ-001",
            type_mark="труба",
            name="Труба",
            unit="м.п.",
            quantity=10.0,
            material="сталь",
            diameter=50,
            source_sheet="Лист 1",
        ),
        SpecItem(
            row_id=2,
            section="В1.3",
            code="ТРУ-002",
            type_mark="труба",
            name="Труба",
            unit="м.п.",
            quantity=10.0,
            material="сталь",
            diameter=50,
            source_sheet="Лист 1",
        ),
    ]
    items[0].block = "Трубопроводы"
    items[1].block = "Трубопроводы"
    result = group_items(items, "ВК")
    assert len(result) == 2


def test_group_different_materials():
    """Разный материал → разные WorkItem."""
    items = [
        SpecItem(
            row_id=1,
            section="В1.2",
            code="ТРУ-001",
            type_mark="труба",
            name="Труба",
            unit="м.п.",
            quantity=10.0,
            material="сталь",
            diameter=50,
            source_sheet="Лист 1",
        ),
        SpecItem(
            row_id=2,
            section="В1.2",
            code="ТРУ-002",
            type_mark="труба",
            name="Труба",
            unit="м.п.",
            quantity=10.0,
            material="пластик",
            diameter=50,
            source_sheet="Лист 1",
        ),
    ]
    items[0].block = "Трубопроводы"
    items[1].block = "Трубопроводы"
    result = group_items(items, "ВК")
    assert len(result) == 2


def test_group_different_diameters():
    """Разный DN → разные WorkItem."""
    items = [
        SpecItem(
            row_id=1,
            section="В1.2",
            code="ТРУ-001",
            type_mark="труба",
            name="Труба",
            unit="м.п.",
            quantity=10.0,
            material="сталь",
            diameter=50,
            source_sheet="Лист 1",
        ),
        SpecItem(
            row_id=2,
            section="В1.2",
            code="ТРУ-002",
            type_mark="труба",
            name="Труба",
            unit="м.п.",
            quantity=10.0,
            material="сталь",
            diameter=100,
            source_sheet="Лист 1",
        ),
    ]
    items[0].block = "Трубопроводы"
    items[1].block = "Трубопроводы"
    result = group_items(items, "ВК")
    assert len(result) == 2


def test_group_case_insensitive():
    """ "Труба" и "труба" в одной группе."""
    items = [
        SpecItem(
            row_id=1,
            section="В1.2",
            code="ТРУ-001",
            type_mark="Труба",
            name="Труба",
            unit="м.п.",
            quantity=10.0,
            material="сталь",
            diameter=50,
            source_sheet="Лист 1",
        ),
        SpecItem(
            row_id=2,
            section="В1.2",
            code="ТРУ-002",
            type_mark="труба",
            name="труба",
            unit="м.п.",
            quantity=10.0,
            material="сталь",
            diameter=50,
            source_sheet="Лист 1",
        ),
    ]
    items[0].block = "Трубопроводы"
    items[1].block = "Трубопроводы"
    result = group_items(items, "ВК")
    assert len(result) == 1


def _fitting(row_id: int, name: str, block: str = "Оборудование") -> SpecItem:
    """Позиция с общим type_mark, но своим наименованием."""
    item = SpecItem(
        row_id=row_id,
        section="В1",
        code="",
        type_mark="ГОСТ 17375-2001*",
        name=name,
        unit="шт.",
        quantity=2.0,
        material="углеродистая сталь",
        diameter=250,
        source_sheet="Лист 1",
    )
    item.block = block
    return item


def test_group_key_includes_name():
    """Разные name при одинаковом ключе → 2 WorkItem (отводы 15°/90°)."""
    items = [
        _fitting(1, "Отвод 15° стальной крутоизогнутый бесшовный Ду 250"),
        _fitting(2, "Отвод 90° стальной крутоизогнутый бесшовный Ду 250"),
    ]

    result = group_items(items, "ВК")

    assert len(result) == 2
    assert [w.source_row_ids for w in result] == [[1], [2]]


def test_group_continuous_only():
    """[A, A, B, A] → 3 группы: A[1,2], B[3], A[4] (не A[1,2,4])."""
    a1 = _fitting(1, "Отвод 15° Ду 250")
    a2 = _fitting(2, "Отвод 15° Ду 250")
    b = SpecItem(
        row_id=3,
        section="В1",
        code="",
        type_mark="ГОСТ 17376-2001*",
        name="Тройник стальной Ду=250 мм",
        unit="шт.",
        quantity=4.0,
        material="углеродистая сталь",
        diameter=250,
        source_sheet="Лист 1",
    )
    b.block = "Оборудование"
    a3 = _fitting(4, "Отвод 15° Ду 250")

    result = group_items([a1, a2, b, a3], "ВК")

    assert len(result) == 3
    assert [w.source_row_ids for w in result] == [[1, 2], [3], [4]]


def test_group_source_row_ids_contiguous():
    """source_row_ids каждой WorkItem — непрерывный отрезок."""
    items = [
        _fitting(1, "Отвод 15° Ду 250"),
        _fitting(2, "Отвод 15° Ду 250"),
        _fitting(3, "Отвод 90° Ду 250"),
        _fitting(4, "Отвод 15° Ду 250"),
        _fitting(5, "Отвод 90° Ду 250"),
    ]

    result = group_items(items, "ВК")

    for work_item in result:
        ids = work_item.source_row_ids
        assert ids == list(range(ids[0], ids[0] + len(ids)))


# ========================
# КОЛИЧЕСТВО
# ========================


def test_group_quantity_sum(sample_pipe_items):
    """Quantity суммируется (без коэффициента для труб)."""
    items = sample_pipe_items
    items[0].block = "Трубопроводы"
    items[1].block = "Трубопроводы"
    result = group_items(items, "ВК")
    # 10 + 15 = 25 (трубы без 7%)
    assert result[0].quantity == pytest.approx(25.0)


def test_group_quantity_air_ducts_7_percent(sample_pipe_items):
    """Воздуховоды: quantity * 1.07 (коэффициент сохранён)."""
    items = sample_pipe_items
    items[0].block = "Воздуховоды"
    items[1].block = "Воздуховоды"
    result = group_items(items, "ВК")
    assert result[0].quantity == pytest.approx(25.0 * QUANTITY_COEFF)


def test_no_7_percent_for_pipes():
    """Труба ⌀100: 9.7 → 9.7 (без 1.07; эталон — 9.7)."""
    item = SpecItem(
        row_id=1,
        section="В1",
        code="",
        type_mark="Трубопровод",
        name="Трубопровод из коррозионно-стойкой стали ⌀100",
        unit="м.п.",
        quantity=9.7,
        material="коррозионно-стойкая сталь",
        diameter=100,
        source_sheet="Лист 1",
    )
    item.block = "Трубопроводы"

    result = group_items([item], "ВК")

    assert len(result) == 1
    assert result[0].quantity == pytest.approx(9.7)


def test_group_quantity_no_7_percent(sample_valve_items):
    """Арматура: quantity без 7%."""
    items = sample_valve_items
    items[0].block = "Арматура и КИП"
    items[1].block = "Арматура и КИП"
    result = group_items(items, "ВК")
    # 5 + 3 = 8 (без коэффициента)
    assert result[0].quantity == 8.0


# ========================
# ИЗОЛЯЦИЯ
# ========================


def test_group_absorb_insulation():
    """Изоляция поглощается по диаметру, has_insulation=True.

    Материалы труб и изоляции не совпадают (сталь vs каучук) —
    привязка идёт по диаметру, а не по material.
    """
    pipe_item = SpecItem(
        row_id=1,
        section="В1.2",
        code="ТРУ-001",
        type_mark="труба",
        name="Труба",
        unit="м.п.",
        quantity=10.0,
        material="сталь",
        diameter=50,
        source_sheet="Лист 1",
    )
    pipe_item.block = "Трубопроводы"

    insulation_item = SpecItem(
        row_id=2,
        section="В1.2",
        code="ИЗ-001",
        type_mark="изоляция минвата",
        name="Скорлупа",
        unit="м.п.",
        quantity=5.0,
        material="вспененный каучук",
        diameter=50,
        source_sheet="Лист 1",
    )
    insulation_item.block = "Тепловая изоляция трубопроводов"

    result = group_items([pipe_item, insulation_item], "ВК")
    # Труба + изоляция м.п. отдельной строкой (объём не теряем)
    assert len(result) == 2
    pipes_wi = [w for w in result if w.block == "Трубопроводы"][0]
    assert pipes_wi.has_insulation is True
    assert pipes_wi.quantity == pytest.approx(10.0)
    ins_wi = [w for w in result if w.block == "Тепловая изоляция трубопроводов"]
    assert ins_wi and ins_wi[0].unit == "м.п."


def test_group_insulation_duct_cover():
    """Окожушка того же диаметра НЕ поглощается — отдельная WorkItem."""
    pipe_item = SpecItem(
        row_id=1,
        section="В1.2",
        code="ТРУ-001",
        type_mark="труба",
        name="Труба",
        unit="м.п.",
        quantity=10.0,
        material="сталь",
        diameter=50,
        source_sheet="Лист 1",
    )
    pipe_item.block = "Трубопроводы"

    duct_cover_item = SpecItem(
        row_id=2,
        section="В1.2",
        code="ОК-001",
        type_mark="окожушка",
        name="Кожух оцинкованный",
        unit="м.п.",
        quantity=3.0,
        diameter=50,
        source_sheet="Лист 1",
    )
    duct_cover_item.block = "Тепловая изоляция трубопроводов"

    result = group_items([pipe_item, duct_cover_item], "ВК")
    # 2 WorkItem (трубы + окожушка)
    assert len(result) == 2
    # У труб нет изоляции (окожушка не поглощается)
    pipes_wi = [w for w in result if w.block == "Трубопроводы"][0]
    assert pipes_wi.has_insulation is False
    # Окожушка осталась отдельной строкой
    cover_wi = [w for w in result if w.block == "Тепловая изоляция трубопроводов"][0]
    assert cover_wi.has_insulation is False


def _pipe(row_id: int, section: str, diameter: int) -> SpecItem:
    """Труба ⌀diameter в системе section."""
    item = SpecItem(
        row_id=row_id,
        section=section,
        code=f"ТРУ-{row_id}",
        type_mark="труба",
        name="Труба",
        unit="м.п.",
        quantity=10.0,
        material="сталь",
        diameter=diameter,
        source_sheet="Лист 1",
    )
    item.block = "Трубопроводы"
    return item


def _insulation(row_id: int, section: str, diameter: int) -> SpecItem:
    """Изоляция ⌀diameter в системе section."""
    item = SpecItem(
        row_id=row_id,
        section=section,
        code=f"ИЗ-{row_id}",
        type_mark="изоляция минвата",
        name="Скорлупа",
        unit="м.п.",
        quantity=5.0,
        material="минеральная вата",
        diameter=diameter,
        source_sheet="Лист 1",
    )
    item.block = "Тепловая изоляция трубопроводов"
    return item


def test_group_absorb_insulation_multiple_systems():
    """Две системы: поглощаются обе пары, а не только последняя."""
    items = [
        _pipe(1, "В1.2", 50),
        _insulation(2, "В1.2", 50),
        _pipe(3, "В2.1", 50),
        _insulation(4, "В2.1", 50),
    ]

    result = group_items(items, "ВК")

    # 2 трубы + 2 строки изоляции м.п.; трубы с флагом
    assert len(result) == 4
    pipes = [w for w in result if w.block == "Трубопроводы"]
    assert len(pipes) == 2
    assert all(w.has_insulation is True for w in pipes)
    assert sorted(w.source_row_ids[0] for w in pipes) == [1, 3]
    assert all(w.quantity == pytest.approx(10.0) for w in pipes)


def test_group_insulation_without_pipes():
    """Изоляция без труб того же диаметра остаётся отдельной строкой."""
    items = [
        _pipe(1, "В1.2", 50),
        _insulation(2, "В1.2", 65),
    ]

    result = group_items(items, "ВК")

    assert len(result) == 2
    pipes_wi = [w for w in result if w.block == "Трубопроводы"][0]
    ins_wi = [w for w in result if w.block == "Тепловая изоляция трубопроводов"][0]
    assert pipes_wi.has_insulation is False
    assert ins_wi.has_insulation is False
    assert ins_wi.quantity == pytest.approx(5.0)


# ========================
# ПОРЯДОК И ПУСТОЙ СПИСОК
# ========================


def test_group_preserves_order():
    """Порядок как в СО (по min row_id)."""
    items = [
        SpecItem(
            row_id=3,
            section="В1.3",
            code="КР-001",
            type_mark="кран",
            name="Кран",
            unit="шт.",
            quantity=5.0,
            source_sheet="Лист 1",
        ),
        SpecItem(
            row_id=1,
            section="В1.2",
            code="ТРУ-001",
            type_mark="труба",
            name="Труба",
            unit="м.п.",
            quantity=10.0,
            material="сталь",
            diameter=50,
            source_sheet="Лист 1",
        ),
    ]
    items[0].block = "Арматура и КИП"
    items[1].block = "Трубопроводы"
    result = group_items(items, "ВК")
    # Первая WorkItem должна иметь min row_id = 1 (трубы)
    assert result[0].source_row_ids[0] == 1
    assert result[1].source_row_ids[0] == 3


def test_group_empty_items():
    """Пустой список → пустой список."""
    result = group_items([], "ВК")
    assert result == []


def test_group_unclassified_fallback():
    """Позиция с block=None → WorkItem с block='Прочее', не падает."""
    from vor.models import Discipline, SpecItem

    items = [
        SpecItem(
            row_id=1,
            section="В1.2",
            code="",
            type_mark="Смеситель",
            name="Смеситель для раковины",
            unit="шт.",
            quantity=2.0,
            source_sheet="test",
            block=None,
        ),
    ]
    result = group_items(items, Discipline.ВК)
    assert len(result) == 1
    assert result[0].block == "Прочее"


def test_work_item_keeps_name_and_type_mark_case():
    """WorkItem.name заполняется из SpecItem, регистр type_mark сохранён."""
    flange = SpecItem(
        row_id=1,
        section="В1",
        code="",
        type_mark="ГОСТ 33259-2015",
        name="Фланец стальной плоский приварной DN125 PN10",
        unit="шт.",
        quantity=2.0,
        source_sheet="test",
    )
    flange.block = "Оборудование"

    pump = SpecItem(
        row_id=2,
        section="В1",
        code="",
        type_mark="Hydro-ME 5 CRVE 20-7",
        name="Установка повышения давления",
        unit="шт.",
        quantity=1.0,
        source_sheet="test",
    )
    pump.block = "Оборудование"

    result = group_items([flange, pump], "ВК")

    assert len(result) == 2
    assert result[0].name == "Фланец стальной плоский приварной DN125 PN10"
    assert result[0].type_mark == "ГОСТ 33259-2015"
    assert result[1].name == "Установка повышения давления"
    assert result[1].type_mark == "Hydro-ME 5 CRVE 20-7"


def test_block_to_work_type_matches_reference():
    """Блоки эталона сопоставлены правильным типам работ."""
    from vor.grouper import _BLOCK_TO_WORK_TYPE
    from vor.models import WorkType

    assert _BLOCK_TO_WORK_TYPE["Оборудование"] == WorkType.MONTAGE
    assert _BLOCK_TO_WORK_TYPE["Арматура и КИП"] == WorkType.INSTALLATION
    assert _BLOCK_TO_WORK_TYPE["Трубопроводы"] == WorkType.MONTAGE
    assert _BLOCK_TO_WORK_TYPE["Тепловая изоляция трубопроводов"] == WorkType.MONTAGE
    assert _BLOCK_TO_WORK_TYPE["Санитарные приборы"] == WorkType.INSTALLATION

    assert "Трубопроводная арматура" not in _BLOCK_TO_WORK_TYPE
    assert "Водомерные узлы" not in _BLOCK_TO_WORK_TYPE
    assert "Тепловая изоляция" not in _BLOCK_TO_WORK_TYPE
    assert "Крепёж и подвески" not in _BLOCK_TO_WORK_TYPE


# ========================
# ФАСОННЫЕ ИЗДЕЛИЯ (2.11u)
# ========================


def _make_pipe(row_id: int, section: str, dn: int = 50) -> SpecItem:
    item = SpecItem(
        row_id=row_id,
        section=section,
        code="",
        type_mark="труба стальная",
        name=f"Труба стальная ⌀{dn}",
        unit="м.п.",
        quantity=10.0,
        material="углеродистая сталь",
        diameter=dn,
        source_sheet="Лист 1",
    )
    item.block = "Трубопроводы"
    return item


def _make_fitting(row_id: int, section: str, dn: int = 50) -> SpecItem:
    item = SpecItem(
        row_id=row_id,
        section=section,
        code="",
        type_mark="ГОСТ 17375-2001*",
        name=f"Отвод 90° стальной Ду {dn}",
        unit="шт.",
        quantity=2.0,
        material="углеродистая сталь",
        diameter=dn,
        source_sheet="Лист 1",
    )
    item.block = "Трубопроводы"
    return item


def _make_insulation(row_id: int, section: str, dn: int = 50) -> SpecItem:
    item = SpecItem(
        row_id=row_id,
        section=section,
        code="",
        type_mark="Цилиндры минераловатные",
        name=f"Цилиндры минераловатные ⌀{dn}",
        unit="м.п.",
        quantity=10.0,
        material=None,
        diameter=dn,
        source_sheet="Лист 1",
    )
    item.block = "Тепловая изоляция трубопроводов"
    return item


def test_absorb_fittings():
    """Труба ⌀50 + отвод ⌀50 в одной системе → 1 WorkItem."""
    items = [_make_pipe(1, "В1"), _make_fitting(2, "В1")]

    result = group_items(items, "ВК")

    assert len(result) == 1
    assert result[0].source_row_ids == [1]
    assert result[0].block == "Трубопроводы"


def test_absorb_fittings_no_pipe():
    """Отвод без трубы в системе остаётся отдельной позицией."""
    items = [_make_fitting(5, "К1")]

    result = group_items(items, "ВК")

    assert len(result) == 1
    assert result[0].source_row_ids == [5]
    assert result[0].block == "Трубопроводы"


def test_absorb_fittings_before_insulation():
    """Фасонка поглощается до изоляции: труба+отвод+изоляция → 1 WorkItem."""
    items = [
        _make_pipe(1, "В1"),
        _make_fitting(2, "В1"),
        _make_insulation(3, "В1"),
    ]

    result = group_items(items, "ВК")

    assert len(result) == 2
    pipes = [w for w in result if w.block == "Трубопроводы"]
    assert pipes and pipes[0].source_row_ids == [1]
    assert pipes[0].has_insulation is True


def test_group_key_ignores_category():
    """category не входит в _group_key: разная категория не дробит группу."""
    items = []
    for row_id, category in ((1, "Оборудование"), (2, "Арматура и КИП")):
        item = SpecItem(
            row_id=row_id,
            section="В1",
            category=category,
            code="",
            type_mark="ГОСТ 33259-2015",
            name="Фланец стальной плоский приварной",
            unit="шт.",
            quantity=2.0,
            material="углеродистая сталь",
            diameter=100,
            source_sheet="Лист 1",
        )
        item.block = "Оборудование"
        items.append(item)

    result = group_items(items, "ВК")

    assert len(result) == 1
    assert result[0].source_row_ids == [1, 2]


def test_absorb_fittings_keeps_fire_muffler():
    """Противопожарная муфта не поглощается (эталон: отдельная строка)."""
    pipe = _pipe(1, "К1", 50)
    muffler = SpecItem(
        row_id=2,
        section="К1",
        code="",
        type_mark="HL860",
        name="Противопожарная муфта HL860 DN50",
        unit="шт.",
        quantity=5.0,
        material=None,
        diameter=50,
        source_sheet="Лист 1",
    )
    muffler.block = "Трубопроводы"

    result = group_items([pipe, muffler], "ВК")

    assert len(result) == 2
    assert [w.source_row_ids for w in result] == [[1], [2]]


def test_absorb_fittings_keeps_compensator():
    """Компенсатор (гибкая вставка) не поглощается."""
    pipe = _pipe(1, "В1", 50)
    compensator = SpecItem(
        row_id=2,
        section="В1",
        code="",
        type_mark="DI7240N",
        name="Компенсатор (гибкая вставка) муфтовый DN50",
        unit="шт.",
        quantity=1.0,
        material=None,
        diameter=50,
        source_sheet="Лист 1",
    )
    compensator.block = "Трубопроводы"

    result = group_items([pipe, compensator], "ВК")

    assert len(result) == 2
    assert [w.source_row_ids for w in result] == [[1], [2]]


def test_absorb_fittings_absorbs_new_patterns():
    """Водорозетка (новый паттерн) поглощается трубой."""
    pipe = _pipe(1, "В1.1", 50)
    vodorozetka = SpecItem(
        row_id=2,
        section="В1.1",
        code="",
        type_mark="PR-Press",
        name="Водорозетка DN16x1/2''BP PR-Press",
        unit="шт.",
        quantity=10.0,
        material=None,
        diameter=16,
        source_sheet="Лист 1",
    )
    vodorozetka.block = "Трубопроводы"

    result = group_items([pipe, vodorozetka], "ВК")

    assert len(result) == 1
    assert result[0].source_row_ids == [1]


def test_no_duplicates_pipes_sml_smart_sml():
    """SML и Smart SML при одинаковом материале/диаметре — одна строка."""
    from vor.grouper import group_items
    from vor.models import SpecItem

    items = [
        SpecItem(
            row_id=1,
            section="В1",
            type_mark="SML",
            name="Труба чугунная",
            unit="м",
            quantity=5.0,
            material="чугун",
            diameter=100,
            block="Трубопроводы",
        ),
        SpecItem(
            row_id=2,
            section="В1",
            type_mark="Smart SML",
            name="Труба чугунная",
            unit="м",
            quantity=3.0,
            material="чугун",
            diameter=100,
            block="Трубопроводы",
        ),
    ]

    result = group_items(items, "ВК")

    assert len(result) == 1
    assert result[0].quantity == 8.0


def test_sanitary_kit_by_room():
    """WC-комплект одного помещения — одна строка (компл., room)."""
    from vor.grouper import group_items
    from vor.models import SpecItem

    items = [
        SpecItem(
            row_id=1,
            section="В1",
            room="С.П1.01.036",
            type_mark="Унитаз",
            name="Унитаз",
            unit="шт.",
            quantity=1.0,
            block="Санитарные приборы",
        ),
        SpecItem(
            row_id=2,
            section="В1",
            room="С.П1.01.036",
            type_mark="Инсталляция",
            name="Инсталляция для унитаза",
            unit="шт.",
            quantity=1.0,
            block="Санитарные приборы",
        ),
    ]

    result = group_items(items, "ВК")

    assert len(result) == 1
    assert result[0].unit == "компл."
    assert result[0].quantity == 2.0
    assert result[0].room == "С.П1.01.036"


def test_valves_dn50_sht():
    """Арматура ≤DN50 — штуки, количества суммируются (не компл.)."""
    from vor.grouper import group_items
    from vor.models import SpecItem

    items = [
        SpecItem(
            row_id=1,
            section="В1",
            type_mark="BVS-R",
            name="Кран шаровой",
            unit="шт.",
            quantity=1.0,
            diameter=25,
            block="Арматура и КИП",
        ),
        SpecItem(
            row_id=2,
            section="В1",
            type_mark="BVS-R",
            name="Кран шаровой",
            unit="шт.",
            quantity=1.0,
            diameter=25,
            block="Арматура и КИП",
        ),
    ]

    result = group_items(items, "ВК")

    assert len(result) == 1
    assert result[0].unit == "шт."
    assert result[0].quantity == 2.0


def test_insulation_mp():
    """Изоляция трубопроводов — м.п.; покрытие (окожушка) — м²."""
    from vor.grouper import group_items
    from vor.models import SpecItem

    insulation = [
        SpecItem(
            row_id=1,
            section="В1",
            type_mark="Изоляция каучук",
            name="Изоляция трубопровода",
            unit="м",
            quantity=10.0,
            diameter=50,
            block="Тепловая изоляция трубопроводов",
        ),
    ]
    cover = [
        SpecItem(
            row_id=2,
            section="В1",
            type_mark="Окожух оцинкованный",
            name="Покрытие теплоизоляции",
            unit="м2",
            quantity=5.0,
            diameter=50,
            block="Покрытие",
        ),
    ]

    result_ins = group_items(insulation, "ВК")
    result_cover = group_items(cover, "ВК")

    assert result_ins[0].unit == "м.п."
    assert result_cover[0].unit == "м²"


def test_sanitary_sink_kit_by_room():
    """Раковина + смеситель + сифон одного помещения — один комплект."""
    from vor.grouper import group_items
    from vor.models import SpecItem

    items = [
        SpecItem(
            row_id=1,
            section="В1",
            room="С.П1.01.036",
            type_mark="Раковина",
            name="Раковина",
            unit="шт.",
            quantity=1.0,
            block="Санитарные приборы",
        ),
        SpecItem(
            row_id=2,
            section="В1",
            room="С.П1.01.036",
            type_mark="Смеситель",
            name="Смеситель для раковины",
            unit="шт.",
            quantity=1.0,
            block="Санитарные приборы",
        ),
        SpecItem(
            row_id=3,
            section="В1",
            room="С.П1.01.036",
            type_mark="Сифон",
            name="Сифон для раковины",
            unit="шт.",
            quantity=1.0,
            block="Санитарные приборы",
        ),
    ]

    result = group_items(items, "ВК")

    assert len(result) == 1
    assert result[0].unit == "компл."
    assert result[0].quantity == 3.0


def test_no_duplicates_pipes_valves():
    """Трубы — без марки/имени; арматура — без имени (нет дублей)."""
    from vor.grouper import group_items
    from vor.models import SpecItem

    pipes = [
        SpecItem(
            row_id=1,
            section="В1",
            type_mark="SML",
            name="Труба чугунная",
            unit="м",
            quantity=5.0,
            material="чугун",
            diameter=100,
            block="Трубопроводы",
        ),
        SpecItem(
            row_id=2,
            section="В1",
            type_mark="Smart SML",
            name="Труба чугунная SML",
            unit="м",
            quantity=3.0,
            material="чугун",
            diameter=100,
            block="Трубопроводы",
        ),
    ]
    valves = [
        SpecItem(
            row_id=3,
            section="В1",
            type_mark="BVS-R",
            name="Кран шаровой PN20",
            unit="шт.",
            quantity=2.0,
            diameter=25,
            block="Арматура и КИП",
        ),
        SpecItem(
            row_id=4,
            section="В1",
            type_mark="BVS-R",
            name="Кран шаровой PN25",
            unit="шт.",
            quantity=3.0,
            diameter=25,
            block="Арматура и КИП",
        ),
    ]

    result_pipes = group_items(pipes, "ВК")
    result_valves = group_items(valves, "ВК")

    assert len(result_pipes) == 1
    assert result_pipes[0].quantity == 8.0
    assert len(result_valves) == 2
    assert sorted(v.quantity for v in result_valves) == [2.0, 3.0]


def test_group_key_flange_gost():
    """Фланцы DN100 с ГОСТ в type_mark — одна строка (без дубля)."""
    from vor.grouper import group_items
    from vor.models import SpecItem

    items = [
        SpecItem(
            row_id=1,
            section="В1",
            type_mark="ГОСТ 33259-2015",
            name="Фланец стальной плоский PN16 DN100",
            unit="шт.",
            quantity=8.0,
            diameter=100,
            block="Арматура и КИП",
        ),
        SpecItem(
            row_id=2,
            section="В1",
            type_mark="Фланец стальной",
            name="Фланец стальной плоский PN16 DN100",
            unit="шт.",
            quantity=8.0,
            diameter=100,
            block="Арматура и КИП",
        ),
    ]

    result = group_items(items, "ВК")

    assert len(result) == 1
    assert result[0].quantity == 16.0


def test_group_key_nrv_pn():
    """NRV-R PN20 и PN25 — разные строки (PN в имени)."""
    from vor.grouper import group_items
    from vor.models import SpecItem

    items = [
        SpecItem(
            row_id=1,
            section="В1",
            type_mark="NRV-R",
            name="Клапан обратный NRV-R PN20 DN20",
            unit="шт.",
            quantity=1.0,
            diameter=20,
            block="Арматура и КИП",
        ),
        SpecItem(
            row_id=2,
            section="В1",
            type_mark="NRV-R",
            name="Клапан обратный NRV-R PN25 DN20",
            unit="шт.",
            quantity=1.0,
            diameter=20,
            block="Арматура и КИП",
        ),
    ]

    assert len(group_items(items, "ВК")) == 2


def test_group_key_neptun_12v_220v():
    """Neptun Profi 12В и 220В — разные строки."""
    from vor.grouper import group_items
    from vor.models import SpecItem

    items = [
        SpecItem(
            row_id=1,
            section="В1",
            type_mark="Neptun Profi",
            name='Кран шаровой Neptun Profi 12В 3/4"',
            unit="шт.",
            quantity=1.0,
            diameter=20,
            block="Арматура и КИП",
        ),
        SpecItem(
            row_id=2,
            section="В1",
            type_mark="Neptun Profi",
            name='Кран шаровой Neptun Profi 220В 3/4"',
            unit="шт.",
            quantity=1.0,
            diameter=20,
            block="Арматура и КИП",
        ),
    ]

    assert len(group_items(items, "ВК")) == 2


def test_group_key_unit_norm():
    """м и м.п. — одна единица (одна строка)."""
    from vor.grouper import group_items
    from vor.models import SpecItem

    items = [
        SpecItem(
            row_id=1,
            section="В1",
            type_mark="SML",
            name="Труба чугунная",
            unit="м",
            quantity=5.0,
            material="чугун",
            diameter=100,
            block="Трубопроводы",
        ),
        SpecItem(
            row_id=2,
            section="В1",
            type_mark="SML",
            name="Труба чугунная",
            unit="м.п.",
            quantity=3.0,
            material="чугун",
            diameter=100,
            block="Трубопроводы",
        ),
    ]

    result = group_items(items, "ВК")

    assert len(result) == 1
    assert result[0].unit == "м.п."
    assert result[0].quantity == 8.0


def test_insulation_mp_not_deleted():
    """Изоляция м.п. остаётся отдельной строкой, труба получает флаг."""
    from vor.grouper import group_items
    from vor.models import SpecItem

    items = [
        SpecItem(
            row_id=1,
            section="В1",
            type_mark="Труба стальная",
            name="Труба",
            unit="м.п.",
            quantity=10.0,
            material="сталь",
            diameter=50,
            block="Трубопроводы",
        ),
        SpecItem(
            row_id=2,
            section="В1",
            type_mark="K-flex ST",
            name="Цилиндры из вспененного каучука",
            unit="м",
            quantity=10.0,
            diameter=50,
            block="Тепловая изоляция трубопроводов",
        ),
    ]

    result = group_items(items, "ВК")

    pipes = [w for w in result if w.block == "Трубопроводы"]
    ins = [w for w in result if w.block == "Тепловая изоляция трубопроводов"]
    assert pipes and pipes[0].has_insulation is True
    assert pipes[0].insulation_length == 10.0
    assert ins and ins[0].unit == "м.п."
    assert ins[0].quantity == 10.0


def test_sanitary_quantity_sum():
    """Санприборы: quantity суммируется, а не 1.0 на сегмент."""
    from vor.grouper import group_items
    from vor.models import SpecItem

    items = [
        SpecItem(
            row_id=1,
            section="В1",
            type_mark="Раковина",
            name="Раковина",
            unit="шт.",
            quantity=2.0,
            block="Санитарные приборы",
        ),
        SpecItem(
            row_id=2,
            section="В1",
            type_mark="Раковина",
            name="Раковина",
            unit="шт.",
            quantity=3.0,
            block="Санитарные приборы",
        ),
    ]

    result = group_items(items, "ВК")

    assert len(result) == 1
    assert result[0].unit == "компл."
    assert result[0].quantity == 5.0
