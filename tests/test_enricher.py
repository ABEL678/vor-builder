"""Тесты для обогатителя (enricher.py).

Проверяют добавление ПНР и участия в комплексном опробовании:
- ПНР на индивидуальные испытания по каждой системе.
- Участие в комплексном опробовании по каждой системе.
- 2 × N строк, где N — число систем.
- Порядок вставки после WorkItem системы.
- Исключение пустых систем.
- Защита от дубликатов.
"""

import pytest

from vor.enricher import (
    enrich_items,
)
from vor.models import Discipline, WorkItem, WorkType

# ========================
# FIXTURES
# ========================


@pytest.fixture
def sample_work_items():
    """Рабочие позиции для двух систем."""
    return [
        # Система В1.2
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы DN50",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline=Discipline.ВК,
            block="Арматура и КИП",
            system="В1.2",
            work_name="Установка крана DN50",
            unit="шт.",
            quantity=2.0,
            work_type=WorkType.INSTALLATION,
        ),
        # Система В1.3
        WorkItem(
            source_row_ids=[3],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.3",
            work_name="Монтаж трубы DN80",
            unit="м.п.",
            quantity=15.0,
            work_type=WorkType.MONTAGE,
        ),
    ]


@pytest.fixture
def single_system_items():
    """Рабочие позиции для одной системы."""
    return [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы DN50",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
        ),
    ]


# ========================
# ТЕСТЫ ОБОГАЩЕНИЯ
# ========================


def test_enrich_empty():
    """Пустой список → пустой."""
    result = enrich_items([], "ВК")
    assert result == []


def test_enrich_single_system(single_system_items):
    """1 система → 2 строки (ПНР + участие)."""
    items = single_system_items
    result = enrich_items(items, "ВК")
    # 1 оригинальная + 2 обогащения = 3
    assert len(result) == 3
    # Первые — оригинальные
    assert result[0] is items[0]
    # Вторые — ПНР
    assert result[1].is_pnr is True
    assert result[1].work_type == WorkType.PNR
    # Третьи — участие
    assert result[2].is_complex is True
    assert result[2].work_type == WorkType.COMPLEX_TEST


def test_enrich_multiple_systems(sample_work_items):
    """3 системы → 6 строк (3×ПНР + 3×участие)."""
    items = list(sample_work_items)
    # Добавим третью систему
    items.append(
        WorkItem(
            source_row_ids=[4],
            discipline=Discipline.ВК,
            block="Оборудование",
            system="В1.4",
            work_name="Установка насоса",
            unit="шт.",
            quantity=1.0,
            work_type=WorkType.INSTALLATION,
        ),
    )
    result = enrich_items(items, "ВК")
    # 4 оригинальные + 6 обогащений (3 системы × 2) = 10
    assert len(result) == 10


def test_enrich_pnr_quantity():
    """ПНР quantity = 1."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
        ),
    ]
    result = enrich_items(items, "ВК")
    pnr = [w for w in result if w.is_pnr][0]
    assert pnr.quantity == 1


def test_enrich_pnr_unit():
    """ПНР unit = "компл."."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
        ),
    ]
    result = enrich_items(items, "ВК")
    pnr = [w for w in result if w.is_pnr][0]
    assert pnr.unit == "компл."


def test_enrich_pnr_work_type():
    """ПНР work_type = PNR."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
        ),
    ]
    result = enrich_items(items, "ВК")
    pnr = [w for w in result if w.is_pnr][0]
    assert pnr.work_type == WorkType.PNR


def test_enrich_pnr_source_row_ids():
    """ПНР source_row_ids = объединение row_ids системы."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline=Discipline.ВК,
            block="Арматура и КИП",
            system="В1.2",
            work_name="Установка крана",
            unit="шт.",
            quantity=3.0,
            work_type=WorkType.INSTALLATION,
        ),
    ]
    result = enrich_items(items, "ВК")
    pnr = [w for w in result if w.is_pnr][0]
    assert sorted(pnr.source_row_ids) == [1, 2]


def test_enrich_pnr_work_name():
    """ПНР work_name содержит название системы."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
        ),
    ]
    result = enrich_items(items, "ВК")
    pnr = [w for w in result if w.is_pnr][0]
    assert pnr.work_name == 'ПНР на индивидуальные испытания системы "В1.2"'


def test_enrich_complex_participation_work_type():
    """Участие work_type = COMPLEX_TEST."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
        ),
    ]
    result = enrich_items(items, "ВК")
    complex_item = [w for w in result if w.is_complex][0]
    assert complex_item.work_type == WorkType.COMPLEX_TEST


def test_enrich_complex_participation_work_name():
    """Участие work_name содержит название системы."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
        ),
    ]
    result = enrich_items(items, "ВК")
    complex_item = [w for w in result if w.is_complex][0]
    assert (
        complex_item.work_name
        == 'Участие в комплексном (совместном) опробовании системы "В1.2"'
    )


def test_enrich_complex_participation_is_complex():
    """Участие is_complex=True."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
        ),
    ]
    result = enrich_items(items, "ВК")
    complex_item = [w for w in result if w.is_complex][0]
    assert complex_item.is_complex is True


def test_enrich_order_preserved(sample_work_items):
    """Порядок оригинальных WorkItem не нарушен."""
    items = list(sample_work_items)
    result = enrich_items(items, "ВК")
    # Оригинальные WorkItem должны остаться на своих местах
    # (возможно, с вставками после них)
    original_row_ids = [item.source_row_ids[0] for item in items]
    result_row_ids = [
        item.source_row_ids[0]
        for item in result
        if not item.is_pnr and not item.is_complex
    ]
    assert result_row_ids == original_row_ids


def test_enrich_pnr_after_system(sample_work_items):
    """ПНР+участие вставлены после WorkItem системы."""
    items = list(sample_work_items)
    result = enrich_items(items, "ВК")

    # Найдём индексы последних WorkItem каждой системы
    last_v12_idx = None
    last_v13_idx = None
    for i, item in enumerate(items):
        if item.system == "В1.2":
            last_v12_idx = i
        if item.system == "В1.3":
            last_v13_idx = i

    # Найдём индексы ПНР и участия
    pnr_v12_idx = None
    complex_v12_idx = None
    pnr_v13_idx = None
    complex_v13_idx = None

    for i, item in enumerate(result):
        if item.system == "В1.2" and item.is_pnr:
            pnr_v12_idx = i
        if item.system == "В1.2" and item.is_complex:
            complex_v12_idx = i
        if item.system == "В1.3" and item.is_pnr:
            pnr_v13_idx = i
        if item.system == "В1.3" and item.is_complex:
            complex_v13_idx = i

    # ПНР и участие должны быть после WorkItem системы
    assert pnr_v12_idx is not None and pnr_v12_idx > last_v12_idx
    assert complex_v12_idx is not None and complex_v12_idx > last_v12_idx
    assert pnr_v13_idx is not None and pnr_v13_idx > last_v13_idx
    assert complex_v13_idx is not None and complex_v13_idx > last_v13_idx


def test_enrich_no_duplicate_pnr():
    """Если ПНР уже есть — дубликат не создан."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline=Discipline.ВК,
            block="Пусконаладочные работы",
            system="В1.2",
            work_name='ПНР на индивидуальные испытания системы "В1.2"',
            unit="компл.",
            quantity=1,
            work_type=WorkType.PNR,
            is_pnr=True,
        ),
    ]
    result = enrich_items(items, "ВК")
    # Только один ПНР (оригинальный)
    pnr_count = sum(1 for w in result if w.is_pnr)
    assert pnr_count == 1


def test_enrich_no_duplicate_complex_participation():
    """Если участие уже есть — дубликат не создан."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline=Discipline.ВК,
            block="Комплексное опробование",
            system="В1.2",
            work_name='Участие в комплексном (совместном) опробовании системы "В1.2"',
            unit="компл.",
            quantity=1,
            work_type=WorkType.COMPLEX_TEST,
            is_complex=True,
        ),
    ]
    result = enrich_items(items, "ВК")
    # Только одно участие (оригинальное)
    complex_count = sum(1 for w in result if w.is_complex)
    assert complex_count == 1


def test_enrich_empty_system_skipped():
    """Пустой system → нет строк."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="",
            work_name="Монтаж трубы",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
        ),
    ]
    result = enrich_items(items, "ВК")
    # Только оригинальная WorkItem, без обогащения
    assert len(result) == 1
    assert result[0] is items[0]


# ========================
# П9-1: ЧАСТИЧНОЕ ОБОГАЩЕНИЕ
# ========================


def test_p9_1_missing_complex():
    """П9-1: система с ПНР, но без участия → добавляется ТОЛЬКО участие."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="A",
            work_name="x",
            unit="м.п.",
            quantity=1.0,
            work_type=WorkType.MONTAGE,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline=Discipline.ВК,
            block="Пусконаладочные работы",
            system="A",
            work_name="ПНР",
            unit="компл.",
            quantity=1,
            work_type=WorkType.PNR,
            is_pnr=True,
        ),
    ]
    result = enrich_items(items, "ВК")
    assert len(result) == 3
    assert sum(1 for it in result if it.is_pnr) == 1
    assert sum(1 for it in result if it.is_complex) == 1


def test_p9_1_missing_pnr():
    """П9-1: система с участием, но без ПНР → добавляется ТОЛЬКО ПНР."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="A",
            work_name="x",
            unit="м.п.",
            quantity=1.0,
            work_type=WorkType.MONTAGE,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline=Discipline.ВК,
            block="Комплексное опробование",
            system="A",
            work_name="участие",
            unit="компл.",
            quantity=1,
            work_type=WorkType.COMPLEX_TEST,
            is_complex=True,
        ),
    ]
    result = enrich_items(items, "ВК")
    assert len(result) == 3
    assert sum(1 for it in result if it.is_pnr) == 1
    assert sum(1 for it in result if it.is_complex) == 1


# ========================
# П9-2: ПОРЯДОК СИСТЕМ A, B, B, A
# ========================


def test_p9_2_interleaved_systems():
    """П9-2: порядок A,B,B,A не должен путать ПНР/участие местами."""

    def mk(system: str, rid: int) -> WorkItem:
        return WorkItem(
            source_row_ids=[rid],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system=system,
            work_name=f"позиция {rid}",
            unit="м.п.",
            quantity=1.0,
            work_type=WorkType.MONTAGE,
        )

    items = [mk("A", 1), mk("B", 2), mk("B", 3), mk("A", 4)]
    result = enrich_items(items, "ВК")

    pnr_a = next(i for i, it in enumerate(result) if it.is_pnr and it.system == "A")
    pnr_b = next(i for i, it in enumerate(result) if it.is_pnr and it.system == "B")

    # Последняя позиция A (rid=4) — индекс 3, B (rid=3) — индекс 2
    assert pnr_a > 3, f"pnr_A на {pnr_a}, ожидалось > 3"
    assert pnr_b > 2, f"pnr_B на {pnr_b}, ожидалось > 2"
    # Порядок вставки по last_index (A=3 > B=2) — pnr_A идёт после pnr_B
    assert pnr_b < pnr_a, f"pnr_B={pnr_b}, pnr_A={pnr_a}: перепутаны"


def test_p9_2_no_duplicates():
    """П9-2: система с ПНР и участием → ничего не добавляется."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="A",
            work_name="x",
            unit="м.п.",
            quantity=1.0,
            work_type=WorkType.MONTAGE,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline=Discipline.ВК,
            block="Пусконаладочные работы",
            system="A",
            work_name="ПНР",
            unit="компл.",
            quantity=1,
            work_type=WorkType.PNR,
            is_pnr=True,
        ),
        WorkItem(
            source_row_ids=[3],
            discipline=Discipline.ВК,
            block="Комплексное опробование",
            system="A",
            work_name="участие",
            unit="компл.",
            quantity=1,
            work_type=WorkType.COMPLEX_TEST,
            is_complex=True,
        ),
    ]
    result = enrich_items(items, "ВК")
    assert len(result) == 3
    assert sum(1 for it in result if it.is_pnr) == 1
    assert sum(1 for it in result if it.is_complex) == 1
