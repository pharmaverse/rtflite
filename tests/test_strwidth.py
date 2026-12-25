import polars as pl
import pytest
from PIL import ImageFont

import rtflite as rtf
from rtflite.fonts_mapping import FontName, FontNumber
from rtflite.pagination.core import count_text_lines
from rtflite.strwidth import (
    RTF_FONT_NAMES,
    RTF_FONT_NUMBERS,
    get_line_count,
    get_string_width,
)
from rtflite.text_conversion import convert_text, encode_text

# Test strings with known characteristics
TEST_STRINGS = {
    "empty": "",
    "single": "a",
    "mixed": "Hello, World!",
    "spaces": "  spaces  ",
    "numbers": "12345",
}

# Sample of fonts to test (both names and numbers)
TEST_FONT_NAMES: list[FontName] = [
    "Times New Roman",
    "Arial",
    "Courier New",
]

# Corresponding numbers for the test fonts
TEST_FONT_NUMBERS: list[FontNumber] = [
    1,
    4,
    9,
]


def test_basic_width_calculation():
    """Test that width increases with string length."""
    width_empty = get_string_width("")
    width_single = get_string_width("a")
    width_multiple = get_string_width("aaa")

    assert width_empty < width_single
    assert width_single < width_multiple
    assert width_multiple > width_empty


def test_different_fonts_by_name():
    """Test that different fonts give different widths using font names."""
    test_string = "Test String"
    widths = {
        font: get_string_width(test_string, font=font) for font in TEST_FONT_NAMES
    }

    # Monospace should be wider than proportional fonts
    assert widths["Courier New"] > widths["Times New Roman"]
    assert widths["Courier New"] > widths["Arial"]


def test_different_fonts_by_number():
    """Test that different fonts give different widths using font numbers."""
    test_string = "Test String"
    widths = {num: get_string_width(test_string, font=num) for num in TEST_FONT_NUMBERS}

    # Monospace (9) should be wider than proportional fonts (1 and 4)
    assert widths[9] > widths[1]  # Courier New > Times New Roman
    assert widths[9] > widths[4]  # Courier New > Arial


def test_font_sizes():
    """Test that font size affects width proportionally."""
    test_string = "Test"
    # Test with both name and number
    width_10pt_name = get_string_width(test_string, font="Arial", font_size=10)
    width_20pt_name = get_string_width(test_string, font="Arial", font_size=20)
    width_10pt_num = get_string_width(test_string, font=4, font_size=10)  # Arial
    width_20pt_num = get_string_width(test_string, font=4, font_size=20)

    # Allow for small rounding differences
    assert pytest.approx(width_20pt_name / width_10pt_name, rel=0.1) == 2.0
    assert pytest.approx(width_20pt_num / width_10pt_num, rel=0.1) == 2.0


def test_font_name_number_equivalence():
    """Test that font names and numbers give identical results."""
    test_string = "Test String"
    for font_name, font_number in RTF_FONT_NUMBERS.items():
        width_by_name = get_string_width(test_string, font=font_name)
        width_by_number = get_string_width(test_string, font=font_number)
        assert width_by_name == width_by_number


def test_invalid_inputs():
    """Test error handling for invalid inputs."""
    # Invalid font name
    with pytest.raises(ValueError):
        get_string_width("Test", font="NonexistentFont")  # type: ignore

    # Invalid font number
    with pytest.raises(ValueError):
        get_string_width("Test", font=12)  # type: ignore

    # Invalid unit
    with pytest.raises(ValueError):
        get_string_width("Test", unit="invalid")  # type: ignore


@pytest.mark.parametrize(
    "font_name",
    [
        "Times New Roman",
        "Times New Roman Greek",
        "Arial Greek",
        "Arial",
        "Helvetica",
        "Calibri",
        "Georgia",
        "Cambria",
        "Courier New",
        "Symbol",
    ],
)
def test_all_supported_font_names(font_name: FontName):
    """Test that all supported font names work without raising exceptions."""
    result = get_string_width("Test", font=font_name)
    assert isinstance(result, float)
    assert result > 0


@pytest.mark.parametrize("font_number", range(1, 11))
def test_all_supported_font_numbers(font_number: FontNumber):
    """Test that all supported font numbers work without raising exceptions."""
    result = get_string_width("Test", font=font_number)
    assert isinstance(result, float)
    assert result > 0


@pytest.mark.parametrize("test_string", TEST_STRINGS.values())
def test_various_string_types(test_string: str):
    """Test different types of strings with both font name and number."""
    # Test with font name
    width_name = get_string_width(test_string, font="Times New Roman")
    assert isinstance(width_name, float)
    # Test with font number
    width_num = get_string_width(test_string, font=1)  # Times New Roman
    assert isinstance(width_num, float)

    if test_string:
        assert width_name > 0
        assert width_num > 0
    else:
        assert width_name == 0
        assert width_num == 0


def test_rtf_font_mappings():
    """Test that RTF font mappings are complete and consistent."""
    # Check that all numbers have corresponding names
    for number in range(1, 11):
        assert number in RTF_FONT_NAMES

    # Check that all names have corresponding numbers
    for name in RTF_FONT_NAMES.values():
        assert name in RTF_FONT_NUMBERS

    # Check bidirectional mapping consistency
    for name, number in RTF_FONT_NUMBERS.items():
        assert RTF_FONT_NAMES[number] == name


def test_width_matches_r2rtf(r_snapshot):
    # ```{r, string_width}
    # text <- c("Application Site Erythema", "12.5 (3.2%)", "Upper respiratory tract")
    # for (font in c(1, 4)) {
    #   for (size in c(9, 12)) {
    #     x <- structure(
    #       text,
    #       text_font = rep(font, 3), text_font_size = rep(size, 3),
    #       text_indent_first = rep(0, 3)
    #     )
    #     width <- r2rtf:::rtf_strwidth(x)
    #     cat(sprintf("%d,%d,%s,%.2f\n", font, size, text, width), sep = "")
    #   }
    # }
    # ```
    texts = ["Application Site Erythema", "12.5 (3.2%)", "Upper respiratory tract"]
    lines = [
        f"{font},{size},{text},{width:.2f}"
        for font in (1, 4)
        for size in (9, 12)
        for text in texts
        for width in [get_string_width(text, font=font, font_size=size)]
    ]
    r_snapshot.assert_match_text("\n".join(lines), name="string_width", ext=".csv")


def test_width_of_formats_matches_r2rtf(r_snapshot):
    # ```{r, string_width_formats}
    # text <- c(
    #   "Tract AVA", "n = 5 {\\b (75%)}", "{\\f3\\fs24 large {\\i italic}} text",
    #   "{\\ul a\n{\\fs19 longer line}} b"
    # )
    # for (font in c(1, 4)) {
    #   for (format in c("", "b", "i", "bi")) {
    #     x <- structure(
    #       text,
    #       text_font = rep(font, 4), text_font_size = rep(9, 4),
    #       text_format = rep(format, 4), text_indent_first = rep(0, 4)
    #     )
    #     width <- r2rtf:::rtf_strwidth(x)
    #     cat(font, format, sprintf("%.2f", width), "\n")
    #   }
    # }
    # ```
    texts = [
        "Tract AVA",
        r"n = 5 {\b (75%)}",
        r"{\f3\fs24 large {\i italic}} text",
        "{\\ul a\n{\\fs19 longer line}} b",
    ]
    lines = []
    for font in (1, 4):
        for text_format in ("", "b", "i", "bi"):
            widths = [
                f"{get_string_width(text, font, 9, text_format=text_format):.2f}"
                for text in texts
            ]
            lines.append(f"{font} {text_format} {' '.join(widths)} ")
    r_snapshot.assert_match_text(
        "\n".join(lines), name="string_width_formats", ext=".txt"
    )


def test_width_of_characters_matches_r2rtf(r_snapshot):
    """The width of each character in 1/1000 of the font size."""
    # ```{r, character_width}
    # text <- c("a\tb", intToUtf8(c(33:126, 161:255), multiple = TRUE))
    # for (font in c(1, 3, 4, 5, 9)) {
    #   for (format in c("", "b", "i", "bi")) {
    #     x <- structure(
    #       text,
    #       text_font = rep(font, 190), text_font_size = rep(72, 190),
    #       text_format = rep(format, 190), text_indent_first = rep(0, 190)
    #     )
    #     width <- round(1000 * r2rtf:::rtf_strwidth(x))
    #     cat("font", font, format, "\n")
    #     cat(sprintf("%s %d\n", c("a tab b", 33:126, 161:255), width), sep = "")
    #   }
    # }
    # ```
    codes = [*range(33, 127), *range(161, 256)]
    texts = {"a tab b": "a\tb"} | {str(code): chr(code) for code in codes}
    lines = []
    for font in (1, 3, 4, 5, 9):
        for text_format in ("", "b", "i", "bi"):
            lines.append(f"font {font} {text_format} ")
            for name, text in texts.items():
                width = get_string_width(text, font, 72, text_format=text_format)
                lines.append(f"{name} {round(1000 * width)}")
    r_snapshot.assert_match_text("\n".join(lines), name="character_width", ext=".txt")


def test_width_does_not_depend_on_layout_engine(monkeypatch):
    """Pillow uses a different default if its raqm library is not available."""
    from rtflite import strwidth

    truetype = ImageFont.truetype
    engines = []

    def record_engine(*args, **kwargs):
        engines.append(kwargs.get("layout_engine"))
        return truetype(*args, **kwargs)

    strwidth._load_font.cache_clear()
    strwidth._get_character_width.cache_clear()
    monkeypatch.setattr(ImageFont, "truetype", record_engine)
    get_string_width("abc")
    assert engines == [ImageFont.Layout.BASIC]


def test_physical_width_does_not_depend_on_dpi():
    for unit in ("in", "mm"):
        assert get_string_width("Hello", unit=unit, dpi=96) == get_string_width(
            "Hello", unit=unit
        )
    inches = get_string_width("Hello")
    assert get_string_width("Hello", unit="mm") == pytest.approx(inches * 25.4)
    assert get_string_width("Hello", unit="px") == pytest.approx(inches * 72)
    assert get_string_width("Hello", unit="px", dpi=96) == pytest.approx(inches * 96)


@pytest.mark.parametrize("line_break", ["\n", "\\line ", "\\line"])
def test_line_breaks(line_break):
    assert get_string_width(f"longest{line_break}1") == get_string_width("longest")
    assert get_line_count(f"a{line_break}2{line_break}3", width=5) == 3


def test_carriage_returns():
    """A carriage return between two words is a line break, and others have no width."""
    assert get_string_width("longest\r1") == get_string_width("longest")
    assert get_string_width("a\r b\r") == get_string_width("a b")
    title = rtf.RTFTitle()
    assert title.calculate_lines("a\rb", available_width=5) == 2
    assert title.calculate_lines("a\r", available_width=5) == 1


def test_line_break_at_the_end_of_a_group():
    assert get_line_count(r"{\b a\line}b", width=5) == 2
    assert get_line_count(r"{\b a\\line}b", width=5) == 1


@pytest.mark.parametrize(
    "text", [r"{\super\dagger}", r"{\super \dagger}", r"{\b \super\cf2\dagger}"]
)
def test_symbol_after_a_format(text):
    """There can be no space between a control word and a LaTeX command."""
    assert get_string_width(convert_text(text)) == pytest.approx(
        get_string_width("\u2020", text_format="b" if r"\b" in text else "")
    )
    assert get_string_width(r"{\bullet a}") > get_string_width(r"{\b a}")


def test_characters_in_rtf_code():
    assert get_string_width(r"5 \uc1\u8805* 4") == get_string_width("5 \u2265 4")
    assert get_string_width(r"\uc1\u-10179*\uc1\u-8704*", font_size=72) == 1


def test_text_of_courier_new_fills_a_line():
    text = "abcd " * 23 + "abcde"
    assert get_string_width(text, 9, 9) == pytest.approx(9)
    assert get_line_count(text, width=9, font=9, font_size=9) == 1


@pytest.mark.parametrize("font", [1, 4])
def test_width_is_the_sum_of_characters(font):
    """Word does not use kerning by default."""
    text = "AVATAR To Wa"
    assert get_string_width(text, font) == pytest.approx(
        sum(get_string_width(character, font) for character in text)
    )


def test_width_of_bold_and_italic_text():
    # Units of 1/1000 em, which are the same in r2rtf
    for font, text_format, width in [
        (1, "", 444), (1, "b", 500), (1, "i", 500), (1, "bi", 500), (1, "u^", 444),
        (4, "", 556), (4, "b", 556), (4, "i", 556), (4, "bi", 556),
    ]:  # fmt: skip
        measured = get_string_width("a", font, 72, text_format=text_format)
        assert measured == pytest.approx(width / 1000, abs=1e-3)
    assert get_string_width("f", 4, 72, text_format="b") > get_string_width("f", 4, 72)
    # There are no files for other fonts
    assert get_string_width("f", 6, text_format="b") == get_string_width("f", 6)
    with pytest.raises(ValueError, match="Unsupported text format: x"):
        get_string_width("a", text_format="bx")


@pytest.mark.parametrize("font", [0, 12, 1.0, "Comic Sans"])
def test_font_that_does_not_exist(font):
    with pytest.raises(ValueError, match="Unsupported font"):
        get_string_width("a", font)


def test_line_count():
    assert get_line_count("", width=1) == 1
    assert get_line_count("a", width=1) == 1
    assert get_line_count("a " * 100, width=1) > 1
    assert get_line_count("a " * 100 + "\nb", width=1) == (
        get_line_count("a " * 100, width=1) + 1
    )


@pytest.mark.parametrize(
    ("text", "n_lines"),
    [
        # The number of lines in LibreOffice
        ("CDISCPILOT01-01-701-1001", 2),
        ("2014-01-02T11:40:00/2014-01-16T09:15:00", 3),
        ("HYPERTRIGLYCERIDAEMIA,HYPERCHOLESTEROLAEMIA", 4),
        ("A" * 40, 4),
        ("0.123456789012345678901234567890", 2),
        ("Subject CDISCPILOT01-01-701-1001 discontinued", 4),
        # LibreOffice needs one more line, because it does not divide the parts between
        # hyphens or slashes
        ("ALT/AST/BILI/ALP/GGT/CK/LDH/CREAT/BUN/GLUC", 3),
        ("t-14-3-01-ae-summary-by-system-organ-class.rtf", 3),
        # The next word is on the last line of a long word
        ("A" * 12 + " A", 2),
        ("A" * 20 + " A", 3),
        ("A " + "A" * 20, 3),
        ("A" * 10 + "\u4e2d" + "A" * 12, 4),
    ],
)
def test_words_that_are_wider_than_a_line(text, n_lines):
    assert get_line_count(text, width=1, font_size=9) == n_lines


@pytest.mark.parametrize(
    ("text", "n_lines"),
    [
        # 13 characters fit, and 14 if it is one word
        *[("a" * n, 1 + (n > 14) + (n > 28)) for n in (13, 14, 15, 28, 29)],
        *[
            (f"{'a' * 30} {'b' * n}", n_lines)
            for n, n_lines in ((9, 3), (10, 4), (14, 4))
        ],
        (f"b {'a' * 30}", 4),
    ],
)
def test_words_in_a_cell_with_margins(text, n_lines):
    """The numbers of lines are the same in r2rtf."""
    assert get_line_count(text, width=1, font="Courier New", font_size=9) == n_lines


def test_word_that_fills_a_line():
    """A line has exactly 6 characters, and rounding errors are ignored."""
    n_lines = [get_line_count("a" * n, 0.35, "Courier New", 8) for n in (6, 7, 12, 13)]
    assert n_lines == [1, 2, 2, 3]


def test_line_count_of_a_narrow_cell():
    assert get_line_count("abc", width=0.01) == 3
    assert get_line_count("\u4e2d\u6587", width=0.01) == 2
    assert get_line_count("abc d", width=0.01) == 4


def test_each_line_has_its_own_width():
    narrow, wide = "ill " * 20, "WWW " * 5
    for width in (0.7, 1, 2):
        n_lines = [get_line_count(text, width) for text in (narrow, wide)]
        assert get_line_count(f"{narrow}\n{wide}", width) == sum(n_lines)
        assert get_line_count(f"{narrow}\u4e2d\\line {wide}", width) >= sum(n_lines)


def test_indentation_of_the_first_line():
    """A line after a line break does not have the indentation of the first line."""
    line = "a" * 20
    width = get_string_width(line) + 0.1
    for text, indent, n_lines in [
        (f"{line}\n{line} b", 0, 3),
        (f"{line} b\n{line} b", -0.5, 3),
        (f"{line[:-2]} a\n{line}", 0.5, 3),
        (f"b\n{line}", 0.5, 2),
    ]:
        assert get_line_count(text, width, indent=indent) == n_lines
        title = rtf.RTFTitle(text=text, text_indent_first=indent * 1440)
        # The space in a cell and in a paragraph is 0.2 inches smaller
        assert count_text_lines(title, width + 0.2) == n_lines


class TestCharactersOfOtherFonts:
    """A program displays characters that the font does not have with another font."""

    CHINESE = "\u4e2d\u6587" * 18

    @pytest.mark.parametrize("font", range(1, 12))
    def test_width(self, font):
        # Chinese, Korean, full-width forms, emoji
        for character in ("\u4e2d", "\uac00", "\uff21", "\u3000", "\U0001f600"):
            assert get_string_width(character * 36, font, 9) == 4.5
        assert get_string_width("\uff76" * 36, font, 9) == 2.25
        # Thai, a mathematical symbol, a character that does not exist
        for character in ("\u0e01", "\u2ab0", "\ufffe"):
            assert get_string_width(character, font) == get_string_width("n", font)

    def test_width_with_characters_of_the_font(self):
        text = "Placebo \u03b1"
        width = get_string_width(text, font_size=9)
        assert get_string_width("\u03b1", font_size=9) != 9 / 72 / 2
        for value in (text + self.CHINESE, self.CHINESE + text):
            assert get_string_width(value, font_size=9) == pytest.approx(width + 4.5)

    @pytest.mark.parametrize(
        "text", [CHINESE, "\uff76" * 72], ids=["Chinese", "half-width katakana"]
    )
    def test_line_count(self, text):
        assert get_line_count(text, width=4.5, font_size=9) == 1
        assert get_line_count(text, width=2, font_size=9) == 3

    def test_characters_without_width(self):
        for text in ("a\tb", "a\x7f\x85b"):
            assert get_string_width(text, font=4) == get_string_width("ab", font=4)
            assert get_string_width(text, font=9) == get_string_width("ab", font=9)
        # Zero-width space and joiner, byte order mark, and an accent that Calibri does
        # not have
        assert get_string_width("a\u200b\u2060\ufeffb") == get_string_width("ab")
        assert get_string_width("e\u0301", font=6) == get_string_width("e", font=6)
        assert get_string_width("\u304b\u3099") == get_string_width("\u304b")

    @pytest.mark.parametrize(
        ("text", "n_lines"),
        [
            # A line has space for 13.6 characters
            ("\u4e2d" * 13, 1),
            ("\u4e2d" * 14, 2),
            ("\u4e2d" * 26, 2),
            ("\u4e2d" * 27, 3),
            # The text has line breaks at spaces, and next to Chinese characters
            ("Reimbursement of hospitalization expenses $ 100000", 3),
            ("Reimbursement of hospitalization expenses \u4e2d\u6587 100000", 3),
            ("Reimbursement\u4e2d\u6587hospitalization\u4e2d\u6587", 2),
            # The won sign is a symbol in a number
            ("a" * 20 + " \u20a9100000 " + "b" * 20, 3),
            ("a" * 20 + " \uffe6100000 " + "b" * 20, 2),
        ],
    )
    def test_line_breaks(self, text, n_lines):
        # The margins inside of a cell are not part of the width
        assert get_line_count(text, width=1.7, font_size=9) == n_lines

    def test_characters_fill_a_line(self):
        assert get_line_count("\u4e2d" * 36, width=18 * 9 / 72, font_size=9) == 2
        assert get_line_count("\u4e2d" * 37, width=18 * 9 / 72, font_size=9) == 3

    def test_page_breaks_of_latex_commands(self):
        """The name of a command is not displayed, unless `text_convert` is off."""

        def count_pages(**attributes):
            return (
                rtf.RTFDocument(
                    df=pl.DataFrame({"x": ["\\alpha \\beta \\gamma " * 6] * 39}),
                    rtf_page=rtf.RTFPage(col_width=2),
                    rtf_body=rtf.RTFBody(**attributes),
                )
                .rtf_encode()
                .count("\\page{")
                + 1
            )

        assert count_pages() == 1
        assert count_pages(text_convert=False) > 1

    def test_page_breaks(self):
        """A page has 13 rows with 3 lines."""
        output = rtf.RTFDocument(
            df=pl.DataFrame({"x": [self.CHINESE] * 27}),
            rtf_page=rtf.RTFPage(col_width=2),
        ).rtf_encode()
        rows = [
            page.count(encode_text(self.CHINESE)) for page in output.split("\\page{")
        ]
        assert rows == [13, 13, 1]
