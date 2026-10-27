"""YAML-справочники: загрузка, кэширование, поиск.

Загружает YAML-файлы из vor/references/, кэширует результат
в памяти и предоставляет функции поиска по ключу/алиасу.

Пример:
    from vor.references.loader import load_materials, find_material

    materials = load_materials()
    canonical = find_material("нержавейка")  # → "нержавеющая сталь"
"""

import functools
from pathlib import Path
from typing import Any

import yaml
from loguru import logger

# Путь к пакету references/
_REFERENCES_DIR = Path(__file__).parent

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


def find_material(text: str) -> str | None:
    """Найти канонический материал по тексту.

    Ищет по подстроке в canonical и aliases (регистронезависимо).
    Удобно для нормализатора — ищет в полном тексте позиции.

    Args:
        text: Текст для поиска (напр. "нержавейка",
              "Труба из нержавеющей стали ⌀100").

    Returns:
        Каноническое название или None.
    """
    text_lower = text.lower().strip()
    materials = load_materials()
    for info in materials.values():
        canonical_lower = info["canonical"].lower()
        if canonical_lower in text_lower:
            return info["canonical"]
        for alias in info["aliases"]:
            if alias.lower() in text_lower:
                return info["canonical"]
    return None


def find_diameter(text: str) -> int | None:
    """Найти DN по тексту.

    Ищет по подстроке в aliases (регистронезависимо).

    Args:
        text: Текст для поиска (напр. "⌀15", "DN20",
              "Труба ⌀100 из нерж. стали").

    Returns:
        Канонический DN или None.
    """
    text_lower = text.lower().strip()
    diameters = load_diameters()
    for dn, info in diameters.items():
        for alias in info["aliases"]:
            if alias.lower() in text_lower:
                return dn
    return None


def find_unit(text: str) -> str | None:
    """Найти каноническую единицу по тексту.

    Ищет по подстроке в canonical и aliases (регистронезависимо).
    Сортирует по длине (длиннее первые), чтобы "м²" matched раньше "м".

    Args:
        text: Текст для поиска (напр. "шт", "м.п.",
              "Труба 10 м.п.").

    Returns:
        Каноническое название или None.
    """
    text_lower = text.lower().strip()
    units = load_units()
    # Сортируем по длине (длиннее первые) — "м²" до "м"
    sorted_units = sorted(
        units.values(), key=lambda u: len(u["canonical"]), reverse=True
    )
    for info in sorted_units:
        canonical_lower = info["canonical"].lower()
        if canonical_lower in text_lower:
            return info["canonical"]
        for alias in info["aliases"]:
            if alias.lower() in text_lower:
                return info["canonical"]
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
