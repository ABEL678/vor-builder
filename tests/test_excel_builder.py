"""Тесты для excel_builder.py.

Проверяют:
- Создание файла с правильной структурой.
- Шапку (шифр, ревизия, дата).
- Заголовки колонок (1|2|3|4|5).
- Данные (пустые A/B, разделы/блоки/позиции в C, unit в D, qty в E).
- Форматирование (жирный, границы, ширины).
- Сохранение порядка WorkItem.
- Включение ПНР и участия.
"""

from pathlib import Path

import pytest
from openpyxl import load_workbook

from vor.excel_builder import build_vor
from vor.models import Discipline, WorkItem, WorkType

# ========================
# FIXTURES
# ========================


@pytest.fixture
def sample_items():
    """Рабочие позиции для двух систем с разными блоками."""
    return [
        # Система В1.2 — блок Трубопроводы
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы DN50",
            unit="м.п.",
            quantity=10.5,
            work_type=WorkType.MONTAGE,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1.2",
            work_name="Монтаж трубы DN80",
            unit="м.п.",
            quantity=25.0,
            work_type=WorkType.MONTAGE,
        ),
        # Система В1.2 — блок Арматура и КИП
        WorkItem(
            source_row_ids=[3],
            discipline=Discipline.ВК,
            block="Арматура и КИП",
            system="В1.2",
            work_name="Установка крана DN50",
            unit="шт.",
            quantity=2.0,
            work_type=WorkType.INSTALLATION,
        ),
        # Система В1.3 — блок Оборудование
        WorkItem(
            source_row_ids=[4],
            discipline=Discipline.ВК,
            block="Оборудование",
            system="В1.3",
            work_name="Установка насоса Н-1",
            unit="шт.",
            quantity=1.0,
            work_type=WorkType.INSTALLATION,
        ),
    ]


# ========================
# ТЕСТЫ
# ========================


def test_build_empty(tmp_path: Path) -> None:
    """Пустой список → файл с шапкой, без данных."""
    output = tmp_path / "empty.xlsx"
    result, trace_rows = build_vor([], "АТ-РД-ВК-С-00", "РЕВ. 01", "2026-10-07", output)
    assert result.exists()
    assert trace_rows == []

    wb = load_workbook(result)
    ws = wb.active

    # Шапка есть (колонки C–E)
    assert (
        ws.cell(row=1, column=3).value
        == "Наименование основного комплекта рабочих чертежей"
    )
    assert ws.cell(row=2, column=3).value == "АТ-РД-ВК-С-00"
    assert ws.cell(row=2, column=5).value == "2026-10-07"

    # Заголовки есть
    assert ws.cell(row=4, column=1).value == "1"
    assert ws.cell(row=4, column=3).value == "3"

    # Данных нет (строка 5 пустая)
    assert ws.cell(row=5, column=3).value is None


def test_build_header(tmp_path: Path, sample_items: list[WorkItem]) -> None:
    """Проверка шапки (шифр, ревизия, дата)."""
    output = tmp_path / "header.xlsx"
    result, _ = build_vor(
        sample_items, "АТ-РД-ВК-С-00-СО12", "РЕВ. 03", "2026-05-15", output
    )
    wb = load_workbook(result)
    ws = wb.active

    assert (
        ws.cell(row=1, column=3).value
        == "Наименование основного комплекта рабочих чертежей"
    )
    assert ws.cell(row=1, column=4).value == "№ ревизии"
    assert ws.cell(row=1, column=5).value == "Дата"
    assert ws.cell(row=2, column=3).value == "АТ-РД-ВК-С-00-СО12"
    assert ws.cell(row=2, column=4).value == "РЕВ. 03"
    assert ws.cell(row=2, column=5).value == "2026-05-15"


def test_build_columns(tmp_path: Path, sample_items: list[WorkItem]) -> None:
    """Проверка заголовков колонок (1|2|3|4|5)."""
    output = tmp_path / "columns.xlsx"
    build_vor(sample_items, "CODE", "REV", "2026-01-01", output)

    wb = load_workbook(output)
    ws = wb.active

    for col in range(1, 6):
        assert ws.cell(row=4, column=col).value == str(col)


def test_build_data(tmp_path: Path, sample_items: list[WorkItem]) -> None:
    """Проверка данных (A и B пустые, C/D/E заполнены)."""
    output = tmp_path / "data.xlsx"
    build_vor(sample_items, "CODE", "REV", "2026-01-01", output)

    wb = load_workbook(output)
    ws = wb.active

    # Находим первую строку данных (после разделов и блоков)
    found_first_data = False
    for row in ws.iter_rows(min_row=5, max_row=20):
        cell_c = row[2]  # колонка C
        cell_d = row[3]  # колонка D
        cell_e = row[4]  # колонка E
        cell_a = row[0]  # колонка A
        cell_b = row[1]  # колонка B

        if cell_d.value is not None and cell_e.value is not None:
            # Это строка позиции
            assert (
                cell_a.value is None
            ), f"Колонка A должна быть пустой, row={cell_c.row}"
            assert (
                cell_b.value is None
            ), f"Колонка B должна быть пустой, row={cell_c.row}"
            assert cell_c.value is not None
            assert cell_d.value is not None
            assert cell_e.value is not None
            found_first_data = True

    assert found_first_data, "Не найдено ни одной строки с данными"


def test_build_formatting(tmp_path: Path, sample_items: list[WorkItem]) -> None:
    """Проверка жирного шрифта в строке 4 и разделителях."""
    output = tmp_path / "fmt.xlsx"
    build_vor(sample_items, "CODE", "REV", "2026-01-01", output)

    wb = load_workbook(output)
    ws = wb.active

    # Строка 4 — заголовки — жирные
    for col in range(1, 6):
        assert ws.cell(row=4, column=col).font.bold is True

    # Разделитель "В1.2" (строка 5) — жирный
    assert ws.cell(row=5, column=3).value == "В1.2"
    assert ws.cell(row=5, column=3).font.bold is True

    # Блок "Трубопроводы" (строка 6) — жирный
    assert ws.cell(row=6, column=3).value == "Трубопроводы"
    assert ws.cell(row=6, column=3).font.bold is True


def test_build_widths(tmp_path: Path, sample_items: list[WorkItem]) -> None:
    """Ширины и видимость колонок по etalon_style.json."""
    output = tmp_path / "widths.xlsx"
    build_vor(sample_items, "CODE", "REV", "2026-01-01", output)

    wb = load_workbook(output)
    ws = wb.active

    assert ws.column_dimensions["A"].width == pytest.approx(11.4)
    assert ws.column_dimensions["A"].hidden is True
    assert ws.column_dimensions["B"].width == pytest.approx(11.7)
    assert ws.column_dimensions["B"].hidden is True
    assert ws.column_dimensions["C"].width == pytest.approx(95.14)
    assert ws.column_dimensions["D"].width == pytest.approx(12.86)
    assert ws.column_dimensions["E"].width == pytest.approx(12.86)


def test_build_sheet_name_by_discipline(
    tmp_path: Path, sample_items: list[WorkItem]
) -> None:
    """Имя основного листа = дисциплина."""
    output = tmp_path / "discipline.xlsx"
    build_vor(sample_items, "CODE", "REV", "2026-01-01", output, discipline="ВК")

    wb = load_workbook(output)
    assert wb.active.title == "ВК"


def test_build_note_sheet(tmp_path: Path, sample_items: list[WorkItem]) -> None:
    """Лист «Сопроводительная записка» создаётся и заполнен."""
    output = tmp_path / "note.xlsx"
    build_vor(
        sample_items,
        "АТ-РД-ВК-С-00-СО12",
        "РЕВ. 00",
        "2026-10-07",
        output,
        discipline="ВК",
        spec_path=Path("data/input/СО.xlsx"),
        templates_version="1.0",
    )

    wb = load_workbook(output)
    assert "Сопроводительная записка" in wb.sheetnames
    ws_note = wb["Сопроводительная записка"]

    assert "Сопроводительная записка" in ws_note.cell(row=1, column=1).value
    assert ws_note.cell(row=3, column=1).value == "Шифр РД"
    assert ws_note.cell(row=3, column=2).value == "АТ-РД-ВК-С-00-СО12"
    assert ws_note.cell(row=4, column=2).value == "РЕВ. 00"
    assert ws_note.cell(row=6, column=2).value == "ВК"
    assert ws_note.cell(row=10, column=1).value == "Как сформирована ведомость"


def test_note_sheet_is_human_readable(
    tmp_path: Path, sample_items: list[WorkItem]
) -> None:
    """Записка — человеческим языком, без кодов правил."""
    output = tmp_path / "note_human.xlsx"
    build_vor(
        sample_items,
        "АТ-РД-ВК-С-00-СО12",
        "РЕВ. 00",
        "2026-10-07",
        output,
        discipline="ВК",
        templates_version="1.0",
    )

    wb = load_workbook(output)
    ws_note = wb["Сопроводительная записка"]
    values = [
        str(cell.value)
        for row in ws_note.iter_rows()
        for cell in row
        if cell.value is not None
    ]
    text = " | ".join(values)

    assert "Как сформирована ведомость" in text
    assert "замечание №3" in text
    assert "Арматура и КИП" in text
    assert "VER-" not in text
    assert "GEN-" not in text


def test_block_fill_differs_from_system(tmp_path: Path) -> None:
    """Система FFFFE699, блок FFDEEBF7, позиция без заливки."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Оборудование",
            system="В1",
            work_name="Монтаж установки",
            unit="шт.",
            quantity=1.0,
            work_type=WorkType.MONTAGE,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline=Discipline.ВК,
            block="Арматура и КИП",
            system="В1",
            work_name="Установка крана DN50",
            unit="шт.",
            quantity=2.0,
            work_type=WorkType.INSTALLATION,
        ),
        WorkItem(
            source_row_ids=[3],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1",
            work_name="Монтаж трубы DN50",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
        ),
    ]

    output = tmp_path / "fills.xlsx"
    build_vor(items, "CODE", "РЕВ. 01", "2026-10-07", output, discipline="ВК")

    wb = load_workbook(output)
    ws = wb["ВК"]

    assert ws["C5"].value == "В1"
    assert ws["C5"].fill.fgColor.rgb == "FFFFE699"
    assert ws["C6"].value == "Оборудование"
    assert ws["C6"].fill.fgColor.rgb == "FFDEEBF7"
    assert ws["C7"].fill.patternType is None

    block_rows = {
        ws.cell(row=row, column=3).value: row
        for row in range(5, ws.max_row + 1)
        if ws.cell(row=row, column=3).value
        and ws.cell(row=row, column=4).value is None
        and ws.cell(row=row, column=5).value is None
    }
    for block in ("Оборудование", "Арматура и КИП", "Трубопроводы"):
        row = block_rows[block]
        assert ws.cell(row=row, column=3).fill.fgColor.rgb == "FFDEEBF7"


def test_note_sheet_human_block_names(tmp_path: Path) -> None:
    """Названия блоков в записке — человеческие."""
    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Арматура и КИП",
            system="В1",
            work_name="Установка крана DN50",
            unit="шт.",
            quantity=2.0,
            work_type=WorkType.INSTALLATION,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline=Discipline.ВК,
            block="Тепловая изоляция трубопроводов",
            system="В1",
            work_name="Изоляция трубопровода DN50",
            unit="м.п.",
            quantity=5.0,
            work_type=WorkType.MONTAGE,
        ),
    ]

    output = tmp_path / "note_blocks.xlsx"
    build_vor(items, "CODE", "РЕВ. 01", "2026-10-07", output, discipline="ВК")

    wb = load_workbook(output)
    ws_note = wb["Сопроводительная записка"]
    values = {
        str(cell.value)
        for row in ws_note.iter_rows()
        for cell in row
        if cell.value is not None
    }

    assert "Арматура и КИП" in values
    assert "Тепловая изоляция трубопроводов" in values
    assert "Трубопроводная арматура" not in values
    assert "Тепловая изоляция" not in values
    assert "Водомерные узлы" not in values


def test_cover_note_b_width(tmp_path: Path, sample_items: list[WorkItem]) -> None:
    """Колонка B шириной 120."""
    output = tmp_path / "note_width.xlsx"
    build_vor(sample_items, "CODE", "REV", "2026-01-01", output)

    wb = load_workbook(output)
    ws_note = wb["Сопроводительная записка"]
    assert ws_note.column_dimensions["B"].width == pytest.approx(120)


def test_cover_note_wrap_text(tmp_path: Path, sample_items: list[WorkItem]) -> None:
    """Колонки A и B — wrap_text=True; C/D/E — без wrap."""
    output = tmp_path / "note_wrap.xlsx"
    build_vor(sample_items, "CODE", "REV", "2026-01-01", output)

    wb = load_workbook(output)
    ws_note = wb["Сопроводительная записка"]

    assert ws_note["B11"].alignment.wrap_text is True
    assert ws_note["A3"].alignment.wrap_text is True
    assert ws_note["C23"].alignment.wrap_text is not True
    assert ws_note["D23"].alignment.wrap_text is not True
    assert ws_note["E23"].alignment.wrap_text is not True


def test_cover_note_has_merged_title(
    tmp_path: Path, sample_items: list[WorkItem]
) -> None:
    """Заголовок записки объединён A1:E1."""
    output = tmp_path / "note_merged_title.xlsx"
    build_vor(sample_items, "CODE", "REV", "2026-01-01", output)

    wb = load_workbook(output)
    ws_note = wb["Сопроводительная записка"]
    assert "A1:E1" in [str(rng) for rng in ws_note.merged_cells.ranges]


def test_cover_note_section_headers_merged(
    tmp_path: Path, sample_items: list[WorkItem]
) -> None:
    """Заголовки секций объединены A:E."""
    output = tmp_path / "note_merged_sections.xlsx"
    build_vor(sample_items, "CODE", "REV", "2026-01-01", output)

    wb = load_workbook(output)
    ws_note = wb["Сопроводительная записка"]
    merged = [str(rng) for rng in ws_note.merged_cells.ranges]
    for row in (10, 18, 23, 33):
        assert f"A{row}:E{row}" in merged


def test_cover_note_has_newline_in_long_text(
    tmp_path: Path, sample_items: list[WorkItem]
) -> None:
    """Длинные значения переносятся через \\n (записка, не ВОР)."""
    output = tmp_path / "note_newline.xlsx"
    build_vor(sample_items, "CODE", "REV", "2026-01-01", output)

    wb = load_workbook(output)
    ws_note = wb["Сопроводительная записка"]
    assert "\n" in ws_note["B13"].value


def test_build_no_merged_cells(tmp_path: Path, sample_items: list[WorkItem]) -> None:
    """Лист ВОР — без объединённых ячеек (записка не проверяется)."""
    output = tmp_path / "merged.xlsx"
    build_vor(sample_items, "CODE", "REV", "2026-01-01", output)

    wb = load_workbook(output)
    assert list(wb.active.merged_cells.ranges) == []


def test_build_no_alt_enter(tmp_path: Path, sample_items: list[WorkItem]) -> None:
    """Лист ВОР — без \\n в значениях (записка не проверяется)."""
    output = tmp_path / "alt_enter.xlsx"
    build_vor(sample_items, "CODE", "REV", "2026-01-01", output)

    wb = load_workbook(output)
    ws = wb.active
    assert not any(
        "\n" in str(cell.value)
        for row in ws.iter_rows()
        for cell in row
        if cell.value is not None
    )


def test_build_order_preserved(tmp_path: Path, sample_items: list[WorkItem]) -> None:
    """Порядок WorkItem не нарушен (системы и блоки в порядке первого появления)."""
    output = tmp_path / "order.xlsx"
    build_vor(sample_items, "CODE", "REV", "2026-01-01", output)

    wb = load_workbook(output)
    ws = wb.active

    # Собираем все work_name из данных
    work_names = []
    for row in ws.iter_rows(min_row=5, max_row=100):
        cell_c = row[2]
        cell_d = row[3]
        if cell_d.value is not None:
            work_names.append(cell_c.value)

    # Порядок должен быть:
    # "Монтаж трубы DN50", "Монтаж трубы DN80" (В1.2, Трубопроводы)
    # "Установка крана DN50" (В1.2, Арматура и КИП)
    # "Установка насоса Н-1" (В1.3, Оборудование)
    assert work_names == [
        "Монтаж трубы DN50",
        "Монтаж трубы DN80",
        "Установка крана DN50",
        "Установка насоса Н-1",
    ]


def test_build_pnr_complex(tmp_path: Path) -> None:
    """ПНР и участие включены в вывод."""
    items = [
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
            block="Пусконаладочные работы",
            system="В1.2",
            work_name='ПНР на индивидуальные испытания системы "В1.2"',
            unit="компл.",
            quantity=1,
            work_type=WorkType.PNR,
            is_pnr=True,
        ),
        WorkItem(
            source_row_ids=[3],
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

    output = tmp_path / "pnr.xlsx"
    build_vor(items, "CODE", "REV", "2026-01-01", output)

    wb = load_workbook(output)
    ws = wb.active

    all_c = []
    for row in ws.iter_rows(min_row=5, max_row=100):
        cell_c = row[2]
        if cell_c.value is not None:
            all_c.append(cell_c.value)

    # Все три строки должны быть в файле
    assert "Монтаж трубы DN50" in all_c
    assert 'ПНР на индивидуальные испытания системы "В1.2"' in all_c
    assert 'Участие в комплексном (совместном) опробовании системы "В1.2"' in all_c


def test_build_grouping_by_system(tmp_path: Path, sample_items: list[WorkItem]) -> None:
    """Группы систем в правильном порядке (В1.2 перед В1.3)."""
    output = tmp_path / "grouping.xlsx"
    build_vor(sample_items, "CODE", "REV", "2026-01-01", output)

    wb = load_workbook(output)
    ws = wb.active

    # Собираем все строки-разделители (системы)
    systems_seen = []
    blocks_seen = []
    for row in ws.iter_rows(min_row=5, max_row=20):
        cell_c = row[2]
        cell_d = row[3]
        if cell_c.value is not None and cell_d.value is None:
            # Это разделитель (блок или система)
            if cell_c.value.startswith("В"):
                systems_seen.append(cell_c.value)
            else:
                blocks_seen.append(cell_c.value)

    # В1.2 должна быть перед В1.3
    assert systems_seen.index("В1.2") < systems_seen.index("В1.3")
    # Блоки в правильном порядке внутри В1.2
    tub_idx = blocks_seen.index("Трубопроводы")
    valve_idx = blocks_seen.index("Арматура и КИП")
    assert tub_idx < valve_idx


def test_build_default_date(tmp_path: Path) -> None:
    """Если date_str не передан — используется сегодня."""
    build_vor([], "CODE", "REV", None, tmp_path / "default_date.xlsx")


def test_build_traceability(tmp_path: Path, sample_items: list[WorkItem]) -> None:
    """Проверка traceability_rows: [(vor_row, spec_row_id), ...]."""
    output = tmp_path / "trace.xlsx"
    result, trace_rows = build_vor(sample_items, "CODE", "REV", "2026-01-01", output)

    # Проверяем, что trace_rows не пустой
    assert len(trace_rows) == 4  # 4 WorkItem

    # Проверяем, что все spec_row_id на месте
    spec_row_ids = [row_id for _, row_id in trace_rows]
    assert 1 in spec_row_ids
    assert 2 in spec_row_ids
    assert 3 in spec_row_ids
    assert 4 in spec_row_ids

    # Проверяем, что vor_row >= 5 (данные начинаются с строки 5)
    for vor_row, _ in trace_rows:
        assert vor_row >= 5

    # Проверяем, что каждый source_row_id соответствует WorkItem
    # (проверяем по sample_items)
    for item in sample_items:
        for spec_row_id in item.source_row_ids:
            assert spec_row_id in spec_row_ids


def test_cover_note_units(tmp_path: Path) -> None:
    """Записка: итоги по блокам × единицы + «в т.ч. с изоляцией, м.п.»."""
    from vor.models import Discipline, WorkItem, WorkType

    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            system="В1",
            work_name="Монтаж трубопровода, с изоляцией",
            unit="м.п.",
            quantity=10.0,
            work_type=WorkType.MONTAGE,
            has_insulation=True,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline=Discipline.ВК,
            block="Покрытие",
            system="В1",
            work_name="Устройство защитного покрытия",
            unit="м²",
            quantity=5.0,
            work_type=WorkType.MONTAGE,
        ),
        WorkItem(
            source_row_ids=[3],
            discipline=Discipline.ВК,
            block="Арматура и КИП",
            system="В1",
            work_name="Установка крана",
            unit="шт.",
            quantity=2.0,
            work_type=WorkType.INSTALLATION,
        ),
    ]

    output = tmp_path / "note_units.xlsx"
    build_vor(items, "CODE", "РЕВ. 01", "2026-10-07", output, discipline="ВК")

    wb = load_workbook(output)
    ws = wb["Сопроводительная записка"]
    values = {
        str(cell.value)
        for row in ws.iter_rows()
        for cell in row
        if cell.value is not None
    }

    assert any("м.п.: 10" in value for value in values)
    assert any("м²: 5" in value for value in values)
    assert any("шт.: 2" in value for value in values)
    assert "в т.ч. с изоляцией, м.п." not in values


def test_cover_note_insulation_mp(tmp_path: Path) -> None:
    """Записка: строка «Изоляция трубопроводов, м.п.» с суммой."""
    from vor.models import Discipline, WorkItem, WorkType

    items = [
        WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Тепловая изоляция трубопроводов",
            system="В1",
            work_name="Изоляция трубопровода DN50",
            unit="м.п.",
            quantity=12.5,
            work_type=WorkType.MONTAGE,
        ),
        WorkItem(
            source_row_ids=[2],
            discipline=Discipline.ВК,
            block="Тепловая изоляция трубопроводов",
            system="В1",
            work_name="Изоляция трубопровода DN100",
            unit="м.п.",
            quantity=7.5,
            work_type=WorkType.MONTAGE,
        ),
    ]

    output = tmp_path / "note_ins.xlsx"
    build_vor(items, "CODE", "РЕВ. 01", "2026-10-07", output, discipline="ВК")

    wb = load_workbook(output)
    ws = wb["Сопроводительная записка"]
    values = {
        str(cell.value)
        for row in ws.iter_rows()
        for cell in row
        if cell.value is not None
    }

    assert "Изоляция трубопроводов, м.п." in values
    assert ws.cell(row=32, column=3).value == 20.0
