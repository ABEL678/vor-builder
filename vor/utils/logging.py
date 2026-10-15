"""Настройка логирования через loguru.

Использование:

    from vor.utils.logging import setup_logging, logger

    setup_logging()  # вызывается один раз при старте приложения
    logger.info("Сообщение")
    logger.warning("Предупреждение")
    logger.error("Ошибка")

Правила (см. docs/context/RULES.md):
    - Использовать {} вместо f-строк (loguru сам подставляет).
    - Не логировать чувствительные данные (пароли, токены).
    - Логировать начало и конец длительных операций.
"""

import sys
from pathlib import Path

from loguru import logger

from vor.config import settings

# Флаг: логирование уже настроено
_configured = False


# Формат логов
_CONSOLE_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
    "<level>{message}</level>"
)

_FILE_FORMAT = (
    "{time:YYYY-MM-DD HH:mm:ss} | "
    "{level: <8} | "
    "{name}:{function}:{line} | "
    "{message}"
)


def setup_logging(
    level: str | None = None,
    log_path: str | Path | None = None,
) -> None:
    """Настроить логирование.

    Вызывается один раз при старте приложения. Повторные вызовы
    игнорируются.

    Args:
        level: Уровень логирования (DEBUG, INFO, WARNING, ERROR).
            Если None — берётся из settings.log_level.
        log_path: Путь к файлу лога. Если None — берётся из
            settings.log_full_path.
    """
    global _configured

    if _configured:
        return

    # Убираем дефолтный handler loguru
    logger.remove()

    # Уровень
    if level is None:
        level = settings.log_level

    # Консоль
    logger.add(
        sys.stderr,
        format=_CONSOLE_FORMAT,
        level=level,
        colorize=True,
        backtrace=True,
        diagnose=True,
    )

    # Файл
    if log_path is None:
        log_path = settings.log_full_path
    else:
        log_path = Path(log_path)

    # Создаём папку, если её нет
    log_path.parent.mkdir(parents=True, exist_ok=True)

    logger.add(
        str(log_path),
        format=_FILE_FORMAT,
        level=level,
        rotation="10 MB",  # ротация при достижении 10 МБ
        retention="30 days",  # хранить 30 дней
        compression="zip",  # старые логи сжимать
        encoding="utf-8",
        backtrace=True,
        diagnose=True,
    )

    _configured = True
    logger.debug("Логирование настроено: level={}, path={}", level, log_path)


def reset_logging() -> None:
    """Сбросить настройки логирования.

    Используется в тестах для повторной настройки.
    В продакшене НЕ вызывать.
    """
    global _configured
    logger.remove()
    _configured = False


# ============================================
# КОНЕЦ ФАЙЛА
# ============================================
