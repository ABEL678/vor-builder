"""Тесты для vor/utils/text.py."""

from vor.utils.text import (
    clean_text,
    is_empty,
    normalize_homoglyphs,
    remove_extra_spaces,
    strip_punctuation,
)


class TestCleanText:
    """Тесты для clean_text."""

    def test_none_returns_empty(self):
        assert clean_text(None) == ""

    def test_empty_returns_empty(self):
        assert clean_text("") == ""

    def test_strips_whitespace(self):
        assert clean_text("  Труба  ") == "Труба"

    def test_collapses_multiple_spaces(self):
        assert clean_text("Труба    нерж.") == "Труба нерж."

    def test_collapses_multiple_dots(self):
        # Множественные точки схлопываются в одну
        assert clean_text("Труба......") == "Труба."

    def test_strips_leading_punctuation(self):
        assert clean_text(", Труба") == "Труба"

    def test_strips_trailing_punctuation(self):
        # Точка сохраняется (аббревиатуры)
        assert clean_text("Труба.") == "Труба."

    def test_strips_both_edges(self):
        # Точка сохраняется, запятые по краям удаляются
        assert clean_text(",, Труба ..") == "Труба ."

    def test_normalizes_homoglyphs(self):
        # Все латинские → кириллические, цифра '6' остаётся
        assert clean_text("Tpy6a") == "Тру6а"

    def test_removes_invisible_chars(self):
        # Неразрывный пробел (U+00A0)
        assert clean_text("Труба\u00a0нерж.") == "Труба нерж."

    def test_number_as_string(self):
        assert clean_text(123) == "123"

    def test_full_cleanup(self):
        s = "  ,,, Труба   нерж......  ⌀100 ,,,  "
        assert clean_text(s) == "Труба нерж. ⌀100"


class TestNormalizeHomoglyphs:
    """Тесты для normalize_homoglyphs."""

    def test_latin_t_to_cyrillic(self):
        assert normalize_homoglyphs("T") == "Т"

    def test_latin_a_to_cyrillic(self):
        assert normalize_homoglyphs("a") == "а"

    def test_word_with_homoglyphs(self):
        # Все латинские → кириллические, цифра '6' остаётся
        assert normalize_homoglyphs("Tpy6a") == "Тру6а"

    def test_cyrillic_unchanged(self):
        assert normalize_homoglyphs("Труба") == "Труба"

    def test_digits_unchanged(self):
        assert normalize_homoglyphs("100") == "100"

    def test_symbols_unchanged(self):
        assert normalize_homoglyphs("⌀100") == "⌀100"


class TestRemoveExtraSpaces:
    """Тесты для remove_extra_spaces."""

    def test_single_spaces_unchanged(self):
        assert remove_extra_spaces("a b c") == "a b c"

    def test_multiple_spaces(self):
        assert remove_extra_spaces("a   b    c") == "a b c"

    def test_leading_trailing(self):
        assert remove_extra_spaces("   a b   ") == "a b"

    def test_tabs_and_newlines(self):
        assert remove_extra_spaces("a\t\tb\n\nc") == "a b c"


class TestStripPunctuation:
    """Тесты для strip_punctuation."""

    def test_leading_comma(self):
        assert strip_punctuation(", Труба") == "Труба"

    def test_trailing_dot(self):
        # Точка сохраняется (аббревиатуры)
        assert strip_punctuation("Труба.") == "Труба."

    def test_both_edges(self):
        assert strip_punctuation("--Труба--") == "Труба"

    def test_no_punctuation(self):
        assert strip_punctuation("Труба") == "Труба"

    def test_inner_punctuation_preserved(self):
        assert strip_punctuation("Труба, нерж.") == "Труба, нерж."


class TestIsEmpty:
    """Тесты для is_empty."""

    def test_none(self):
        assert is_empty(None) is True

    def test_empty(self):
        assert is_empty("") is True

    def test_spaces(self):
        assert is_empty("   ") is True

    def test_tabs(self):
        assert is_empty("\t\t") is True

    def test_text(self):
        assert is_empty("Труба") is False

    def test_text_with_spaces(self):
        assert is_empty("  Труба  ") is False


# ============================================
# КОНЕЦ ФАЙЛА
# ============================================
