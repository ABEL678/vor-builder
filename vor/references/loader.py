"""YAML-справочники: загрузка, кэширование, поиск.

Загружает YAML-файлы из vor/references/, кэширует результат
в памяти и предоставляет функции поиска по ключу/алиасу.

Пример:
    from vor.references.loader import load_materials, find_material

    materials = load_materials()
    canonical = find_material("нержавейка")  # → "нержавеющая сталь"
"""

import functools
import re
from pathlib import Path
from typing import Any

import pymorphy3
import yaml
from loguru import logger

# Путь к пакету references/
_REFERENCES_DIR = Path(__file__).parent

# Пробел между знаком диаметра и числом: "⌀ 15" → "⌀15"
_DIAMETER_PREFIX_SPACE = re.compile(r"(⌀|Ø|Ду|DN|D)\s+(\d)", re.IGNORECASE)

# Морфологический анализатор для лемматизированного поиска материала.
_MORPH = pymorphy3.MorphAnalyzer()

# Слово: буквы/цифры, дефис и пунктуация — разделители.
# "PE-Xa" → ["pe", "xa"], "коррозионно-стойкой" → ["коррозионно", "стойкой"]
_WORD_RE = re.compile(r"[0-9a-zа-яё]+")

# ========================================
# ЗАГРУЗКА
# ========================================


def _resolve_path(filename: str, subdir: str | None = None) -> Path:
    """Собрать путь к YAML-файлу.

    Args:
        filename: Имя файла (напр. "materials.yaml").
        subdir: Подкаталог (напр. "blocks", None для корня).

    Returns:
        Абсолютный путь к файлу.
    """
    if subdir:
        return _REFERENCES_DIR / subdir / filename
    return _REFERENCES_DIR / filename


@functools.cache
def load_materials() -> dict[str, dict[str, Any]]:
    """Загрузить справочник материалов.

    Returns:
        Словарь {key: {canonical, aliases}}.
    """
    path = _resolve_path("materials.yaml")
    try:
        with path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except FileNotFoundError:
        logger.error("Файл не найден: {}", path)
        raise
    except yaml.YAMLError as e:
        logger.error("Ошибка парсинга YAML {}: {}", path, e)
        raise ValueError(f"Ошибка парсинга {path}: {e}") from e

    result: dict[str, dict[str, Any]] = {}
    for item in data.get("materials", []):
        key = item["key"]
        result[key] = {
            "canonical": item["canonical"],
            "aliases": item.get("aliases", []),
        }
    logger.debug("Загружено {} материалов", len(result))
    return result


@functools.cache
def load_diameters() -> dict[int, dict[str, Any]]:
    """Загрузить справочник диаметров.

    Returns:
        Словарь {dn: {aliases}}.
    """
    path = _resolve_path("diameters.yaml")
    try:
        with path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except FileNotFoundError:
        logger.error("Файл не найден: {}", path)
        raise
    except yaml.YAMLError as e:
        logger.error("Ошибка парсинга YAML {}: {}", path, e)
        raise ValueError(f"Ошибка парсинга {path}: {e}") from e

    result: dict[int, dict[str, Any]] = {}
    for item in data.get("diameters", []):
        dn = item["dn"]
        result[dn] = {"aliases": item.get("aliases", [])}
    logger.debug("Загружено {} диаметров", len(result))
    return result


@functools.cache
def load_units() -> dict[str, dict[str, Any]]:
    """Загрузить справочник единиц измерения.

    Returns:
        Словарь {key: {canonical, aliases}}.
    """
    path = _resolve_path("units.yaml")
    try:
        with path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except FileNotFoundError:
        logger.error("Файл не найден: {}", path)
        raise
    except yaml.YAMLError as e:
        logger.error("Ошибка парсинга YAML {}: {}", path, e)
        raise ValueError(f"Ошибка парсинга {path}: {e}") from e

    result: dict[str, dict[str, Any]] = {}
    for item in data.get("units", []):
        key = item["key"]
        result[key] = {
            "canonical": item["canonical"],
            "aliases": item.get("aliases", []),
        }
    logger.debug("Загружено {} единиц", len(result))
    return result


@functools.cache
def load_blocks(discipline: str) -> dict[str, dict[str, Any]]:
    """Загрузить блоки дисциплины.

    Args:
        discipline: Код дисциплины (напр. "ВК").

    Returns:
        Словарь {key: {canonical, patterns}}.

    Raises:
        FileNotFoundError: Если файл blocks/{discipline}.yaml не найден.
    """
    path = _resolve_path(f"{discipline}.yaml", subdir="blocks")
    try:
        with path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except FileNotFoundError:
        logger.error("Файл не найден: {}", path)
        raise
    except yaml.YAMLError as e:
        logger.error("Ошибка парсинга YAML {}: {}", path, e)
        raise ValueError(f"Ошибка парсинга {path}: {e}") from e

    result: dict[str, dict[str, Any]] = {}
    for item in data.get("blocks", []):
        key = item["key"]
        result[key] = {
            "canonical": item["canonical"],
            "patterns": item.get("patterns", []),
        }
    logger.debug("Загружено {} блоков для {}", len(result), discipline)
    return result


@functools.cache
def load_templates(discipline: str) -> list[dict[str, Any]]:
    """Загрузить шаблоны наименований дисциплины.

    Args:
        discipline: Код дисциплины (напр. "ВК").

    Returns:
        Список шаблонов.

    Raises:
        FileNotFoundError: Если файл templates/{discipline}.yaml не найден.
    """
    path = _resolve_path(f"{discipline}.yaml", subdir="templates")
    try:
        with path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except FileNotFoundError:
        logger.error("Файл не найден: {}", path)
        raise
    except yaml.YAMLError as e:
        logger.error("Ошибка парсинга YAML {}: {}", path, e)
        raise ValueError(f"Ошибка парсинга {path}: {e}") from e

    templates = data.get("templates", [])
    logger.debug("Загружено {} шаблонов для {}", len(templates), discipline)
    return templates


@functools.cache
def load_validators(discipline: str) -> list[dict[str, Any]]:
    """Загрузить правила валидации дисциплины.

    Args:
        discipline: Код дисциплины (напр. "ВК").

    Returns:
        Список правил.

    Raises:
        FileNotFoundError: Если файл validators/{discipline}.yaml не найден.
    """
    path = _resolve_path(f"{discipline}.yaml", subdir="validators")
    try:
        with path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except FileNotFoundError:
        logger.error("Файл не найден: {}", path)
        raise
    except yaml.YAMLError as e:
        logger.error("Ошибка парсинга YAML {}: {}", path, e)
        raise ValueError(f"Ошибка парсинга {path}: {e}") from e

    rules = data.get("rules", [])
    logger.debug("Загружено {} правил для {}", len(rules), discipline)
    return rules


@functools.cache
def load_spec_layouts() -> dict[str, int] | None:
    """Загрузить шаблон раскладки колонок спецификации (опционально).

    Файл `spec_layouts.yaml` — необязательный override для
    контент-базированного определения колонок. Если файл не найден,
    пуст (только комментарии) или содержит нераспознанные значения —
    возвращает None, и парсер работает по эвристике.

    Returns:
        Словарь {ключ: 0-based индекс} или None.
    """
    path = _resolve_path("spec_layouts.yaml")
    if not path.exists():
        return None
    try:
        with path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as e:
        logger.warning("Ошибка парсинга spec_layouts.yaml: {}", e)
        return None
    if not isinstance(data, dict):
        return None

    allowed_keys = {"type_mark", "name", "unit", "quantity"}
    result: dict[str, int] = {}
    for key in allowed_keys:
        value = data.get(key)
        if isinstance(value, int) and not isinstance(value, bool):
            result[key] = value

    if not result:
        return None
    if not allowed_keys.issubset(result):
        logger.warning(
            "spec_layouts.yaml: неполный набор колонок {} — используется эвристика",
            sorted(result),
        )
    logger.debug("Загружена раскладка колонок: {}", result)
    return result


# ========================================
# ПОИСК
# ========================================


@functools.lru_cache(maxsize=4096)
def _token_lemmas(word: str) -> frozenset[str]:
    """Все леммы слова (pymorphy3 отдаёт несколько разборов).

    Берём не только первый разбор: у «стали» первый — глагол
    «стать», а нужен существительное «сталь».

    Args:
        word: Слово в нижнем регистре.

    Returns:
        Множество нормальных форм.
    """
    return frozenset(parse.normal_form for parse in _MORPH.parse(word))


@functools.lru_cache(maxsize=2048)
def _phrase_lemmas(phrase: str) -> tuple[frozenset[str], ...]:
    """Разбить фразу на токены и получить леммы каждого.

    Args:
        phrase: Текст или алиас материала.

    Returns:
        Кортеж множеств лемм по токенам.
    """
    return tuple(_token_lemmas(word) for word in _WORD_RE.findall(phrase.lower()))


def _contains_phrase(
    haystack: tuple[frozenset[str], ...],
    needle: tuple[frozenset[str], ...],
) -> bool:
    """Проверить вхождение лемматизированной фразы подряд.

    Args:
        haystack: Леммы текста.
        needle: Леммы искомой фразы.

    Returns:
        True, если токены needle идут подряд в haystack и на каждой
        позиции множества лемм пересекаются.
    """
    size = len(needle)
    if not size:
        return False
    for start in range(len(haystack) - size + 1):
        if all(needle[offset] & haystack[start + offset] for offset in range(size)):
            return True
    return False


def find_material(text: str) -> str | None:
    """Найти канонический материал по тексту (лемматизированно).

    Текст и алиасы разбиваются на слова и лемматизируются
    (pymorphy3), поэтому падежные формы совпадают:
    «из нержавеющей стали» → canonical «нержавеющая сталь».

    Args:
        text: Текст для поиска (напр. "нержавейка",
              "Труба из нержавеющей стали ⌀100").

    Returns:
        Каноническое название или None.
    """
    text_lemmas = _phrase_lemmas(text)
    for info in load_materials().values():
        canonical = info["canonical"]
        if _contains_phrase(text_lemmas, _phrase_lemmas(canonical)):
            return canonical
        for alias in info["aliases"]:
            if _contains_phrase(text_lemmas, _phrase_lemmas(alias)):
                return canonical
    return None


def find_diameter(text: str) -> int | None:
    """Найти DN по тексту.

    Поиск устойчив к написанию обозначения:
    - пробел после знака снимается: "⌀ 15" → "⌀15";
    - алиасы проверяются longest-first, чтобы "⌀150" не
      совпадал с "⌀15";
    - совпадение ограничено границами числа: `(?<!\\d)…(?!\\d)`,
      поэтому "⌀150" не даёт 15, "⌀250" не даёт 25.

    Args:
        text: Текст для поиска (напр. "⌀15", "⌀ 150", "DN20",
              "Труба ⌀100 из нерж. стали").

    Returns:
        Канонический DN или None.
    """
    normalized = _DIAMETER_PREFIX_SPACE.sub(r"\1\2", text.strip()).lower()

    candidates: list[tuple[str, int]] = []
    for dn, info in load_diameters().items():
        for alias in info["aliases"]:
            candidates.append((alias.lower(), dn))

    # Longest-first: "⌀150" раньше "⌀15", "125" раньше "12"
    candidates.sort(key=lambda pair: len(pair[0]), reverse=True)

    for alias, dn in candidates:
        pattern = rf"(?<!\d){re.escape(alias)}(?!\d)"
        if re.search(pattern, normalized):
            return dn
    return None


def find_unit(text: str) -> str | None:
    """Найти каноническую единицу по тексту.

    Ищет по подстроке в canonical и aliases (регистронезависимо).
    Кандидаты сортируются по длине (длиннее первые), чтобы "м²"
    matched раньше "м", а "м.п." — раньше "м".

    Args:
        text: Текст для поиска (напр. "шт", "м.п.",
              "Труба 10 м.п.").

    Returns:
        Каноническое название или None.
    """
    text_lower = text.lower().strip()
    units = load_units()

    candidates: list[tuple[str, str]] = []
    for info in units.values():
        canonical = info["canonical"]
        candidates.append((canonical.lower(), canonical))
        for alias in info["aliases"]:
            candidates.append((alias.lower(), canonical))

    # Longest-first: "м.п." / "м²" раньше "м"
    candidates.sort(key=lambda pair: len(pair[0]), reverse=True)

    for needle, canonical in candidates:
        if needle in text_lower:
            return canonical
    return None


# ========================================
# УТИЛИТЫ
# ========================================


def clear_cache() -> None:
    """Очистить кэш загрузки (для тестов)."""
    load_materials.cache_clear()
    load_diameters.cache_clear()
    load_units.cache_clear()
    load_blocks.cache_clear()
    load_templates.cache_clear()
    load_validators.cache_clear()
    load_spec_layouts.cache_clear()
    logger.debug("Кэш справочников очищен")
