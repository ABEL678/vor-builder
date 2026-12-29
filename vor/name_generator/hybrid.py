"""Гибридный генератор наименований: шаблоны + локальная LLM.

Стратегия:
1. Если для позиции найден шаблон (TemplateGenerator) — используем шаблон.
2. Если шаблона нет (fallback-случай) — запрашиваем локальную LLM
   (Ollama) с few-shot примерами из реестра замечаний.
3. При недоступности LLM или непригодном ответе — откат на шаблонный
   fallback (генерация не прерывается).
"""

from __future__ import annotations

import re
from pathlib import Path

from loguru import logger

from vor.models import WorkItem
from vor.name_generator.base import NameGenerator
from vor.name_generator.company_llm import CompanyLLMClient
from vor.name_generator.llm_client import (
    LLMError,
    OllamaClient,
    load_few_shot_examples,
)
from vor.name_generator.template import TemplateGenerator

_VERBS = ("Монтаж", "Установка", "Устройство")


class HybridGenerator(NameGenerator):
    """Шаблоны + LLM для непокрытых шаблонами позиций.

    Клиент LLM либо передаётся готовым (LLM компании из настроек СОД —
    ``CompanyLLMClient``), либо создаётся локальный ``OllamaClient``.
    """

    def __init__(
        self,
        discipline: str = "ВК",
        *,
        db_path: str | Path | None = None,
        llm_client: OllamaClient | CompanyLLMClient | None = None,
        template_generator: TemplateGenerator | None = None,
    ) -> None:
        """Инициализировать гибридный генератор.

        Args:
            discipline: Код дисциплины.
            db_path: Путь к БД для кэша LLM (None — из settings).
            llm_client: Готовый клиент LLM (для тестов и LLM компании).
            template_generator: Готовый шаблонный генератор (для тестов).
        """
        self.discipline = discipline
        self._template = template_generator or TemplateGenerator(discipline)
        self._llm = llm_client or OllamaClient(db_path=db_path)
        self.template_count = 0
        self.llm_count = 0
        self.fallback_count = 0

    def generate(self, work_item: WorkItem) -> str:
        """Сгенерировать наименование: шаблон → LLM → fallback."""
        if self._template._select_template(work_item) is not None:
            self.template_count += 1
            return self._template.generate(work_item)

        prompt = self._build_prompt(work_item)
        answer: str | None = None
        try:
            answer = self._llm.generate(prompt)
        except LLMError as exc:
            logger.warning("LLM недоступна, откат на шаблон: {}", exc)

        if answer:
            self.llm_count += 1
            return self._ensure_verb(answer, work_item)

        self.fallback_count += 1
        return self._template.generate(work_item)

    def version(self) -> str:
        """Версия генератора."""
        return f"1.0-hybrid+{self._llm.model}"

    def _build_prompt(self, work_item: WorkItem) -> str:
        """Собрать промпт с few-shot примерами из реестра замечаний."""
        examples = self._examples(work_item.block or "")
        examples_text = (
            "\n".join(f"- {ex}" for ex in examples)
            if examples
            else "- соблюдай типовые формулировки наименований работ"
        )
        return (
            f"Дисциплина: {self.discipline}\n"
            f"Блок: {work_item.block or ''}\n"
            f"Система: {work_item.system or ''}\n\n"
            f"Требования заказчика (примеры):\n{examples_text}\n\n"
            f"Позиция СО:\n"
            f"Тип/марка: {work_item.type_mark or ''}\n"
            f"Наименование: {work_item.name or ''}\n"
            f"Ед.изм.: {work_item.unit or ''}\n"
            f"Количество: {work_item.quantity}\n\n"
            "Сформируй одно нормативное наименование работы, начиная с "
            "«Монтаж», «Установка» или «Устройство». Без пояснений."
        )

    def _examples(self, block: str) -> list[str]:
        """Few-shot примеры (кэшируются в памяти на генератор)."""
        cache = getattr(self, "_examples_cache", None)
        if cache is None:
            cache = {}
            self._examples_cache = cache
        if block not in cache:
            cache[block] = load_few_shot_examples(self.discipline, block, k=5)
        return cache[block]

    @staticmethod
    def _ensure_verb(name: str, work_item: WorkItem) -> str:
        """Гарантировать ведущий глагол (GEN-001)."""
        cleaned = re.sub(r"\s+", " ", name).strip()
        if not cleaned.startswith(_VERBS):
            cleaned = f"{work_item.work_type.value} {cleaned}"
        return cleaned
