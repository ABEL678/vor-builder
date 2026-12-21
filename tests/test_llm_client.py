"""Тесты клиента локальной LLM (Ollama) и few-shot примеров."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from vor.db import Database
from vor.name_generator.llm_client import (
    LLMError,
    OllamaClient,
    _is_valid_answer,
    load_few_shot_examples,
)


def _client(handler, tmp_path: Path) -> OllamaClient:
    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(transport=transport)
    return OllamaClient(
        model="qwen2.5:7b-instruct",
        host="http://localhost:11434/",
        db_path=tmp_path / "cache.db",
        client=http_client,
    )


def test_generate_sends_chat_request_and_caches(tmp_path: Path) -> None:
    """Запрос в /api/chat, ответ валидируется и кэшируется в БД."""
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert str(request.url) == "http://localhost:11434/api/chat"
        body = json.loads(request.content)
        assert body["model"] == "qwen2.5:7b-instruct"
        assert body["stream"] is False
        assert body["options"]["temperature"] == 0.1
        assert body["messages"][0]["role"] == "system"
        assert body["messages"][1]["content"] == "Тест"
        return httpx.Response(
            200, json={"message": {"content": "  Монтаж тестового узла  "}}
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
    """Отказ LLM → None, в кэш не пишется, повторный вызов идёт в сеть."""
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            200,
            json={"message": {"content": "Извините, я не могу помочь"}},
        )

    client = _client(handler, tmp_path)

    assert client.generate("Тест") is None
    assert client.generate("Тест") is None
    assert len(calls) == 2


def test_generate_rejects_answer_without_verb(tmp_path: Path) -> None:
    """Ответ без ведущего глагола → None (требование GEN-001)."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"message": {"content": "Тестовый узел"}})

    client = _client(handler, tmp_path)
    assert client.generate("Тест") is None


def test_generate_http_error_raises_llm_error(tmp_path: Path) -> None:
    """HTTP-ошибка Ollama → LLMError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="internal error")

    client = _client(handler, tmp_path)
    with pytest.raises(LLMError):
        client.generate("Тест")


def test_generate_network_error_raises_llm_error(tmp_path: Path) -> None:
    """Ollama недоступна → LLMError."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    client = _client(handler, tmp_path)
    with pytest.raises(LLMError):
        client.generate("Тест")


def test_generate_bad_json_raises_llm_error(tmp_path: Path) -> None:
    """Некорректный JSON → LLMError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not json")

    client = _client(handler, tmp_path)
    with pytest.raises(LLMError):
        client.generate("Тест")


def test_generate_unexpected_payload_raises_llm_error(tmp_path: Path) -> None:
    """Ответ без message.content → LLMError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"unexpected": True})

    client = _client(handler, tmp_path)
    with pytest.raises(LLMError):
        client.generate("Тест")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Монтаж трубы", True),
        ("Установка крана", True),
        ("Устройство изоляции", True),
        ("монтаж трубы", False),
        ("", False),
        ("Извините, не могу", False),
        ("Монтаж " + "х" * 600, False),
        ('"Монтаж трубы"', True),
    ],
)
def test_is_valid_answer(text: str, expected: bool) -> None:
    """Валидация ответа LLM."""
    assert _is_valid_answer(text) is expected


def test_load_few_shot_examples() -> None:
    """Few-shot примеры берутся из реестра замечаний."""
    examples = load_few_shot_examples("ВК", "Трубопроводы", k=5)
    assert examples
    assert len(examples) <= 5
    assert all(isinstance(item, str) and item for item in examples)

    two = load_few_shot_examples("ВК", "Трубопроводы", k=2)
    assert len(two) == 2
