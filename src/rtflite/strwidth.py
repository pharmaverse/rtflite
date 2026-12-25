import importlib.resources as pkg_resources
import math
import re
from collections.abc import Mapping
from functools import cache
from itertools import groupby
from numbers import Real
from typing import Literal
from unicodedata import category, east_asian_width

from PIL import ImageFont

import rtflite.fonts

from .core.constants import RTFConstants
from .fonts_mapping import FontMapping, FontName, FontNumber
from .rich_text import TextStyle, split_rich_text
from .text_conversion import replace_carriage_returns

Unit = Literal["in", "mm", "px"]

RTF_FONT_NUMBERS = FontMapping.get_font_name_to_number_mapping()
RTF_FONT_NAMES: Mapping[int, FontName] = FontMapping.get_font_number_to_name_mapping()

_POINTS_PER_INCH = 72
_MM_PER_INCH = 25.4

# Fonts are measured at a large size and scaled, so that widths are not rounded
# to whole pixels
_MEASURE_SIZE = 2048

_SENTENCE_END = re.compile(r"[.?!][)\"']?$")
# Line breaks. An escaped backslash is matched as well, because the text after it is not
# a control word.
_LINE_BREAK = re.compile(r"(\\\\)|\n|\\line(?![a-zA-Z]) ?")
# Characters in RTF code. A character after U+FFFF has two control words.
_UNICODE = re.compile(r"(?:\\uc1\\u-?\d+[*?])+")

# A text can fill a line exactly, so rounding errors are ignored
_TOLERANCE = 1e-6

# The width that is planned for the text of a cell is smaller than the width between its
# margins, because the number of characters in a line is an estimate. A word that fits
# between the margins has no line break
FREE_WIDTH = 0.05


@cache
def _load_font(path: str) -> ImageFont.FreeTypeFont:
    # The default layout engine depends on the installation of Pillow. The basic
    # engine is always available, so page breaks are the same everywhere.
    return ImageFont.truetype(
        str(pkg_resources.files(rtflite.fonts) / path),
        size=_MEASURE_SIZE,
        layout_engine=ImageFont.Layout.BASIC,
    )


def _get_east_asian_width(character: str) -> str:
    """Get the East Asian width, for example "W" for wide."""
    # Python 3.11 has "F" for characters that do not exist
    return "N" if category(character) == "Cn" else east_asian_width(character)


@cache
def _get_character_width(
    character: str, font_name: FontName, bold: bool, italic: bool
) -> float:
    """Get the width of a character in em, which is the font size.

    A program displays characters that the font does not have with another font.
    Full-width characters, such as Chinese ones and emoji, have a width of 1 em in all
    fonts, and half-width forms of 0.5 em. The width of "n" is an estimate for other
    characters, as in r2rtf.
    """
    # Characters that are not displayed, such as tabs, and accents that are added to a
    # character
    kind = category(character)
    if kind == "Cc" or (character > "\xff" and kind in ("Mn", "Me", "Cf")):
        return 0.0
    if not character.isascii():
        kind = _get_east_asian_width(character)
        if kind in "FW":
            return 1.0
        # The won sign U+20A9 also has this width, but it is in the fonts
        if kind == "H" and character > "\uff00":
            return 0.5

    font = _load_font(FontMapping.get_font_path(font_name, bold, italic))
    # The font has no character for U+FFFF, so this is the box of a missing glyph
    if not character.isascii() and font.getbbox(character) == font.getbbox("\uffff"):
        character = "n"
    if font_name == "Courier New":
        # The metric-compatible font has 1229 / 2048
        return 0.6
    width = font.getlength(character) / _MEASURE_SIZE * 1000
    # The metrics of r2rtf have whole numbers, which are cut for Arial
    is_arial = font_name in ("Arial", "Arial Greek", "Helvetica")
    return (math.floor(width) if is_arial else round(width)) / 1000


def _measure(text: str, style: TextStyle) -> float:
    """Get the width of a text in inches.

    This is the sum of the widths of the characters. Word does not use kerning by
    default.
    """
    font_name = RTF_FONT_NAMES[style.font]
    width = sum(
        _get_character_width(character, font_name, style.bold, style.italic)
        for character in text
    )
    return width * style.font_size / _POINTS_PER_INCH


def _decode_unicode(match: re.Match[str]) -> str:
    """Get the characters of RTF code such as `\\uc1\\u8805*`."""
    units = re.findall(r"-?\d+(?=[*?])", match.group())
    data = b"".join((int(unit) % 0x10000).to_bytes(2, "little") for unit in units)
    return data.decode("utf-16-le", errors="replace")


def measure_lines(
    text: str,
    font: FontName | FontNumber = "Times New Roman",
    font_size: float = 12,
    text_format: str = "",
    indent: float = 0,
) -> list[tuple[str, float]]:
    """Get the visible text and the width in inches of each line of a text.

    The arguments are the same as in `get_string_width()`. `indent` is the indentation
    of the first line in inches. A line after a line break does not have it.
    """
    font_number = font if isinstance(font, int) else RTF_FONT_NUMBERS.get(font)
    if font_number is None or font_number not in RTF_FONT_NAMES:
        kind = "number" if isinstance(font, int) else "name"
        raise ValueError(f"Unsupported font {kind}: {font}")
    for code in text_format:
        if code not in RTFConstants.FORMAT_CODES:
            raise ValueError(f"Unsupported text format: {code}")

    # The end of a group can also be the end of the control word for a line break
    text = _LINE_BREAK.sub(lambda match: match[1] or "\n", text)
    text = _UNICODE.sub(_decode_unicode, text)
    style = TextStyle(
        font_number,
        font_size,
        bold="b" in text_format,
        italic="i" in text_format,
    )
    lines = [("", float(indent))]
    for part, part_style in split_rich_text(text, style):
        for i, value in enumerate(part.split("\n")):
            line, width = ("", 0.0) if i else lines.pop()
            lines.append((line + value, width + _measure(value, part_style)))
    return lines


def get_string_width(
    text: str,
    font: FontName | FontNumber = "Times New Roman",
    font_size: float = 12,
    unit: Unit = "in",
    dpi: float = 72.0,
    text_format: str = "",
) -> float:
    """
    Calculate the width of a string for a given font and size.
    Uses metric-compatible fonts that match the metrics of common proprietary fonts.

    Characters with the East Asian width "wide" or "full-width", such as Chinese
    characters and emoji, have a width of 1 em, which is the font size, and half-width
    forms of 0.5 em. Other characters that the font does not have, such as some
    mathematical symbols, have the width of "n".

    Args:
        text: The string to measure. Formatting added by `rich_text()` is used, but
            not measured. For text with line breaks, the width of the longest line is
            returned.
        font: RTF font name or RTF font number (1-11).
        font_size: Font size in points.
        unit: Unit to return the width in.
        dpi: Dots per inch used to convert the width to pixels.
        text_format: Text format, for example `"b"` for bold text and `"i"` for italic
            text. Bold and italic text in Calibri, Georgia, and Cambria is measured as
            regular text.

    Returns:
        Width of the string in the specified unit.

    Raises:
        TypeError: If the text is not a string, or the font size is not a number.
        ValueError: If an unsupported font name/number, font size, unit, or text format
            is provided.
    """
    if not isinstance(text, str):
        raise TypeError(f"`text` must be a string, got {type(text).__name__}")
    if not isinstance(font_size, Real) or isinstance(font_size, bool):
        raise TypeError(f"`font_size` must be a number, got {type(font_size).__name__}")
    if not 0 < font_size < math.inf:
        raise ValueError(f"`font_size` must be a positive number, got {font_size}")
    if unit not in ("in", "mm", "px"):
        raise ValueError(f"Unsupported unit: {unit}")

    lines = measure_lines(replace_carriage_returns(text), font, font_size, text_format)
    inches = max(width for _, width in lines)

    if unit == "mm":
        return inches * _MM_PER_INCH
    if unit == "px":
        return inches * dpi
    return inches


def get_line_count(
    text: str,
    width: float,
    font: FontName | FontNumber = "Times New Roman",
    font_size: float = 12,
    indent: float = 0,
    text_format: str = "",
) -> int:
    """
    Estimate the number of lines of a text like r2rtf.

    Each line of a text with line breaks is counted on its own. If it is wider than
    `width`, the average width of its characters gives the number of characters that
    fit, and it is divided at its spaces, and before and after East Asian characters. A
    character with the width of the font size counts as two characters. A word is only
    divided if it is wider than `width` plus 0.05 inches.

    Args:
        text: The text to measure.
        width: Available width in inches.
        font: RTF font name or RTF font number (1-11).
        font_size: Font size in points.
        indent: Indentation of the first line in inches. A line after a line break does
            not have it.
        text_format: Text format, for example `"b"` for bold text.

    Returns:
        Number of lines, at least 1.
    """
    lines = measure_lines(text, font, font_size, text_format, indent)
    if width <= 0:
        return len(lines)

    n_lines = 0
    for line, line_width in lines:
        if line_width / width - _TOLERANCE > 1:
            density = _get_text_length(line) / line_width  # Characters per inch
            n_lines += _count_wrapped_lines(
                line,
                max_length=max(1, int(density * width + _TOLERANCE)),
                max_word_length=max(
                    1, int(density * (width + FREE_WIDTH) + _TOLERANCE)
                ),
            )
        else:
            n_lines += 1
    return n_lines


def _get_text_length(text: str) -> int:
    """Count the characters of a text. Full-width characters count as two."""
    return sum(map(_get_length, text))


def _get_length(character: str) -> int:
    return (
        1 if character.isascii() or _get_east_asian_width(character) not in "FW" else 2
    )


def _is_east_asian(character: str) -> bool:
    """Check if there can be a line break before and after a character."""
    return (
        not character.isascii()
        and _get_east_asian_width(character) in "FHW"
        and character != "\u20a9"  # The won sign is in a number
    )


def _split_word(word: str) -> list[tuple[int, int, int]]:
    """Divide a word into parts without a line break.

    Returns:
        For each part: its length, the length of the space after it, and the least free
        space at the end of a line. A line of `strwrap()` has fewer characters than its
        width, but East Asian characters can fill a line.
    """
    if word.isascii():
        return [(len(word), 1, 1)]
    parts: list[tuple[int, int]] = []
    for is_east_asian, group in groupby(word, _is_east_asian):
        lengths = [_get_length(character) for character in group]
        parts += [(n, 0) for n in lengths] if is_east_asian else [(sum(lengths), 1)]
    last = len(parts) - 1
    return [(length, int(i == last), free) for i, (length, free) in enumerate(parts)]


def _count_wrapped_lines(text: str, max_length: int, max_word_length: int) -> int:
    """Count the lines of `strwrap(text, width = max_length)` in R, at least 1.

    A word that is longer than `max_word_length` is divided, unlike in `strwrap()`.
    """
    # An additional space at the end of a sentence is kept
    words = re.split(r"[ \t]", re.sub(r"[ \t]$", "", text))
    parts = [
        part
        for i, word in enumerate(words)
        if word or (i > 0 and _SENTENCE_END.search(words[i - 1]))
        for part in _split_word(word)
    ]
    n_lines = used = 0
    for length, space, free in parts:
        if used and used + length + free > max_length:
            used = 0
            if not length:
                continue
        n_lines += not used
        if free:  # Not one East Asian character
            n_full = max(0, length - 1) // max_word_length
            n_lines += n_full
            length -= n_full * max_word_length
        used += length + space
    return max(1, n_lines)
