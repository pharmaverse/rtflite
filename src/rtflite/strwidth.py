import importlib.resources as pkg_resources
import re
from collections.abc import Mapping
from functools import cache
from itertools import groupby
from typing import Literal
from unicodedata import category, east_asian_width

from PIL import ImageFont

import rtflite.fonts

from .fonts_mapping import FontMapping, FontName, FontNumber
from .rich_text import strip_rich_text

Unit = Literal["in", "mm", "px"]

_FONT_PATHS = FontMapping.get_font_paths()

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


@cache
def _load_font(font_name: FontName) -> ImageFont.FreeTypeFont:
    font_path = pkg_resources.files(rtflite.fonts) / _FONT_PATHS[font_name]
    # The default layout engine depends on the installation of Pillow. The basic
    # engine is always available, so page breaks are the same everywhere.
    return ImageFont.truetype(
        str(font_path),
        size=_MEASURE_SIZE,
        layout_engine=ImageFont.Layout.BASIC,
    )


def _get_east_asian_width(character: str) -> str:
    """Get the East Asian width, for example "W" for wide."""
    # Python 3.11 has "F" for characters that do not exist
    return "N" if category(character) == "Cn" else east_asian_width(character)


@cache
def _get_fixed_width(character: str, font_name: FontName) -> float | None:
    """Get the width in em of a character that is not measured with the font.

    A program displays it with another font. Full-width characters, such as Chinese
    ones and emoji, have a width of 1 em in all fonts. 0.5 em is the width of
    half-width forms, and an estimate for other characters.
    """
    if character.isascii():
        return None
    # Accents that are added to a character, and characters that are not displayed
    if character > "\xff" and category(character) in ("Mn", "Me", "Cf"):
        return 0.0
    if _get_east_asian_width(character) in "FW":
        return 1.0

    # The font has no character for U+FFFF, so this is the box of a missing glyph
    font = _load_font(font_name)
    return 0.5 if font.getbbox(character) == font.getbbox("\uffff") else None


def _measure(text: str, font_name: FontName) -> float:
    """Measure characters of a font at the size `_MEASURE_SIZE`."""
    if font_name == "Courier New":
        # The metric-compatible font has 1229 instead of 1228.8
        return len(text) * 0.6 * _MEASURE_SIZE
    return _load_font(font_name).getlength(text)


def _get_line_length(line: str, font_name: FontName) -> float:
    """Measure a line of text at the size `_MEASURE_SIZE`."""
    if line.isascii():
        return _measure(line, font_name)

    length = 0.0
    for width, group in groupby(line, lambda c: _get_fixed_width(c, font_name)):
        text = "".join(group)
        if width is None:
            length += _measure(text, font_name)
        else:
            length += len(text) * width * _MEASURE_SIZE
    return length


def _decode_unicode(match: re.Match[str]) -> str:
    """Get the characters of RTF code such as `\\uc1\\u8805*`."""
    units = re.findall(r"-?\d+(?=[*?])", match.group())
    data = b"".join((int(unit) % 0x10000).to_bytes(2, "little") for unit in units)
    return data.decode("utf-16-le", errors="replace")


def split_lines(text: str) -> list[str]:
    """Split the visible text at explicit line breaks."""
    # The end of a group can also be the end of the control word for a line break
    text = _LINE_BREAK.sub(lambda match: match[1] or "\n", text)
    return strip_rich_text(_UNICODE.sub(_decode_unicode, text)).split("\n")


def get_string_width(
    text: str,
    font: FontName | FontNumber = "Times New Roman",
    font_size: float = 12,
    unit: Unit = "in",
    dpi: float = 72.0,
) -> float:
    """
    Calculate the width of a string for a given font and size.
    Uses metric-compatible fonts that match the metrics of common proprietary fonts.

    Characters with the East Asian width "wide" or "full-width", such as Chinese
    characters and emoji, have a width of 1 em, which is the font size. Other
    characters that the font does not have, such as half-width katakana, have a width
    of 0.5 em.

    Args:
        text: The string to measure. Formatting added by `rich_text()` is ignored.
            For text with line breaks, the width of the longest line is returned.
        font: RTF font name or RTF font number (1-11).
        font_size: Font size in points.
        unit: Unit to return the width in.
        dpi: Dots per inch used to convert the width to pixels.

    Returns:
        Width of the string in the specified unit.

    Raises:
        ValueError: If an unsupported font name/number or unit is provided.
    """
    # Convert font type number to name if needed
    if isinstance(font, int):
        if font not in RTF_FONT_NAMES:
            raise ValueError(f"Unsupported font number: {font}")
        font_name = RTF_FONT_NAMES[font]
    else:
        font_name = font

    if font_name not in _FONT_PATHS:
        raise ValueError(f"Unsupported font name: {font_name}")

    if unit not in ("in", "mm", "px"):
        raise ValueError(f"Unsupported unit: {unit}")

    points = (
        max(_get_line_length(line, font_name) for line in split_lines(text))
        * font_size
        / _MEASURE_SIZE
    )
    inches = points / _POINTS_PER_INCH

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
) -> int:
    """
    Estimate the number of lines of a text like r2rtf.

    Explicit line breaks start a new line. If the longest line is wider than `width`,
    the average width of its characters gives the number of characters in a line, and
    each line is divided at its spaces, and before and after East Asian characters. A
    character with the width of the font size counts as two characters.

    Args:
        text: The text to measure.
        width: Available width in inches.
        font: RTF font name or RTF font number (1-11).
        font_size: Font size in points.
        indent: Indentation of the first line in inches.

    Returns:
        Number of lines, at least 1.
    """
    lines = split_lines(text)
    text_width = get_string_width(text, font=font, font_size=font_size) + indent
    if width <= 0 or text_width / width - _TOLERANCE <= 1:
        return len(lines)

    n_lines = 0
    for line, line_width in zip(
        lines, get_line_widths(text, font, font_size, indent), strict=True
    ):
        if line_width / width - _TOLERANCE > 1:
            max_length = _get_text_length(line) / line_width * width + _TOLERANCE
            n_lines += _count_wrapped_lines(line, int(max_length))
        else:
            n_lines += 1
    return n_lines


def get_line_widths(
    text: str,
    font: FontName | FontNumber = "Times New Roman",
    font_size: float = 12,
    indent: float = 0,
) -> list[float]:
    """Estimate the width of each line of a text with line breaks like r2rtf.

    Only the longest line is measured. The average width of its characters gives the
    width of the other lines.
    """
    lengths = [_get_text_length(line) for line in split_lines(text)]
    text_width = get_string_width(text, font=font, font_size=font_size) + indent
    return [length / max(1, *lengths) * text_width for length in lengths]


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


def _count_wrapped_lines(text: str, max_length: int) -> int:
    """Count the lines of `strwrap(text, width = max_length)` in R, at least 1."""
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
        used += length + space
    return max(1, n_lines)
