"""Тесты для vor/spec_parser.py.

15 тестов + 1 дополнительный (empty type_mark).
"""

from __future__ import annotations

from pathlib import Path

import openpyxl
import pytest

from vor.exceptions import SpecParseError
from vor.models import SpecItem
from vor.references.loader import clear_cache
from vor.spec_parser import parse_spec, parse_spec_sheet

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

        with pytest.raises(SpecParseError):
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

        with pytest.raises(SpecParseError):
            parse_spec(path)

    def test_parse_empty_type_mark(self, tmp_path: Path) -> None:
        """Пустой type_mark — строка пропускается в _extract_items."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws["A1"] = "№"
        ws["B1"] = "Раздел"
        ws["C1"] = "Тип"
        ws["D1"] = "Марка"
        ws["E1"] = "Наименование"
        ws["F1"] = "Ед."
        ws["G1"] = "Кол-во"

        # Строка 1: нормальный type_mark
        ws["A2"] = 1
        ws["B2"] = "В1.2"
        ws["C2"] = "Труба"
        ws["D2"] = "⌀50"
        ws["E2"] = "Труба из нержавеющей стали"
        ws["F2"] = "м"
        ws["G2"] = 10

        # Строка 2: пустой type_mark — будет пропущена в _extract_items
        ws["A3"] = 2
        ws["B3"] = "В1.2"
        ws["C3"] = ""  # Пустой type_mark
        ws["D3"] = "⌀50"
        ws["E3"] = "Фитинг"
        ws["F3"] = "шт."
        ws["G3"] = 5

        path = tmp_path / "empty_type.xlsx"
        wb.save(path)

        items = parse_spec(path)
        # Только одна позиция — вторая строка с пустым type_mark пропущена
        assert len(items) == 1
        assert items[0].type_mark == "Труба"
        assert items[0].name == "Труба из нержавеющей стали"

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
# НОВЫЕ ТЕСТЫ: контент-базированное определение колонок
# ====================================================================


class TestContentBasedDetection:
    """Тесты нового контент-базированного определения колонок."""

    def test_detect_columns_content_based(self, tmp_path: Path) -> None:
        """СО с заголовками — колонки определяются по контенту."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Лист1"

        # Заголовок
        ws["A1"] = "№"
        ws["B1"] = "Тип"
        ws["C1"] = "Наименование"
        ws["D1"] = "Ед."
        ws["E1"] = "Кол-во"

        # Данные
        ws["A2"] = 1
        ws["B2"] = "Труба"
        ws["C2"] = "Труба из нержавеющей стали"
        ws["D2"] = "м"
        ws["E2"] = 10

        ws["A3"] = 2
        ws["B3"] = "Фитинг"
        ws["C3"] = "Фитинг соединительный"
        ws["D3"] = "шт."
        ws["E3"] = 20

        ws["A4"] = 3
        ws["B4"] = "Кран"
        ws["C4"] = "Кран шаровый"
        ws["D4"] = "шт."
        ws["E4"] = 5

        path = tmp_path / "content_based.xlsx"
        wb.save(path)
        clear_cache()

        items = parse_spec(path)

        assert len(items) == 3
        assert items[0].type_mark == "Труба"
        assert items[0].name == "Труба из нержавеющей стали"
        assert items[0].unit == "м"
        assert items[0].quantity == 10.0

    def test_detect_columns_shifted(self, tmp_path: Path) -> None:
        """Колонки сдвинуты: type_mark в A, name в B, unit в E, quantity в G."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Лист1"

        # Заголовки
        ws["A1"] = "№"
        ws["B1"] = "Тип"
        ws["C1"] = "Наименование"
        ws["D1"] = "Производитель"
        ws["E1"] = "Ед."
        ws["F1"] = "Артикул"
        ws["G1"] = "Кол-во"

        # Данные
        ws["A2"] = 1
        ws["B2"] = "Труба"
        ws["C2"] = "Труба ПВХ"
        ws["D2"] = "Производитель А"
        ws["E2"] = "м"
        ws["F2"] = "ART-001"
        ws["G2"] = 15

        ws["A3"] = 2
        ws["B3"] = "Клей"
        ws["C3"] = "Клей для ПВХ"
        ws["D3"] = "Производитель Б"
        ws["E3"] = "кг"
        ws["F3"] = "ART-002"
        ws["G3"] = 2

        ws["A4"] = 3
        ws["B4"] = "Фитинг"
        ws["C4"] = "Фитинг ПВХ"
        ws["D4"] = "Производитель А"
        ws["E4"] = "шт."
        ws["F4"] = "ART-003"
        ws["G4"] = 8

        path = tmp_path / "shifted.xlsx"
        wb.save(path)
        clear_cache()

        items = parse_spec(path)

        assert len(items) == 3
        assert items[0].unit == "м"
        assert items[1].unit == "кг"
        assert items[2].unit == "шт."
        assert items[0].quantity == 15.0
        assert items[1].quantity == 2.0

    def test_detect_columns_missing_unit(self, tmp_path: Path) -> None:
        """Нет колонки с единицами → SpecParseError."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Лист1"

        # Заголовки
        ws["A1"] = "№"
        ws["B1"] = "Тип"
        ws["C1"] = "Наименование"
        ws["D1"] = "Производитель"

        # Колонка A: номерная (1,2), B: type_mark, C: name, D: текст (не единицы)
        # Нет колонки с единицами измерения
        ws["A2"] = 1
        ws["B2"] = "Труба"
        ws["C2"] = "Труба ПВХ"
        ws["D2"] = "Производитель А"

        ws["A3"] = 2
        ws["B3"] = "Кран"
        ws["C3"] = "Кран шаровый"
        ws["D3"] = "Производитель Б"

        path = tmp_path / "no_unit.xlsx"
        wb.save(path)
        clear_cache()

        with pytest.raises(SpecParseError, match="Не найдена колонка: unit"):
            parse_spec(path)

    def test_detect_columns_missing_quantity(self, tmp_path: Path) -> None:
        """Нет числовой колонки → SpecParseError."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Лист1"

        # Заголовки
        ws["A1"] = "№"
        ws["B1"] = "Тип"
        ws["C1"] = "Наименование"
        ws["D1"] = "Ед."
        ws["E1"] = "Производитель"

        # Колонка A: номерная, B: type_mark, C: name, D: unit, E: текст
        # Нет колонки с числами (количеством)
        ws["A2"] = 1
        ws["B2"] = "Труба"
        ws["C2"] = "Труба ПВХ"
        ws["D2"] = "м"
        ws["E2"] = "Производитель А"

        ws["A3"] = 2
        ws["B3"] = "Кран"
        ws["C3"] = "Кран шаровый"
        ws["D3"] = "шт."
        ws["E3"] = "Производитель Б"

        path = tmp_path / "no_quantity.xlsx"
        wb.save(path)
        clear_cache()

        with pytest.raises(SpecParseError, match="Не найдена колонка: quantity"):
            parse_spec(path)

    def test_spec_layouts_override(self, tmp_path: Path) -> None:
        """YAML override переопределяет контент-базированное определение."""
        # Создаём spec_layouts.yaml с override
        layouts_dir = Path(__file__).parent.parent / "vor" / "references"
        layouts_file = layouts_dir / "spec_layouts.yaml"

        # Сохраняем оригинальный файл
        original = layouts_file.read_text(encoding="utf-8") if layouts_file.exists() else None

        try:
            # Записываем override напрямую
            # A=№(0), B=type_mark(1), C=name(2), D=unit(3), E=quantity(4)
            layouts_file.write_text(
                "type_mark: 1\nname: 2\nunit: 3\nquantity: 4\n",
                encoding="utf-8",
            )
            clear_cache()

            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Лист1"

            # Заголовок
            ws["A1"] = "№"
            ws["B1"] = "Тип"
            ws["C1"] = "Наименование"
            ws["D1"] = "Ед."
            ws["E1"] = "Кол-во"

            ws["A2"] = 1
            ws["B2"] = "Труба"
            ws["C2"] = "Труба ПВХ"
            ws["D2"] = "м"
            ws["E2"] = 10

            ws["A3"] = 2
            ws["B3"] = "Кран"
            ws["C3"] = "Кран шаровый"
            ws["D3"] = "шт."
            ws["E3"] = 5

            path = tmp_path / "override.xlsx"
            wb.save(path)

            items = parse_spec(path)

            assert len(items) == 2
            assert items[0].type_mark == "Труба"
            assert items[0].name == "Труба ПВХ"
            assert items[0].unit == "м"
            assert items[0].quantity == 10.0
        finally:
            # Восстанавливаем оригинальный файл
            if original is not None:
                layouts_file.write_text(original, encoding="utf-8")
            else:
                if layouts_file.exists():
                    layouts_file.unlink()
            clear_cache()

    def test_detect_columns_real_spec_structure(self, tmp_path: Path) -> None:
        """DataFrame с колонками как в реальном файле:
        A=type_mark, B=наименование, C=доп, D=производитель, E=unit, F=quantity."""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Лист1"

        # Заголовки
        ws["A1"] = "№"
        ws["B1"] = "Тип"
        ws["C1"] = "Наименование"
        ws["D1"] = "Доп.инфо"
        ws["E1"] = "Производитель"
        ws["F1"] = "Ед."
        ws["G1"] = "Кол-во"

        # Данные
        ws["A2"] = 1
        ws["B2"] = "Труба"
        ws["C2"] = "Труба из нержавеющей стали ⌀100"
        ws["D2"] = "доп.инфо"
        ws["E2"] = "Производитель А"
        ws["F2"] = "м"
        ws["G2"] = 25

        ws["A3"] = 2
        ws["B3"] = "Фитинг"
        ws["C3"] = "Фитинг сварной ⌀100"
        ws["D3"] = "доп.инфо 2"
        ws["E3"] = "Производитель Б"
        ws["F3"] = "шт."
        ws["G3"] = 12

        ws["A4"] = 3
        ws["B4"] = "Кран"
        ws["C4"] = "Кран шаровый ⌀50"
        ws["D4"] = "доп.инфо 3"
        ws["E4"] = "Производитель А"
        ws["F4"] = "шт."
        ws["G4"] = 8

        path = tmp_path / "real_spec.xlsx"
        wb.save(path)
        clear_cache()

        items = parse_spec(path)

        assert len(items) == 3
        assert items[0].type_mark == "Труба"
        assert items[0].name == "Труба из нержавеющей стали ⌀100"
        assert items[0].unit == "м"
        assert items[0].quantity == 25.0
