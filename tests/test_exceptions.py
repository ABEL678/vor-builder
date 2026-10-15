"""Тесты для vor/exceptions.py."""

import pytest

from vor.exceptions import (
    ClassificationError,
    EnrichmentError,
    ExcelBuildError,
    GroupingError,
    NameGenerationError,
    NormalizationError,
    SharePointError,
    SpecParseError,
    ValidationFailedError,
    VorBuilderError,
)


class TestHierarchy:
    """Тесты иерархии исключений."""

    def test_base_is_exception(self):
        assert issubclass(VorBuilderError, Exception)

    def test_all_inherit_from_base(self):
        subclasses = [
            SpecParseError,
            NormalizationError,
            ClassificationError,
            GroupingError,
            NameGenerationError,
            ValidationFailedError,
            EnrichmentError,
            ExcelBuildError,
            SharePointError,
        ]
        for cls in subclasses:
            assert issubclass(
                cls, VorBuilderError
            ), f"{cls.__name__} не наследуется от VorBuilderError"

    def test_catch_all_via_base(self):
        """Все ошибки проекта ловятся через VorBuilderError."""
        with pytest.raises(VorBuilderError):
            raise SpecParseError("Тест")

        with pytest.raises(VorBuilderError):
            raise SharePointError("Тест")


class TestRaising:
    """Тесты возбуждения исключений."""

    def test_spec_parse_error(self):
        with pytest.raises(SpecParseError) as exc:
            raise SpecParseError("Файл не найден")
        assert "Файл не найден" in str(exc.value)

    def test_normalization_error(self):
        with pytest.raises(NormalizationError):
            raise NormalizationError("Неизвестный диаметр")

    def test_classification_error(self):
        with pytest.raises(ClassificationError):
            raise ClassificationError("Блок не найден")

    def test_grouping_error(self):
        with pytest.raises(GroupingError):
            raise GroupingError("Прослеживаемость нарушена")

    def test_name_generation_error(self):
        with pytest.raises(NameGenerationError):
            raise NameGenerationError("Шаблон не найден")

    def test_validation_failed_error(self):
        with pytest.raises(ValidationFailedError):
            raise ValidationFailedError("Найдены критические ошибки")

    def test_enrichment_error(self):
        with pytest.raises(EnrichmentError):
            raise EnrichmentError("Система не определена")

    def test_excel_build_error(self):
        with pytest.raises(ExcelBuildError):
            raise ExcelBuildError("Шаблон не найден")

    def test_sharepoint_error(self):
        with pytest.raises(SharePointError):
            raise SharePointError("Ошибка подключения")


class TestMessages:
    """Тесты сообщений."""

    def test_message_preserved(self):
        msg = "Тестовое сообщение об ошибке"
        exc = SpecParseError(msg)
        assert str(exc) == msg

    def test_with_context(self):
        """Можно добавить контекст через from e."""
        try:
            try:
                raise ValueError("Исходная ошибка")
            except ValueError as e:
                raise SpecParseError("Ошибка парсинга") from e
        except SpecParseError as exc:
            assert exc.__cause__ is not None
            assert isinstance(exc.__cause__, ValueError)


# ============================================
# КОНЕЦ ФАЙЛА
# ============================================
