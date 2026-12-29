"""Тесты REST API-слоя vor-builder (vor/api_rest.py)."""

from __future__ import annotations

import asyncio
import threading
import time
from datetime import date
from pathlib import Path

import httpx
import openpyxl
import pytest
from fastapi import FastAPI

from vor import api_rest
from vor.config import settings
from vor.pipeline import PipelineResult

TOKEN = "test-token-123"


def _make_app() -> FastAPI:
    """Новый FastAPI-стенд с зарегистрированным REST API."""
    app = FastAPI()
    api_rest.register_api(app)
    return app


def _make_spec(path: Path) -> Path:
    """Создать образец СО (xlsx) с одной строкой трубы."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Лист1"
    headers = ["№", "Раздел", "Тип", "Марка", "Наименование", "Ед.", "Кол-во"]
    for col, value in zip("ABCDEFG", headers, strict=True):
        ws[f"{col}1"] = value
    ws["A2"] = 1
    ws["B2"] = "В1.2"
    ws["C2"] = "Труба"
    ws["D2"] = "⌀50"
    ws["E2"] = "Труба из нержавеющей стали"
    ws["F2"] = "м"
    ws["G2"] = 10.5
    wb.save(path)
    return path


@pytest.fixture
def api_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    """Изолированное окружение: токен, БД, upload-каталог, рабочий каталог."""
    monkeypatch.setattr(settings, "vor_builder_api_token", TOKEN)
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "vor.db"))
    upload_dir = tmp_path / "input"
    upload_dir.mkdir()
    monkeypatch.setattr(api_rest, "UPLOAD_DIR", upload_dir)
    (tmp_path / "data" / "output").mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    return {"tmp": tmp_path, "upload": upload_dir}


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    )


# ============================================
# HEALTH / ТОКЕН
# ============================================


async def test_health_no_token_401(api_env: dict) -> None:
    async with _client(_make_app()) as client:
        response = await client.get("/api/v1/health")
    assert response.status_code == 401


async def test_health_bad_token_401(api_env: dict) -> None:
    async with _client(_make_app()) as client:
        response = await client.get(
            "/api/v1/health",
            headers={"Authorization": "Bearer wrong"},
        )
    assert response.status_code == 401


async def test_health_bearer_ok(api_env: dict) -> None:
    async with _client(_make_app()) as client:
        response = await client.get(
            "/api/v1/health",
            headers={"Authorization": f"Bearer {TOKEN}"},
        )
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_health_x_vor_token_ok(api_env: dict) -> None:
    async with _client(_make_app()) as client:
        response = await client.get(
            "/api/v1/health",
            headers={"X-Vor-Token": TOKEN},
        )
    assert response.status_code == 200


async def test_empty_configured_token_is_fail_closed(
    api_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "vor_builder_api_token", "")
    async with _client(_make_app()) as client:
        response = await client.get(
            "/api/v1/health",
            headers={"Authorization": "Bearer anything"},
        )
    assert response.status_code == 401


def test_redact_headers_masks_token() -> None:
    redacted = api_rest.redact_headers(
        {
            "Authorization": f"Bearer {TOKEN}",
            "X-Vor-Token": TOKEN,
            "Content-Type": "application/json",
        }
    )
    assert ALL_MASKED in (redacted["Authorization"], redacted["X-Vor-Token"])
    assert TOKEN not in str(redacted)
    assert redacted["Content-Type"] == "application/json"


ALL_MASKED = "***"


# ============================================
# ГЕНЕРАЦИЯ
# ============================================


async def test_generation_invalid_body_400(api_env: dict) -> None:
    async with _client(_make_app()) as client:
        response = await client.post(
            "/api/v1/generations",
            headers={"Authorization": f"Bearer {TOKEN}"},
            json={"discipline": "ВК"},
        )
    assert response.status_code == 400


async def test_generation_invalid_discipline_400(api_env: dict) -> None:
    spec = _make_spec(api_env["upload"] / "spec.xlsx")
    async with _client(_make_app()) as client:
        response = await client.post(
            "/api/v1/generations",
            headers={"Authorization": f"Bearer {TOKEN}"},
            json={"discipline": "НЕТАКОЙ", "spec_path": spec.name},
        )
    assert response.status_code == 400


async def test_generation_path_traversal_400(api_env: dict) -> None:
    async with _client(_make_app()) as client:
        response = await client.post(
            "/api/v1/generations",
            headers={"Authorization": f"Bearer {TOKEN}"},
            json={"discipline": "ВК", "spec_path": "../vor.db"},
        )
    assert response.status_code == 400


async def test_generation_json_spec_path(
    api_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec = _make_spec(api_env["upload"] / "spec.xlsx")
    monkeypatch.setattr(api_rest, "generate_vor", _fake_generate)
    async with _client(_make_app()) as client:
        response = await client.post(
            "/api/v1/generations",
            headers={"Authorization": f"Bearer {TOKEN}"},
            json={"discipline": "ВК", "spec_path": spec.name},
        )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "ok"
    assert body["spec_id"] == 1
    assert body["vor_id"] == 2


async def test_generation_upload_xlsx(
    api_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec = _make_spec(api_env["tmp"] / "upload_src.xlsx")
    monkeypatch.setattr(api_rest, "generate_vor", _fake_generate)
    async with _client(_make_app()) as client:
        response = await client.post(
            "/api/v1/generations",
            headers={"Authorization": f"Bearer {TOKEN}"},
            data={"discipline": "ВК"},
            files={
                "spec": (
                    spec.name,
                    spec.read_bytes(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "ok"


async def test_generation_real_pipeline(
    api_env: dict,
) -> None:
    """Проверка на реальном образце СО (без моков)."""
    spec = _make_spec(api_env["upload"] / "spec.xlsx")
    async with _client(_make_app()) as client:
        response = await client.post(
            "/api/v1/generations",
            headers={"Authorization": f"Bearer {TOKEN}"},
            json={"discipline": "ВК", "spec_path": spec.name},
        )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "ok"
    assert isinstance(body["spec_id"], int)
    assert isinstance(body["vor_id"], int)
    assert isinstance(body["metrics"], dict)
    assert isinstance(body["validation_errors"], list)
    assert body["output_reference"].endswith(".xlsx")


def test_parallel_generations_serialized(
    api_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Два параллельных POST не выполняются одновременно (мьютекс)."""
    state = {"current": 0, "max": 0}
    lock = threading.Lock()

    def fake_generate_vor(**kwargs):
        with lock:
            state["current"] += 1
            state["max"] = max(state["max"], state["current"])
        time.sleep(0.15)
        with lock:
            state["current"] -= 1
        return PipelineResult(
            work_items=[],
            validation_errors=[],
            output_path=None,
            spec_id=1,
            vor_id=2,
            metrics={},
        )

    monkeypatch.setattr(api_rest, "generate_vor", fake_generate_vor)
    spec = _make_spec(api_env["upload"] / "spec.xlsx")
    app = _make_app()

    async def _run() -> list[httpx.Response]:
        async with _client(app) as client:
            payload = {"discipline": "ВК", "spec_path": spec.name}
            headers = {"Authorization": f"Bearer {TOKEN}"}
            return await asyncio.gather(
                client.post("/api/v1/generations", headers=headers, json=payload),
                client.post("/api/v1/generations", headers=headers, json=payload),
            )

    responses = asyncio.run(_run())
    assert all(r.status_code == 201 for r in responses)
    assert state["max"] == 1


def _fake_generate(**kwargs) -> PipelineResult:
    """Подмена generate_vor для тестов контракта ответа."""
    return PipelineResult(
        work_items=[],
        validation_errors=[],
        output_path=None,
        spec_id=1,
        vor_id=2,
        metrics={"parsed_count": 0},
    )


# ============================================
# СКАЧИВАНИЕ ФАЙЛА ВОР
# ============================================


async def test_generation_file_download(
    api_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GET /api/v1/generations/{vor_id}/file отдаёт xlsx ВОР."""
    from vor.db import Database

    monkeypatch.setattr(api_rest, "PROJECT_ROOT", api_env["tmp"])
    vor_file = api_env["tmp"] / "data" / "output" / "ВОР-TEST.xlsx"
    vor_file.write_bytes(b"xlsx-bytes")
    with Database(settings.db_full_path) as db:
        spec_id = db.save_specification(
            spec_code="TEST",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(
            spec_id=spec_id,
            output_file="data/output/ВОР-TEST.xlsx",
        )

    async with _client(_make_app()) as client:
        no_token = await client.get(f"/api/v1/generations/{vor_id}/file")
        response = await client.get(
            f"/api/v1/generations/{vor_id}/file",
            headers={"Authorization": f"Bearer {TOKEN}"},
        )
    assert no_token.status_code == 401
    assert response.status_code == 200
    assert response.content == b"xlsx-bytes"


async def test_generation_file_missing_404(api_env: dict) -> None:
    """Несуществующая ВОР → 404."""
    async with _client(_make_app()) as client:
        response = await client.get(
            "/api/v1/generations/999999/file",
            headers={"Authorization": f"Bearer {TOKEN}"},
        )
    assert response.status_code == 404


async def test_generation_file_outside_root_400(
    api_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Путь файла вне корня проекта → 400 (защита от обхода)."""
    from vor.db import Database

    outside = api_env["tmp"] / "secret.txt"
    outside.write_text("x", encoding="utf-8")
    # PROJECT_ROOT в тесте — временный каталог; подменяем его на подкаталог
    root = api_env["tmp"] / "proj"
    (root / "data" / "output").mkdir(parents=True)
    monkeypatch.setattr(api_rest, "PROJECT_ROOT", root)
    with Database(settings.db_full_path) as db:
        spec_id = db.save_specification(
            spec_code="TEST",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id, output_file=str(outside))

    async with _client(_make_app()) as client:
        response = await client.get(
            f"/api/v1/generations/{vor_id}/file",
            headers={"Authorization": f"Bearer {TOKEN}"},
        )
    assert response.status_code == 400


# ============================================
# LLM КОМПАНИИ (llm_* поля)
# ============================================


def _capture_generate(calls: list[dict]):
    """generate_vor-заглушка, складывающая kwargs вызова."""

    def fake(**kwargs) -> PipelineResult:
        calls.append(kwargs)
        return _fake_generate(**kwargs)

    return fake


async def test_generation_json_llm_config_passed(
    api_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """llm_* поля JSON передаются в generate_vor как CompanyLLMConfig."""
    spec = _make_spec(api_env["upload"] / "spec.xlsx")
    calls: list[dict] = []
    monkeypatch.setattr(api_rest, "generate_vor", _capture_generate(calls))
    async with _client(_make_app()) as client:
        response = await client.post(
            "/api/v1/generations",
            headers={"Authorization": f"Bearer {TOKEN}"},
            json={
                "discipline": "ВК",
                "spec_path": spec.name,
                "generator_type": "hybrid",
                "llm_provider": "openai_compatible",
                "llm_base_url": "https://foundation-models.api.cloud.ru/v1",
                "llm_model": "GigaChat/GigaChat-4-708B-A41",
                "llm_api_key": "sk-company-secret",
            },
        )
    assert response.status_code == 201
    assert calls, "generate_vor не вызван"
    llm = calls[0]["llm_config"]
    assert llm is not None
    assert llm.base_url == "https://foundation-models.api.cloud.ru/v1"
    assert llm.model == "GigaChat/GigaChat-4-708B-A41"
    assert llm.api_key == "sk-company-secret"
    assert "sk-company-secret" not in response.text


async def test_generation_multipart_llm_config_passed(
    api_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """llm_* поля multipart передаются в generate_vor."""
    spec = _make_spec(api_env["tmp"] / "upload_src.xlsx")
    calls: list[dict] = []
    monkeypatch.setattr(api_rest, "generate_vor", _capture_generate(calls))
    async with _client(_make_app()) as client:
        response = await client.post(
            "/api/v1/generations",
            headers={"Authorization": f"Bearer {TOKEN}"},
            data={
                "discipline": "ВК",
                "generator_type": "hybrid",
                "llm_base_url": "https://foundation-models.api.cloud.ru/v1",
                "llm_model": "GigaChat/GigaChat-4-708B-A41",
                "llm_api_key": "sk-company-secret",
            },
            files={
                "spec": (
                    spec.name,
                    spec.read_bytes(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
    assert response.status_code == 201
    assert calls and calls[0]["llm_config"] is not None
    assert calls[0]["llm_config"].model == "GigaChat/GigaChat-4-708B-A41"


async def test_generation_partial_llm_fields_400(
    api_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Частично переданные llm_* поля → 400 без утечки ключа."""
    spec = _make_spec(api_env["upload"] / "spec.xlsx")
    async with _client(_make_app()) as client:
        response = await client.post(
            "/api/v1/generations",
            headers={"Authorization": f"Bearer {TOKEN}"},
            json={
                "discipline": "ВК",
                "spec_path": spec.name,
                "llm_model": "GigaChat/GigaChat-4-708B-A41",
                "llm_api_key": "sk-company-secret",
            },
        )
    assert response.status_code == 400
    assert "sk-company-secret" not in response.text


async def test_generation_unsupported_llm_provider_400(
    api_env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Неподдерживаемый провайдер LLM → 400."""
    spec = _make_spec(api_env["upload"] / "spec.xlsx")
    async with _client(_make_app()) as client:
        response = await client.post(
            "/api/v1/generations",
            headers={"Authorization": f"Bearer {TOKEN}"},
            json={
                "discipline": "ВК",
                "spec_path": spec.name,
                "llm_provider": "ollama",
                "llm_base_url": "http://localhost:11434/v1",
                "llm_model": "qwen",
                "llm_api_key": "k",
            },
        )
    assert response.status_code == 400
