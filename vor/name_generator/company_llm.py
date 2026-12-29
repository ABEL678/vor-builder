"""Клиент LLM компании (OpenAI-совместимый endpoint, передаётся из СОД).

СОД владеет настройками ИИ компании (провайдер, модель, ключ, базовый URL)
и передаёт их в запросе генерации. Вор-билдер ключ не хранит: он живёт
только в памяти вызова, в БД (llm_cache) и логи не попадает.

Протокол: ``POST {base_url}/chat/completions`` с ``Authorization: Bearer``,
тело ``{model, messages, temperature}``; ответ — ``choices[0].message.content``.

Кэш ответов — таблица ``llm_cache`` (ключ — SHA-256 модели и промпта);
при недоступности/ошибке LLM — ``LLMError``, генератор откатывается на
шаблоны (генерация не прерывается).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from loguru import logger

from vor.name_generator.llm_client import (
    SYSTEM_PROMPT as _SYSTEM_PROMPT,
)
from vor.name_generator.llm_client import (
    LLMError,
    _collapse,
    _is_valid_answer,
    _strip_quotes,
)

# Валидный по умолчанию таймаут запроса к LLM компании, сек.
DEFAULT_TIMEOUT = 60.0

# Единственный поддерживаемый провайдер LLM компании (OpenAI-совместимый).
SUPPORTED_PROVIDERS = frozenset({"openai_compatible"})


@dataclass(frozen=True)
class CompanyLLMConfig:
    """Настройки LLM компании, переданные из СОД в запросе генерации.

    ``api_key`` скрыт из repr, чтобы ключ не попал в логи и текст ошибок.
    """

    base_url: str
    api_key: str = field(repr=False)
    model: str
    timeout: float = DEFAULT_TIMEOUT
    verify_ssl: bool = True

    def __post_init__(self) -> None:
        if not (self.base_url or "").strip():
            raise ValueError("LLM компании: не задан base_url")
        if not (self.api_key or "").strip():
            raise ValueError("LLM компании: не задан api_key")
        if not (self.model or "").strip():
            raise ValueError("LLM компании: не задана модель")


class CompanyLLMClient:
    """Клиент OpenAI-совместимой LLM компании (без локальной Ollama).

    Аргументы ``api_key``/``base_url``/``model`` приходят из настроек
    компании СОД и не сохраняются на диске. Ключ не выводится в тексты
    ошибок и логи.
    """

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        db_path: str | Path | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        verify_ssl: bool = True,
        client: httpx.Client | None = None,
    ) -> None:
        """Создать клиент LLM компании.

        Args:
            base_url: Базовый URL API с версией (например
                ``https://foundation-models.api.cloud.ru/v1``).
            api_key: API-ключ компании.
            model: Модель (например ``GigaChat/GigaChat-4-708B-A41``).
            db_path: Путь к БД для кэша ответов (None — без кэша).
            timeout: Таймаут HTTP-запроса, сек.
            verify_ssl: Проверять SSL-сертификат прокси/провайдера.
            client: Готовый httpx.Client (для тестов).
        """
        self.base_url = (base_url or "").strip().rstrip("/")
        self._api_key = (api_key or "").strip()
        self.model = (model or "").strip()
        self._db_path = db_path
        self._timeout = timeout
        self._verify_ssl = verify_ssl
        self._client = client

    @property
    def key_configured(self) -> bool:
        """Задан ли API-ключ (сам ключ наружу не отдаётся)."""
        return bool(self._api_key)

    def generate(self, prompt: str) -> str | None:
        """Сгенерировать ответ LLM по промпту.

        Порядок: кэш → запрос к endpoint → проверка ответа → кэш.

        Args:
            prompt: Пользовательский промпт.

        Returns:
            Текст ответа или None, если ответ отброшен (отказ/мусор).

        Raises:
            LLMError: LLM недоступна или вернула ошибку.
        """
        cache_key = self._cache_key(prompt)
        cached = self._get_cached(cache_key)
        if cached is not None:
            logger.debug("LLM компании cache hit: {}", cache_key[:12])
            return cached

        raw = self._request(prompt)
        answer = _collapse(_strip_quotes(raw))
        if not _is_valid_answer(answer):
            logger.warning(
                "LLM компании вернула непригодный ответ: {!r}",
                raw[:200],
            )
            return None

        self._save_cache(cache_key, prompt, answer)
        return answer

    def _request(self, prompt: str) -> str:
        """Отправить запрос к ``{base_url}/chat/completions``."""
        if not self.base_url:
            raise LLMError("LLM компании: не задан базовый URL")
        if not self.key_configured:
            raise LLMError("LLM компании: не задан API-ключ")
        if not self.model:
            raise LLMError("LLM компании: не задана модель")

        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        client = self._client or httpx.Client(
            timeout=self._timeout,
            verify=self._verify_ssl,
            follow_redirects=False,
        )
        try:
            response = client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPStatusError as exc:
            # Текст httpx не содержит ключа — в заголовке запроса; тело
            # ответа не подставляем.
            raise LLMError(
                f"LLM компании вернула HTTP {exc.response.status_code} ({url})"
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMError(f"LLM компании недоступна ({url}): {exc}") from exc
        except (TypeError, ValueError) as exc:
            raise LLMError(f"Некорректный ответ LLM компании: {exc}") from exc
        finally:
            if self._client is None:
                client.close()

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"Неожиданный ответ LLM компании: {data}") from exc
        return str(content or "")

    def _cache_key(self, prompt: str) -> str:
        """SHA-256 от модели и промпта."""
        payload = f"{self.model}\n{prompt}".encode()
        return hashlib.sha256(payload).hexdigest()

    def _get_cached(self, key: str) -> str | None:
        """Прочитать ответ из кэша БД (ошибки БД не ломают генерацию)."""
        if self._db_path is None:
            return None
        from vor.db import Database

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
        if self._db_path is None:
            return
        from vor.db import Database

        try:
            with Database(self._db_path) as db:
                db.save_llm_cache(key, prompt, answer, self.model)
        except Exception as exc:  # кэш не критичен
            logger.debug("Не удалось сохранить кэш LLM: {}", exc)
