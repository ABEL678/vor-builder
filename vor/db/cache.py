"""Методы Database для справочников и кэша LLM."""

import json
from typing import Any


class CacheMixin:
    """Методы для справочников и кэша LLM."""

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
