"""Генератор наименований работ по Jinja2-шаблонам.

Реализует стратегию формирования work_name из WorkItem на основе
YAML-шаблонов дисциплины (templates/*.yaml).

Поток:
    grouper -> TemplateGenerator.generate() -> validator

Пример:
    from vor.name_generator import TemplateGenerator

    gen = TemplateGenerator(discipline="ВК")
    name = gen.generate(work_item)
"""

import re
from typing import Any

import pymorphy3
from jinja2 import DictLoader, Environment, StrictUndefined
from loguru import logger

from vor.models import WorkItem
from vor.references.loader import load_templates

# Глобальный морфологический анализатор (поток-безопасен для чтения)
_MORPH = pymorphy3.MorphAnalyzer()

# Маппинг support_type: паттерн -> склонённая форма
_SUPPORT_TYPE_MAP: dict[str, str] = {
    "хомут": "хомута",
    "кронштейн": "кронштейна",
    "подвеск": "подвески",
    "креп": "крепления",
    "опор": "опор",
    "траверс": "траверса",
    "шпильк": "шпильки",
    "анкер": "анкера",
    "дюбел": "дюбеля",
}


def _decline_genitive(text: str | None) -> str:
    """Склонить фразу в родительный падеж по словам.

    Разбивает фразу на слова, склоняет каждое русское слово,
    пропускает латиницу, цифры, артикулы, предлоги.
    Сохраняет регистр первого символа каждого слова.

    Args:
        text: Исходный текст (напр. "Установка повышения давления").

    Returns:
        Текст в родительном падеже (каждое русское слово),
        или исходный текст, если склонение невозможно.
    """
    if not text:
        return ""
    words = text.split()
    result: list[str] = []
    for word in words:
        # Пропускаем слова без русских букв (латиница, цифры,
        # артикулы, ГОСТы)
        if not any("а" <= ch.lower() <= "я" or ch.lower() == "ё"
                   for ch in word):
            result.append(word)
            continue
        preserves_case = word[0].isupper() if word else False
        word_lower = word.lower()
        parses = _MORPH.parse(word_lower)
        if not parses:
            result.append(word)
            continue
        inflected = parses[0].inflect(frozenset(["gen1"]))
        if inflected is None:
            result.append(word)
        else:
            declined = inflected.word
            if preserves_case and declined:
                declined = declined[0].upper() + declined[1:]
            result.append(declined)
    return " ".join(result)


def _resolve_support_type(type_mark: str) -> str:
    """Найти склонённую форму support_type из type_mark.

    Ищет паттерны из _SUPPORT_TYPE_MAP в type_mark (регистронезависимо).
    Первый найденный паттерн возвращает склонённую форму.

    Args:
        type_mark: Исходный тип/марка (напр. "хомут ХР100").

    Returns:
        Склонённая форма или type_mark как fallback.
    """
    type_mark_lower = type_mark.lower()
    for pattern, declined in _SUPPORT_TYPE_MAP.items():
        if pattern in type_mark_lower:
            return declined
    return type_mark


def _collapse_whitespace(text: str) -> str:
    """Свернуть множественные пробелы в один.

    Args:
        text: Исходный текст.

    Returns:
        Текст с одинарными пробелами.
    """
    return re.sub(r"\s+", " ", text).strip()


class TemplateGenerator:
    """Генератор наименований работ по Jinja2-шаблонам.

    Загружает шаблоны из YAML-файла дисциплины, выбирает подходящий
    по conditions (block, type_mark_contains), заполняет плейсхолдеры
    и рендерит результат.

    Attributes:
        discipline: Код дисциплины (напр. "ВК").
        templates: Список загруженных шаблонов.
        _env: Jinja2-окружение.
    """

    def __init__(self, discipline: str = "ВК") -> None:
        """Инициализировать генератор для дисциплины.

        Args:
            discipline: Код дисциплины (напр. "ВК").
        """
        self.discipline = discipline
        self.templates = load_templates(discipline)
        self._env = Environment(
            loader=DictLoader({}),
            undefined=StrictUndefined,
            autoescape=False,
        )
        logger.info(
            "TemplateGenerator инициализирован: discipline={}, templates={}",
            discipline,
            len(self.templates),
        )

    def generate(self, work_item: WorkItem) -> str:
        """Сгенерировать наименование работы из WorkItem.

        Выбирает подходящий шаблон по conditions, заполняет
        плейсхолдеры (material, material_decl, dn, item_name_decl,
        support_type), рендерит Jinja2, применяет post-processing
        (has_insulation, collapse whitespace).

        Args:
            work_item: Позиция ВОР от группировщика.

        Returns:
            Сгенерированное наименование работы.
        """
        # 1. Выбрать шаблон
        template_def = self._select_template(work_item)
        if template_def is None:
            return self._fallback(work_item)

        # 2. Заполнить плейсхолдеры
        context = self._build_context(work_item, template_def)

        # 3. Рендер Jinja2
        try:
            pattern = template_def["pattern"]
            template = self._env.from_string(pattern)
            result = template.render(**context)
        except Exception as exc:
            logger.error(
                "Ошибка рендера шаблона {}: {}",
                template_def.get("id", "?"),
                exc,
            )
            return self._fallback(work_item)

        # 4. Post-processing
        result = _collapse_whitespace(result)

        # 4a. has_insulation
        if work_item.has_insulation and work_item.block == "Трубопроводы":
            result = result.replace(
                "с фасонными частями, креплениями",
                "с фасонными частями, креплениями, изоляцией",
            )

        logger.debug("Сгенерировано: {} -> {}", work_item.block, result)
        return result

    def version(self) -> str:
        """Возвращает строковую версию генератора.

        Returns:
            Версия генератора.
        """
        return "1.0-jinja2"

    def _select_template(self, work_item: WorkItem) -> dict[str, Any] | None:
        """Выбрать первый подходящий шаблон.

        Приоритет:
        1. name_contains — поиск по полному наименованию из СО.
        2. type_mark_contains — fallback для обратной совместимости.
        3. Только block — если нет ни name_contains, ни type_mark_contains.

        Args:
            work_item: Позиция ВОР.

        Returns:
            Определение шаблона или None.
        """
        name_lower = (work_item.name or "").lower()
        type_mark_lower = (work_item.type_mark or "").lower()

        for tpl in self.templates:
            conditions = tpl.get("conditions", {})

            # Проверка block (точное совпадение)
            block_match = conditions.get("block")
            if block_match and work_item.block != block_match:
                continue

            # Приоритет 1: name_contains
            name_patterns = conditions.get("name_contains", [])
            if name_patterns and any(
                pat.lower() in name_lower for pat in name_patterns
            ):
                logger.debug(
                    "Шаблон выбран по name_contains: {} (block={}, name={})",
                    tpl["id"],
                    block_match,
                    name_patterns,
                )
                return tpl

            # Приоритет 2 (fallback): type_mark_contains
            type_mark_patterns = conditions.get("type_mark_contains", [])
            if type_mark_patterns and any(
                pat.lower() in type_mark_lower for pat in type_mark_patterns
            ):
                logger.debug(
                    "Шаблон выбран по type_mark_contains: {} (block={}, type_mark={})",
                    tpl["id"],
                    block_match,
                    type_mark_patterns,
                )
                return tpl

            # Если у шаблона нет ни name_contains, ни type_mark_contains —
            # матчимся только по block
            if not name_patterns and not type_mark_patterns:
                logger.debug(
                    "Шаблон выбран по block: {} (block={})",
                    tpl["id"],
                    block_match,
                )
                return tpl

        return None

    def _build_context(
        self, work_item: WorkItem, template_def: dict[str, Any]
    ) -> dict[str, Any]:
        """Собрать контекст для рендера шаблона.

        Args:
            work_item: Позиция ВОР.
            template_def: Определение шаблона.

        Returns:
            Словарь плейсхолдеров для Jinja2.
        """
        # Извлекаем плейсхолдеры из pattern
        pattern = template_def["pattern"]
        placeholder_names = self._extract_placeholder_names(pattern)

        context: dict[str, Any] = {}

        for name in placeholder_names:
            if name == "material":
                context[name] = work_item.material or ""
            elif name == "material_decl":
                context[name] = _decline_genitive(work_item.material)
            elif name == "dn":
                context[name] = str(work_item.diameter) if work_item.diameter else ""
            elif name == "item_name_decl":
                context[name] = _decline_genitive(
                    work_item.name or work_item.type_mark or ""
                )
            elif name == "support_type":
                context[name] = _resolve_support_type(work_item.type_mark or "")
            elif name == "has_insulation":
                context[name] = work_item.has_insulation
            else:
                context[name] = ""

        return context

    @staticmethod
    def _extract_placeholder_names(pattern: str) -> set[str]:
        """Извлечь имена плейсхолдеров из Jinja2-паттерна.

        Извлекает:
        - {{ variable }} — стандартные плейсхолдеры.
        - {% if variable %} — переменные в условиях.

        Args:
            pattern: Шаблон Jinja2.

        Returns:
            Множество имён плейсхолдеров.
        """
        names: set[str] = set()
        # {{ variable }}
        for match in re.finditer(r"\{\{\s*(\w+)\s*\}\}", pattern):
            names.add(match.group(1))
        # {% if variable %}, {% if variable and ... %}
        for match in re.finditer(r"\{%\s*if\s+([\w\s&|]+)\s*%\}", pattern):
            for token in match.group(1).split():
                token = token.strip("&|")
                if token and token.isidentifier():
                    names.add(token)
        return names

    def _fallback(self, work_item: WorkItem) -> str:
        """Fallback-генерация при отсутствии подходящего шаблона.

        Args:
            work_item: Позиция ВОР.

        Returns:
            Базовое наименование.
        """
        base = work_item.name or work_item.type_mark or ""
        result = f"Монтаж {_decline_genitive(base)}" if base else "Монтаж"
        logger.warning(
            "Нет подходящего шаблона для block={}, name={}, type_mark={} -> fallback: {}",
            work_item.block,
            work_item.name,
            work_item.type_mark,
            result,
        )
        return result
