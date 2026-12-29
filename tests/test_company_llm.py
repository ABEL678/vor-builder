"""Тесты клиента LLM компании (OpenAI-совместимый endpoint из СОД)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from vor.db import Database
from vor.models import Discipline, WorkItem, WorkType
from vor.name_generator import CompanyLLMClient, CompanyLLMConfig
from vor.name_generator.hybrid import HybridGenerator
from vor.name_generator.llm_client import LLMError
from vor.pipeline import _get_generator

API_KEY = "sk-company-secret-123"
BASE_URL = "https://foundation-models.api.cloud.ru/v1"


def _client(handler, tmp_path: Path) -> CompanyLLMClient:
    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(transport=transport)
    return CompanyLLMClient(
        base_url=BASE_URL,
        api_key=API_KEY,
        model="GigaChat/GigaChat-4-708B-A41",
        db_path=tmp_path / "cache.db",
        client=http_client,
    )


def test_generate_sends_chat_completions_and_caches(tmp_path: Path) -> None:
    """Запрос к /chat/completions с Bearer-ключом; ответ валидируется и кэшируется."""
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert str(request.url) == f"{BASE_URL}/chat/completions"
        assert request.headers["Authorization"] == f"Bearer {API_KEY}"
        body = json.loads(request.content)
        assert body["model"] == "GigaChat/GigaChat-4-708B-A41"
        assert body["temperature"] == 0.1
        assert body["messages"][0]["role"] == "system"
        assert body["messages"][1]["content"] == "Тест"
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": "  Монтаж тестового узла  "}}
                ]
            },
        )

    client = _client(handler, tmp_path)

    assert client.generate("Тест") == "Монтаж тестового узла"
    # Второй вызов — из кэша, без HTTP
    assert client.generate("Тест") == "Монтаж тестового узла"
    assert len(calls) == 1

    with Database(tmp_path / "cache.db") as db:
        stats = db.get_llm_cache_stats()
    assert stats["count"] == 1


def test_generate_rejects_refusal_and_does_not_cache(tmp_path: Path) -> None:
    """Отказной ответ LLM отбрасывается и не кэшируется."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": "Извините, не могу помочь"}}
                ]
            },
        )

    client = _client(handler, tmp_path)

    assert client.generate("Тест") is None
    with Database(tmp_path / "cache.db") as db:
        assert db.get_llm_cache_stats()["count"] == 0


def test_generate_http_error_raises_llm_error_without_key(
    tmp_path: Path,
) -> None:
    """HTTP-ошибка → LLMError; ключ не попадает в текст ошибки."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"detail": "boom"})

    client = _client(handler, tmp_path)

    with pytest.raises(LLMError) as exc_info:
        client.generate("Тест")
    assert "500" in str(exc_info.value)
    assert API_KEY not in str(exc_info.value)


def test_generate_network_error_raises_llm_error(tmp_path: Path) -> None:
    """Сетевая ошибка → LLMError."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    client = _client(handler, tmp_path)

    with pytest.raises(LLMError):
        client.generate("Тест")


def test_generate_unexpected_payload_raises_llm_error(tmp_path: Path) -> None:
    """Неожиданный JSON → LLMError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"unexpected": True})

    client = _client(handler, tmp_path)

    with pytest.raises(LLMError):
        client.generate("Тест")


def test_generate_without_key_raises_llm_error(tmp_path: Path) -> None:
    """Пустой ключ → LLMError (fail-closed, без сетевых запросов)."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("HTTP-вызов не ожидался")

    transport = httpx.MockTransport(handler)
    client = CompanyLLMClient(
        base_url=BASE_URL,
        api_key="",
        model="model",
        db_path=tmp_path / "cache.db",
        client=httpx.Client(transport=transport),
    )

    with pytest.raises(LLMError):
        client.generate("Тест")


def test_config_validation_and_repr_hides_key() -> None:
    """CompanyLLMConfig проверяет поля и не показывает ключ в repr."""
    with pytest.raises(ValueError):
        CompanyLLMConfig(base_url="", api_key="k", model="m")
    with pytest.raises(ValueError):
        CompanyLLMConfig(base_url="https://x/v1", api_key="", model="m")
    with pytest.raises(ValueError):
        CompanyLLMConfig(base_url="https://x/v1", api_key="k", model="")

    config = CompanyLLMConfig(base_url=BASE_URL, api_key=API_KEY, model="m")
    assert API_KEY not in repr(config)


def test_get_generator_hybrid_with_company_llm(tmp_path: Path) -> None:
    """_get_generator(..., "hybrid", llm_config=...) → CompanyLLMClient."""
    config = CompanyLLMConfig(
        base_url=BASE_URL, api_key=API_KEY, model="GigaChat/GigaChat-4-708B-A41"
    )

    gen = _get_generator(
        "ВК", "hybrid", db_path=tmp_path / "cache.db", llm_config=config
    )

    assert isinstance(gen, HybridGenerator)
    assert isinstance(gen._llm, CompanyLLMClient)
    assert gen._llm.model == "GigaChat/GigaChat-4-708B-A41"
    assert gen.version() == "1.0-hybrid+GigaChat/GigaChat-4-708B-A41"


def test_hybrid_uses_company_llm_for_uncovered_block(tmp_path: Path) -> None:
    """Гибрид с клиентом компании вызывает CompanyLLMClient для блока без шаблона."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": "Установка тестового прибора"}}
                ]
            },
        )

    llm = _client(handler, tmp_path)
    gen = HybridGenerator("ВК", llm_client=llm)
    item = WorkItem(
        source_row_ids=[1],
        discipline=Discipline.ВК,
        block="Прочее",
        system="В1",
        work_name="",
        unit="шт.",
        quantity=1.0,
        work_type=WorkType.MONTAGE,
        type_mark="Прибор",
        name="Прибор тестовый",
    )

    assert gen.generate(item) == "Установка тестового прибора"
    assert gen.llm_count == 1
