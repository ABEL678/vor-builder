"""Сервис валидации СО.

Запускает пайплайн в режиме проверки (без сохранения в БД) и возвращает
результат с ошибками валидации.
"""

from __future__ import annotations

from typing import Any

from vor.config import PROJECT_ROOT
from vor.db import Database
from vor.pipeline import PipelineResult, generate_vor
from vor.services.errors import SpecNotFoundError, SpecSourceMissingError

OUTPUT_DIR = PROJECT_ROOT / "data" / "output"


def validate_for_spec(
    spec_id: int,
    *,
    generator_type: str = "template",
) -> PipelineResult:
    """Проверить спецификацию через пайплайн без сохранения в БД.

    Args:
        spec_id: ID спецификации.
        generator_type: Тип генератора.

    Returns:
        PipelineResult с ошибками валидации.

    Raises:
        SpecNotFoundError: Спецификация не найдена.
        SpecSourceMissingError: У спецификации нет source_file.
    """
    with Database() as db:
        spec: dict[str, Any] | None = db.get_specification(spec_id)
    if spec is None:
        raise SpecNotFoundError(f"Спецификация ID={spec_id} не найдена")
    if not spec.get("source_file"):
        raise SpecSourceMissingError("СО не имеет source_file (этап 3)")

    return generate_vor(
        spec_path=spec["source_file"],
        discipline=spec["discipline"],
        spec_code=spec["spec_code"],
        revision=spec["revision"],
        generator_type=generator_type,
        db_path=None,
        output_path=OUTPUT_DIR / f"_validation_{spec_id}.xlsx",
    )
