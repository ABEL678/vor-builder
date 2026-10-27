"""Тесты для vor/spec_parser.py.

15 тестов + тесты позиционной схемы ГОСТ 21.110.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import openpyxl
import pandas as pd
import pytest
from loguru import logger

from vor.exceptions import SpecParseError
from vor.models import SpecItem
from vor.normalizer import normalize_items
from vor.spec_parser import _filter_items, parse_spec, parse_spec_meta, parse_spec_sheet

# ====================================================================
# FIXTURES
# ====================================================================


@pytest.fixture
def sample_spec(tmp_path: Path) -> Path:
    """Создать минимальный валидный xlsx с СО.

    Структура:
    A: №, B: Раздел, C: Тип, D: Марка, E: Наименование,
    F: Ед., G: Кол-во
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Лист1"

    # Заголовок
    ws["A1"] = "№"
    ws["B1"] = "Раздел"
    ws["C1"] = "Тип"
    ws["D1"] = "Марка"
    ws["E1"] = "Наименование"
    ws["F1"] = "Ед."
    ws["G1"] = "Кол-во"

    # Данные — секция В1.2
    ws["A2"] = 1
    ws["B2"] = "В1.2"
    ws["C2"] = "Труба"
    ws["D2"] = "⌀50"
    ws["E2"] = "Труба из нержавеющей стали"
    ws["F2"] = "м"
    ws["G2"] = 10.5

    ws["A3"] = 2
    ws["B3"] = "В1.2"
    ws["C3"] = "Фитинг"
    ws["D3"] = "⌀50"
    ws["E3"] = "Фитинг соединительный"
    ws["F3"] = "шт."
    ws["G3"] = 20

    # Секция В2.1
    ws["A4"] = 3
    ws["B4"] = "В2.1"
    ws["C4"] = "Кран"
    ws["D4"] = "⌀25"
    ws["E4"] = "Кран шаровый"
    ws["F4"] = "шт."
    ws["G4"] = 5

    path = tmp_path / "spec.xlsx"
    wb.save(path)
    return path


@pytest.fixture
def spec_with_merged_cells(tmp_path: Path) -> Path:
    """Создать xlsx с объединёнными ячейками (section)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Лист1"

    # Заголовок
    ws["A1"] = "№"
    ws["B1"] = "Раздел"
    ws["C1"] = "Тип"
    ws["D1"] = "Марка"
    ws["E1"] = "Наименование"
    ws["F1"] = "Ед."
    ws["G1"] = "Кол-во"

    # Объединённая ячейка раздела (В1.2 на 3 строки)
    ws.merge_cells("B2:B4")
    ws["B2"] = "В1.2"

    ws["A2"] = 1
    ws["C2"] = "Труба"
    ws["D2"] = "⌀50"
    ws["E2"] = "Труба ПВХ"
    ws["F2"] = "м"
    ws["G2"] = 15

    ws["A3"] = 2
    ws["C3"] = "Клей"
    ws["D3"] = "—"
    ws["E3"] = "Клей для ПВХ"
    ws["F3"] = "кг"
    ws["G3"] = 2

    ws["A4"] = 3
    ws["C4"] = "Фитинг"
    ws["D4"] = "⌀50"
    ws["E4"] = "Фитинг ПВХ"
    ws["F4"] = "шт."
    ws["G4"] = 8

    path = tmp_path / "spec_merged.xlsx"
    wb.save(path)
    return path


@pytest.fixture
def spec_with_formulas(tmp_path: Path) -> Path:
    """Создать xlsx с числом в колонке количества."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Лист1"

    ws["A1"] = "№"
    ws["B1"] = "Раздел"
    ws["C1"] = "Тип"
    ws["D1"] = "Марка"
    ws["E1"] = "Наименование"
    ws["F1"] = "Ед."
    ws["G1"] = "Кол-во"

    ws["A2"] = 1
    ws["B2"] = "В1.2"
    ws["C2"] = "Труба"
    ws["D2"] = "⌀50"
    ws["E2"] = "Труба"
    ws["F2"] = "м"
    # Число вместо формулы
    ws["G2"] = 15

    path = tmp_path / "spec_formula.xlsx"
    wb.save(path)
    return path


@pytest.fixture
def spec_with_sections(tmp_path: Path) -> Path:
    """Создать xlsx с секциями (паттерн В1, В2)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Лист1"

    ws["A1"] = "№"
    ws["B1"] = "Раздел"
    ws["C1"] = "Тип"
    ws["D1"] = "Марка"
    ws["E1"] = "Наименование"
    ws["F1"] = "Ед."
    ws["G1"] = "Кол-во"

    # Секция В1
    ws["A2"] = 1
    ws["B2"] = "В1"
    ws["C2"] = "Труба"
    ws["D2"] = "⌀50"
    ws["E2"] = "Труба"
    ws["F2"] = "м"
    ws["G2"] = 10

    # Секция В2
    ws["A3"] = 2
    ws["B3"] = "В2"
    ws["C3"] = "Кран"
    ws["D3"] = "⌀25"
    ws["E3"] = "Кран"
    ws["F3"] = "шт."
    ws["G3"] = 3

    path = tmp_path / "spec_sections.xlsx"
    wb.save(path)
    return path


@pytest.fixture
def spec_with_total(tmp_path: Path) -> Path:
    """Создать xlsx со строкой «Итого»."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Лист1"

    ws["A1"] = "№"
    ws["B1"] = "Раздел"
    ws["C1"] = "Тип"
    ws["D1"] = "Марка"
    ws["E1"] = "Наименование"
    ws["F1"] = "Ед."
    ws["G1"] = "Кол-во"

    ws["A2"] = 1
    ws["B2"] = "В1.2"
    ws["C2"] = "Труба"
    ws["D2"] = "⌀50"
    ws["E2"] = "Труба"
    ws["F2"] = "м"
    ws["G2"] = 10

    ws["A3"] = 2
    ws["B3"] = ""
    ws["C3"] = ""
    ws["D3"] = ""
    ws["E3"] = "Итого"
    ws["F3"] = ""
    ws["G3"] = ""

    path = tmp_path / "spec_total.xlsx"
    wb.save(path)
    return path


# ====================================================================
# ТЕСТЫ
# ====================================================================


class TestParseSpec:
    """Тесты публичной функции parse_spec."""

    def test_parse_valid_file(self, sample_spec: Path) -> None:
        """Валидный файл → list[SpecItem] с правильными полями."""
        items = parse_spec(sample_spec)

        assert len(items) == 3
        assert isinstance(items[0], SpecItem)

        # Первая позиция
        assert items[0].row_id == 1
        assert items[0].section == "В1.2"
        assert items[0].type_mark == "Труба"
        assert items[0].name == "Труба из нержавеющей стали"
        assert items[0].unit == "м"
        assert items[0].quantity == 10.5
        assert items[0].source_sheet == "spec.xlsx"

        # Вторая позиция
        assert items[1].row_id == 2
        assert items[1].type_mark == "Фитинг"

        # Третья позиция (другая секция)
        assert items[2].row_id == 3
        assert items[2].section == "В2.1"

    def test_parse_empty_file(self, tmp_path: Path) -> None:
        """Пустой файл → SpecParseError."""
        wb = openpyxl.Workbook()
        path = tmp_path / "empty.xlsx"
        wb.save(path)

        with pytest.raises(SpecParseError):
            parse_spec(path)

    def test_parse_no_header(self, tmp_path: Path) -> None:
        """Файл без заголовков → SpecParseError."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws["A1"] = "foo"
        ws["B1"] = "bar"
        ws["C1"] = "baz"
        path = tmp_path / "no_header.xlsx"
        wb.save(path)

        with pytest.raises(SpecParseError, match="Не распознана структура"):
            parse_spec(path)

    def test_parse_missing_type_mark(self, tmp_path: Path) -> None:
        """Файл без колонки C (тип/марка) → SpecParseError."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws["A1"] = "№"
        ws["B1"] = "Наименование"
        ws["C1"] = "Кол-во"
        ws["A2"] = 1
        ws["B2"] = "Труба"
        ws["C2"] = 10
        path = tmp_path / "no_type.xlsx"
        wb.save(path)

        with pytest.raises(SpecParseError, match="Не распознана структура"):
            parse_spec(path)

    def test_parse_empty_type_mark(self, tmp_path: Path) -> None:
        """Пустой type_mark → позиция сохраняется, type_mark = name."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws["A1"] = "№"
        ws["B1"] = "Раздел"
        ws["C1"] = "Тип"
        ws["D1"] = "Марка"
        ws["E1"] = "Наименование"
        ws["F1"] = "Ед."
        ws["G1"] = "Кол-во"

        ws["A2"] = 1
        ws["B2"] = "В1.2"
        ws["C2"] = ""  # Пустой type_mark
        ws["D2"] = "⌀50"
        ws["E2"] = "Труба"
        ws["F2"] = "м"
        ws["G2"] = 10

        path = tmp_path / "empty_type.xlsx"
        wb.save(path)

        items = parse_spec(path)

        assert len(items) == 1
        assert items[0].name == "Труба"
        assert items[0].type_mark == "Труба"

    def test_parse_nonexistent_file(self, tmp_path: Path) -> None:
        """Файл не найден → FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            parse_spec(tmp_path / "nonexistent.xlsx")

    def test_parse_not_xlsx(self, tmp_path: Path) -> None:
        """Не xlsx файл → SpecParseError."""
        path = tmp_path / "file.txt"
        path.write_text("hello")

        with pytest.raises(SpecParseError, match="Формат файла не поддерживается"):
            parse_spec(path)


class TestParseSpecSheet:
    """Тесты parse_spec_sheet."""

    def test_parse_specific_sheet(self, sample_spec: Path) -> None:
        """Чтение конкретного листа по имени."""
        items = parse_spec_sheet(sample_spec, sheet_name="Лист1")
        assert len(items) == 3

    def test_parse_specific_sheet_by_index(self, sample_spec: Path) -> None:
        """Чтение конкретного листа по индексу."""
        items = parse_spec_sheet(sample_spec, sheet_name=0)
        assert len(items) == 3

    def test_parse_nonexistent_sheet(self, sample_spec: Path) -> None:
        """Лист не найден → SpecParseError."""
        with pytest.raises(SpecParseError, match="не найден"):
            parse_spec_sheet(sample_spec, sheet_name="НеСуществует")


class TestMergedCells:
    """Тесты объединённых ячеек (секции)."""

    def test_parse_merged_cells(self, spec_with_merged_cells: Path) -> None:
        """Объединённые ячейки секций → fallback из колонки B работает."""
        items = parse_spec(spec_with_merged_cells)

        assert len(items) == 3
        # Все три позиции в одной секции (из колонки B)
        for item in items:
            assert item.section == "В1.2"


class TestFormulas:
    """Тесты чисел в колонке количества."""

    def test_parse_formulas(self, spec_with_formulas: Path) -> None:
        """Числа в quantity → корректный float."""
        items = parse_spec(spec_with_formulas)

        assert len(items) == 1
        assert items[0].quantity == 15.0


class TestSections:
    """Тесты секций."""

    def test_parse_sections(self, spec_with_sections: Path) -> None:
        """Строки-разделы → correct section assignment."""
        items = parse_spec(spec_with_sections)

        assert len(items) == 2
        assert items[0].section == "В1"
        assert items[1].section == "В2"


class TestFiltering:
    """Тесты отсевa мусора."""

    def test_parse_filter_total(self, spec_with_total: Path) -> None:
        """Строки «Итого» → отсеяны."""
        items = parse_spec(spec_with_total)

        assert len(items) == 1
        assert items[0].name != "Итого"

    def test_parse_filter_empty_rows(self, sample_spec: Path) -> None:
        """Пустые строки → отсеяны."""
        items = parse_spec(sample_spec)

        # Все items должны иметь непустые row_id
        for item in items:
            assert item.row_id > 0

    def test_filter_items_pe_xa(self) -> None:
        """«сшитого» не содержит слова «итого» → строка не отбрасывается."""
        df = pd.DataFrame(
            [
                {
                    "row_id": 1,
                    "section": "В1.1",
                    "code": "",
                    "type_mark": "PE-Xa",
                    "name": (
                        "Труба белая PE-Xa без покрытия из сшитого "
                        "полиэтилена однослойная ⌀16"
                    ),
                    "unit": "м",
                    "quantity": "276.9",
                    "note": "",
                }
            ]
        )

        result = _filter_items(df)

        assert len(result) == 1
        assert result.iloc[0]["name"].startswith("Труба белая PE-Xa")

    def test_filter_items_itogo(self) -> None:
        """«Итого по разделу» (целое слово) → строка отбрасывается."""
        df = pd.DataFrame(
            [
                {
                    "row_id": 1,
                    "section": "",
                    "code": "",
                    "type_mark": "Итого",
                    "name": "Итого по разделу",
                    "unit": "м",
                    "quantity": "10",
                    "note": "",
                }
            ]
        )

        result = _filter_items(df)

        assert result.empty


class TestRowId:
    """Тесты row_id."""

    def test_parse_row_id(self, sample_spec: Path) -> None:
        """row_id соответствует номеру строки в Excel (1-based)."""
        items = parse_spec(sample_spec)

        assert items[0].row_id == 1
        assert items[1].row_id == 2
        assert items[2].row_id == 3

    def test_parse_row_id_is_int(self, sample_spec: Path) -> None:
        """row_id — целое число."""
        items = parse_spec(sample_spec)

        for item in items:
            assert isinstance(item.row_id, int)


class TestCodeNotExtracted:
    """Тест что колонка D (код) не извлекается."""

    def test_code_is_empty(self, sample_spec: Path) -> None:
        """Поле code в SpecItem должно быть пустой строкой."""
        items = parse_spec(sample_spec)

        for item in items:
            assert item.code == ""


# ====================================================================
# ПОЗИЦИОННАЯ СХЕМА ГОСТ 21.110
# ====================================================================


def _write_gost_sheet(
    path: Path,
    rows: list[list[object]],
) -> Path:
    """Записать лист с шапкой «1»..«9» и переданными строками."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Лист1"
    for col, value in enumerate(range(1, 10), start=1):
        ws.cell(row=1, column=col, value=value)
    for row_idx, row in enumerate(rows, start=2):
        for col_idx, value in enumerate(row, start=1):
            if value != "":
                ws.cell(row=row_idx, column=col_idx, value=value)
    wb.save(path)
    return path


@pytest.fixture
def positional_gost_spec(tmp_path: Path) -> Path:
    """Позиционная схема ГОСТ 21.110 с разделами в A."""
    rows = [
        ["В1 - Водопровод", "", "", "", "", "", "", "", ""],
        ["Оборудование", "", "", "", "", "", "", "", ""],
        [
            "",
            "Установка повышения давления",
            "Hydro-ME 5 CRVE 20-7",
            "",
            "Vandjord",
            "шт.",
            1,
            1080,
            "",
        ],
        [
            "",
            "Фланец стальной плоский DN125",
            "ГОСТ 33259-2015",
            "",
            "",
            "шт.",
            2,
            5.4,
            "",
        ],
    ]
    return _write_gost_sheet(tmp_path / "gost_positional.xlsx", rows)


@pytest.fixture
def positional_invalid_unit(tmp_path: Path) -> Path:
    """Позиционная схема: одна позиция с пустой единицей."""
    rows = [
        ["В1 - Водопровод", "", "", "", "", "", "", "", ""],
        ["", "Труба стальная", "Сталь", "", "", "м", 5, "", ""],
        ["", "Фланец стальной", "ГОСТ 33259-2015", "", "", "", 2, "", ""],
        ["", "Позиция резервная 1", "Марка 1", "", "", "шт.", 0, "", ""],
        ["", "Позиция резервная 2", "Марка 2", "", "", "шт.", 0, "", ""],
        ["", "Позиция резервная 3", "Марка 3", "", "", "шт.", 0, "", ""],
        ["", "Позиция резервная 4", "Марка 4", "", "", "шт.", 0, "", ""],
    ]
    return _write_gost_sheet(tmp_path / "gost_invalid_unit.xlsx", rows)


@pytest.fixture
def positional_empty_type(tmp_path: Path) -> Path:
    """Позиционная схема: одна позиция с пустым типом/маркой."""
    rows = [
        ["В1 - Водопровод", "", "", "", "", "", "", "", ""],
        ["", "Труба стальная", "Сталь", "", "", "шт.", 1, "", ""],
        ["", "Кран шаровый", "", "", "", "шт.", 3, "", ""],
        ["", "Позиция резервная 1", "Марка 1", "", "", "шт.", 0, "", ""],
        ["", "Позиция резервная 2", "Марка 2", "", "", "шт.", 0, "", ""],
        ["", "Позиция резервная 3", "Марка 3", "", "", "шт.", 0, "", ""],
        ["", "Позиция резервная 4", "Марка 4", "", "", "шт.", 0, "", ""],
    ]
    return _write_gost_sheet(tmp_path / "gost_empty_type.xlsx", rows)


@pytest.fixture
def positional_no_sections(tmp_path: Path) -> Path:
    """Позиционная схема: разделы в A, позиции в B."""
    rows = [
        ["В1 - Водопровод", "", "", "", "", "", "", "", ""],
        ["", "Труба стальная", "Сталь", "", "", "м", 3, "", ""],
        ["В2 - Пожаротушение", "", "", "", "", "", "", "", ""],
        ["", "Кран шаровый", "Латунь", "", "", "шт.", 1, "", ""],
    ]
    return _write_gost_sheet(tmp_path / "gost_sections.xlsx", rows)


class TestPositionalScheme:
    """Тесты позиционной схемы ГОСТ 21.110."""

    def test_parse_positional_gost_scheme(self, positional_gost_spec: Path) -> None:
        """Позиционная схема распознаётся, поля извлекаются верно."""
        items = parse_spec(positional_gost_spec)

        assert len(items) == 2
        assert items[0].name == "Установка повышения давления"
        assert items[0].type_mark == "Hydro-ME 5 CRVE 20-7"
        assert items[0].unit == "шт."
        assert items[0].quantity == 1.0
        assert items[0].section == "В1 - Водопровод"
        assert items[1].name == "Фланец стальной плоский DN125"
        assert items[1].quantity == 2.0

    def test_parse_positional_skips_invalid(
        self, positional_invalid_unit: Path
    ) -> None:
        """Позиция с пустой единицей пропускается."""
        items = parse_spec(positional_invalid_unit)

        assert len(items) == 1
        assert items[0].quantity == 5.0
        assert items[0].unit == "м"

    def test_parse_positional_empty_type_mark(
        self, positional_empty_type: Path
    ) -> None:
        """Позиция с пустым type_mark не пропускается: type_mark = name."""
        items = parse_spec(positional_empty_type)

        assert len(items) == 2
        assert items[0].type_mark == "Сталь"
        assert items[1].name == "Кран шаровый"
        assert items[1].type_mark == "Кран шаровый"

    def test_parse_positional_no_sections(self, positional_no_sections: Path) -> None:
        """Строки-разделы из A не попадают в позиции."""
        items = parse_spec(positional_no_sections)

        assert len(items) == 2
        names = [item.name for item in items]
        assert names == ["Труба стальная", "Кран шаровый"]
        assert items[0].section == "В1 - Водопровод"
        assert items[1].section == "В2 - Пожаротушение"


# ====================================================================
# КАТЕГОРИЯ СО (2.11v)
# ====================================================================


class TestCategory:
    """category — раздел СО, не система."""

    REAL_SPEC = Path("data/input/АТ-РД-ВК-С-00-СО12.xlsx")

    def test_parse_real_spec_category(self) -> None:
        """Реальная СО: category заполнена и соответствует разделу."""
        if not self.REAL_SPEC.exists():
            pytest.skip("Реальная СО не найдена")

        items = parse_spec(self.REAL_SPEC)
        assert items

        filled = [item for item in items if item.category]
        assert len(filled) / len(items) >= 0.95

        allowed = {
            "Оборудование",
            "Арматура и КИП",
            "Трубопроводы",
            "Тепловая изоляция трубопроводов",
            "Санитарные приборы",
        }
        assert {item.category for item in items} <= allowed

        equipment_flange = next(
            item
            for item in items
            if item.name.startswith("Фланец стальной плоский приварной DN125 PN10")
        )
        assert equipment_flange.category == "Оборудование"

        valve_flange = next(
            item
            for item in items
            if item.name.startswith(
                "Фланец стальной плоский приварной тип 01 PN10 DN150"
            )
        )
        assert valve_flange.category == "Арматура и КИП"

        normalized = normalize_items(items)
        assert [it.category for it in normalized] == [it.category for it in items]


# ====================================================================
# МЕТАДАННЫЕ ШАПКИ СО (2.12-fix)
# ====================================================================


class TestSpecMeta:
    """Шифр, ревизия и дата из шапки СО."""

    REAL_SPEC = Path("data/input/АТ-РД-ВК-С-00-СО12.xlsx")

    def test_parse_spec_meta_real(self) -> None:
        """Реальная СО: шифр, ревизия, дата."""
        if not self.REAL_SPEC.exists():
            pytest.skip("Реальная СО не найдена")

        meta = parse_spec_meta(self.REAL_SPEC)
        assert meta == {
            "spec_code": "АТ-РД-ВК-С-00-СО12",
            "revision": "РЕВ. 01",
            "date": "2026-10-07",
        }

    def test_parse_spec_meta_from_header(self, tmp_path: Path) -> None:
        """Значения берутся из шапки (справа от подписи)."""
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet["A1"] = "Наименование основного комплекта рабочих чертежей"
        sheet["B1"] = "АТ-РД-ВК-С-00-СО99"
        sheet["A2"] = "№ ревизии"
        sheet["B2"] = "РЕВ. 03"
        sheet["A3"] = "Дата"
        sheet["B3"] = datetime(2026, 5, 15)
        path = tmp_path / "meta.xlsx"
        workbook.save(path)

        meta = parse_spec_meta(path)
        assert meta == {
            "spec_code": "АТ-РД-ВК-С-00-СО99",
            "revision": "РЕВ. 03",
            "date": "2026-05-15",
        }

    def test_parse_spec_meta_fallback_warns(self, tmp_path: Path) -> None:
        """Без шапки — fallback с предупреждением про --revision/--date."""
        messages: list[str] = []
        handler_id = logger.add(lambda m: messages.append(str(m)), level="WARNING")
        try:
            workbook = openpyxl.Workbook()
            workbook.active["A1"] = "Спецификация без шапки"
            path = tmp_path / "no_meta.xlsx"
            workbook.save(path)

            meta = parse_spec_meta(path)
        finally:
            logger.remove(handler_id)

        assert meta["spec_code"] == "no_meta"
        assert meta["revision"] == "РЕВ. 01"
        assert any("--revision" in message for message in messages)
        assert any("--date" in message for message in messages)

    def test_parse_spec_meta_from_etalon_layout(self, tmp_path: Path) -> None:
        """Подпись над значением (как в эталоне ВОР)."""
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet["C1"] = "Наименование основного комплекта рабочих чертежей"
        sheet["D1"] = "№ ревизии"
        sheet["E1"] = "Дата"
        sheet["C2"] = "АТ-РД-ВК-С-00-СО77"
        sheet["D2"] = "РЕВ. 05"
        sheet["E2"] = datetime(2026, 7, 1)
        path = tmp_path / "meta_etalon.xlsx"
        workbook.save(path)

        meta = parse_spec_meta(path)
        assert meta == {
            "spec_code": "АТ-РД-ВК-С-00-СО77",
            "revision": "РЕВ. 05",
            "date": "2026-07-01",
        }
