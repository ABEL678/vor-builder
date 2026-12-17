"""Сервис спецификаций оборудования (СО).

Отвечает за чтение/удаление СО из БД, импорт файла СО (парсинг +
сохранение) и экспорт позиций СО в Excel.
"""

from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from openpyxl import Workbook

from vor.config import PROJECT_ROOT
from vor.db import Database
from vor.services.errors import SpecificationInUseError
from vor.spec_parser import parse_spec, parse_spec_meta

# Каталог для загруженных через UI файлов СО
UPLOAD_DIR = PROJECT_ROOT / "data" / "input"
# Каталог экспорта
OUTPUT_DIR = PROJECT_ROOT / "data" / "output"


@dataclass(frozen=True)
class SpecImportResult:
    """Результат импорта файла СО."""

    spec_id: int
    items_count: int
    spec_code: str
    revision: str
    revision_date: date


def list_specifications(discipline: str | None = None) -> list[dict[str, Any]]:
    """Список загруженных спецификаций.

    Args:
        discipline: Фильтр по дисциплине (None — все).

    Returns:
        Список словарей спецификаций из БД.
    """
    with Database() as db:
        return db.list_specifications(discipline)


def get_specification(spec_id: int) -> dict[str, Any] | None:
    """Получить спецификацию по ID.

    Args:
        spec_id: ID спецификации.

    Returns:
        Словарь спецификации или None.
    """
    with Database() as db:
        return db.get_specification(spec_id)


def list_vors_for_spec(spec_id: int) -> list[dict[str, Any]]:
    """Список ВОР, связанных со спецификацией.

    Args:
        spec_id: ID спецификации.

    Returns:
        Список словарей ВОР этой спецификации.
    """
    with Database() as db:
        return [v for v in db.list_vor_documents() if v["spec_id"] == spec_id]


def delete_specification(spec_id: int, *, cascade: bool = False) -> None:
    """Удалить спецификацию.

    Args:
        spec_id: ID спецификации.
        cascade: Удалять ли связанные ВОР (каскадно).

    Raises:
        SpecificationInUseError: Если есть связанные ВОР и cascade=False.
    """
    try:
        with Database() as db:
            if cascade:
                db.delete_specification_cascade(spec_id)
            else:
                db.delete_specification(spec_id)
    except sqlite3.IntegrityError as exc:
        raise SpecificationInUseError("Нельзя удалить: есть связанные ВОР") from exc


def get_spec_items(spec_id: int) -> list[dict[str, Any]]:
    """Позиции спецификации из БД.

    Args:
        spec_id: ID спецификации.

    Returns:
        Список словарей позиций СО.
    """
    with Database() as db:
        return db.get_spec_items(spec_id)


def export_spec_xlsx(spec_id: int) -> Path | None:
    """Экспортировать позиции СО в Excel.

    Файл сохраняется в OUTPUT_DIR под именем ``СО-<spec_code>.xlsx``.

    Args:
        spec_id: ID спецификации.

    Returns:
        Путь к сохранённому файлу или None, если спецификация/позиции
        не найдены.
    """
    with Database() as db:
        items = db.get_spec_items(spec_id)
        spec = db.get_specification(spec_id)

    if spec is None or not items:
        return None

    wb = Workbook()
    ws = wb.active
    ws.title = "СО"
    ws.append(["№", "Тип/марка", "Наименование", "Ед.", "Кол-во", "Блок", "Система"])
    for idx, item in enumerate(items, start=1):
        ws.append(
            [
                idx,
                item.get("type_mark", ""),
                item.get("name", ""),
                item.get("unit", ""),
                item.get("quantity", 0),
                item.get("block", ""),
                item.get("section", ""),
            ]
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / f"СО-{spec['spec_code']}.xlsx"
    wb.save(path)
    return path


def import_spec_file(
    file_path: Path,
    *,
    discipline: str = "ВК",
    db_path: str | Path | None = None,
) -> SpecImportResult:
    """Распарсить файл СО и сохранить в БД.

    Args:
        file_path: Путь к сохранённому xlsx-файлу СО.
        discipline: Код дисциплины.
        db_path: Путь к БД (None — из settings).

    Returns:
        SpecImportResult с ID и метаданными спецификации.
    """
    items = parse_spec(file_path)
    meta = parse_spec_meta(file_path)

    spec_code = meta.get("spec_code") or file_path.stem
    revision = meta.get("revision") or "РЕВ. 00"
    try:
        revision_date = date.fromisoformat(meta.get("date") or "")
    except ValueError:
        revision_date = date.today()

    source_hash = hashlib.sha256(Path(file_path).read_bytes()).hexdigest()
    with Database(db_path) as db:
        spec_id = db.save_specification(
            spec_code=spec_code,
            revision=revision,
            revision_date=revision_date,
            discipline=discipline,
            source_file=str(file_path),
            source_hash=source_hash,
            parsed_data={"count": len(items)},
        )
        db.save_spec_items(spec_id, items)

    return SpecImportResult(
        spec_id=spec_id,
        items_count=len(items),
        spec_code=spec_code,
        revision=revision,
        revision_date=revision_date,
    )
