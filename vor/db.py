"""Работа с базой данных SQLite.

Используется стандартный sqlite3 (stdlib), без ORM.

Схема БД — в docs/context/DATABASE.md.

Пример:

    from vor.db import Database

    with Database() as db:
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 03",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
            source_file="data/input/СО_ВК.xlsx",
            source_hash="abc123",
            parsed_data={"sections": []},
        )
        print(spec_id)
"""

import contextlib
import json
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from loguru import logger

from vor.config import settings

# DDL-схема (создаётся при первом подключении)
DDL = """
-- Спецификации
CREATE TABLE IF NOT EXISTS specifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spec_code TEXT NOT NULL,
    revision TEXT NOT NULL,
    revision_date DATE NOT NULL,
    discipline TEXT NOT NULL,
    source_file TEXT,
    source_hash TEXT,
    parsed_data JSON,
    status TEXT DEFAULT 'draft',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(spec_code, revision)
);

-- ВОР
CREATE TABLE IF NOT EXISTS vor_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spec_id INTEGER NOT NULL,
    vor_code TEXT,
    revision TEXT,
    revision_date DATE,
    output_file TEXT,
    generator_version TEXT,
    metrics JSON,
    status TEXT DEFAULT 'draft',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (spec_id) REFERENCES specifications(id)
);

-- Прослеживаемость
CREATE TABLE IF NOT EXISTS vor_traceability (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vor_id INTEGER NOT NULL,
    vor_row INTEGER NOT NULL,
    spec_row_id INTEGER NOT NULL,
    FOREIGN KEY (vor_id) REFERENCES vor_documents(id)
);

-- Замечания
CREATE TABLE IF NOT EXISTS vor_feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vor_id INTEGER NOT NULL,
    issue_text TEXT NOT NULL,
    severity TEXT,
    affected_rows JSON,
    fix_description TEXT,
    status TEXT DEFAULT 'open',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fixed_at TIMESTAMP,
    FOREIGN KEY (vor_id) REFERENCES vor_documents(id)
);

-- Справочники (кэш YAML)
CREATE TABLE IF NOT EXISTS references_ (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ref_type TEXT NOT NULL,
    discipline TEXT,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    aliases JSON,
    priority INTEGER DEFAULT 0,
    UNIQUE(ref_type, discipline, key)
);

-- Кэш LLM
CREATE TABLE IF NOT EXISTS llm_cache (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    input_hash TEXT UNIQUE NOT NULL,
    input_text TEXT,
    output_text TEXT,
    model TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Индексы
CREATE INDEX IF NOT EXISTS idx_specs_code
    ON specifications(spec_code);
CREATE INDEX IF NOT EXISTS idx_specs_discipline
    ON specifications(discipline);
CREATE INDEX IF NOT EXISTS idx_vor_spec
    ON vor_documents(spec_id);
CREATE INDEX IF NOT EXISTS idx_trace_vor
    ON vor_traceability(vor_id);
CREATE INDEX IF NOT EXISTS idx_trace_spec
    ON vor_traceability(spec_row_id);
CREATE INDEX IF NOT EXISTS idx_feedback_vor
    ON vor_feedback(vor_id);
CREATE INDEX IF NOT EXISTS idx_feedback_status
    ON vor_feedback(status);
CREATE INDEX IF NOT EXISTS idx_refs_type
    ON references_(ref_type, discipline);
CREATE INDEX IF NOT EXISTS idx_llm_hash
    ON llm_cache(input_hash);
"""


class Database:
    """Обёртка над SQLite.

    Используется как контекстный менеджер:

        with Database() as db:
            db.save_specification(...)

    Или напрямую:

        db = Database()
        try:
            ...
        finally:
            db.close()
    """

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
        logger.debug("БД открыта: {}", self._db_path)

    def close(self) -> None:
        """Закрыть соединение."""
        if self._conn is not None:
            self._conn.close()
            self._conn = None
            logger.debug("БД закрыта: {}", self._db_path)

    def __enter__(self) -> "Database":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    # ========================================
    # SPECIFICATIONS
    # ========================================

    def save_specification(
        self,
        spec_code: str,
        revision: str,
        revision_date: date,
        discipline: str,
        source_file: str = "",
        source_hash: str = "",
        parsed_data: dict[str, Any] | None = None,
        status: str = "draft",
    ) -> int:
        """Сохранить спецификацию.

        Если такая (spec_code, revision) уже есть — обновляет.

        Args:
            spec_code: Шифр СО (АТ-РД-ВК-С-00).
            revision: Ревизия (РЕВ. 03).
            revision_date: Дата ревизии.
            discipline: Дисциплина (ВК, ОВ1, ...).
            source_file: Путь к исходному файлу.
            source_hash: SHA-256 файла.
            parsed_data: Распарсенные позиции (dict).
            status: Статус (draft / approved).

        Returns:
            ID записи в БД.
        """
        data_json = (
            json.dumps(parsed_data, ensure_ascii=False)
            if parsed_data is not None
            else None
        )
        date_str = (
            revision_date.isoformat()
            if isinstance(revision_date, date)
            else str(revision_date)
        )

        cursor = self._conn.execute(
            """
            INSERT INTO specifications
                (spec_code, revision, revision_date, discipline,
                 source_file, source_hash, parsed_data, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(spec_code, revision) DO UPDATE SET
                revision_date = excluded.revision_date,
                discipline = excluded.discipline,
                source_file = excluded.source_file,
                source_hash = excluded.source_hash,
                parsed_data = excluded.parsed_data,
                status = excluded.status,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                spec_code,
                revision,
                date_str,
                discipline,
                source_file,
                source_hash,
                data_json,
                status,
            ),
        )
        self._conn.commit()

        # Возвращаем id существующей или новой записи
        if cursor.lastrowid:
            return cursor.lastrowid

        row = self._conn.execute(
            """
            SELECT id FROM specifications
            WHERE spec_code = ? AND revision = ?
            """,
            (spec_code, revision),
        ).fetchone()
        return row["id"] if row else 0

    def get_specification(self, spec_id: int) -> dict[str, Any] | None:
        """Получить спецификацию по ID.

        Args:
            spec_id: ID записи.

        Returns:
            Словарь с данными или None, если не найдено.
        """
        row = self._conn.execute(
            "SELECT * FROM specifications WHERE id = ?",
            (spec_id,),
        ).fetchone()
        return self._row_to_dict(row) if row else None

    def get_specification_by_code(
        self, spec_code: str, revision: str
    ) -> dict[str, Any] | None:
        """Получить спецификацию по шифру и ревизии."""
        row = self._conn.execute(
            """
            SELECT * FROM specifications
            WHERE spec_code = ? AND revision = ?
            """,
            (spec_code, revision),
        ).fetchone()
        return self._row_to_dict(row) if row else None

    def list_specifications(
        self, discipline: str | None = None
    ) -> list[dict[str, Any]]:
        """Список спецификаций.

        Args:
            discipline: Фильтр по дисциплине (опционально).

        Returns:
            Список словарей.
        """
        if discipline:
            rows = self._conn.execute(
                """
                SELECT * FROM specifications
                WHERE discipline = ?
                ORDER BY created_at DESC
                """,
                (discipline,),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM specifications ORDER BY created_at DESC"
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def delete_specification(self, spec_id: int) -> bool:
        """Удалить спецификацию по ID.

        Returns:
            True, если удалено.
        """
        cursor = self._conn.execute(
            "DELETE FROM specifications WHERE id = ?",
            (spec_id,),
        )
        self._conn.commit()
        return cursor.rowcount > 0

    # ========================================
    # УТИЛИТЫ
    # ========================================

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


# ============================================
# КОНЕЦ ФАЙЛА
# ============================================
