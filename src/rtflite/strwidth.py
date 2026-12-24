import importlib.resources as pkg_resources
import math
import re
from collections.abc import Mapping
from functools import cache
from typing import Literal
from unicodedata import east_asian_width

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


def split_lines(text: str) -> list[str]:
    """Split the visible text at explicit line breaks."""
    return _LINE_BREAK.sub(lambda match: match[1] or "\n", strip_rich_text(text)).split(
        "\n"
    )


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

    Args:
        text: The string to measure. Formatting added by `rich_text()` is ignored.
            For text with line breaks, the width of the longest line is returned.
        font: RTF font name or RTF font number (1-10).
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

    font_obj = _load_font(font_name)
    points = (
        max(font_obj.getlength(line) for line in split_lines(text))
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
    each line is divided at its spaces.

    Args:
        text: The text to measure.
        width: Available width in inches.
        font: RTF font name or RTF font number (1-10).
        font_size: Font size in points.
        indent: Indentation of the first line in inches.

    Returns:
        Number of lines, at least 1.
    """
    lines = split_lines(text)
    text_width = get_string_width(text, font=font, font_size=font_size) + indent
    if width <= 0 or text_width <= width:
        return len(lines)

    character_width = text_width / max(1, *(len(line) for line in lines))
    max_length = int(width / character_width)
    n_lines = 0
    for line in lines:
        if any(east_asian_width(character) in "FW" for character in line):
            # There can be a line break between any of these characters
            n_lines += math.ceil(
                (get_string_width(line, font=font, font_size=font_size) + indent)
                / width
            )
        else:
            n_lines += _count_wrapped_lines(line, max_length)
    return n_lines


def _count_wrapped_lines(text: str, max_length: int) -> int:
    """Count the lines of `strwrap(text, width = max_length)` in R, at least 1."""
    # An additional space at the end of a sentence is kept
    words = re.split(r"[ \t]", re.sub(r"[ \t]$", "", text))
    lengths = [
        len(word)
        for i, word in enumerate(words)
        if word or (i > 0 and _SENTENCE_END.search(words[i - 1]))
    ]
    n_lines = used = 0
    for length in lengths:
        if used and used + length + 1 > max_length:
            used = 0
            if not length:
                continue
        n_lines += not used
        used += length + 1
    return max(1, n_lines)
