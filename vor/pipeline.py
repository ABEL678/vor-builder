"""Оркестратор генерации ВОР.

Последовательно вызывает модули ядра:
  spec_parser -> normalizer -> classifier -> grouper ->
  name_generator -> validator -> enricher -> excel_builder

Пример:
    from vor.pipeline import generate_vor

    result = generate_vor(
        spec_path="data/input/СО_ВК.xlsx",
        discipline="ВК",
        output_path="data/output/ВОР_ВК.xlsx",
    )
    print(result.work_items)
    print(result.validation_errors)
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from loguru import logger

from vor.classifier import classify_items
from vor.db import Database
from vor.enricher import enrich_items
from vor.excel_builder import VOR_BUILDER_VERSION, build_vor
from vor.exceptions import (
    ClassificationError,
    EnrichmentError,
    ExcelBuildError,
    GroupingError,
    NormalizationError,
    SpecParseError,
    VorBuilderError,
)
from vor.grouper import group_items
from vor.models import ValidationError, WorkItem
from vor.name_generator import (
    CompanyLLMClient,
    CompanyLLMConfig,
    HybridGenerator,
    NameGenerator,
    TemplateGenerator,
)
from vor.normalizer import normalize_items
from vor.spec_parser import DEFAULT_SPEC_REVISION, parse_spec, parse_spec_meta
from vor.validator import validate

# ====================================================================
# РЕЗУЛЬТАТ ПЕЙЙЛАЙНА
# ====================================================================


@dataclass(frozen=True)
class PipelineResult:
    """Результат работы оркестратора.

    Attributes:
        work_items: Список WorkItem (позиции ВОР).
        validation_errors: Список ошибок валидации.
        output_path: Путь к созданному xlsx (None если не сохраняли).
        spec_id: ID спецификации в БД (None если не сохраняли).
        vor_id: ID ВОР в БД (None если не сохраняли).
        metrics: Дополнительные метрики генерации.
    """

    work_items: list[WorkItem]
    validation_errors: list[ValidationError]
    output_path: Path | None
    spec_id: int | None
    vor_id: int | None
    metrics: dict = field(default_factory=dict)


#: Колбэк прогресса: (шаг 0..8, описание шага).
ProgressCallback = Callable[[int, str], None]


# ====================================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ====================================================================


def _report_progress(
    cb: ProgressCallback | None,
    step: int,
    message: str,
) -> None:
    """Сообщить о прогрессе генерации.

    Args:
        cb: Колбэк прогресса (может быть None).
        step: Номер шага (0 — старт, 8 — готово).
        message: Описание шага.
    """
    if cb is None:
        return
    try:
        cb(step, message)
    except Exception as e:
        logger.warning("progress_cb: {}", e)


def _deduplicate(items: list[WorkItem]) -> list[WorkItem]:
    """Слить одинаковые позиции после генерации наименований.

    Группировка в grouper идёт сегментами (сохранение порядка СО),
    поэтому одинаковые по (block, system, work_name, unit) позиции могут
    встретиться несколько раз. Объединяем их, суммируя количество и
    сохраняя все source_row_ids.

    Args:
        items: WorkItem с заполненным work_name.

    Returns:
        Список без дублей, отсортированный по min(source_row_ids).
    """
    grouped: dict[tuple, list[WorkItem]] = {}
    passthrough: list[WorkItem] = []
    for item in items:
        if not item.work_name:
            passthrough.append(item)
            continue
        if item.block == "Санитарные приборы":
            # Санприборы не дедуплицируем: каждый сегмент — отдельная
            # позиция (унитаз/раковина/сифон/трап/…), иначе теряются типы.
            passthrough.append(item)
            continue
        if item.block == "Трубопроводы":
            key = (
                item.block,
                item.system,
                item.material,
                item.diameter,
                item.unit,
            )
        else:
            key = (item.block, item.system, item.work_name, item.unit)
        grouped.setdefault(key, []).append(item)

    result: list[WorkItem] = list(passthrough)
    for group in grouped.values():
        first = group[0]
        if len(group) == 1:
            result.append(first)
            continue

        lengths = [
            item.insulation_length
            for item in group
            if item.insulation_length is not None
        ]
        result.append(
            first.model_copy(
                update={
                    "quantity": round(sum(i.quantity for i in group), 2),
                    "source_row_ids": sorted(
                        {rid for item in group for rid in item.source_row_ids}
                    ),
                    "has_insulation": any(i.has_insulation for i in group),
                    "insulation_length": (round(sum(lengths), 2) if lengths else None),
                    "is_pnr": any(i.is_pnr for i in group),
                    "is_complex": any(i.is_complex for i in group),
                }
            )
        )

    result.sort(key=lambda item: min(item.source_row_ids))
    return result


def _extract_spec_code(spec_path: Path) -> str:
    """Извлечь spec_code из имени файла (stem).

    Пример: "АТ-РД-ВК-С-00-СО12.xlsx" -> "АТ-РД-ВК-С-00-СО12"

    Args:
        spec_path: Путь к файлу спецификации.

    Returns:
        Шифр обозначения без расширения.
    """
    return spec_path.stem


def _meta_date(value: str | None) -> date | None:
    """Разобрать дату из метаданных шапки СО.

    Args:
        value: Дата в формате YYYY-MM-DD либо None.

    Returns:
        Объект date или None, если дата отсутствует/некорректна.
    """
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _compute_hash(file_path: Path) -> str:
    """Вычислить SHA-256 хеш файла.

    Args:
        file_path: Путь к файлу.

    Returns:
        Hex-строка хеша.
    """
    sha256 = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()[:16]


def _get_generator(
    discipline: str,
    generator_type: str,
    db_path: str | Path | None = None,
    *,
    llm_config: CompanyLLMConfig | None = None,
) -> NameGenerator:
    """Создать генератор наименований по типу.

    Args:
        discipline: Код дисциплины (напр. "ВК").
        generator_type: "template" | "hybrid" | "fine_tuned".
        db_path: Путь к БД для кэша LLM (для hybrid).
        llm_config: Настройки LLM компании (из СОД). Если переданы —
            гибридный генератор использует их вместо локальной Ollama.

    Returns:
        Экземпляр NameGenerator.

    Raises:
        ValueError: Если generator_type неизвестен.
        NotImplementedError: Если генератор ещё не реализован.
    """
    if generator_type == "template":
        return TemplateGenerator(discipline)
    if generator_type == "hybrid":
        client = (
            CompanyLLMClient(
                base_url=llm_config.base_url,
                api_key=llm_config.api_key,
                model=llm_config.model,
                db_path=db_path,
                timeout=llm_config.timeout,
                verify_ssl=llm_config.verify_ssl,
            )
            if llm_config is not None
            else None
        )
        return HybridGenerator(
            discipline, db_path=db_path, llm_client=client
        )
    if generator_type == "fine_tuned":
        # TODO: FineTunedGenerator (этап 3)
        raise NotImplementedError("FineTunedGenerator — этап 3")
    raise ValueError(f"Неизвестный генератор: {generator_type}")


# ====================================================================
# ОСНОВНАЯ ФУНКЦИЯ
# ====================================================================


def generate_vor(
    spec_path: str | Path,
    discipline: str = "ВК",
    spec_code: str = "",
    revision: str = "",
    revision_date: date | None = None,
    output_path: str | Path | None = None,
    generator_type: str = "template",
    db_path: str | Path | None = None,
    progress_cb: ProgressCallback | None = None,
    llm_config: CompanyLLMConfig | None = None,
) -> PipelineResult:
    """Сгенерировать ВОР из файла спецификации оборудования.

    Последовательно вызывает модули ядра:
      spec_parser -> normalizer -> classifier -> grouper ->
      name_generator -> validator -> enricher -> excel_builder

    Validator выполняется ДО enricher. ПНР и "Участие в комплексном"
    строки ещё не созданы на момент валидации. Значит, ПНР/комплексные
    строки НЕ проходят валидацию. Это правильно — они генерируются
    детерминировано и всегда корректны.

    Args:
        spec_path: Путь к xlsx-файлу спецификации.
        discipline: Код дисциплины (напр. "ВК").
        spec_code: Шифр обозначения (параметр приоритет, fallback из имени).
        revision: Ревизия (параметр приоритет, fallback "РЕВ. 00").
        revision_date: Дата ревизии (по умолчанию — сегодня).
        output_path: Путь сохранения xlsx (None = auto).
        generator_type: Тип генератора ("template", "hybrid", "fine_tuned").
        db_path: Путь к БД (None = не сохранять).
        progress_cb: Колбэк прогресса (шаг 0..8, описание). Вызывается
            9 раз: 0 — старт, 1..8 — после каждого шага. Исключения
            в колбэке логируются и не ломают генерацию.

    Returns:
        PipelineResult с результатами генерации.

    Raises:
        VorBuilderError: Если не удалось распарсить/сгенерировать.
        FileNotFoundError: Если файл не найден.
    """
    spec_path = Path(spec_path)
    logger.info("=" * 60)
    logger.info("Генерация ВОР: {}", spec_path)
    logger.info("Дисциплина: {}, Генератор: {}", discipline, generator_type)

    # Метаданные из шапки СО (шифр, ревизия, дата)
    try:
        meta = parse_spec_meta(spec_path)
        logger.info("Метаданные СО: {}", meta)
    except (FileNotFoundError, SpecParseError) as e:
        logger.warning("Не удалось прочитать шапку СО: {}", e)
        meta = {}

    # Fallback spec_code из имени файла
    if not spec_code:
        spec_code = meta.get("spec_code") or _extract_spec_code(spec_path)
        logger.info("SpecCode (из имени): {}", spec_code)

    # Revision/date — из шапки СО, иначе текущее поведение
    revision = revision or meta.get("revision") or DEFAULT_SPEC_REVISION
    revision_date = revision_date or _meta_date(meta.get("date")) or date.today()

    # Auto output_path: ВОР-<spec_code>.xlsx
    if output_path is None:
        output_path = Path("data/output") / f"ВОР-{spec_code}.xlsx"
    output_path = Path(output_path)

    metrics: dict = {}

    _report_progress(progress_cb, 0, "Старт")

    # =========================================================================
    # 1. Парсинг
    # =========================================================================
    logger.info("Шаг 1/8: Парсинг СО...")
    try:
        items = parse_spec(spec_path)
    except (FileNotFoundError, VorBuilderError) as e:
        logger.error("Ошибка парсинга: {}", e)
        raise

    metrics["parsed_count"] = len(items)
    logger.info("Парсинг завершён: {} позиций", len(items))
    _report_progress(progress_cb, 1, "Парсинг")

    # =========================================================================
    # 2. Нормализация
    # =========================================================================
    logger.info("Шаг 2/8: Нормализация...")
    try:
        items = normalize_items(items)
    except NormalizationError as e:
        logger.error("Ошибка нормализации: {}", e)
        raise

    logger.info("Нормализация завершена: {} позиций", len(items))
    _report_progress(progress_cb, 2, "Нормализация")

    # =========================================================================
    # 3. Классификация
    # =========================================================================
    logger.info("Шаг 3/8: Классификация...")
    try:
        items = classify_items(items, discipline)
    except ClassificationError as e:
        logger.error("Ошибка классификации: {}", e)
        raise

    classified = sum(1 for item in items if item.block is not None)
    metrics["classified_count"] = classified
    metrics["unclassified_count"] = len(items) - classified
    logger.info(
        "Классификация завершена: {} классифицировано, {} не классифицировано",
        classified,
        len(items) - classified,
    )
    _report_progress(progress_cb, 3, "Классификация")

    # =========================================================================
    # 4. Группировка
    # =========================================================================
    logger.info("Шаг 4/8: Группировка...")
    try:
        work_items = group_items(items, discipline)
    except GroupingError as e:
        logger.error("Ошибка группировки: {}", e)
        raise

    metrics["work_items_count"] = len(work_items)
    logger.info("Группировка завершена: {} WorkItem", len(work_items))
    _report_progress(progress_cb, 4, "Группировка")

    # =========================================================================
    # 5. Генерация наименований
    # =========================================================================
    logger.info("Шаг 5/8: Генерация наименований...")
    try:
        generator = _get_generator(
            discipline, generator_type, db_path, llm_config=llm_config
        )
    except (ValueError, NotImplementedError) as e:
        logger.error("Ошибка выбора генератора: {}", e)
        raise

    generated_count = 0
    fallback_count = 0
    for item in work_items:
        name = generator.generate(item)
        if name.startswith(f"{item.work_type.value}: "):
            fallback_count += 1
        else:
            generated_count += 1
        item.work_name = name

    metrics["generated_count"] = generated_count
    metrics["fallback_count"] = fallback_count
    logger.info(
        "Генерация завершена: {} сгенерировано, {} fallback",
        generated_count,
        fallback_count,
    )
    _report_progress(progress_cb, 5, "Наименования")

    # Дедупликация одинаковых позиций из разных сегментов группировки
    before = len(work_items)
    # Валидация порядка (ORD-001) рассчитана на непрерывные сегменты СО;
    # дедупликация объединяет несмежные сегменты, поэтому валидируем
    # исходный (сегментный) список, а в ВОР отдаём дедуплицированный.
    validate_items = work_items
    work_items = _deduplicate(work_items)
    metrics["deduplicated_count"] = len(work_items)
    logger.info("Дедупликация: {} → {} WorkItem", before, len(work_items))

    # =========================================================================
    # 6. Валидация (ДО enricher — ПНР ещё не созданы)
    # =========================================================================
    logger.info("Шаг 6/8: Валидация...")
    errors = validate(validate_items, discipline)
    metrics["errors_count"] = len(errors)
    logger.info("Валидация завершена: {} ошибок", len(errors))
    _report_progress(progress_cb, 6, "Валидация")

    # =========================================================================
    # 7. Обогащение (ПНР, комплексные)
    # =========================================================================
    logger.info("Шаг 7/8: Обогащение...")
    try:
        work_items = enrich_items(work_items, discipline)
    except EnrichmentError as e:
        logger.error("Ошибка обогащения: {}", e)
        raise

    metrics["enriched_count"] = len(work_items)
    logger.info("Обогащение завершено: {} WorkItem", len(work_items))
    _report_progress(progress_cb, 7, "Обогащение")

    # =========================================================================
    # 8. Сборка Excel
    # =========================================================================
    logger.info("Шаг 8/8: Сборка Excel...")
    try:
        output_path, traceability_rows = build_vor(
            work_items,
            spec_code,
            revision,
            revision_date.isoformat(),
            output_path,
            discipline=discipline,
            spec_path=spec_path,
            errors=errors,
            templates_version=generator.version(),
            version=VOR_BUILDER_VERSION,
        )
    except ExcelBuildError as e:
        logger.error("Ошибка сборки Excel: {}", e)
        raise

    metrics["traceability_rows"] = len(traceability_rows)
    logger.info("Excel-файл сохранён: {}", output_path)
    _report_progress(progress_cb, 8, "Excel")

    # =========================================================================
    # Сохранение в БД
    # =========================================================================
    spec_id: int | None = None
    vor_id: int | None = None

    if db_path is not None:
        logger.info("Сохранение в БД: {}...", db_path)
        try:
            with Database(db_path) as db:
                # 1. Сохранить спецификацию
                spec_id = db.save_specification(
                    spec_code=spec_code,
                    revision=revision,
                    revision_date=revision_date,
                    discipline=discipline,
                    source_file=str(spec_path),
                    source_hash=_compute_hash(spec_path),
                    parsed_data={"count": metrics["parsed_count"]},
                )
                logger.info("Спецификация сохранена: spec_id={}", spec_id)
                db.save_spec_items(spec_id, items)
                logger.info("Позиции СО сохранены: {} записей", len(items))

                # 2. Сохранить ВОР (повторная генерация той же СО заменяет
                #    прежнюю ВОР, а не плодит строки)
                vor_id = db.save_vor(
                    spec_id=spec_id,
                    vor_code=spec_code,
                    revision=revision,
                    revision_date=revision_date,
                    output_file=str(output_path),
                    generator_version=generator.version(),
                    metrics=metrics,
                    replace_for_spec=True,
                )
                logger.info("ВОР сохранена: vor_id={}", vor_id)
                db.save_vor_items(vor_id, work_items)
                logger.info("Позиции ВОР сохранены: {} записей", len(work_items))

                # 3. Сохранить прослеживаемость
                if traceability_rows:
                    db.save_traceability_batch(vor_id, traceability_rows)
                    logger.info(
                        "Прослеживаемость сохранена: {} записей",
                        len(traceability_rows),
                    )
        except Exception as e:
            logger.warning("Ошибка сохранения в БД: {}", e)
            # Не прерываем pipeline — данные уже в Excel
            spec_id = None
            vor_id = None

    result = PipelineResult(
        work_items=work_items,
        validation_errors=errors,
        output_path=output_path,
        spec_id=spec_id,
        vor_id=vor_id,
        metrics=metrics,
    )

    logger.info(
        "Генерация ВОР завершена: {} WorkItem, {} ошибок", len(work_items), len(errors)
    )
    logger.info("=" * 60)

    return result
