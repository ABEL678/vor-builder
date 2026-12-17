"""Методы Database для замечаний к ВОР."""

import json
from datetime import date
from typing import Any


class FeedbackMixin:
    """Методы для замечаний."""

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
