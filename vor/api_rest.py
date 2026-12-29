"""REST API-слой vor-builder (интеграция с СОД).

Маршруты (версия v1):
    GET  /api/v1/health      → 200 {"status": "ok"}
    POST /api/v1/generations → 201
        {spec_id, vor_id, metrics, validation_errors, output_reference, status}

Аутентификация — shared-токен в заголовке (Authorization: Bearer <token>
или X-Vor-Token), сравнение через hmac.compare_digest, fail-closed: без
валидного токена — 401. Токен читается из env VOR_BUILDER_API_TOKEN
(settings.vor_builder_api_token); пустой токен — API закрыт.

Генерации сериализуются мьютексом: одна SQLite-запись vor.db.
Ядро и pipeline не меняются — используется существующий generate_vor.
"""

from __future__ import annotations

import asyncio
import hmac
import threading
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from loguru import logger

from vor.config import PROJECT_ROOT, settings
from vor.db import Database
from vor.exceptions import VorBuilderError
from vor.models import Discipline
from vor.name_generator import CompanyLLMConfig
from vor.pipeline import PipelineResult, generate_vor
from vor.services.specs import UPLOAD_DIR

# Максимальный размер загружаемого файла СО (50 МБ)
MAX_UPLOAD_BYTES = 50 * 1024 * 1024

# Допустимые типы генератора
ALLOWED_GENERATORS = frozenset({"template", "hybrid"})

# Заголовки, значения которых нельзя писать в логи
_SENSITIVE_HEADERS = frozenset(
    {"authorization", "proxy-authorization", "x-vor-token"}
)

# Мьютекс: одновременные генерации не должны конкурировать за vor.db
_generation_lock = threading.Lock()


# ============================================
# АУТЕНТИФИКАЦИЯ
# ============================================


def _extract_provided_token(headers: Mapping[str, str]) -> str:
    """Извлечь токен из заголовков запроса.

    Поддерживаются: ``Authorization: Bearer <token>`` и ``X-Vor-Token``.
    """
    auth = headers.get("authorization") or ""
    if auth.lower().startswith("bearer "):
        return auth[len("bearer ") :].strip()
    return (headers.get("x-vor-token") or "").strip()


def is_authorized(headers: Mapping[str, str]) -> bool:
    """Проверить shared-токен (fail-closed).

    Пустой ожидаемый токен или пустой переданный — отказ.
    Сравнение — hmac.compare_digest.
    """
    expected = (settings.vor_builder_api_token or "").strip()
    provided = _extract_provided_token(headers)
    if not expected or not provided:
        return False
    return hmac.compare_digest(
        provided.encode("utf-8"), expected.encode("utf-8")
    )


def redact_headers(headers: Mapping[str, str]) -> dict[str, str]:
    """Замаскировать чувствительные заголовки перед логированием."""
    return {
        str(key): ("***" if str(key).lower() in _SENSITIVE_HEADERS else value)
        for key, value in headers.items()
    }


def _unauthorized() -> JSONResponse:
    """Ответ 401 без подробностей."""
    return JSONResponse(status_code=401, content={"detail": "unauthorized"})


# ============================================
# СЕРИАЛИЗАЦИЯ РЕЗУЛЬТАТА
# ============================================


def _output_reference(output_path: Path | None) -> str:
    """Текстовая ссылка на результат: путь относительно корня проекта."""
    if output_path is None:
        return ""
    path = Path(output_path)
    try:
        return path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def serialize_result(result: PipelineResult) -> dict[str, Any]:
    """Преобразовать PipelineResult в JSON-тело ответа 201."""
    return {
        "spec_id": result.spec_id,
        "vor_id": result.vor_id,
        "metrics": result.metrics,
        "validation_errors": [
            {
                "rule_id": err.rule_id,
                "severity": str(getattr(err.severity, "value", err.severity)),
                "message": err.message,
                "work_name": err.work_name,
                "source_row_ids": list(err.source_row_ids),
            }
            for err in result.validation_errors
        ],
        "output_reference": _output_reference(result.output_path),
        "status": "ok",
    }


# ============================================
# РАЗБОР ЗАПРОСА ГЕНЕРАЦИИ
# ============================================


@dataclass(frozen=True)
class GenerationRequest:
    """Разобранный запрос POST /api/v1/generations."""

    discipline: str
    spec_path: Path
    revision: str = ""
    revision_date: date | None = None
    generator_type: str = "template"
    llm_config: CompanyLLMConfig | None = None


def _parse_llm_config(raw: dict[str, str]) -> CompanyLLMConfig | None:
    """Разобрать настройки LLM компании из полей запроса (llm_*).

    Все три поля (llm_base_url, llm_model, llm_api_key) должны быть
    переданы вместе либо отсутствовать. Ключ не попадает в текст ошибок.
    """
    base_url = (raw.get("llm_base_url") or "").strip()
    model = (raw.get("llm_model") or "").strip()
    api_key = (raw.get("llm_api_key") or "").strip()
    if not (base_url or model or api_key):
        return None
    if not (base_url and model and api_key):
        raise ValueError(
            "LLM компании: llm_base_url, llm_model и llm_api_key "
            "передаются только вместе"
        )
    provider = (raw.get("llm_provider") or "openai_compatible").strip().lower()
    if provider != "openai_compatible":
        raise ValueError(
            f"LLM компании: провайдер {provider!r} не поддерживается "
            "(доступен openai_compatible)"
        )
    try:
        return CompanyLLMConfig(
            base_url=base_url, api_key=api_key, model=model
        )
    except ValueError as exc:
        raise ValueError(str(exc)) from exc


def _validate_discipline(raw: str) -> str:
    """Проверить код дисциплины по справочнику Discipline."""
    discipline = (raw or "").strip()
    allowed = {d.value for d in Discipline}
    if not discipline:
        raise ValueError("не указана дисциплина (discipline)")
    if discipline not in allowed:
        raise ValueError(f"неизвестная дисциплина: {discipline}")
    return discipline


def _parse_revision_date(raw: str) -> date | None:
    """Разобрать дату ревизии (ISO) или вернуть None."""
    text = (raw or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ValueError("revision_date: ожидается ISO-дата (YYYY-MM-DD)") from exc


def _validate_generator_type(raw: str) -> str:
    """Проверить тип генератора."""
    value = (raw or "template").strip() or "template"
    if value not in ALLOWED_GENERATORS:
        raise ValueError(f"неизвестный генератор: {value}")
    return value


def _resolve_spec_path(raw: str) -> Path:
    """Разрешить spec_path внутри data/input (fail-closed, без обхода путей)."""
    if not raw:
        raise ValueError("не указан файл СО (spec) или spec_path")
    if Path(raw).is_absolute():
        raise ValueError("spec_path должен быть относительным путём в data/input")
    base = UPLOAD_DIR.resolve()
    candidate = (UPLOAD_DIR / raw).resolve()
    if not candidate.is_relative_to(base):
        raise ValueError("spec_path выходит за пределы data/input")
    if candidate.suffix.lower() != ".xlsx":
        raise ValueError("ожидается файл .xlsx")
    if not candidate.is_file():
        raise ValueError(f"файл не найден: {raw}")
    return candidate


async def _save_upload(upload: Any) -> Path:
    """Сохранить загруженный xlsx в data/input под уникальным именем."""
    filename = Path(str(getattr(upload, "filename", "") or "")).name
    if not filename.lower().endswith(".xlsx"):
        raise ValueError("ожидается файл .xlsx")
    content = await upload.read()
    if not content:
        raise ValueError("пустой файл СО")
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("файл СО слишком большой")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    target = UPLOAD_DIR / f"{Path(filename).stem}-{uuid4().hex[:8]}.xlsx"
    target.write_bytes(content)
    return target


async def parse_generation_request(request: Request) -> GenerationRequest:
    """Разобрать тело запроса (multipart для файла или JSON с spec_path)."""
    content_type = (request.headers.get("content-type") or "").lower()

    discipline_raw = ""
    revision = ""
    revision_date_raw = ""
    generator_type_raw = ""
    spec_path_raw = ""
    llm_raw: dict[str, str] = {}
    upload: Any = None

    if (
        content_type.startswith("multipart/form-data")
        or content_type.startswith("application/x-www-form-urlencoded")
    ):
        form = await request.form()
        discipline_raw = str(form.get("discipline") or "")
        revision = str(form.get("revision") or "").strip()
        revision_date_raw = str(form.get("revision_date") or "")
        generator_type_raw = str(form.get("generator_type") or "")
        spec_path_raw = str(form.get("spec_path") or "").strip()
        llm_raw = {
            key: str(form.get(key) or "")
            for key in (
                "llm_provider",
                "llm_base_url",
                "llm_model",
                "llm_api_key",
            )
        }
        upload = form.get("spec")
    elif content_type.startswith("application/json"):
        try:
            payload = await request.json()
        except Exception as exc:
            raise ValueError("некорректный JSON") from exc
        if not isinstance(payload, dict):
            raise ValueError("ожидается JSON-объект")
        discipline_raw = str(payload.get("discipline") or "")
        revision = str(payload.get("revision") or "").strip()
        revision_date_raw = str(payload.get("revision_date") or "")
        generator_type_raw = str(payload.get("generator_type") or "")
        spec_path_raw = str(payload.get("spec_path") or "").strip()
        llm_raw = {
            key: str(payload.get(key) or "")
            for key in (
                "llm_provider",
                "llm_base_url",
                "llm_model",
                "llm_api_key",
            )
        }
    else:
        raise ValueError("ожидается multipart/form-data или JSON")

    discipline = _validate_discipline(discipline_raw)
    revision_date = _parse_revision_date(revision_date_raw)
    generator_type = _validate_generator_type(generator_type_raw)
    llm_config = _parse_llm_config(llm_raw)

    if upload is not None and hasattr(upload, "read"):
        spec_path = await _save_upload(upload)
    else:
        spec_path = _resolve_spec_path(spec_path_raw)

    return GenerationRequest(
        discipline=discipline,
        spec_path=spec_path,
        revision=revision,
        revision_date=revision_date,
        generator_type=generator_type,
        llm_config=llm_config,
    )


# ============================================
# ГЕНЕРАЦИЯ (СЕРИАЛИЗОВАННАЯ)
# ============================================


def _run_generation(
    *,
    spec_path: Path,
    discipline: str,
    revision: str,
    revision_date: date | None,
    generator_type: str,
    llm_config: CompanyLLMConfig | None = None,
) -> PipelineResult:
    """Запустить генерацию под мьютексом (одна запись в vor.db)."""
    with _generation_lock:
        return generate_vor(
            spec_path=spec_path,
            discipline=discipline,
            revision=revision,
            revision_date=revision_date,
            generator_type=generator_type,
            db_path=settings.db_full_path,
            llm_config=llm_config,
        )


# ============================================
# РЕГИСТРАЦИЯ МАРШРУТОВ
# ============================================


def register_api(app: FastAPI) -> None:
    """Зарегистрировать REST-маршруты v1 на FastAPI-приложении."""

    @app.get("/api/v1/health")
    async def api_health(request: Request) -> JSONResponse:
        """Health-проверка сервиса (требует токен)."""
        if not is_authorized(request.headers):
            return _unauthorized()
        return JSONResponse(status_code=200, content={"status": "ok"})

    @app.post("/api/v1/generations")
    async def api_generations(request: Request) -> JSONResponse:
        """Сгенерировать ВОР из СО (СО → ВОР)."""
        if not is_authorized(request.headers):
            return _unauthorized()

        try:
            parsed = await parse_generation_request(request)
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"detail": str(exc)})

        logger.info(
            "REST: генерация ВОР: дисциплина={}, файл={}, генератор={}, LLM={}",
            parsed.discipline,
            parsed.spec_path.name,
            parsed.generator_type,
            parsed.llm_config is not None,
        )
        try:
            result = await asyncio.to_thread(
                _run_generation,
                spec_path=parsed.spec_path,
                discipline=parsed.discipline,
                revision=parsed.revision,
                revision_date=parsed.revision_date,
                generator_type=parsed.generator_type,
                llm_config=parsed.llm_config,
            )
        except (VorBuilderError, FileNotFoundError, ValueError) as exc:
            logger.warning("REST: ошибка генерации ВОР: {}", exc)
            return JSONResponse(status_code=400, content={"detail": str(exc)})
        except Exception:
            logger.exception("REST: внутренняя ошибка генерации ВОР")
            return JSONResponse(
                status_code=500, content={"detail": "internal error"}
            )

        return JSONResponse(status_code=201, content=serialize_result(result))

    @app.get("/api/v1/generations/{vor_id}/file")
    async def api_generation_file(vor_id: int, request: Request):
        """Скачать xlsx ВОР по ID (для передачи в документы СОД)."""
        if not is_authorized(request.headers):
            return _unauthorized()
        with Database(settings.db_full_path) as db:
            vor = db.get_vor(int(vor_id))
        if vor is None:
            return JSONResponse(status_code=404, content={"detail": "ВОР не найдена"})
        raw_path = vor.get("output_file") or ""
        if not raw_path:
            return JSONResponse(
                status_code=404, content={"detail": "у ВОР нет файла"}
            )
        path = Path(raw_path)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        resolved = path.resolve()
        allowed_roots = (
            PROJECT_ROOT.resolve(),
            (PROJECT_ROOT / "data" / "output").resolve(),
        )
        if not any(resolved.is_relative_to(root) for root in allowed_roots):
            return JSONResponse(
                status_code=400, content={"detail": "недопустимый путь файла ВОР"}
            )
        if not resolved.is_file():
            return JSONResponse(
                status_code=404, content={"detail": "файл ВОР не найден"}
            )
        return FileResponse(
            resolved,
            media_type=(
                "application/vnd.openxmlformats-officedocument"
                ".spreadsheetml.sheet"
            ),
            filename=resolved.name,
        )
