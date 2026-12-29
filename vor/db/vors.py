"""Методы Database для ВОР, позиций ВОР и прослеживаемости."""

import contextlib
import json
from datetime import date
from typing import Any

from vor.models import WorkItem


class VorsMixin:
    """Методы для ВОР и прослеживаемости."""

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
        *,
        replace_for_spec: bool = False,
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
            replace_for_spec: Если True — прежние ВОР той же спецификации
                удаляются (вместе с позициями, прослеживаемостью и
                замечаниями), остаётся одна актуальная запись.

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

        if replace_for_spec:
            # Повторная генерация той же СО не плодит строки: сносим прежние
            # ВОР этой спецификации в одной транзакции с вставкой новой.
            with self._conn:
                old_ids = [
                    row["id"]
                    for row in self._conn.execute(
                        "SELECT id FROM vor_documents WHERE spec_id = ?",
                        (spec_id,),
                    )
                ]
                for old_id in old_ids:
                    self._conn.execute(
                        "DELETE FROM vor_feedback WHERE vor_id = ?", (old_id,)
                    )
                    self._conn.execute(
                        "DELETE FROM vor_traceability WHERE vor_id = ?", (old_id,)
                    )
                    self._conn.execute(
                        "DELETE FROM vor_items WHERE vor_id = ?", (old_id,)
                    )
                    self._conn.execute(
                        "DELETE FROM vor_documents WHERE id = ?", (old_id,)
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
            return cursor.lastrowid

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

    def save_vor_items(self, vor_id: int, items: list[WorkItem]) -> int:
        """Сохранить позиции ВОР (заменяет прежние).

        Args:
            vor_id: ID ВОР.
            items: Позиции WorkItem.

        Returns:
            Количество сохранённых позиций.
        """
        rows = [
            (
                vor_id,
                idx,
                item.system,
                item.block,
                (
                    str(item.work_type.value)
                    if hasattr(item.work_type, "value")
                    else str(item.work_type)
                ),
                item.work_name,
                item.unit,
                item.quantity,
                json.dumps(item.source_row_ids),
                item.type_mark,
                item.material,
                item.diameter,
                1 if item.is_pnr else 0,
                1 if item.is_complex else 0,
                item.room,
            )
            for idx, item in enumerate(items)
        ]
        with self._conn:
            self._conn.execute("DELETE FROM vor_items WHERE vor_id = ?", (vor_id,))
            self._conn.executemany(
                """
                INSERT INTO vor_items
                    (vor_id, idx, system, block, work_type, work_name, unit,
                     quantity, source_row_ids, type_mark, material, diameter,
                     is_pnr, is_complex, room)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
        return len(rows)

    def get_vor_items(self, vor_id: int) -> list[dict[str, Any]]:
        """Получить позиции ВОР.

        Args:
            vor_id: ID ВОР.

        Returns:
            Список словарей (ORDER BY idx); source_row_ids — list.
        """
        rows = self._conn.execute(
            "SELECT * FROM vor_items WHERE vor_id = ? ORDER BY idx",
            (vor_id,),
        ).fetchall()
        result: list[dict[str, Any]] = []
        for row in rows:
            data = self._row_to_dict(row)
            with contextlib.suppress(json.JSONDecodeError, TypeError):
                data["source_row_ids"] = json.loads(data.get("source_row_ids") or "[]")
            data["is_pnr"] = bool(data.get("is_pnr"))
            data["is_complex"] = bool(data.get("is_complex"))
            result.append(data)
        return result

    def delete_vor_items(self, vor_id: int) -> bool:
        """Удалить позиции ВОР.

        Args:
            vor_id: ID ВОР.

        Returns:
            True, если что-то удалено.
        """
        cursor = self._conn.execute("DELETE FROM vor_items WHERE vor_id = ?", (vor_id,))
        self._conn.commit()
        return cursor.rowcount > 0

    def update_vor_document(
        self,
        vor_id: int,
        *,
        revision: str | None = None,
        date: Any = None,
        positions: int | None = None,
        errors: int | None = None,
        output_file: str | None = None,
    ) -> bool:
        """Обновить поля ВОР.

        Args:
            vor_id: ID ВОР.
            revision: Новая ревизия.
            date: Новая дата.
            positions: Количество позиций (metrics).
            errors: Количество ошибок (metrics).
            output_file: Путь к xlsx.

        Returns:
            True, если запись обновлена.
        """
        current = self.get_vor(vor_id)
        if current is None:
            return False

        fields: list[str] = []
        values: list[Any] = []
        if revision is not None:
            fields.append("revision = ?")
            values.append(revision)
        if date is not None:
            fields.append("revision_date = ?")
            values.append(date.isoformat() if hasattr(date, "isoformat") else str(date))
        if output_file is not None:
            fields.append("output_file = ?")
            values.append(str(output_file))
        if positions is not None or errors is not None:
            metrics = current.get("metrics") or {}
            if not isinstance(metrics, dict):
                metrics = {}
            if positions is not None:
                metrics["work_items_count"] = positions
            if errors is not None:
                metrics["errors_count"] = errors
            fields.append("metrics = ?")
            values.append(json.dumps(metrics, ensure_ascii=False))

        if not fields:
            return False

        values.append(vor_id)
        cursor = self._conn.execute(
            f"UPDATE vor_documents SET {', '.join(fields)} WHERE id = ?",
            values,
        )
        self._conn.commit()
        return cursor.rowcount > 0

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
            self._conn.execute("DELETE FROM vor_items WHERE vor_id = ?", (vor_id,))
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
            self._conn.execute("DELETE FROM spec_items WHERE spec_id = ?", (spec_id,))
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
                self._conn.execute("DELETE FROM vor_items WHERE vor_id = ?", (vor_id,))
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
