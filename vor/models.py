"""Pydantic-модели проекта vor-builder.

Все сущности домена: позиции СО, позиции ВОР, ошибки валидации,
enum'ы дисциплин и типов работ.

Правило: модели не содержат логики — только структура данных.
"""

from enum import StrEnum

from pydantic import BaseModel, Field

# ============================================
# ENUM'Ы
# ============================================


class WorkType(StrEnum):
    """Тип работ в ведомости объёмов работ."""

    MONTAGE = "Монтаж"
    INSTALLATION = "Установка"
    PNR = "ПНР"
    COMPLEX_TEST = "Комплексное опробование"


class Discipline(StrEnum):
    """Дисциплина (раздел рабочей документации)."""

    ВК = "ВК"
    ОВ1 = "ОВ1"
    ОВ2 = "ОВ2"
    ОВ3 = "ОВ3"
    ОВ4 = "ОВ4"
    ЭМ = "ЭМ"
    ЭК = "ЭК"
    ЭГ = "ЭГ"
    ЭО = "ЭО"
    АУГПТ = "АУГПТ"
    ГПТ = "ГПТ"
    ППА = "ППА"
    СОУЭ = "СОУЭ"
    АУПС = "АУПС"
    СКС = "СКС"
    АК = "АК"
    АСУД = "АСУД"
    АСУЭ = "АСУЭ"
    ВК1 = "ВК1"
    ВК2 = "ВК2"
    ТМ = "ТМ"
    ХЦ = "ХЦ"


class Severity(StrEnum):
    """Уровень критичности ошибки валидации."""

    CRITICAL = "critical"
    WARNING = "warning"
    INFO = "info"


# ============================================
# МОДЕЛИ
# ============================================


class SpecItem(BaseModel):
    """Позиция спецификации оборудования (СО).

    Извлекается парсером из xlsx-файла СО.

    Attributes:
        row_id: Номер строки в исходной СО (для прослеживаемости).
        section: Раздел/система (например, «В1.2»).
        code: Код обозначения (колонка D в СО).
        type_mark: Тип/марка (колонка C в СО) — используется для
            формирования наименования работы.
        name: Наименование позиции.
        unit: Единица измерения (м, м², шт., компл.).
        quantity: Количество.
        note: Примечание (опционально).
        source_sheet: Имя листа в xlsx-файле.
    """

    row_id: int = Field(..., ge=0, description="Номер строки в СО")
    section: str = Field(..., min_length=1, description="Раздел/система")
    category: str | None = Field(
        default=None,
        description="Раздел СО (Оборудование / Трубопроводная арматура / …)",
    )
    code: str = Field(default="", description="Код обозначения")
    material: str | None = Field(
        default=None, description="Каноническое название материала"
    )
    diameter: int | None = Field(default=None, description="Диаметр в мм (DN)")
    block: str | None = Field(
        default=None, description="Блок ВОР (None = не классифицировано)"
    )
    type_mark: str = Field(..., min_length=1, description="Тип/марка")
    name: str = Field(default="", description="Наименование")
    unit: str = Field(..., min_length=1, description="Единица измерения")
    quantity: float = Field(..., ge=0, description="Количество")
    note: str | None = Field(default=None, description="Примечание")
    source_sheet: str = Field(default="", description="Имя листа")
    room: str | None = Field(default=None, description="Помещение (С.П1.01.036 и т.п.)")


class WorkItem(BaseModel):
    """Позиция ведомости объёмов работ (ВОР).

    Формируется из одной или нескольких SpecItem в результате
    нормализации, классификации, группировки и генерации.

    Attributes:
        source_row_ids: Список row_id из СО (прослеживаемость).
        discipline: Дисциплина.
        block: Блок ВОР (например, «Арматура и КИП»).
        system: Система (например, «В1.2»).
        work_name: Сгенерированное наименование работы.
        unit: Единица измерения.
        quantity: Количество.
        work_type: Тип работы (монтаж, установка, ПНР).
        is_pnr: Флаг — это строка ПНР.
        is_complex: Флаг — это строка комплексного опробования.
    """

    source_row_ids: list[int] = Field(
        ..., min_length=1, description="Список row_id из СО"
    )
    discipline: Discipline = Field(..., description="Дисциплина")
    block: str = Field(..., min_length=1, description="Блок ВОР")
    system: str = Field(default="", description="Система")
    work_name: str = Field(..., description="Наименование работы (заполняется на 1.14)")
    unit: str = Field(..., min_length=1, description="Единица измерения")
    quantity: float = Field(..., ge=0, description="Количество")
    work_type: WorkType = Field(default=WorkType.MONTAGE, description="Тип работы")
    is_pnr: bool = Field(default=False, description="Строка ПНР")
    is_complex: bool = Field(
        default=False, description="Строка комплексного опробования"
    )
    has_insulation: bool = Field(
        default=False, description="Изоляция в составе монтажа"
    )
    insulation_length: float | None = Field(
        default=None, description="Длина изоляции трубы, м.п."
    )
    type_mark: str | None = Field(
        default=None, description="Тип/марка из SpecItem (для генерации наименования)"
    )
    name: str = Field(
        default="",
        description="Исходное наименование из СО",
    )
    material: str | None = Field(
        default=None, description="Канонический материал (из grouper)"
    )
    diameter: int | None = Field(
        default=None, description="Канонический DN в мм (из grouper)"
    )
    room: str | None = Field(default=None, description="Помещение (для санприборов)")


class ValidationError(BaseModel):
    """Ошибка валидации наименования работы.

    Attributes:
        rule_id: Идентификатор правила (например, «GEN-001»).
        severity: Уровень критичности.
        message: Текст сообщения.
        work_name: Наименование, к которому относится ошибка.
        source_row_ids: Список row_id из СО (прослеживаемость).
    """

    rule_id: str = Field(..., min_length=1, description="ID правила")
    severity: Severity = Field(..., description="Уровень критичности")
    message: str = Field(..., min_length=1, description="Текст ошибки")
    work_name: str = Field(..., min_length=1, description="Наименование")
    source_row_ids: list[int] = Field(
        default_factory=list, description="Список row_id из СО"
    )


# ============================================
# КОНЕЦ ФАЙЛА
# ============================================
