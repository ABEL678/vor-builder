"""Сервис ведомостей объёмов работ (ВОР).

Отвечает за чтение/удаление ВОР, загрузку позиций ВОР из БД,
сохранение правок и пересборку xlsx.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from loguru import logger

from vor.config import PROJECT_ROOT
from vor.db import Database
from vor.excel_builder import build_vor
from vor.models import ValidationError, WorkItem


@dataclass(frozen=True)
class VorPositions:
    """Результат загрузки позиций ВОР."""

    vor: dict[str, Any] | None
    items: list[WorkItem]


def list_vor_overview() -> list[dict[str, Any]]:
    """Список ВОР с метриками и дисциплиной для таблицы-шапки.

    Returns:
        Список словарей: {id, vor_code, spec_code, revision, date,
            discipline, positions, errors}.
    """
    with Database() as db:
        vors = db.list_vor_documents()
        specs = {s["id"]: s for s in db.list_specifications()}
        rows: list[dict[str, Any]] = []
        for vor in vors:
            full = db.get_vor(vor["id"]) or {}
            metrics = full.get("metrics") or {}
            if not isinstance(metrics, dict):
                metrics = {}
            spec = specs.get(vor["spec_id"], {})
            created = str(vor.get("created_at") or "")[:10]
            rows.append(
                {
                    "id": vor["id"],
                    "vor_code": f"ВОР-{vor['spec_code']}",
                    "spec_code": vor["spec_code"],
                    "revision": vor["revision"],
                    "date": created,
                    "discipline": spec.get("discipline", "—"),
                    "positions": metrics.get("work_items_count", "—"),
                    "errors": metrics.get("errors_count", "—"),
                }
            )
        return rows


def get_vor_positions(vor_id: int) -> VorPositions:
    """Загрузить ВОР и её позиции из БД.

    Args:
        vor_id: ID ВОР.

    Returns:
        VorPositions(vor=None, items=[]) если ВОР не найдена.
    """
    with Database() as db:
        vor = db.get_vor(int(vor_id))
        vor_rows = db.get_vor_items(int(vor_id))
        spec_id = (vor or {}).get("spec_id")
        spec = db.get_specification(spec_id) if spec_id else None

    if vor is None:
        return VorPositions(vor=None, items=[])

    discipline = (spec or {}).get("discipline", "ВК")
    items: list[WorkItem] = []
    for row in vor_rows:
        data = {
            key: value
            for key, value in row.items()
            if key not in {"id", "vor_id", "idx"}
        }
        data["discipline"] = discipline
        try:
            items.append(WorkItem.model_validate(data))
        except Exception as exc:
            logger.warning("vor_items: пропущена строка: {}", exc)

    return VorPositions(vor=vor, items=items)


def delete_vor_cascade(vor_id: int) -> None:
    """Удалить ВОР с позициями, трассировкой и замечаниями.

    Args:
        vor_id: ID ВОР.
    """
    with Database() as db:
        db.delete_vor_cascade(int(vor_id))


def resolve_path(raw: str | Path | None) -> Path | None:
    """Разрешить путь к существующему файлу (относительно корня проекта).

    Args:
        raw: Путь из state или БД.

    Returns:
        Path к существующему файлу или None.
    """
    if not raw:
        return None
    path = Path(str(raw))
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path if path.is_file() else None


def get_vor_output_path(vor_id: int) -> Path | None:
    """Путь к xlsx выбранной ВОР.

    Args:
        vor_id: ID ВОР.

    Returns:
        Path к существующему файлу или None.
    """
    with Database() as db:
        vor = db.get_vor(int(vor_id))
    if not vor:
        return None
    return resolve_path(vor.get("output_file"))


def rebuild_vor_xlsx(
    items: list[WorkItem],
    spec: dict[str, Any],
    output_path: Path,
    *,
    errors: list[ValidationError] | None = None,
) -> Path:
    """Пересобрать xlsx ВОР из отредактированных WorkItem.

    Args:
        items: Позиции ВОР.
        spec: Словарь спецификации (spec_code, revision, ...).
        output_path: Путь сохранения xlsx.
        errors: Ошибки валидации для сопроводительной записки.

    Returns:
        Путь к сохранённому файлу.
    """
    path, _ = build_vor(
        items,
        spec["spec_code"],
        spec["revision"],
        spec.get("revision_date"),
        output_path,
        discipline=spec["discipline"],
        spec_path=spec.get("source_file"),
        errors=errors or [],
        templates_version=None,
    )
    return path


def save_vor_edits(vor_id: int, items: list[WorkItem]) -> None:
    """Сохранить отредактированные позиции ВОР и обновить метрики.

    Args:
        vor_id: ID ВОР.
        items: Позиции ВОР после правок.
    """
    with Database() as db:
        db.save_vor_items(vor_id, items)
        db.update_vor_document(vor_id, positions=len(items))
