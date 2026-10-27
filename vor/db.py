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
    priority INTEGER DEFAULT 0
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_refs_unique
    ON references_(ref_type, COALESCE(discipline, ''), key);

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
    # VOR_DOCUMENTS
    # ========================================

    def save_vor(
        self,
        spec_id: int,
        vor_code: str = "",
        revision: str = "",
        revision_date: date | None = None,
        output_file: str = "",
        generator_version: str = "",
        metrics: dict[str, Any] | None = None,
        status: str = "draft",
    ) -> int:
        """Сохранить ведомость ВОР.

        Args:
            spec_id: ID спецификации.
            vor_code: Шифр ВОР.
            revision: Ревизия.
            revision_date: Дата ревизии.
            output_file: Путь к сгенерированному xlsx.
            generator_version: Версия генератора.
            metrics: Метрики генерации.
            status: Статус (draft / approved / sent).

        Returns:
            ID записи в БД.
        """
        metrics_json = (
            json.dumps(metrics, ensure_ascii=False) if metrics is not None else None
        )
        revision_date_str = (
            revision_date.isoformat()
            if isinstance(revision_date, date)
            else str(revision_date) if revision_date else None
        )

        cursor = self._conn.execute(
            """
            INSERT INTO vor_documents
                (spec_id, vor_code, revision, revision_date,
                 output_file, generator_version, metrics, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                spec_id,
                vor_code,
                revision,
                revision_date_str,
                output_file,
                generator_version,
                metrics_json,
                status,
            ),
        )
        self._conn.commit()
        return cursor.lastrowid

    def get_vor(self, vor_id: int) -> dict[str, Any] | None:
        """Получить ВОР по ID.

        Args:
            vor_id: ID записи.

        Returns:
            Словарь с данными или None.
        """
        row = self._conn.execute(
            "SELECT * FROM vor_documents WHERE id = ?",
            (vor_id,),
        ).fetchone()
        return self._row_to_dict(row) if row else None

    def list_vor_by_spec(self, spec_id: int) -> list[dict[str, Any]]:
        """Список ВОР по спецификации.

        Args:
            spec_id: ID спецификации.

        Returns:
            Список словарей.
        """
        rows = self._conn.execute(
            """
            SELECT * FROM vor_documents
            WHERE spec_id = ?
            ORDER BY created_at DESC
            """,
            (spec_id,),
        ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def update_vor_status(self, vor_id: int, status: str) -> bool:
        """Обновить статус ВОР.

        Args:
            vor_id: ID ВОР.
            status: Новый статус (draft / approved / sent).

        Returns:
            True, если обновлено.
        """
        cursor = self._conn.execute(
            """
            UPDATE vor_documents
            SET status = ?
            WHERE id = ?
            """,
            (status, vor_id),
        )
        self._conn.commit()
        return cursor.rowcount > 0

    def delete_vor(self, vor_id: int) -> bool:
        """Удалить ВОР по ID.

        Args:
            vor_id: ID ВОР.

        Returns:
            True, если удалено.
        """
        cursor = self._conn.execute(
            "DELETE FROM vor_documents WHERE id = ?",
            (vor_id,),
        )
        self._conn.commit()
        return cursor.rowcount > 0

    def delete_vor_cascade(self, vor_id: int) -> bool:
        """Удалить ВОР вместе с замечаниями и прослеживаемостью.

        Транзакция: vor_feedback → vor_traceability → vor_documents.

        Args:
            vor_id: ID ВОР.

        Returns:
            True, если ВОР удалён.
        """
        with self._conn:
            self._conn.execute("DELETE FROM vor_feedback WHERE vor_id = ?", (vor_id,))
            self._conn.execute(
                "DELETE FROM vor_traceability WHERE vor_id = ?", (vor_id,)
            )
            cursor = self._conn.execute(
                "DELETE FROM vor_documents WHERE id = ?", (vor_id,)
            )
        return cursor.rowcount > 0

    def delete_specification_cascade(self, spec_id: int) -> bool:
        """Удалить СО вместе со всеми ВОР (замечания и трассировка).

        Args:
            spec_id: ID спецификации.

        Returns:
            True, если СО удалена.
        """
        with self._conn:
            vor_ids = [
                row["id"]
                for row in self._conn.execute(
                    "SELECT id FROM vor_documents WHERE spec_id = ?", (spec_id,)
                )
            ]
            for vor_id in vor_ids:
                self._conn.execute(
                    "DELETE FROM vor_feedback WHERE vor_id = ?", (vor_id,)
                )
                self._conn.execute(
                    "DELETE FROM vor_traceability WHERE vor_id = ?", (vor_id,)
                )
                self._conn.execute("DELETE FROM vor_documents WHERE id = ?", (vor_id,))
            cursor = self._conn.execute(
                "DELETE FROM specifications WHERE id = ?", (spec_id,)
            )
        return cursor.rowcount > 0

    def list_vor_documents(self) -> list[dict[str, Any]]:
        """Список всех ВОР с названием СО.

        Выполняет JOIN vor_documents с specifications,
        чтобы показать spec_code в списке.

        Returns:
            Список словарей: {id, spec_id, spec_code, revision,
                revision_date, output_file, generator_version,
                status, created_at}.
        """
        rows = self._conn.execute("""
            SELECT vd.id, vd.spec_id, s.spec_code, vd.revision,
                   vd.revision_date, vd.output_file,
                   vd.generator_version, vd.status, vd.created_at
            FROM vor_documents vd
            JOIN specifications s ON vd.spec_id = s.id
            ORDER BY vd.created_at DESC
            """).fetchall()
        return [self._row_to_dict(r) for r in rows]

    # ========================================
    # VOR_TRACEABILITY
    # ========================================

    def save_traceability(self, vor_id: int, vor_row: int, spec_row_id: int) -> int:
        """Сохранить запись прослеживаемости.

        Args:
            vor_id: ID ВОР.
            vor_row: Номер строки в итоговом xlsx.
            spec_row_id: row_id из parsed_data.

        Returns:
            ID записи.
        """
        cursor = self._conn.execute(
            """
            INSERT INTO vor_traceability (vor_id, vor_row, spec_row_id)
            VALUES (?, ?, ?)
            """,
            (vor_id, vor_row, spec_row_id),
        )
        self._conn.commit()
        return cursor.lastrowid

    def save_traceability_batch(
        self,
        vor_id: int,
        rows: list[tuple[int, int]],
    ) -> int:
        """Пакетно сохранить записи прослеживаемости.

        Args:
            vor_id: ID ВОР.
            rows: Список кортежей (vor_row, spec_row_id).

        Returns:
            Количество вставленных записей.
        """
        if not rows:
            return 0
        values = [(vor_id, vor_row, spec_row_id) for vor_row, spec_row_id in rows]
        cursor = self._conn.executemany(
            """
            INSERT INTO vor_traceability (vor_id, vor_row, spec_row_id)
            VALUES (?, ?, ?)
            """,
            values,
        )
        self._conn.commit()
        return cursor.rowcount

    def get_traceability(self, vor_id: int) -> list[dict[str, Any]]:
        """Получить записи прослеживаемости по ID ВОР.

        Args:
            vor_id: ID ВОР.

        Returns:
            Список словарей.
        """
        rows = self._conn.execute(
            """
            SELECT * FROM vor_traceability
            WHERE vor_id = ?
            ORDER BY vor_row
            """,
            (vor_id,),
        ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def get_spec_row_ids_for_vor_row(self, vor_id: int, vor_row: int) -> list[int]:
        """Получить spec_row_ids для строки ВОР.

        Args:
            vor_id: ID ВОР.
            vor_row: Номер строки в итоговом xlsx.

        Returns:
            Список spec_row_id.
        """
        rows = self._conn.execute(
            """
            SELECT spec_row_id FROM vor_traceability
            WHERE vor_id = ? AND vor_row = ?
            """,
            (vor_id, vor_row),
        ).fetchall()
        return [r["spec_row_id"] for r in rows]

    # ========================================
    # VOR_FEEDBACK
    # ========================================

    def save_feedback(
        self,
        vor_id: int,
        issue_text: str,
        severity: str = "",
        affected_rows: list[int] | None = None,
        fix_description: str = "",
        status: str = "open",
    ) -> int:
        """Сохранить замечание к ВОР.

        Args:
            vor_id: ID ВОР.
            issue_text: Текст замечания.
            severity: severity (critical / warning / info).
            affected_rows: Строки, к которым относится.
            fix_description: Описание исправления.
            status: Статус (open / fixed / rejected).

        Returns:
            ID записи.
        """
        affected_json = (
            json.dumps(affected_rows, ensure_ascii=False)
            if affected_rows is not None
            else None
        )

        cursor = self._conn.execute(
            """
            INSERT INTO vor_feedback
                (vor_id, issue_text, severity, affected_rows,
                 fix_description, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                vor_id,
                issue_text,
                severity,
                affected_json,
                fix_description,
                status,
            ),
        )
        self._conn.commit()
        return cursor.lastrowid

    def get_feedback(self, feedback_id: int) -> dict[str, Any] | None:
        """Получить замечание по ID.

        Args:
            feedback_id: ID замечания.

        Returns:
            Словарь с данными или None.
        """
        row = self._conn.execute(
            "SELECT * FROM vor_feedback WHERE id = ?",
            (feedback_id,),
        ).fetchone()
        return self._row_to_dict(row) if row else None

    def list_feedback(
        self,
        vor_id: int | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        """Список замечаний с фильтрацией.

        Args:
            vor_id: Фильтр по ID ВОР.
            status: Фильтр по статусу (open / fixed / rejected).

        Returns:
            Список словарей.
        """
        conditions: list[str] = []
        params: list[Any] = []

        if vor_id is not None:
            conditions.append("vor_id = ?")
            params.append(vor_id)
        if status is not None:
            conditions.append("status = ?")
            params.append(status)

        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        query = f"SELECT * FROM vor_feedback{where} ORDER BY created_at DESC"

        rows = self._conn.execute(query, params).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def mark_feedback_fixed(
        self, feedback_id: int, fixed_at: date | None = None
    ) -> bool:
        """Отметить замечание исправленным.

        Args:
            feedback_id: ID замечания.
            fixed_at: Дата исправления.

        Returns:
            True, если обновлено.
        """
        fixed_at_str = (
            fixed_at.isoformat()
            if isinstance(fixed_at, date)
            else str(fixed_at) if fixed_at else None
        )
        cursor = self._conn.execute(
            """
            UPDATE vor_feedback
            SET status = 'fixed', fixed_at = ?
            WHERE id = ?
            """,
            (fixed_at_str, feedback_id),
        )
        self._conn.commit()
        return cursor.rowcount > 0

    def delete_feedback(self, feedback_id: int) -> bool:
        """Удалить замечание по ID.

        Args:
            feedback_id: ID замечания.

        Returns:
            True, если удалено.
        """
        cursor = self._conn.execute(
            "DELETE FROM vor_feedback WHERE id = ?",
            (feedback_id,),
        )
        self._conn.commit()
        return cursor.rowcount > 0

    # ========================================
    # REFERENCES_
    # ========================================

    def save_reference(
        self,
        ref_type: str,
        key: str,
        value: str,
        discipline: str | None = None,
        aliases: list[str] | None = None,
        priority: int = 0,
    ) -> int:
        """Сохранить справочную запись.

        Args:
            ref_type: Тип (material / diameter / block / template).
            key: Ключ.
            value: Значение.
            discipline: Дисциплина (NULL = общий).
            aliases: Альтернативные написания.
            priority: Приоритет.

        Returns:
            ID записи.
        """
        aliases_json = (
            json.dumps(aliases, ensure_ascii=False) if aliases is not None else None
        )

        # Проверяем существование записи
        existing = self._conn.execute(
            """
            SELECT id FROM references_
            WHERE ref_type = ? AND key = ?
              AND COALESCE(discipline, '') = COALESCE(?, '')
            """,
            (ref_type, key, discipline),
        ).fetchone()

        if existing:
            # Обновляем существующую
            self._conn.execute(
                """
                UPDATE references_
                SET value = ?, aliases = ?, priority = ?
                WHERE id = ?
                """,
                (value, aliases_json, priority, existing["id"]),
            )
            self._conn.commit()
            return existing["id"]

        # Вставляем новую
        cursor = self._conn.execute(
            """
            INSERT INTO references_
                (ref_type, discipline, key, value, aliases, priority)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (ref_type, discipline, key, value, aliases_json, priority),
        )
        self._conn.commit()
        return cursor.lastrowid

    def get_reference(
        self,
        ref_type: str,
        key: str,
        discipline: str | None = None,
    ) -> dict[str, Any] | None:
        """Получить справочную запись.

        Args:
            ref_type: Тип.
            key: Ключ.
            discipline: Дисциплина.

        Returns:
            Словарь с данными или None.
        """
        row = self._conn.execute(
            """
            SELECT * FROM references_
            WHERE ref_type = ? AND key = ?
              AND COALESCE(discipline, '') = COALESCE(?, '')
            """,
            (ref_type, key, discipline),
        ).fetchone()
        return self._row_to_dict(row) if row else None

    def list_references(
        self,
        ref_type: str | None = None,
        discipline: str | None = None,
    ) -> list[dict[str, Any]]:
        """Список справочных записей с фильтрацией.

        Args:
            ref_type: Фильтр по типу.
            discipline: Фильтр по дисциплине.

        Returns:
            Список словарей.
        """
        conditions: list[str] = []
        params: list[Any] = []

        if ref_type is not None:
            conditions.append("ref_type = ?")
            params.append(ref_type)
        if discipline is not None:
            conditions.append("COALESCE(discipline, '') = ?")
            params.append(discipline)

        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        query = f"SELECT * FROM references_{where} ORDER BY priority DESC"

        rows = self._conn.execute(query, params).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def clear_references(
        self,
        ref_type: str | None = None,
        discipline: str | None = None,
    ) -> int:
        """Очистить справочные записи.

        Args:
            ref_type: Фильтр по типу.
            discipline: Фильтр по дисциплине.

        Returns:
            Количество удалённых записей.
        """
        conditions: list[str] = []
        params: list[Any] = []

        if ref_type is not None:
            conditions.append("ref_type = ?")
            params.append(ref_type)
        if discipline is not None:
            conditions.append("COALESCE(discipline, '') = ?")
            params.append(discipline)

        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        query = f"DELETE FROM references_{where}"

        cursor = self._conn.execute(query, params)
        self._conn.commit()
        return cursor.rowcount

    # ========================================
    # LLM_CACHE
    # ========================================

    def get_llm_cache(self, input_hash: str) -> dict[str, Any] | None:
        """Получить запись кэша LLM.

        Args:
            input_hash: SHA-256 от входа.

        Returns:
            Словарь с данными или None.
        """
        row = self._conn.execute(
            "SELECT * FROM llm_cache WHERE input_hash = ?",
            (input_hash,),
        ).fetchone()
        return self._row_to_dict(row) if row else None

    def save_llm_cache(
        self,
        input_hash: str,
        input_text: str = "",
        output_text: str = "",
        model: str = "",
    ) -> int:
        """Сохранить запись в кэш LLM.

        Args:
            input_hash: SHA-256 от входа.
            input_text: Промпт.
            output_text: Ответ LLM.
            model: Модель.

        Returns:
            ID записи.
        """
        cursor = self._conn.execute(
            """
            INSERT OR REPLACE INTO llm_cache
                (input_hash, input_text, output_text, model)
            VALUES (?, ?, ?, ?)
            """,
            (input_hash, input_text, output_text, model),
        )
        self._conn.commit()
        return cursor.lastrowid

    def clear_llm_cache(self, older_than_days: int | None = None) -> int:
        """Очистить кэш LLM.

        Args:
            older_than_days: Если None — очистить всё.
                Если число — только старше N дней.

        Returns:
            Количество удалённых записей.
        """
        if older_than_days is not None:
            cutoff = "created_at < datetime('now', '-' || ? || ' days')"
            cursor = self._conn.execute(
                f"DELETE FROM llm_cache WHERE {cutoff}",
                (older_than_days,),
            )
        else:
            cursor = self._conn.execute("DELETE FROM llm_cache")
        self._conn.commit()
        return cursor.rowcount

    def get_llm_cache_stats(self) -> dict[str, int | str | None]:
        """Статистика кэша LLM.

        Returns:
            dict с ключами:
            - count: int — число записей
            - oldest_created_at: str | None
            - newest_created_at: str | None
        """
        row = self._conn.execute("""
            SELECT
                COUNT(*) as count,
                MIN(created_at) as oldest_created_at,
                MAX(created_at) as newest_created_at
            FROM llm_cache
            """).fetchone()
        return {
            "count": row["count"],
            "oldest_created_at": row["oldest_created_at"],
            "newest_created_at": row["newest_created_at"],
        }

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
