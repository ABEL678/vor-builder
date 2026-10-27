"""Снять стили эталонной ВОР в JSON.

Читает tests/fixtures/ВОР-АТ-РД-ВК-С-00-СО12.xlsx (лист «ВК»)
и сохраняет шрифты/заливку/выравнивание/границы/форматы/ширины
в docs/context/etalon_style.json.

Запуск:
    python scripts/dump_etalon_style.py
"""

from __future__ import annotations

import json
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
ETALON = ROOT / "tests" / "fixtures" / "ВОР-АТ-РД-ВК-С-00-СО12.xlsx"
OUTPUT = ROOT / "docs" / "context" / "etalon_style.json"

SHEET_NAME = "ВК"
COLUMNS = ("A", "B", "C", "D", "E")
ROWS = range(1, 11)


def _color(value) -> str | None:
    """Привести Color openpyxl к строке (rgb/theme/indexed)."""
    if value is None:
        return None
    rgb = getattr(value, "rgb", None)
    if isinstance(rgb, str):
        return rgb
    if rgb is not None:
        return str(rgb)
    theme = getattr(value, "theme", None)
    if theme is not None:
        return f"theme:{theme}"
    indexed = getattr(value, "indexed", None)
    if indexed is not None:
        return f"indexed:{indexed}"
    return str(value)


def _side(side) -> dict:
    """Сериализовать Side границы."""
    return {"style": side.style, "color": _color(side.color)}


def _border(border) -> dict:
    """Сериализовать Border."""
    return {
        "left": _side(border.left),
        "right": _side(border.right),
        "top": _side(border.top),
        "bottom": _side(border.bottom),
    }


def _cell(cell) -> dict:
    """Сериализовать ячейку."""
    value = cell.value
    if hasattr(value, "isoformat"):
        value = value.isoformat()
    return {
        "coordinate": cell.coordinate,
        "value": value,
        "font": {
            "name": cell.font.name,
            "size": cell.font.size,
            "bold": cell.font.bold,
            "italic": cell.font.italic,
            "color": _color(cell.font.color),
        },
        "fill": {"fgColor": _color(cell.fill.fgColor)},
        "alignment": {
            "horizontal": cell.alignment.horizontal,
            "vertical": cell.alignment.vertical,
            "wrap_text": cell.alignment.wrap_text,
        },
        "border": _border(cell.border),
        "number_format": cell.number_format,
    }


def main() -> None:
    """Снять стили и сохранить JSON."""
    wb = load_workbook(ETALON)
    ws = wb[SHEET_NAME]

    data = {
        "source": str(ETALON.relative_to(ROOT)).replace("\\", "/"),
        "sheet": SHEET_NAME,
        "columns": {
            col: {
                "width": ws.column_dimensions[col].width,
                "hidden": ws.column_dimensions[col].hidden,
            }
            for col in COLUMNS
        },
        "rows": {
            str(row): {"height": ws.row_dimensions[row].height}
            for row in ROWS
        },
        "merged_cells": [str(rng) for rng in ws.merged_cells.ranges],
        "cells": {
            str(row): {col: _cell(ws[f"{col}{row}"]) for col in COLUMNS}
            for row in ROWS
        },
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"OK: {OUTPUT} ({OUTPUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
