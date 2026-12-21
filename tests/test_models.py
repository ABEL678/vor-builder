"""Тесты для vor/models.py."""

import pytest
from pydantic import ValidationError as PydanticValidationError

from vor.models import (
    Discipline,
    Severity,
    SpecItem,
    ValidationError,
    WorkItem,
    WorkType,
)

# ============================================
# ENUM'Ы
# ============================================


class TestWorkType:
    """Тесты для WorkType."""

    def test_montage_value(self):
        assert WorkType.MONTAGE == "Монтаж"

    def test_installation_value(self):
        assert WorkType.INSTALLATION == "Установка"

    def test_pnr_value(self):
        assert WorkType.PNR == "ПНР"

    def test_complex_test_value(self):
        assert WorkType.COMPLEX_TEST == "Комплексное опробование"

    def test_from_string(self):
        assert WorkType("Монтаж") == WorkType.MONTAGE


class TestDiscipline:
    """Тесты для Discipline."""

    def test_vk_value(self):
        assert Discipline.ВК == "ВК"

    def test_ov1_value(self):
        assert Discipline.ОВ1 == "ОВ1"

    def test_all_disciplines_present(self):
        expected = {
            "ВК",
            "ОВ1",
            "ОВ2",
            "ОВ3",
            "ОВ4",
            "ЭМ",
            "ЭК",
            "ЭГ",
            "ЭО",
            "АУГПТ",
            "ГПТ",
            "ППА",
            "СОУЭ",
            "АУПС",
            "СКС",
            "АК",
            "АСУД",
            "АСУЭ",
            "ВК1",
            "ВК2",
            "ТМ",
            "ХЦ",
        }
        actual = {d.value for d in Discipline}
        assert actual == expected


class TestSeverity:
    """Тесты для Severity."""

    def test_critical_value(self):
        assert Severity.CRITICAL == "critical"

    def test_warning_value(self):
        assert Severity.WARNING == "warning"

    def test_info_value(self):
        assert Severity.INFO == "info"


# ============================================
# SpecItem
# ============================================


class TestSpecItem:
    """Тесты для SpecItem."""

    def test_create_minimal(self):
        item = SpecItem(
            row_id=1,
            section="В1.2",
            type_mark="Труба нерж. ⌀100",
            unit="м",
            quantity=3.5,
        )
        assert item.row_id == 1
        assert item.type_mark == "Труба нерж. ⌀100"
        assert item.quantity == 3.5
        assert item.code == ""
        assert item.note is None

    def test_create_full(self):
        item = SpecItem(
            row_id=15,
            section="В1.2",
            code="ТР-001",
            type_mark="Труба нерж. ⌀100",
            name="Труба из нержавеющей стали",
            unit="м",
            quantity=3.5,
            note="Согласно ГОСТ",
            source_sheet="Спецификация",
        )
        assert item.code == "ТР-001"
        assert item.name == "Труба из нержавеющей стали"
        assert item.source_sheet == "Спецификация"

    def test_row_id_negative_fails(self):
        with pytest.raises(PydanticValidationError):
            SpecItem(
                row_id=-1,
                section="В1.2",
                type_mark="Труба",
                unit="м",
                quantity=1,
            )

    def test_quantity_negative_fails(self):
        with pytest.raises(PydanticValidationError):
            SpecItem(
                row_id=1,
                section="В1.2",
                type_mark="Труба",
                unit="м",
                quantity=-1,
            )

    def test_type_mark_empty_fails(self):
        with pytest.raises(PydanticValidationError):
            SpecItem(
                row_id=1,
                section="В1.2",
                type_mark="",
                unit="м",
                quantity=1,
            )

    def test_unit_empty_fails(self):
        with pytest.raises(PydanticValidationError):
            SpecItem(
                row_id=1,
                section="В1.2",
                type_mark="Труба",
                unit="",
                quantity=1,
            )


# ============================================
# WorkItem
# ============================================


class TestWorkItem:
    """Тесты для WorkItem."""

    def test_create_minimal(self):
        item = WorkItem(
            source_row_ids=[1, 2, 3],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            work_name="Монтаж трубопровода",
            unit="м.п.",
            quantity=10.5,
        )
        assert item.discipline == Discipline.ВК
        assert item.block == "Трубопроводы"
        assert item.work_type == WorkType.MONTAGE
        assert item.is_pnr is False
        assert item.is_complex is False
        assert item.system == ""

    def test_source_row_ids_empty_fails(self):
        with pytest.raises(PydanticValidationError):
            WorkItem(
                source_row_ids=[],
                discipline=Discipline.ВК,
                block="Трубопроводы",
                work_name="Монтаж трубопровода",
                unit="м.п.",
                quantity=10,
            )

    def test_work_name_empty_allowed(self):
        """Пустой work_name допустим (заполняется на 1.14)."""
        wi = WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="Трубопроводы",
            work_name="",
            unit="м.п.",
            quantity=10,
        )
        assert wi.work_name == ""

    def test_quantity_negative_fails(self):
        with pytest.raises(PydanticValidationError):
            WorkItem(
                source_row_ids=[1],
                discipline=Discipline.ВК,
                block="Трубопроводы",
                work_name="Монтаж трубопровода",
                unit="м.п.",
                quantity=-1,
            )

    def test_pnr_flag(self):
        item = WorkItem(
            source_row_ids=[1],
            discipline=Discipline.ВК,
            block="ПНР",
            work_name="ПНР системы В1.2",
            unit="компл.",
            quantity=1,
            work_type=WorkType.PNR,
            is_pnr=True,
        )
        assert item.is_pnr is True
        assert item.work_type == WorkType.PNR


# ============================================
# ValidationError
# ============================================


class TestValidationError:
    """Тесты для ValidationError."""

    def test_create(self):
        err = ValidationError(
            rule_id="GEN-001",
            severity=Severity.CRITICAL,
            message="Нет слова Монтаж или Установка",
            work_name="Труба из нержавеющей стали",
            source_row_ids=[15],
        )
        assert err.rule_id == "GEN-001"
        assert err.severity == Severity.CRITICAL
        assert err.source_row_ids == [15]

    def test_default_source_row_ids(self):
        err = ValidationError(
            rule_id="GEN-001",
            severity=Severity.WARNING,
            message="Тестовое сообщение",
            work_name="Тест",
        )
        assert err.source_row_ids == []

    def test_rule_id_empty_fails(self):
        with pytest.raises(PydanticValidationError):
            ValidationError(
                rule_id="",
                severity=Severity.CRITICAL,
                message="Сообщение",
                work_name="Тест",
            )

    def test_message_empty_fails(self):
        with pytest.raises(PydanticValidationError):
            ValidationError(
                rule_id="GEN-001",
                severity=Severity.CRITICAL,
                message="",
                work_name="Тест",
            )


# ============================================
# КОНЕЦ ФАЙЛА
# ============================================
