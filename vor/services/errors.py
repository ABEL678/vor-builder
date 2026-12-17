"""Исключения сервисного слоя."""

from vor.exceptions import VorBuilderError


class ServiceError(VorBuilderError):
    """Базовое исключение сервисного слоя."""


class SpecNotFoundError(ServiceError):
    """Спецификация с указанным ID не найдена."""


class SpecSourceMissingError(ServiceError):
    """У спецификации отсутствует файл-источник (source_file)."""


class SpecificationInUseError(ServiceError):
    """Нельзя удалить спецификацию: есть связанные ВОР."""
