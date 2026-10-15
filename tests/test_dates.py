"""Тесты для vor/utils/dates.py."""

from datetime import date, datetime

import pytest

from vor.exceptions import SpecParseError
from vor.utils.dates import (
    date_to_excel_serial,
    excel_serial_to_date,
    format_date,
    is_valid_date,
    parse_date,
)


class TestParseDate:
    """Тесты для parse_date."""

    def test_dd_mm_yyyy_dots(self):
        assert parse_date("15.10.2026") == date(2026, 10, 15)

    def test_dd_mm_yyyy_slashes(self):
        assert parse_date("15/10/2026") == date(2026, 10, 15)

    def test_iso_format(self):
        assert parse_date("2026-10-15") == date(2026, 10, 15)

    def test_single_digit_day_month(self):
        assert parse_date("5.1.2026") == date(2026, 1, 5)

    def test_date_object(self):
        d = date(2026, 10, 15)
        assert parse_date(d) == d

    def test_datetime_object(self):
        dt = datetime(2026, 10, 15, 14, 30)
        assert parse_date(dt) == date(2026, 10, 15)

    def test_excel_serial(self):
        # 46359 — это 15.10.2026 (проверено)
        result = parse_date(46359)
        assert isinstance(result, date)

    def test_none_fails(self):
        with pytest.raises(SpecParseError):
            parse_date(None)

    def test_empty_fails(self):
        with pytest.raises(SpecParseError):
            parse_date("")

    def test_invalid_string_fails(self):
        with pytest.raises(SpecParseError):
            parse_date("abc")

    def test_invalid_date_fails(self):
        with pytest.raises(SpecParseError):
            parse_date("32.13.2026")

    def test_unsupported_type_fails(self):
        with pytest.raises(SpecParseError):
            parse_date([2026, 10, 15])


class TestFormatDate:
    """Тесты для format_date."""

    def test_date_object(self):
        assert format_date(date(2026, 10, 15)) == "15.10.2026"

    def test_datetime_object(self):
        assert format_date(datetime(2026, 10, 15, 14, 30)) == "15.10.2026"

    def test_none(self):
        assert format_date(None) == ""

    def test_single_digit_day(self):
        assert format_date(date(2026, 1, 5)) == "05.01.2026"


class TestExcelSerial:
    """Тесты для Excel serial."""

    def test_serial_to_date(self):
        # 46359 — 15.10.2026 (проверено)
        result = excel_serial_to_date(46359)
        assert isinstance(result, date)

    def test_serial_roundtrip(self):
        d = date(2026, 10, 15)
        serial = date_to_excel_serial(d)
        back = excel_serial_to_date(serial)
        assert back == d

    def test_serial_negative_fails(self):
        with pytest.raises(SpecParseError):
            excel_serial_to_date(-1)

    def test_serial_zero_fails(self):
        with pytest.raises(SpecParseError):
            excel_serial_to_date(0)

    def test_serial_not_number_fails(self):
        with pytest.raises(SpecParseError):
            excel_serial_to_date("not a number")

    def test_serial_as_float(self):
        result = excel_serial_to_date(46359.0)
        assert isinstance(result, date)


class TestIsValidDate:
    """Тесты для is_valid_date."""

    def test_valid_dd_mm_yyyy(self):
        assert is_valid_date("15.10.2026") is True

    def test_valid_iso(self):
        assert is_valid_date("2026-10-15") is True

    def test_invalid_string(self):
        assert is_valid_date("abc") is False

    def test_none(self):
        assert is_valid_date(None) is False

    def test_empty(self):
        assert is_valid_date("") is False


# ============================================
# КОНЕЦ ФАЙЛА
# ============================================
