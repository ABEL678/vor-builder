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

# Ведущие слова-работы больше не снимаются: слова из name не пропускаем.
# Склоняем наименование целиком.

# Предлоги и союзы: до них склоняем, после — оставляем как есть
_DECLINE_STOP_WORDS: frozenset[str] = frozenset(
    {
        "с",
        "со",
        "из",
        "от",
        "до",
        "для",
        "на",
        "по",
        "в",
        "во",
        "к",
        "ко",
        "у",
        "без",
        "при",
        "о",
        "об",
        "за",
        "под",
        "над",
        "между",
        "и",
        "или",
    }
)

# Типы изоляции: паттерн в type_mark/name -> формулировка эталона
_INSULATION_TYPES: tuple[tuple[str, str], ...] = (
    ("каучук", "трубками из вспененного каучука"),
    ("минват", "минераловатными цилиндрами кашированными"),
    ("минерал", "минераловатными цилиндрами кашированными"),
    ("цилиндр", "минераловатными цилиндрами кашированными"),
    ("вата", "минераловатными цилиндрами кашированными"),
    ("скорлуп", "скорлупами"),
    ("прошивн", "прошивными матами"),
    ("wired mat", "прошивными матами"),
    ("мат", "прошивными матами"),
    ("кф", "прошивными матами"),
)


def _decline_genitive(text: str | None) -> str:
    """Склонить текст в родительный падеж (pymorphy3).

    Args:
        text: Исходный текст (напр. "нержавеющая сталь").

    Returns:
        Текст в родительном падеже, или исходный текст,
        если склонение невозможно.
    """
    if not text:
        return ""

    words = text.split()
    declined_words: list[str] = []
    for word in words:
        # После предлога/союза падеж не меняем: "с активированным углем"
        if word.lower().strip(",") in _DECLINE_STOP_WORDS:
            declined_words.append(word)
            declined_words.extend(words[len(declined_words) :])
            break

        # Аббревиатуры (ВЧШГ, ПЭ, ПВХ, НПВХ) не склоняем
        letters = [ch for ch in word if ch.isalpha()]
        if len(letters) > 1 and all(ch.isupper() for ch in letters):
            declined_words.append(word)
            continue

        parses = _MORPH.parse(word)
        if not parses:
            declined_words.append(word)
            continue

        # Прилагательные в наименованиях стоят в именительном падеже,
        # но pymorphy часто отдаёт первым женский родительный
        # ("стальной" → gent), поэтому явно ищем nomn.
        if parses[0].tag.POS in {"ADJF", "PRTF", "ADJS"}:
            parse = next(
                (
                    p
                    for p in parses
                    if "nomn" in p.tag and p.tag.POS == parses[0].tag.POS
                ),
                parses[0],
            )
        elif "gent" in parses[0].tag:
            # Существительное уже в родительном падеже — не трогаем
            declined_words.append(word)
            continue
        else:
            parse = parses[0]

        try:
            inflected = parse.inflect(frozenset(["gen1"]))
        except Exception:
            logger.warning("Не удалось склонить: {}", word)
            declined_words.append(word)
            continue

        declined_words.append(inflected.word if inflected else word)

    return " ".join(declined_words)


def _lower_first_letter(text: str | None) -> str:
    """Сделать первую букву строчной, кроме аббревиатур и латиницы.

    Аббревиатура определяется как первое слово, все буквы которого
    заглавные ("УФ", "ФСФ"). Имена собственные и марки, начинающиеся
    с латиницы, не трогаем.

    Args:
        text: Склонённое наименование.

    Returns:
        Текст со строчной первой буквой, если это допустимо.
    """
    if not text:
        return ""

    if not text[0].isalpha() or text[0].isascii():
        return text

    first_word = text.split()[0]
    # Аббревиатура — первый сегмент до дефиса целиком заглавный: "УФ-..."
    first_segment = re.split(r"[-–—]", first_word)[0]
    letters = [ch for ch in first_segment if ch.isalpha()]
    if letters and all(ch.isupper() for ch in letters):
        return text

    return text[0].lower() + text[1:]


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


def _resolve_insulation_type(work_item: WorkItem) -> str:
    """Определить формулировку типа изоляции по type_mark/name.

    Args:
        work_item: Позиция ВОР.

    Returns:
        Формулировка типа изоляции или исходный type_mark.
    """
    text = f"{work_item.type_mark or ''} {work_item.name or ''}".lower()
    for pattern, formulation in _INSULATION_TYPES:
        if pattern in text:
            return formulation
    return work_item.type_mark or ""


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
        плейсхолдеры, рендерит Jinja2, применяет post-processing
        (collapse whitespace).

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

        # 4a. has_insulation намеренно НЕ выводится в текст:
        # изоляция поглощена (has_insulation=True), суффикс
        # « с изоляцией» читался странно — как в эталоне заказчика.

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

        Args:
            work_item: Позиция ВОР.

        Returns:
            Определение шаблона или None.
        """
        type_mark_lower = (work_item.type_mark or "").lower()

        for tpl in self.templates:
            conditions = tpl.get("conditions", {})

            # Проверка block (строка или список строк)
            block_match = conditions.get("block")
            if block_match:
                allowed = (
                    block_match if isinstance(block_match, list) else [block_match]
                )
                if work_item.block not in allowed:
                    continue

            # Проверка type_mark_contains (подстрока)
            type_mark_patterns = conditions.get("type_mark_contains", [])
            if type_mark_patterns and not any(
                pat.lower() in type_mark_lower for pat in type_mark_patterns
            ):
                continue

            # Все условия совпали
            logger.debug(
                "Шаблон выбран: {} (block={}, type_mark={})",
                tpl["id"],
                block_match,
                type_mark_patterns,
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

        name_raw = work_item.name or ""
        type_mark_raw = work_item.type_mark or ""
        base = name_raw or type_mark_raw

        # Если name пуст, базой служит type_mark — не дублируем марку
        type_mark_suffix = ""
        if name_raw and type_mark_raw and type_mark_raw not in base:
            type_mark_suffix = type_mark_raw

        # Полный контекст: часть переменных используется в {% if %},
        # поэтому наполняем все известные ключи, а не только {{ }}.
        context: dict[str, Any] = {
            "name": base,
            "name_nominative": base,
            "name_genitive": _lower_first_letter(_decline_genitive(base)),
            "type_mark": type_mark_suffix,
            "material": work_item.material or "",
            "material_decl": _decline_genitive(work_item.material),
            "dn": str(work_item.diameter) if work_item.diameter else "",
            "insulation_type": _resolve_insulation_type(work_item),
            "has_insulation": bool(work_item.has_insulation),
            "room": work_item.room or "",
            "item_name_decl": _decline_genitive(type_mark_raw),
            "support_type": _resolve_support_type(type_mark_raw),
        }

        for name in placeholder_names:
            context.setdefault(name, "")

        return context

    @staticmethod
    def _extract_placeholder_names(pattern: str) -> set[str]:
        """Извлечь имена плейсхолдеров из Jinja2-паттерна.

        Args:
            pattern: Шаблон Jinja2 (напр. "Монтаж {{ material }}").

        Returns:
            Множество имён плейсхолдеров.
        """
        names: set[str] = set()
        for match in re.finditer(r"\{\{\s*(\w+)\s*\}\}", pattern):
            names.add(match.group(1))
        return names

    def _fallback(self, work_item: WorkItem) -> str:
        """Fallback-генерация при отсутствии подходящего шаблона.

        База — name (или type_mark, если name пуст). Марка добавляется,
        только если она не совпадает с базой и не входит в неё.

        Args:
            work_item: Позиция ВОР.

        Returns:
            Базовое наименование работы.
        """
        name_raw = work_item.name or ""
        type_mark_raw = work_item.type_mark or ""
        base = name_raw or type_mark_raw

        if base[:1].islower():
            base = _decline_genitive(base)

        result = work_item.work_type.value
        if base:
            result = f"{result} {base}"
        if type_mark_raw and type_mark_raw not in base:
            result = f"{result} {type_mark_raw}"

        logger.warning(
            "Нет подходящего шаблона для block={}, type_mark={} -> fallback: {}",
            work_item.block,
            type_mark_raw,
            result,
        )
        return _collapse_whitespace(result)
