"""Сборщик Excel-файла ВОР из списка WorkItem.

Создаёт xlsx-файл по формату заказчика (эталон — ``etalon_style.json``):
- 5 колонок: A(скрыта) | B(скрыта) | C(Раздел/Блок/Наименование)
              | D(Ед.изм.) | E(Количество)
- Строки 1–2: шапка документа в колонках C–E (шифр, ревизия, дата)
- Строка 3: пустая
- Строка 4: заголовки колонок 1 | 2 | 3 | 4 | 5
- Строки 5+: данные с иерархией (раздел → блок → позиция)
- Лист «Сопроводительная записка»: правила, расчёт, итоги, ошибки

Поток:
    enricher -> excel_builder -> файл

Пример:
    from vor.excel_builder import build_vor
    from pathlib import Path

    build_vor(
        items, "АТ-РД-ВК-С-00-СО12", "РЕВ. 01", "2026-10-07",
        Path("output.xlsx"), discipline="ВК"
    )
"""

from datetime import date
from pathlib import Path

from loguru import logger
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.worksheet import Worksheet

from vor.models import ValidationError, WorkItem

VOR_BUILDER_VERSION = "0.1.0"

# ========================
# КОНСТАНТЫ СТИЛЕЙ
# ========================

_HEADER_TITLE_FONT = Font(name="Calibri", size=12, bold=True)
_HEADER_LABEL_FONT = Font(name="Calibri", size=11, bold=True)
_COLUMN_HEADER_FONT = Font(name="Arial", size=11, bold=True)
_SECTION_FONT = Font(name="Arial", size=11, bold=True)
_NORMAL_FONT = Font(name="Arial", size=11)

_NOTE_FONT = Font(name="Arial", size=10)
_NOTE_BOLD_FONT = Font(name="Arial", size=10, bold=True)
_NOTE_TITLE_FONT = Font(name="Arial", size=14, bold=True)
_NOTE_SECTION_FONT = Font(name="Arial", size=12, bold=True)

_HEADER_FILL = PatternFill("solid", fgColor="FFD0CFCF")
_COLUMN_HEADER_FILL = PatternFill("solid", fgColor="FFBDD7EE")
_SECTION_FILL = PatternFill("solid", fgColor="FFFFE699")
_BLOCK_FILL = PatternFill("solid", fgColor="FFDEEBF7")

_THIN_BORDER = Border(
    left=Side(style="thin"),
    right=Side(style="thin"),
    top=Side(style="thin"),
    bottom=Side(style="thin"),
)

_CENTER_WRAP_ALIGN = Alignment(horizontal="center", vertical="center", wrap_text=True)
_LEFT_WRAP_ALIGN = Alignment(horizontal="left", vertical="center", wrap_text=True)
_RIGHT_WRAP_ALIGN = Alignment(horizontal="right", vertical="center", wrap_text=True)
_HEADER_ALIGN = Alignment(horizontal="left", vertical="center")
_LEFT_ALIGN = Alignment(horizontal="left", vertical="center")
_RIGHT_ALIGN = Alignment(horizontal="right", vertical="center")

_NOTE_LEFT_WRAP = Alignment(horizontal="left", vertical="top", wrap_text=True)
_NOTE_CENTER = Alignment(horizontal="left", vertical="center", wrap_text=False)
_NOTE_TITLE_ALIGN = Alignment(horizontal="center", vertical="center", wrap_text=True)

# Заголовки секций записки (объединяются A:E)
_NOTE_SECTION_ROWS = (10, 18, 23, 33)

# (ширина, скрыта)
_COLUMN_WIDTHS = {
    "A": (11.4, True),
    "B": (11.7, True),
    "C": (95.14, False),
    "D": (12.86, False),
    "E": (12.86, False),
}

_NOTE_COLUMN_WIDTHS = {"A": 28, "B": 120, "C": 18, "D": 18, "E": 18}

_NOTE_SHEET_TITLE = "Сопроводительная записка"

_HUMAN_BLOCK_NAMES = {
    "Трубопроводная арматура": "Арматура и КИП",
    "Тепловая изоляция": "Тепловая изоляция трубопроводов",
}

_MAX_SUMMARY_BLOCKS = 8


def build_vor(
    items: list[WorkItem],
    spec_code: str,
    revision: str,
    date_str: str | None = None,
    output_path: Path | str = "data/output/ВОР.xlsx",
    *,
    discipline: str = "ВОР",
    spec_path: Path | str | None = None,
    errors: list[ValidationError] | None = None,
    templates_version: str | None = None,
    version: str = VOR_BUILDER_VERSION,
) -> tuple[Path, list[tuple[int, int]]]:
    """Собрать Excel-файл ВОР из списка WorkItem.

    Создаёт xlsx-файл с шапкой документа, заголовками колонок
    и данными, сгруппированными по системе (раздел) и блоку.
    Дополнительно создаётся лист «Сопроводительная записка».

    Args:
        items: Список WorkItem (после enricher).
        spec_code: Шифр обозначения (напр. "АТ-РД-ВК-С-00-СО12").
        revision: Ревизия (напр. "РЕВ. 01").
        date_str: Дата в формате YYYY-MM-DD (по умолчанию — сегодня).
        output_path: Путь сохранения xlsx.
        discipline: Код дисциплины — имя основного листа.
        spec_path: Путь к исходной СО (для сопроводительной записки).
        errors: Ошибки валидации (для сопроводительной записки).
        templates_version: Версия шаблонов генератора.
        version: Версия vor-builder.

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
        "Сборка Excel: {} позиций, шифр={}, ревизия={}, дата={}, лист={}",
        len(items),
        spec_code,
        revision,
        date_str,
        discipline,
    )

    wb = Workbook()
    ws = wb.active
    ws.title = discipline if discipline else "ВОР"

    _apply_header(ws, spec_code, revision, date_str)
    _apply_column_headers(ws)
    traceability_rows = _apply_data(ws, items)
    _apply_formatting(ws)

    _build_note_sheet(
        wb,
        items=items,
        spec_code=spec_code,
        revision=revision,
        date_str=date_str,
        discipline=discipline,
        spec_path=spec_path,
        errors=errors,
        templates_version=templates_version,
        version=version,
    )

    wb.save(str(output_path))

    logger.info("Excel-файл сохранён: {}", output_path)

    return output_path, traceability_rows


def _apply_header(ws, spec_code: str, revision: str, date_str: str) -> None:
    """Записать строки 1–2 (шапка документа) в колонки C–E.

    Строка 1: "Наименование основного комплекта..." | "№ ревизии" | "Дата"
    Строка 2: шифр | ревизия | дата

    Args:
        ws: Рабочий лист openpyxl.
        spec_code: Шифр обозначения.
        revision: Ревизия.
        date_str: Дата в формате YYYY-MM-DD.
    """
    ws.cell(row=1, column=3, value="Наименование основного комплекта рабочих чертежей")
    ws.cell(row=1, column=4, value="№ ревизии")
    ws.cell(row=1, column=5, value="Дата")

    ws.cell(row=2, column=3, value=spec_code)
    ws.cell(row=2, column=4, value=revision)
    ws.cell(row=2, column=5, value=date_str)


def _apply_column_headers(ws) -> None:
    """Записать строку 4 (заголовки 1 | 2 | 3 | 4 | 5).

    Args:
        ws: Рабочий лист openpyxl.
    """
    for col_idx in range(1, 6):
        cell = ws.cell(row=4, column=col_idx, value=str(col_idx))
        cell.font = _COLUMN_HEADER_FONT
        cell.alignment = _CENTER_WRAP_ALIGN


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

    # Записываем данные группами
    for idx, (system, block) in enumerate(group_order):
        group_items = groups[(system, block)]

        # Строка раздела (system) — только в начале системы
        if idx == 0 or group_order[idx - 1][0] != system:
            cell_c = ws.cell(row=row, column=3, value=system)
            cell_c.fill = _SECTION_FILL
            row += 1

        # Строка блока
        cell_c = ws.cell(row=row, column=3, value=block)
        cell_c.fill = _BLOCK_FILL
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
    # Шапка (строки 1–2) — только колонки C–E
    for row_idx in (1, 2):
        for col_idx in (3, 4, 5):
            cell = ws.cell(row=row_idx, column=col_idx)
            if row_idx == 1 and col_idx != 3:
                cell.font = _HEADER_LABEL_FONT
            else:
                cell.font = _HEADER_TITLE_FONT
            cell.alignment = _HEADER_ALIGN
            cell.border = _THIN_BORDER
            cell.fill = _HEADER_FILL

    ws.cell(row=2, column=5).number_format = "DD.MM.YYYY"

    # Заголовки колонок (строка 4) — A–E
    for col_idx in range(1, 6):
        cell = ws.cell(row=4, column=col_idx)
        cell.font = _COLUMN_HEADER_FONT
        cell.alignment = _CENTER_WRAP_ALIGN
        cell.border = _THIN_BORDER
        cell.fill = _COLUMN_HEADER_FILL

    # Данные (строки 5+)
    for row_idx in range(5, ws.max_row + 1):
        cell_c = ws.cell(row=row_idx, column=3)
        cell_d = ws.cell(row=row_idx, column=4)
        cell_e = ws.cell(row=row_idx, column=5)

        if cell_c.value is None and cell_d.value is None and cell_e.value is None:
            continue

        if cell_c.value is not None:
            is_separator = cell_d.value is None and cell_e.value is None
            cell_c.font = _SECTION_FONT if is_separator else _NORMAL_FONT
            cell_c.alignment = _LEFT_WRAP_ALIGN
            cell_c.border = _THIN_BORDER

        if cell_d.value is not None:
            cell_d.font = _NORMAL_FONT
            cell_d.alignment = _CENTER_WRAP_ALIGN
            cell_d.border = _THIN_BORDER

        if cell_e.value is not None:
            cell_e.font = _NORMAL_FONT
            cell_e.alignment = _RIGHT_WRAP_ALIGN
            cell_e.border = _THIN_BORDER
            cell_e.number_format = "0.00"

    # Ширины и видимость колонок
    for col_letter, (width, hidden) in _COLUMN_WIDTHS.items():
        dimension = ws.column_dimensions[col_letter]
        dimension.width = width
        dimension.hidden = hidden

    logger.info("_apply_formatting: стили применены")


def _build_note_sheet(
    wb,
    *,
    items: list[WorkItem],
    spec_code: str,
    revision: str,
    date_str: str,
    discipline: str,
    spec_path: Path | str | None,
    errors: list[ValidationError] | None,
    templates_version: str | None,
    version: str,
) -> Worksheet:
    """Создать лист «Сопроводительная записка».

    Args:
        wb: Книга openpyxl.
        items: Список WorkItem.
        spec_code: Шифр обозначения.
        revision: Ревизия.
        date_str: Дата ревизии.
        discipline: Код дисциплины.
        spec_path: Путь к исходной СО.
        errors: Ошибки валидации.
        templates_version: Версия шаблонов генератора.
        version: Версия vor-builder.

    Returns:
        Созданный рабочий лист.
    """
    ws = wb.create_sheet(_NOTE_SHEET_TITLE)
    errors = errors or []
    bold_cells: set[str] = set()

    def put(row: int, column: int, value, bold: bool = False):
        cell = ws.cell(row=row, column=column, value=value)
        if bold:
            bold_cells.add(cell.coordinate)
        return cell

    put(1, 1, "Сопроводительная записка к ведомости объёмов работ", bold=True)

    put(3, 1, "Шифр РД")
    put(3, 2, spec_code)
    put(4, 1, "Ревизия")
    put(4, 2, revision)
    put(5, 1, "Дата ревизии")
    put(5, 2, date_str)
    put(6, 1, "Дисциплина")
    put(6, 2, discipline)
    put(7, 1, "Источник (СО)")
    put(7, 2, str(spec_path) if spec_path else "—")
    put(8, 1, "Сформировано")
    put(8, 2, f"{date.today()}, vor-builder {version}")

    put(10, 1, "Как сформирована ведомость", bold=True)
    put(11, 1, "Состав работ")
    put(
        11,
        2,
        "Монтаж и установка объединены в одну строку; изоляция труб "
        "показана внутри монтажа трубопроводов — так требует "
        "замечание №3",
    )
    put(12, 1, "Фланцы")
    put(
        12,
        2,
        "Фланцы отнесены к разделу «Арматура и КИП»; три фланца "
        "из раздела СО «Оборудование» оставлены в «Оборудовании»",
    )
    put(13, 1, "Счётчики и узлы учёта")
    put(
        13,
        2,
        "Отдельного блока нет.\n"
        "Счётчики и узлы учёта отнесены к разделу «Арматура и КИП»",
    )
    put(14, 1, "Фасонные изделия")
    put(
        14,
        2,
        "Отводы, тройники, переходы, муфты и колена учтены " "в разделе «Трубопроводы»",
    )
    put(15, 1, "Метраж труб")
    put(
        15,
        2,
        "Количество труб принято по СО без надбавки; коэффициент 1,07 "
        "применяется только к кабелю",
    )
    put(16, 1, "Наименования")
    put(
        16,
        2,
        "Материал добавляется в наименование, только если он указан "
        "в СО; иначе строка попадает в предупреждения",
    )

    put(18, 1, "Расчёт количеств", bold=True)
    put(19, 1, "Количество")
    put(19, 2, "Сумма количества по группе позиций")
    put(20, 1, "Ключ группировки")
    put(
        20,
        2,
        "Блок, система, тип или марка, материал, диаметр, "
        "единица измерения, наименование",
    )
    put(21, 1, "Коэффициент")
    put(21, 2, "1,0 для труб; 1,07 — только для кабеля и воздуховодов")

    put(23, 1, "Итоги по блокам: позиций / сумма количества", bold=True)

    block_order: list[str] = []
    block_stats: dict[str, dict[str, list]] = {}
    for item in items:
        raw_block = item.block or "—"
        block = _HUMAN_BLOCK_NAMES.get(raw_block, raw_block)
        if block not in block_stats:
            block_stats[block] = {}
            block_order.append(block)
        unit = item.unit or "—"
        stat = block_stats[block].setdefault(unit, [0, 0.0])
        stat[0] += 1
        stat[1] += item.quantity

    for offset, block in enumerate(block_order[:_MAX_SUMMARY_BLOCKS]):
        units = block_stats[block]
        count = sum(int(stat[0]) for stat in units.values())
        summary = "; ".join(
            f"{unit}: {round(stat[1], 2)}" for unit, stat in units.items()
        )
        put(24 + offset, 1, block)
        put(24 + offset, 2, count)
        put(24 + offset, 3, summary)

    insulation_mp = sum(
        item.quantity
        for item in items
        if item.block == "Тепловая изоляция трубопроводов" and item.unit == "м.п."
    )
    put(32, 1, "Изоляция трубопроводов, м.п.")
    put(32, 3, round(insulation_mp, 2))

    put(33, 1, "Предупреждения проверки: тип / количество", bold=True)
    put(34, 1, "Не указан материал")
    put(34, 2, "предупреждение")
    put(34, 3, len([e for e in errors if e.rule_id == "GEN-003"]))
    put(35, 1, "Критические")
    put(35, 2, "—")
    put(35, 3, len([e for e in errors if e.severity == "critical"]))
    put(36, 1, "Пояснение")
    put(
        36,
        2,
        "Предупреждения не блокируют выпуск: в СО для части труб "
        "не указан материал, поэтому в наименовании он не приводится.\n"
        "Материал можно уточнить в СО или вручную.",
    )

    put(37, 1, "Версия шаблонов")
    put(37, 2, templates_version or "—")
    put(38, 1, "Версия vor-builder")
    put(38, 2, version)

    # Записка — отдельный текстовый лист: объединение и переносы
    # разрешены (запрет merge/ALT+ENTER относится только к листу ВОР).
    ws.merge_cells("A1:E1")
    for row_idx in _NOTE_SECTION_ROWS:
        ws.merge_cells(f"A{row_idx}:E{row_idx}")

    section_cells = {f"A{row_idx}" for row_idx in _NOTE_SECTION_ROWS}

    # Стили: только заполненные ячейки
    for row in ws.iter_rows():
        for cell in row:
            if cell.value is None:
                continue
            cell.border = _THIN_BORDER
            if cell.coordinate == "A1":
                cell.font = _NOTE_TITLE_FONT
                cell.alignment = _NOTE_TITLE_ALIGN
                continue
            if cell.coordinate in section_cells:
                cell.font = _NOTE_SECTION_FONT
                cell.fill = _BLOCK_FILL
                cell.alignment = _NOTE_CENTER
                continue
            if cell.coordinate in bold_cells:
                cell.font = _NOTE_BOLD_FONT
            else:
                cell.font = _NOTE_FONT
            col = cell.column
            if col in (1, 2):
                cell.alignment = _NOTE_LEFT_WRAP
            elif isinstance(cell.value, (int, float)):
                cell.alignment = _RIGHT_ALIGN
            else:
                cell.alignment = _NOTE_CENTER

    for col_letter, width in _NOTE_COLUMN_WIDTHS.items():
        ws.column_dimensions[col_letter].width = width

    logger.info("_build_note_sheet: лист «{}» создан", _NOTE_SHEET_TITLE)

    return ws
