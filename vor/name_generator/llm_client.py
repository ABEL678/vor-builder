"""Клиент локальной LLM (Ollama) и few-shot примеры.

Использует httpx (соблюдение стека проекта, без пакета `ollama`).
Кэш ответов — таблица ``llm_cache`` в SQLite (через Database).
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import httpx
import yaml
from loguru import logger

from vor.config import PROJECT_ROOT, settings
from vor.db import Database

# Системный промпт
SYSTEM_PROMPT = (
    "Ты — инженер-сметчик. Преобразуй позицию спецификации оборудования "
    "в нормативное наименование работы для ведомости объёмов работ. "
    "Наименование должно начинаться с «Монтаж», «Установка» или «Устройство». "
    "Ответь ТОЛЬКО наименованием, без пояснений и кавычек."
)

# Допустимые ведущие глаголы
_VERB_PREFIXES = ("Монтаж", "Установка", "Устройство")

# Маркеры мусора в ответе LLM
_REFUSAL_MARKERS = (
    "не могу",
    "не могу помочь",
    "как ии",
    "as an ai",
    "not possible",
    "извините",
)


def _strip_quotes(text: str) -> str:
    """Убрать кавычки и лишние пробелы."""
    return text.strip().strip('"').strip("'").strip()


def _collapse(text: str) -> str:
    """Свернуть множественные пробелы."""
    return re.sub(r"\s+", " ", text).strip()


def _is_valid_answer(name: str) -> bool:
    """Проверить, что ответ LLM годится в ВОР.

    Требования:
    - не пустой, разумной длины;
    - начинается с «Монтаж» / «Установка» / «Устройство»;
    - не содержит отказных фраз.

    Args:
        name: Ответ LLM.

    Returns:
        True, если наименование пригодно.
    """
    text = _collapse(_strip_quotes(name))
    if not text or len(text) > 500:
        return False
    lower = text.lower()
    if any(marker in lower for marker in _REFUSAL_MARKERS):
        return False
    return text.startswith(_VERB_PREFIXES)


class LLMError(Exception):
    """Ошибка обращения к локальной LLM."""


class OllamaClient:
    """Клиент локальной Ollama через HTTP API (httpx).

    Поддерживает кэш ответов в таблице llm_cache (по SHA-256 промпта
    и модели). При недоступности Ollama поднимает LLMError — вызывающий
    генератор откатывается на шаблоны.
    """

    def __init__(
        self,
        model: str | None = None,
        host: str | None = None,
        db_path: str | Path | None = None,
        *,
        timeout: float = 60.0,
        client: httpx.Client | None = None,
    ) -> None:
        """Создать клиент Ollama.

        Args:
            model: Модель Ollama (None — из settings.ollama_model).
            host: Адрес Ollama (None — из settings.ollama_host).
            db_path: Путь к БД для кэша (None — из settings).
            timeout: Таймаут HTTP-запроса, сек.
            client: Готовый httpx.Client (для тестов).
        """
        self.model = model or settings.ollama_model
        self.host = (host or settings.ollama_host).rstrip("/")
        self._db_path = db_path or settings.db_full_path
        self._timeout = timeout
        self._client = client

    def generate(self, prompt: str) -> str | None:
        """Сгенерировать ответ LLM по промпту.

        Порядок: кэш → запрос к Ollama → сохранение в кэш.

        Args:
            prompt: Пользовательский промпт.

        Returns:
            Текст ответа или None, если ответ отброшен (отказ/мусор).

        Raises:
            LLMError: Ollama недоступна или вернула ошибку.
        """
        cache_key = self._cache_key(prompt)
        cached = self._get_cached(cache_key)
        if cached is not None:
            logger.debug("LLM cache hit: {}", cache_key[:12])
            return cached

        raw = self._request(prompt)
        answer = _collapse(_strip_quotes(raw))
        if not _is_valid_answer(answer):
            logger.warning("LLM вернула непригодный ответ: {!r}", raw[:200])
            return None

        self._save_cache(cache_key, prompt, answer)
        return answer

    def _request(self, prompt: str) -> str:
        """Отправить запрос к Ollama /api/chat."""
        url = f"{self.host}/api/chat"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "options": {"temperature": 0.1},
        }
        client = self._client or httpx.Client(timeout=self._timeout)
        try:
            response = client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPError as exc:
            raise LLMError(f"Ollama недоступна ({url}): {exc}") from exc
        except (TypeError, ValueError) as exc:
            raise LLMError(f"Некорректный ответ Ollama: {exc}") from exc
        finally:
            if self._client is None:
                client.close()

        try:
            content = data["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise LLMError(f"Неожиданный ответ Ollama: {data}") from exc
        return str(content)

    def _cache_key(self, prompt: str) -> str:
        """SHA-256 от модели и промпта."""
        payload = f"{self.model}\n{prompt}".encode()
        return hashlib.sha256(payload).hexdigest()

    def _get_cached(self, key: str) -> str | None:
        """Прочитать ответ из кэша БД (ошибки БД не ломают генерацию)."""
        try:
            with Database(self._db_path) as db:
                row = db.get_llm_cache(key)
        except Exception as exc:  # кэш не критичен
            logger.debug("Кэш LLM недоступен: {}", exc)
            return None
        if not row:
            return None
        output = row.get("output_text")
        return str(output) if output else None

    def _save_cache(self, key: str, prompt: str, answer: str) -> None:
        """Сохранить ответ в кэш БД (ошибки не ломают генерацию)."""
        try:
            with Database(self._db_path) as db:
                db.save_llm_cache(key, prompt, answer, self.model)
        except Exception as exc:  # кэш не критичен
            logger.debug("Не удалось сохранить кэш LLM: {}", exc)


def load_few_shot_examples(
    discipline: str,
    _block: str,
    k: int = 5,
) -> list[str]:
    """Подобрать few-shot примеры из docs/feedback/issues.yaml.

    Реестр замечаний содержит требования заказчика к наименованиям.
    Отбираем до k требований, применимых к дисциплине
    (``affected_disciplines``: точное совпадение, префикс или «все»).

    Args:
        discipline: Код дисциплины.
        _block: Блок ВОР (резерв для будущей фильтрации).
        k: Максимум примеров.

    Returns:
        Список строк-примеров (пустой, если файл недоступен).
    """
    path = PROJECT_ROOT / "docs" / "feedback" / "issues.yaml"
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    issues = (data or {}).get("issues") or []
    examples: list[str] = []
    for issue in issues:
        affected = issue.get("affected_disciplines") or []
        if affected and not any(
            a == "все" or a == discipline or discipline.startswith(str(a))
            for a in affected
        ):
            continue
        requirement = str(issue.get("requirement") or "").strip()
        if requirement:
            examples.append(requirement)
        if len(examples) >= k:
            break
    return examples
