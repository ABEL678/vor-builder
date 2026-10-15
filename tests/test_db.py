"""Тесты для vor/db.py.

Используем БД в памяти (:memory:) — тесты не трогают реальный файл.
"""

from datetime import date

import pytest

from vor.db import Database


@pytest.fixture
def db():
    """БД в памяти для тестов."""
    database = Database(":memory:")
    yield database
    database.close()


class TestInit:
    """Тесты инициализации."""

    def test_creates_tables(self, db: Database):
        """При инициализации создаются все таблицы."""
        tables = db._conn.execute("""
            SELECT name FROM sqlite_master
            WHERE type='table'
            ORDER BY name
            """).fetchall()
        names = {t["name"] for t in tables}
        assert "specifications" in names
        assert "vor_documents" in names
        assert "vor_traceability" in names
        assert "vor_feedback" in names
        assert "references_" in names
        assert "llm_cache" in names

    def test_foreign_keys_enabled(self, db: Database):
        result = db._conn.execute("PRAGMA foreign_keys").fetchone()
        assert result[0] == 1

    def test_close(self, db: Database):
        db.close()
        assert db._conn is None


class TestSpecifications:
    """Тесты CRUD для specifications."""

    def test_save_minimal(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 03",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        assert spec_id > 0

    def test_save_full(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 03",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
            source_file="data/input/СО_ВК.xlsx",
            source_hash="abc123",
            parsed_data={"sections": [{"code": "В1.2"}]},
        )
        spec = db.get_specification(spec_id)
        assert spec is not None
        assert spec["spec_code"] == "АТ-РД-ВК-С-00"
        assert spec["discipline"] == "ВК"
        assert spec["parsed_data"] == {"sections": [{"code": "В1.2"}]}

    def test_save_duplicate_updates(self, db: Database):
        """Повторное сохранение обновляет существующую запись."""
        id1 = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 03",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        id2 = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 03",
            revision_date=date(2026, 10, 16),
            discipline="ВК",
            source_file="new_file.xlsx",
        )
        assert id1 == id2
        spec = db.get_specification(id1)
        assert spec["source_file"] == "new_file.xlsx"

    def test_get_nonexistent(self, db: Database):
        assert db.get_specification(9999) is None

    def test_get_by_code(self, db: Database):
        db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 03",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        spec = db.get_specification_by_code("АТ-РД-ВК-С-00", "РЕВ. 03")
        assert spec is not None
        assert spec["revision"] == "РЕВ. 03"

    def test_get_by_code_not_found(self, db: Database):
        spec = db.get_specification_by_code("XXX", "YYY")
        assert spec is None

    def test_list_empty(self, db: Database):
        assert db.list_specifications() == []

    def test_list_all(self, db: Database):
        db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 03",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        db.save_specification(
            spec_code="АТ-РД-ОВ1-С-00",
            revision="РЕВ. 02",
            revision_date=date(2026, 10, 12),
            discipline="ОВ1",
        )
        specs = db.list_specifications()
        assert len(specs) == 2

    def test_list_by_discipline(self, db: Database):
        db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 03",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        db.save_specification(
            spec_code="АТ-РД-ОВ1-С-00",
            revision="РЕВ. 02",
            revision_date=date(2026, 10, 12),
            discipline="ОВ1",
        )
        vk_specs = db.list_specifications(discipline="ВК")
        assert len(vk_specs) == 1
        assert vk_specs[0]["discipline"] == "ВК"

    def test_delete(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 03",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        assert db.delete_specification(spec_id) is True
        assert db.get_specification(spec_id) is None

    def test_delete_nonexistent(self, db: Database):
        assert db.delete_specification(9999) is False


class TestContextManager:
    """Тесты контекстного менеджера."""

    def test_with_statement(self):
        with Database(":memory:") as db:
            spec_id = db.save_specification(
                spec_code="АТ-РД-ВК-С-00",
                revision="РЕВ. 03",
                revision_date=date(2026, 10, 15),
                discipline="ВК",
            )
            assert spec_id > 0
        # После выхода из with — соединение закрыто
        assert db._conn is None


# ============================================
# КОНЕЦ ФАЙЛА
# ============================================
