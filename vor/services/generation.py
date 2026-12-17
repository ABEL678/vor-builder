"""Сервис генерации ВОР.

Оркеструет запуск pipeline.generate_vor по спецификации из БД.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from vor.config import settings
from vor.db import Database
from vor.pipeline import PipelineResult, generate_vor
from vor.services.errors import SpecNotFoundError, SpecSourceMissingError

ProgressCallback = Callable[[int, str], None]


def _load_spec(spec_id: int) -> dict[str, Any]:
    """Загрузить спецификацию и проверить наличие файла-источника.

    Args:
        spec_id: ID спецификации.

    Returns:
        Словарь спецификации.

    Raises:
        SpecNotFoundError: Спецификация не найдена.
        SpecSourceMissingError: У спецификации нет source_file.
    """
    with Database() as db:
        spec = db.get_specification(spec_id)
    if spec is None:
        raise SpecNotFoundError(f"Спецификация ID={spec_id} не найдена")
    if not spec.get("source_file"):
        raise SpecSourceMissingError("СО не имеет source_file (этап 3)")
    return spec


def generate_for_spec(
    spec_id: int,
    *,
    generator_type: str = "template",
    progress_cb: ProgressCallback | None = None,
) -> PipelineResult:
    """Сгенерировать ВОР по спецификации из БД.

    Args:
        spec_id: ID спецификации.
        generator_type: Тип генератора ("template" | "hybrid").
        progress_cb: Колбэк прогресса пайплайна (шаг 0..8, описание).

    Returns:
        PipelineResult с результатами генерации.

    Raises:
        SpecNotFoundError: Спецификация не найдена.
        SpecSourceMissingError: У спецификации нет source_file.
    """
    spec = _load_spec(spec_id)
    return generate_vor(
        spec_path=spec["source_file"],
        discipline=spec["discipline"],
        spec_code=spec["spec_code"],
        revision=spec["revision"],
        generator_type=generator_type,
        db_path=settings.db_full_path,
        progress_cb=progress_cb,
    )
