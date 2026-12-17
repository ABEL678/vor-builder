"""Базовое подключение к SQLite и утилиты Database."""

import contextlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from loguru import logger

from vor.config import settings
from vor.db.schema import DDL


class _DatabaseCore:
    """Базовое подключение к SQLite."""

    def __init__(self, db_path: str | Path | None = None):
        """Открыть соединение с БД.

        Args:
            db_path: Путь к файлу БД. Если None — берётся из settings.
                Если ":memory:" — БД в памяти (для тестов).
        """
        if db_path is None:
            db_path = settings.db_full_path
        elif db_path == ":memory:":
            pass
        else:
            db_path = Path(db_path)

        # Создаём папку, если нужно
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)

        self._db_path = str(db_path)
        self._conn: sqlite3.Connection | None = None
        self._open()

    def _open(self) -> None:
        """Открыть соединение и создать таблицы."""
        self._conn = sqlite3.connect(self._db_path)
        self._conn.row_factory = sqlite3.Row
        # Включаем поддержку внешних ключей
        self._conn.execute("PRAGMA foreign_keys = ON")
        # Создаём таблицы
        self._conn.executescript(DDL)
        self._conn.commit()
        self._migrate_vor_items_room()
        logger.debug("БД открыта: {}", self._db_path)

    def _migrate_vor_items_room(self) -> None:
        """Добавить vor_items.room в существующую БД (миграция)."""
        columns = {
            row["name"] for row in self._conn.execute("PRAGMA table_info(vor_items)")
        }
        if "room" in columns:
            return
        try:
            self._conn.execute("ALTER TABLE vor_items ADD COLUMN room TEXT")
            self._conn.commit()
            logger.info("Миграция: vor_items.room добавлена")
        except sqlite3.OperationalError as exc:
            logger.warning("Миграция vor_items.room: {}", exc)

    def close(self) -> None:
        """Закрыть соединение."""
        if self._conn is not None:
            self._conn.close()
            self._conn = None
            logger.debug("БД закрыта: {}", self._db_path)

    def __enter__(self) -> "_DatabaseCore":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        """Преобразовать sqlite3.Row в dict, распарсив JSON-поля."""
        d = dict(row)
        # Распарсим известные JSON-поля
        for field in ("parsed_data", "metrics", "affected_rows", "aliases"):
            if field in d and d[field] is not None:
                with contextlib.suppress(json.JSONDecodeError, TypeError):
                    d[field] = json.loads(d[field])
        return d
