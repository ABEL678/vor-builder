"""Методы Database для спецификаций и позиций СО."""

import json
from datetime import date
from typing import Any

from vor.models import SpecItem


class SpecsMixin:
    """Методы для спецификаций и позиций СО."""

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

    def save_spec_items(self, spec_id: int, items: list[SpecItem]) -> int:
        """Сохранить позиции СО (заменяет прежние).

        Args:
            spec_id: ID спецификации.
            items: Позиции из парсера.

        Returns:
            Количество сохранённых позиций.
        """
        rows = [
            (
                spec_id,
                idx,
                item.row_id,
                item.section,
                item.code,
                item.type_mark,
                item.name,
                item.unit,
                item.quantity,
                item.note,
                item.block,
                item.material,
                item.diameter,
                item.category,
            )
            for idx, item in enumerate(items)
        ]
        with self._conn:
            self._conn.execute("DELETE FROM spec_items WHERE spec_id = ?", (spec_id,))
            self._conn.executemany(
                """
                INSERT INTO spec_items
                    (spec_id, idx, row_id, section, code, type_mark, name,
                     unit, quantity, note, block, material, diameter, category)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
        return len(rows)

    def get_spec_items(self, spec_id: int) -> list[dict[str, Any]]:
        """Получить позиции СО.

        Args:
            spec_id: ID спецификации.

        Returns:
            Список словарей (ORDER BY idx).
        """
        rows = self._conn.execute(
            "SELECT * FROM spec_items WHERE spec_id = ? ORDER BY idx",
            (spec_id,),
        ).fetchall()
        return [self._row_to_dict(row) for row in rows]

    def delete_spec_items(self, spec_id: int) -> bool:
        """Удалить позиции СО.

        Args:
            spec_id: ID спецификации.

        Returns:
            True, если что-то удалено.
        """
        cursor = self._conn.execute(
            "DELETE FROM spec_items WHERE spec_id = ?", (spec_id,)
        )
        self._conn.commit()
        return cursor.rowcount > 0

    def update_specification(
        self,
        spec_id: int,
        *,
        revision: str | None = None,
        revision_date: Any = None,
        discipline: str | None = None,
        status: str | None = None,
        position_count: int | None = None,
    ) -> bool:
        """Обновить поля спецификации.

        Args:
            spec_id: ID спецификации.
            revision: Новая ревизия.
            revision_date: Новая дата ревизии.
            discipline: Новая дисциплина.
            status: Новый статус.
            position_count: Количество позиций (parsed_data["count"]).

        Returns:
            True, если запись обновлена.
        """
        current = self.get_specification(spec_id)
        if current is None:
            return False

        fields: list[str] = []
        values: list[Any] = []
        if revision is not None:
            fields.append("revision = ?")
            values.append(revision)
        if revision_date is not None:
            fields.append("revision_date = ?")
            values.append(
                revision_date.isoformat()
                if hasattr(revision_date, "isoformat")
                else str(revision_date)
            )
        if discipline is not None:
            fields.append("discipline = ?")
            values.append(discipline)
        if status is not None:
            fields.append("status = ?")
            values.append(status)
        if position_count is not None:
            parsed = current.get("parsed_data") or {}
            if not isinstance(parsed, dict):
                parsed = {}
            parsed["count"] = position_count
            fields.append("parsed_data = ?")
            values.append(json.dumps(parsed, ensure_ascii=False))

        if not fields:
            return False

        fields.append("updated_at = CURRENT_TIMESTAMP")
        values.append(spec_id)
        cursor = self._conn.execute(
            f"UPDATE specifications SET {', '.join(fields)} WHERE id = ?",
            values,
        )
        self._conn.commit()
        return cursor.rowcount > 0
