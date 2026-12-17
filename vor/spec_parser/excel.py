"""Чтение листа Excel в DataFrame для парсера СО."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd
from loguru import logger

from vor.exceptions import SpecParseError


def _read_excel(
    file_path: str | Path,
    sheet_name: str | int = 0,
) -> pd.DataFrame:
    """Прочитать xlsx через openpyxl (data_only=True) → pandas DataFrame.

    Используем openpyxl напрямую, чтобы получить значения формул
    (data_only=True) и объединённые ячейки (merge_cells=True).

    Args:
        file_path: Путь к xlsx-файлу.
        sheet_name: Имя или индекс листа.

    Returns:
        DataFrame с прочитанными данными.

    Raises:
        SpecParseError: Если лист не найден.
    """
    try:
        wb = openpyxl.load_workbook(
            str(file_path),
            read_only=False,
            data_only=True,
        )
    except Exception as exc:
        raise SpecParseError(f"Не удалось открыть файл: {exc}") from exc

    # Находим нужный лист
    ws: openpyxl.worksheet.worksheet.Worksheet
    if isinstance(sheet_name, int):
        try:
            ws = wb.worksheets[sheet_name]
        except IndexError as err:
            wb.close()
            raise SpecParseError(
                f"Лист с индексом '{sheet_name}' не найден: {file_path}"
            ) from err
    else:
        if sheet_name not in wb.sheetnames:
            wb.close()
            raise SpecParseError(f"Лист '{sheet_name}' не найден: {file_path}")
        ws = wb[sheet_name]

    # Собираем данные из листа через ws.iter_rows()
    # Это позволяет обработать объединённые ячейки
    rows_data: list[list[Any]] = []
    for row in ws.iter_rows(
        min_row=1,
        max_row=ws.max_row,
        max_col=ws.max_column,
    ):
        rows_data.append([cell.value for cell in row])

    # Обработка объединённых ячеек: заполняем пустые ячейки
    # значением из первой ячейки диапазона
    if ws.merged_cells:
        for merged_range in ws.merged_cells.ranges:
            first_cell = ws.cell(
                row=merged_range.min_row,
                column=merged_range.min_col,
            ).value
            for row in range(merged_range.min_row, merged_range.max_row + 1):
                for col in range(merged_range.min_col, merged_range.max_col + 1):
                    r_idx = row - 1
                    c_idx = col - 1
                    if (
                        r_idx < len(rows_data)
                        and c_idx < len(rows_data[r_idx])
                        and (
                            rows_data[r_idx][c_idx] is None
                            or rows_data[r_idx][c_idx] == ""
                        )
                    ):
                        rows_data[r_idx][c_idx] = first_cell

    # Определяем максимальное количество колонок
    max_cols = max(len(r) for r in rows_data) if rows_data else 0

    # Заполняем короткие строки до max_cols
    for i, row in enumerate(rows_data):
        if len(row) < max_cols:
            rows_data[i] = list(row) + [""] * (max_cols - len(row))

    # Создаём DataFrame
    df = pd.DataFrame(rows_data)

    # Заменяем NaN на пустые строки для единообразной обработки
    df = df.fillna("")

    logger.debug("Прочитано {} строк, {} колонок", df.shape[0], df.shape[1])

    return df
