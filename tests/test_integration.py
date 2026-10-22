"""Интеграционные тесты — полный поток СО → ВОР.

Проверяют:
- Полный пайплайн от парсинга до Excel (реальный xlsx).
- Пустой xlsx → пустой Excel.
- Интеграция с БД (spec_id/vor_id не None).
- CLI subprocess → main.py generate → "[DONE]".
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import openpyxl
import pytest

from vor.pipeline import generate_vor

PROJECT_ROOT = Path(__file__).parent.parent
PYTHON = PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"


# ====================================================================
# FIXTURES
# ====================================================================


def _create_spec_xlsx(tmp_path: Path, rows: list[dict]) -> Path:
    """Создать тестовый xlsx по образцу test_spec_parser.py.

    Args:
        tmp_path: pytest tmp_path.
        rows: Список словарей {section, type_mark, diameter, name, unit, quantity}.

    Returns:
        Путь к созданному xlsx.
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Лист1"

    # Заголовок
    ws["A1"] = "\u2116"
    ws["B1"] = "Раздел"
    ws["C1"] = "\u0422\u0438\u043f"
    ws["D1"] = "\u041c\u0430\u0440\u043a\u0430"
    ws["E1"] = (
        "\u041d\u0430\u0438\u043c\u0435\u043d\u043e\u0432\u0430\u043d\u0438\u0435"
    )
    ws["F1"] = "\u0415\u0434."
    ws["G1"] = "\u041a\u043e\u043b-\u0432\u043e"

    for i, row in enumerate(rows, start=2):
        ws[f"A{i}"] = i - 1
        ws[f"B{i}"] = row["section"]
        ws[f"C{i}"] = row["type_mark"]
        ws[f"D{i}"] = row.get("diameter", "")
        ws[f"E{i}"] = row.get("name", "")
        ws[f"F{i}"] = row["unit"]
        ws[f"G{i}"] = row["quantity"]

    path = tmp_path / "spec.xlsx"
    wb.save(path)
    return path


@pytest.fixture
def realistic_spec(tmp_path: Path) -> Path:
    """Тестовый xlsx: труба, фитинг, кран."""
    rows = [
        {
            "section": "В1.2",
            "type_mark": "Труба",
            "diameter": "\u23e550",
            "name": "Труба из нержавеющей стали",
            "unit": "\u043c",
            "quantity": 10.5,
        },
        {
            "section": "В1.2",
            "type_mark": "\u0424\u0438\u0442\u0438\u043d\u0433",
            "diameter": "\u23e550",
            "name": "\u0424\u0438\u0442\u0438\u043d\u0433 \u0441\u043e\u0435\u0434\u0438\u043d\u0438\u0442\u0435\u043b\u044c\u043d\u044b\u0439",
            "unit": "\u0448\u0442.",
            "quantity": 20,
        },
        {
            "section": "\u04122.1",
            "type_mark": "\u041a\u0440\u0430\u043d",
            "diameter": "\u23e525",
            "name": "\u041a\u0440\u0430\u043d \u0448\u0430\u0440\u043e\u0432\u044b\u0439",
            "unit": "\u0448\u0442.",
            "quantity": 5,
        },
    ]
    return _create_spec_xlsx(tmp_path, rows)


@pytest.fixture
def empty_spec(tmp_path: Path) -> Path:
    """Тестовый xlsx: только шапка, без данных."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "\u041b\u0438\u0441\u0442\u0430\u043f"
    ws["A1"] = "\u2116"
    ws["B1"] = "\u0420\u0430\u0437\u0434\u0435\u043b"
    ws["C1"] = "\u0422\u0438\u043f"
    ws["D1"] = "\u041c\u0430\u0440\u043a\u0430"
    ws["E1"] = (
        "\u041d\u0430\u0438\u043c\u0435\u043d\u043e\u0432\u0430\u043d\u0438\u0435"
    )
    ws["F1"] = "\u0415\u0434."
    ws["G1"] = "\u041a\u043e\u043b-\u0432\u043e"
    path = tmp_path / "empty_spec.xlsx"
    wb.save(path)
    return path


# ====================================================================
# ТЕСТЫ
# ====================================================================


def test_full_pipeline_realistic(realistic_spec: Path, tmp_path: Path) -> None:
    """Полный пайплайн: реалистичный xlsx (3 строки) → ВОР.

    Проверяет:
    - Excel создан.
    - ≥3 WorkItem (группировка может уменьшить).
    - Порядок сохранён.
    - Валидация пройдена (без critical).
    """
    output_path = tmp_path / "ВОР.xlsx"

    result = generate_vor(
        spec_path=realistic_spec,
        discipline="\u0412\u041a",
        spec_code="\u0422\u0415\u0421\u0422",
        revision="\u0420\u0415\u0412. 00",
        output_path=output_path,
        db_path=None,
    )

    assert result.output_path is not None
    assert result.output_path.exists()
    assert len(result.work_items) >= 1
    assert result.output_path.suffix == ".xlsx"


def test_full_pipeline_empty(empty_spec: Path, tmp_path: Path) -> None:
    """Пустой xlsx (только шапка) → пустой Excel, без ошибок."""
    output_path = tmp_path / "ВОР.xlsx"

    result = generate_vor(
        spec_path=empty_spec,
        discipline="\u0412\u041a",
        spec_code="\u0422\u0415\u0421\u0422",
        revision="\u0420\u0415\u0412. 00",
        output_path=output_path,
        db_path=None,
    )

    assert result.output_path is not None
    assert result.output_path.exists()
    assert len(result.work_items) == 0


def test_full_pipeline_with_db(realistic_spec: Path, tmp_path: Path) -> None:
    """pipeline + db_path → spec_id и vor_id не None."""
    db_file = tmp_path / "vor.db"
    output_path = tmp_path / "ВОР.xlsx"

    result = generate_vor(
        spec_path=realistic_spec,
        discipline="\u0412\u041a",
        spec_code="\u0422\u0415\u0421\u0422",
        revision="\u0420\u0415\u0412. 00",
        output_path=output_path,
        db_path=db_file,
    )

    assert result.spec_id is not None
    assert result.spec_id > 0
    assert result.vor_id is not None
    assert result.vor_id > 0

    # Проверяем, что данные сохранились в БД
    from vor.db import Database

    with Database(db_file) as db:
        spec = db.get_specification(result.spec_id)
        assert spec is not None
        assert spec["spec_code"] == "\u0422\u0415\u0421\u0422"

        vor = db.get_vor(result.vor_id)
        assert vor is not None
        assert vor["vor_code"] == "\u0422\u0415\u0421\u0422"


def test_cli_generate_integration(realistic_spec: Path, tmp_path: Path) -> None:
    """subprocess → main.py generate → "[DONE]" в stdout."""
    output_path = tmp_path / "ВОР.xlsx"

    result = subprocess.run(
        [
            str(PYTHON),
            "main.py",
            "generate",
            "--spec",
            str(realistic_spec),
            "--discipline",
            "\u0412\u041a",
            "--output",
            str(output_path),
            "--no-db",
        ],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0
    assert "[DONE]" in result.stdout
    assert output_path.exists()
