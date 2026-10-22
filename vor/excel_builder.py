"""Сборщик Excel-файла ВОР из списка WorkItem.

Создаёт xlsx-файл по формату заказчика:
- 5 колонок: A(пустая) | B(пустая) | C(Раздел/Блок/Наименование)
              | D(Ед.изм.) | E(Количество)
- Строки 1–2: шапка документа (шифр, ревизия, дата)
- Строка 3: пустая
- Строка 4: заголовки колонок (1 | 2 | 3 | 4 | 5)
- Строки 5+: данные с иерархией (раздел → блок → позиция)

Поток:
    enricher -> excel_builder -> файл

Пример:
    from vor.excel_builder import build_vor
    from pathlib import Path

    build_vor(
        items, "АТ-РД-ВК-С-00-СО12", "РЕВ. 01", "2026-10-07",
        Path("output.xlsx")
    )
"""

from datetime import date
from pathlib import Path

from loguru import logger
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side

from vor.models import WorkItem

# ========================
# КОНСТАНТЫ СТИЛЕЙ
# ========================

_HEADER_FONT = Font(bold=True, size=12)
_TITLE_FONT = Font(bold=True, size=10)
_SECTION_FONT = Font(bold=True, size=10)
_NORMAL_FONT = Font(size=10)

_THIN_BORDER = Border(
    left=Side(style="thin"),
    right=Side(style="thin"),
    top=Side(style="thin"),
    bottom=Side(style="thin"),
)

_CENTER_ALIGN = Alignment(horizontal="center", vertical="center")
_LEFT_ALIGN = Alignment(horizontal="left", vertical="center")
_RIGHT_ALIGN = Alignment(horizontal="right", vertical="center")

_COLUMN_WIDTHS = {"A": 10, "B": 10, "C": 70, "D": 10, "E": 12}

_HEADER_COLUMNS = ["A", "B", "C", "D", "E"]


def build_vor(
    items: list[WorkItem],
    spec_code: str,
    revision: str,
    date_str: str | None = None,
    output_path: Path | str = "data/output/ВОР.xlsx",
) -> tuple[Path, list[tuple[int, int]]]:
    """Собрать Excel-файл ВОР из списка WorkItem.

    Создаёт xlsx-файл с шапкой документа, заголовками колонок
    и данными, сгруппированными по системе (раздел) и блоку.

    Args:
        items: Список WorkItem (после enricher).
        spec_code: Шифр обозначения (напр. "АТ-РД-ВК-С-00-СО12").
        revision: Ревизия (напр. "РЕВ. 01").
        date_str: Дата в формате YYYY-MM-DD (по умолчанию — сегодня).
        output_path: Путь сохранения xlsx.

    Returns:
        Кортеж (путь к созданному файлу, traceability_rows).
        traceability_rows = [(vor_row, spec_row_id), ...]
        где vor_row — реальная строка в Excel (с учётом разделителей).

    Raises:
        FileNotFoundError: Если не удалось создать файл.
    """
    if date_str is None:
        date_str = date.today().isoformat()

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    logger.info(
        "Сборка Excel: {} позиций, шифр={}, ревизия={}, дата={}",
        len(items),
        spec_code,
        revision,
        date_str,
    )

    wb = Workbook()
    ws = wb.active
    ws.title = "ВОР"

    _apply_header(ws, spec_code, revision, date_str)
    _apply_column_headers(ws)
    traceability_rows = _apply_data(ws, items)
    _apply_formatting(ws)

    wb.save(str(output_path))

    logger.info("Excel-файл сохранён: {}", output_path)

    return output_path, traceability_rows


def _apply_header(ws, spec_code: str, revision: str, date_str: str) -> None:
    """Записать строки 1–2 (шапка документа).

    Строка 1: "Наименование основного комплекта..." | "№ ревизии" | "Дата"
    Строка 2: шифр | ревизия | дата

    Args:
        ws: Рабочий лист openpyxl.
        spec_code: Шифр обозначения.
        revision: Ревизия.
        date_str: Дата в формате YYYY-MM-DD.
    """
    ws.cell(row=1, column=1, value="Наименование основного комплекта рабочих чертежей")
    ws.cell(row=1, column=2, value="№ ревизии")
    ws.cell(row=1, column=3, value="Дата")

    ws.cell(row=2, column=1, value=spec_code)
    ws.cell(row=2, column=2, value=revision)
    ws.cell(row=2, column=3, value=date_str)


def _apply_column_headers(ws) -> None:
    """Записать строку 4 (заголовки 1 | 2 | 3 | 4 | 5).

    Args:
        ws: Рабочий лист openpyxl.
    """
    for col_idx in range(1, 6):
        cell = ws.cell(row=4, column=col_idx, value=str(col_idx))
        cell.font = _TITLE_FONT
        cell.alignment = _CENTER_ALIGN


def _apply_data(ws, items: list[WorkItem]) -> list[tuple[int, int]]:
    """Записать данные (строки 5+) с иерархией раздел→блок→позиция.

    Группирует WorkItem по (system, block) в порядке первого появления.
    Вставляет строки-разделители для каждой системы и каждого блока.

    Args:
        ws: Рабочий лист openpyxl.
        items: Список WorkItem.

    Returns:
        Список traceability: [(vor_row, spec_row_id), ...]
        где vor_row — реальная строка в Excel (с учётом разделителей).
    """
    if not items:
        logger.info("_apply_data: пустой список, пропуск")
        return []

    traceability_rows: list[tuple[int, int]] = []

    # Определяем порядок групп (system, block) по первому появлению
    groups: dict[tuple[str, str | None], list[WorkItem]] = {}
    group_order: list[tuple[str, str | None]] = []
    systems_order: list[str] = []

    for item in items:
        system = item.system
        block = item.block

        if system not in systems_order:
            systems_order.append(system)

        key = (system, block)
        if key not in groups:
            groups[key] = []
            group_order.append(key)
        groups[key].append(item)

    row = 5

    # Определяем последние индексы каждой системы в group_order
    system_last_group: dict[str, int] = {}
    for idx, (system, _block) in enumerate(group_order):
        system_last_group[system] = idx

    # Записываем данные группами
    for idx, (system, block) in enumerate(group_order):
        group_items = groups[(system, block)]

        # Строка раздела (system) — только в начале системы
        if idx == 0 or group_order[idx - 1][0] != system:
            ws.cell(row=row, column=3, value=system)
            row += 1

        # Строка блока
        ws.cell(row=row, column=3, value=block)
        row += 1

        # Позиции
        for item in group_items:
            ws.cell(row=row, column=3, value=item.work_name)
            ws.cell(row=row, column=4, value=item.unit)
            ws.cell(row=row, column=5, value=item.quantity)

            # Сохраняем прослеживаемость для каждой source_row_id
            for spec_row_id in item.source_row_ids:
                traceability_rows.append((row, spec_row_id))

            row += 1

    logger.info("_apply_data: записано {} строк данных", row - 5)

    return traceability_rows


def _apply_formatting(ws) -> None:
    """Применить стили: шрифты, границы, выравнивание, ширины.

    Args:
        ws: Рабочий лист openpyxl.
    """
    # Шапка (строки 1–2)
    for row_idx in (1, 2):
        for col_idx in range(1, 6):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.font = _HEADER_FONT
            cell.alignment = _CENTER_ALIGN
            cell.border = _THIN_BORDER

    # Заголовки колонок (строка 4)
    for col_idx in range(1, 6):
        cell = ws.cell(row=4, column=col_idx)
        cell.font = _TITLE_FONT
        cell.alignment = _CENTER_ALIGN
        cell.border = _THIN_BORDER

    # Применяем стили ко всем заполненным ячейкам
    for row in ws.iter_rows():
        for cell in row:
            if cell.value is not None:
                # Пропускаем строки 1–4 (уже стилизованы)
                if cell.row <= 4:
                    continue

                # Колонка C — разделители (жирные)
                if cell.column == 3:
                    # Проверяем: если в строке заполнены только колонки B/C
                    # и колонка D/E пустые — это разделитель
                    prev_cell = ws.cell(row=cell.row, column=2)
                    next_d = ws.cell(row=cell.row, column=4)
                    next_e = ws.cell(row=cell.row, column=5)

                    if (
                        prev_cell.value is None
                        and next_d.value is None
                        and next_e.value is None
                    ):
                        cell.font = _SECTION_FONT
                    else:
                        cell.font = _NORMAL_FONT

                cell.alignment = _LEFT_ALIGN
                cell.border = _THIN_BORDER

    # Колонка E — числовой формат и выравнивание
    for row in ws.iter_rows(min_col=5, max_col=5):
        cell = row[0]
        if cell.row > 4 and cell.value is not None:
            cell.alignment = _RIGHT_ALIGN
            cell.number_format = "0.00"

    # Ширины колонок
    for col_letter, width in _COLUMN_WIDTHS.items():
        ws.column_dimensions[col_letter].width = width

    logger.info("_apply_formatting: стили применены")
