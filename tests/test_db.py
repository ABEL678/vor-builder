"""Тесты для vor/db.py.

Используем БД в памяти (:memory:) — тесты не трогают реальный файл.
"""

from datetime import date

import pytest

from vor.db import Database
from vor.models import Discipline, SpecItem, WorkItem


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


class TestVorDocuments:
    """Тесты CRUD для vor_documents."""

    def test_save_minimal(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id)
        assert vor_id > 0

    def test_save_full(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(
            spec_id=spec_id,
            vor_code="ВОР-ВК-001",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            output_file="data/output/ВОР_ВК.xlsx",
            generator_version="template-v1.0",
            metrics={"total_items": 10},
            status="draft",
        )
        vor = db.get_vor(vor_id)
        assert vor is not None
        assert vor["vor_code"] == "ВОР-ВК-001"
        assert vor["metrics"] == {"total_items": 10}

    def test_get_by_id(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id, vor_code="ВОР-ВК-001")
        vor = db.get_vor(vor_id)
        assert vor is not None
        assert vor["vor_code"] == "ВОР-ВК-001"

    def test_get_nonexistent(self, db: Database):
        assert db.get_vor(9999) is None

    def test_list_by_spec(self, db: Database):
        spec_id1 = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        spec_id2 = db.save_specification(
            spec_code="АТ-РД-ОВ1-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ОВ1",
        )
        db.save_vor(spec_id=spec_id1, vor_code="ВОР-ВК-001")
        db.save_vor(spec_id=spec_id1, vor_code="ВОР-ВК-002")
        db.save_vor(spec_id=spec_id2, vor_code="ВОР-ОВ1-001")

        result = db.list_vor_by_spec(spec_id1)
        assert len(result) == 2
        assert all(v["vor_code"].startswith("ВОР-ВК") for v in result)

    def test_update_status(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id)
        assert db.update_vor_status(vor_id, "approved") is True
        vor = db.get_vor(vor_id)
        assert vor["status"] == "approved"

    def test_delete(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id)
        assert db.delete_vor(vor_id) is True
        assert db.get_vor(vor_id) is None


class TestTraceability:
    """Тесты CRUD для vor_traceability."""

    def test_save_single(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id)
        trace_id = db.save_traceability(vor_id=vor_id, vor_row=1, spec_row_id=10)
        assert trace_id > 0

    def test_save_batch(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id)
        rows = [(1, 10), (1, 11), (2, 12)]
        count = db.save_traceability_batch(vor_id, rows)
        assert count == 3
        trace = db.get_traceability(vor_id)
        assert len(trace) == 3

    def test_save_batch_empty(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id)
        count = db.save_traceability_batch(vor_id, [])
        assert count == 0

    def test_get_by_vor_id(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id)
        db.save_traceability(vor_id=vor_id, vor_row=1, spec_row_id=10)
        db.save_traceability(vor_id=vor_id, vor_row=1, spec_row_id=11)
        result = db.get_traceability(vor_id)
        assert len(result) == 2

    def test_get_nonexistent(self, db: Database):
        assert db.get_traceability(9999) == []

    def test_get_spec_row_ids_for_vor_row(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id)
        db.save_traceability(vor_id=vor_id, vor_row=1, spec_row_id=10)
        db.save_traceability(vor_id=vor_id, vor_row=1, spec_row_id=11)
        db.save_traceability(vor_id=vor_id, vor_row=2, spec_row_id=12)
        row_ids = db.get_spec_row_ids_for_vor_row(vor_id, vor_row=1)
        assert sorted(row_ids) == [10, 11]


class TestFeedback:
    """Тесты CRUD для vor_feedback."""

    def test_save_minimal(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id)
        fb_id = db.save_feedback(vor_id=vor_id, issue_text="Ошибка")
        assert fb_id > 0

    def test_save_full(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id)
        fb_id = db.save_feedback(
            vor_id=vor_id,
            issue_text="Неверное количество",
            severity="critical",
            affected_rows=[1, 2, 3],
            fix_description="Исправить количество",
            status="open",
        )
        fb = db.get_feedback(fb_id)
        assert fb is not None
        assert fb["severity"] == "critical"
        assert fb["affected_rows"] == [1, 2, 3]

    def test_get_by_id(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id)
        fb_id = db.save_feedback(vor_id=vor_id, issue_text="Тест")
        fb = db.get_feedback(fb_id)
        assert fb is not None
        assert fb["issue_text"] == "Тест"

    def test_get_nonexistent(self, db: Database):
        assert db.get_feedback(9999) is None

    def test_list_by_vor(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id)
        db.save_feedback(vor_id=vor_id, issue_text="Ошибка 1")
        db.save_feedback(vor_id=vor_id, issue_text="Ошибка 2")
        result = db.list_feedback(vor_id=vor_id)
        assert len(result) == 2

    def test_list_by_status(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id)
        db.save_feedback(vor_id=vor_id, issue_text="Открытая", status="open")
        db.save_feedback(vor_id=vor_id, issue_text="Исправленная", status="fixed")
        result = db.list_feedback(status="open")
        assert len(result) == 1
        assert result[0]["issue_text"] == "Открытая"

    def test_mark_fixed(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id)
        fb_id = db.save_feedback(vor_id=vor_id, issue_text="Тест")
        assert db.mark_feedback_fixed(fb_id, date(2026, 10, 16)) is True
        fb = db.get_feedback(fb_id)
        assert fb["status"] == "fixed"
        assert fb["fixed_at"] is not None

    def test_delete(self, db: Database):
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )
        vor_id = db.save_vor(spec_id=spec_id)
        fb_id = db.save_feedback(vor_id=vor_id, issue_text="Тест")
        assert db.delete_feedback(fb_id) is True
        assert db.get_feedback(fb_id) is None


class TestReferences:
    """Тесты CRUD для references_."""

    def test_save_minimal(self, db: Database):
        ref_id = db.save_reference(
            ref_type="material",
            key="stainless_steel",
            value="нержавеющая сталь",
        )
        assert ref_id > 0

    def test_save_with_aliases(self, db: Database):
        db.save_reference(
            ref_type="material",
            key="copper",
            value="медь",
            aliases=["Cu", "М1"],
            priority=1,
        )
        ref = db.get_reference("material", "copper", None)
        assert ref is not None
        assert ref["aliases"] == ["Cu", "М1"]

    def test_save_duplicate(self, db: Database):
        id1 = db.save_reference(
            ref_type="material",
            key="copper",
            value="медь",
            aliases=["Cu"],
        )
        id2 = db.save_reference(
            ref_type="material",
            key="copper",
            value="медь",
            aliases=["Cu", "М1"],
        )
        assert id1 == id2
        ref = db.get_reference("material", "copper", None)
        assert ref["aliases"] == ["Cu", "М1"]

    def test_get_by_key(self, db: Database):
        db.save_reference(
            ref_type="diameter",
            key="DN15",
            value="15",
            aliases=["⌀15"],
        )
        ref = db.get_reference("diameter", "DN15", None)
        assert ref is not None
        assert ref["value"] == "15"

    def test_get_nonexistent(self, db: Database):
        assert db.get_reference("material", "nonexistent", None) is None

    def test_list_by_type(self, db: Database):
        db.save_reference(ref_type="material", key="m1", value="v1")
        db.save_reference(ref_type="material", key="m2", value="v2")
        db.save_reference(ref_type="diameter", key="d1", value="v3")
        result = db.list_references(ref_type="material")
        assert len(result) == 2

    def test_list_all(self, db: Database):
        db.save_reference(ref_type="material", key="m1", value="v1")
        db.save_reference(ref_type="diameter", key="d1", value="v2")
        result = db.list_references()
        assert len(result) == 2

    def test_clear_by_type(self, db: Database):
        db.save_reference(ref_type="material", key="m1", value="v1")
        db.save_reference(ref_type="diameter", key="d1", value="v2")
        count = db.clear_references(ref_type="material")
        assert count == 1
        assert len(db.list_references(ref_type="material")) == 0
        assert len(db.list_references(ref_type="diameter")) == 1


class TestLlmCache:
    """Тесты CRUD для llm_cache."""

    def test_save(self, db: Database):
        cache_id = db.save_llm_cache(
            input_hash="abc123",
            input_text="Труба ⌀100",
            output_text="Монтаж трубы",
            model="qwen2.5",
        )
        assert cache_id > 0

    def test_get_hit(self, db: Database):
        db.save_llm_cache(
            input_hash="abc123",
            input_text="Труба ⌀100",
            output_text="Монтаж трубы",
            model="qwen2.5",
        )
        result = db.get_llm_cache("abc123")
        assert result is not None
        assert result["output_text"] == "Монтаж трубы"

    def test_get_miss(self, db: Database):
        assert db.get_llm_cache("nonexistent") is None

    def test_get_nonexistent(self, db: Database):
        assert db.get_llm_cache("zzz") is None

    def test_clear_all(self, db: Database):
        db.save_llm_cache(input_hash="h1", output_text="t1")
        db.save_llm_cache(input_hash="h2", output_text="t2")
        count = db.clear_llm_cache()
        assert count == 2
        assert db.get_llm_cache("h1") is None

    def test_clear_ttl(self, db: Database):
        db.save_llm_cache(input_hash="old", output_text="old")
        db.save_llm_cache(input_hash="new", output_text="new")
        # Старые записи (>30 дней) должны быть удалены
        count = db.clear_llm_cache(older_than_days=30)
        # Так как записи созданы сегодня — ни одна не удалена
        assert count == 0
        assert db.get_llm_cache("old") is not None

    def test_stats_empty(self, db: Database):
        stats = db.get_llm_cache_stats()
        assert stats["count"] == 0
        assert stats["oldest_created_at"] is None
        assert stats["newest_created_at"] is None

    def test_stats_with_entries(self, db: Database):
        db.save_llm_cache(input_hash="h1", output_text="t1")
        db.save_llm_cache(input_hash="h2", output_text="t2")
        stats = db.get_llm_cache_stats()
        assert stats["count"] == 2
        assert stats["oldest_created_at"] is not None
        assert stats["newest_created_at"] is not None


class TestCascade:
    """Тесты каскадного удаления (P0: удаление СО с ВОР)."""

    def _make_spec(self, db: Database) -> int:
        return db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )

    def test_delete_vor_cascade(self, db: Database):
        """delete_vor_cascade удаляет замечания, трассировку и ВОР."""
        spec_id = self._make_spec(db)
        vor_id = db.save_vor(spec_id=spec_id)
        db.save_traceability(vor_id, 1, 2)
        fb_id = db.save_feedback(vor_id=vor_id, issue_text="Тест")

        assert db.delete_vor_cascade(vor_id) is True

        assert db.get_vor(vor_id) is None
        assert db.get_feedback(fb_id) is None
        assert db.get_traceability(vor_id) == []
        assert db.delete_vor_cascade(9999) is False

    def test_delete_specification_cascade(self, db: Database):
        """delete_specification_cascade удаляет СО и все её ВОР."""
        spec_id = self._make_spec(db)
        vor1 = db.save_vor(spec_id=spec_id)
        vor2 = db.save_vor(spec_id=spec_id)
        db.save_traceability(vor1, 1, 2)
        db.save_traceability(vor2, 2, 3)
        fb1 = db.save_feedback(vor_id=vor1, issue_text="Тест 1")
        fb2 = db.save_feedback(vor_id=vor2, issue_text="Тест 2")

        assert db.delete_specification_cascade(spec_id) is True

        assert db.get_specification(spec_id) is None
        assert db.list_vor_documents() == []
        assert db.get_feedback(fb1) is None
        assert db.get_feedback(fb2) is None

    def test_delete_specification_cascade_nonexistent(self, db: Database):
        """Для несуществующей СО — False."""
        assert db.delete_specification_cascade(9999) is False


# ============================================
# КОНЕЦ ФАЙЛА
# ============================================


class TestItems:
    """Тесты spec_items / vor_items / update (P0: хранение позиций)."""

    def _make_spec(self, db: Database) -> int:
        return db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 01",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
        )

    def _make_vor(self, db: Database, spec_id: int) -> int:
        return db.save_vor(spec_id=spec_id, revision="РЕВ. 01")

    def _spec_items(self) -> list[SpecItem]:
        return [
            SpecItem(
                row_id=1,
                section="В1",
                type_mark="Труба стальная DN50",
                name="Труба",
                unit="м",
                quantity=10.0,
                block="Трубопроводы",
            ),
            SpecItem(
                row_id=2,
                section="В1",
                type_mark="Кран шаровой DN50",
                name="Кран",
                unit="шт.",
                quantity=2.0,
                block="Арматура и КИП",
            ),
        ]

    def _vor_items(self) -> list[WorkItem]:
        return [
            WorkItem(
                source_row_ids=[1],
                discipline=Discipline.ВК,
                block="Трубопроводы",
                system="В1",
                work_name="Монтаж трубы DN50",
                unit="м",
                quantity=10.0,
            ),
            WorkItem(
                source_row_ids=[2],
                discipline=Discipline.ВК,
                block="Арматура и КИП",
                system="В1",
                work_name="Установка крана DN50",
                unit="шт.",
                quantity=2.0,
                room="С.П1.01.036",
            ),
        ]

    def test_save_get_spec_items(self, db: Database):
        """save_spec_items заменяет позиции, get_spec_items — ORDER BY idx."""
        spec_id = self._make_spec(db)

        assert db.save_spec_items(spec_id, self._spec_items()) == 2
        items = db.get_spec_items(spec_id)
        assert [item["row_id"] for item in items] == [1, 2]
        assert items[0]["type_mark"] == "Труба стальная DN50"
        assert items[0]["quantity"] == 10.0

        assert db.save_spec_items(spec_id, self._spec_items()[:1]) == 1
        assert len(db.get_spec_items(spec_id)) == 1

    def test_save_get_vor_items(self, db: Database):
        """save_vor_items/get_vor_items: JSON source_row_ids и bool-флаги."""
        spec_id = self._make_spec(db)
        vor_id = self._make_vor(db, spec_id)

        assert db.save_vor_items(vor_id, self._vor_items()) == 2
        items = db.get_vor_items(vor_id)

        assert [item["idx"] for item in items] == [0, 1]
        assert items[0]["source_row_ids"] == [1]
        assert items[0]["work_name"] == "Монтаж трубы DN50"
        assert items[0]["is_pnr"] is False
        assert items[1]["room"] == "С.П1.01.036"

    def test_update_specification(self, db: Database):
        """update_specification меняет ревизию/статус/count."""
        spec_id = self._make_spec(db)

        assert db.update_specification(
            spec_id,
            revision="РЕВ. 02",
            status="approved",
            position_count=42,
        )
        spec = db.get_specification(spec_id)
        assert spec is not None
        assert spec["revision"] == "РЕВ. 02"
        assert spec["status"] == "approved"
        assert spec["parsed_data"]["count"] == 42

        assert db.update_specification(9999, status="approved") is False

    def test_update_vor_document(self, db: Database):
        """update_vor_document меняет revision/metrics/output_file."""
        spec_id = self._make_spec(db)
        vor_id = self._make_vor(db, spec_id)

        assert db.update_vor_document(
            vor_id,
            positions=1450,
            errors=14,
            output_file="data/output/new.xlsx",
        )
        vor = db.get_vor(vor_id)
        assert vor is not None
        assert vor["output_file"] == "data/output/new.xlsx"
        assert vor["metrics"]["work_items_count"] == 1450
        assert vor["metrics"]["errors_count"] == 14

        assert db.update_vor_document(9999, positions=0) is False

    def test_delete_vor_cascade_with_items(self, db: Database):
        """delete_vor_cascade удаляет и vor_items."""
        spec_id = self._make_spec(db)
        vor_id = self._make_vor(db, spec_id)
        db.save_vor_items(vor_id, self._vor_items())

        assert db.delete_vor_cascade(vor_id) is True
        assert db.get_vor(vor_id) is None
        assert db.get_vor_items(vor_id) == []

    def test_delete_specification_cascade_with_items(self, db: Database):
        """delete_specification_cascade удаляет spec_items и vor_items."""
        spec_id = self._make_spec(db)
        vor_id = self._make_vor(db, spec_id)
        db.save_spec_items(spec_id, self._spec_items())
        db.save_vor_items(vor_id, self._vor_items())

        assert db.delete_specification_cascade(spec_id) is True
        assert db.get_specification(spec_id) is None
        assert db.get_spec_items(spec_id) == []
        assert db.get_vor_items(vor_id) == []
