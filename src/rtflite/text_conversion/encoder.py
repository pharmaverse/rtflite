"""
Encoding of text values for RTF documents.

Text values can contain markup: LaTeX commands, shortcuts such as `{^a}` and `>=`,
and RTF control words. Everything else is written so that it is displayed as is.
"""

import re
from collections.abc import Sequence

from ..core.constants import RTFConstants
from ..rich_text import COLOR_SPAN, match_color_reference
from .converter import TextConverter

# RTF control words that are useful in a text value. Words that define the structure
# of a document or table are not included, because rtflite writes those. The lists are
# the same as in r2rtf (R/text_encoding.R).
_CONTROL_WORDS = (
    # Characters
    "plain b i ul ulnone uld uldb ulw ulth uldash uldashd uldashdd ulwave strike "
    "striked super sub nosupersub caps scaps outl shad embo impr noproof "
    # Paragraphs
    "par pard intbl ql qr qc qj qd keep keepn hyphpar tqr tqc tqdec "
    # Breaks and special characters
    "line tab page column emdash endash emspace enspace qmspace bullet lquote rquote "
    "ldblquote rdblquote zwj zwnj ltrmark rtlmark "
    # Fields and page numbers
    "field fldinst fldrslt flddirty fldedit fldlock chpgn chdate chtime chdpl chdpa "
    "sectnum pgnhardcoding totalpage "
    # Pictures
    "pict pngblip jpegblip emfblip shppict nonshppict"
)

# RTF control words that need a number
_CONTROL_WORDS_WITH_NUMBER = (
    "u uc f fs cf cb highlight chshdng chcbpat chcfpat expnd expndtw kerning up dn "
    "charscalex lang fi li ri sb sa sl slmult tx "
    "picw pich picwgoal pichgoal picscalex picscaley"
)

# RTF control words that are switched off with the number 0, as in `\b0`
_CONTROL_WORDS_WITH_SWITCH = (
    "b i ul uld uldb ulw ulth uldash uldashd uldashdd ulwave strike striked caps scaps "
    "outl shad embo impr hyphpar"
)

# Other RTF control words that change the display of the text after them
_OTHER_FORMATS = (
    "plain ulnone super sub nosupersub f fs cf cb highlight chshdng chcbpat chcfpat "
    "expnd expndtw kerning up dn charscalex"
)

_ALLOWED_WORDS = frozenset(_CONTROL_WORDS.split())
_ALLOWED_WORDS_WITH_NUMBER = frozenset(_CONTROL_WORDS_WITH_NUMBER.split())
_SWITCHES = frozenset(_CONTROL_WORDS_WITH_SWITCH.split())
_PLACEHOLDER_WORDS = {"pgnhardcoding", "totalpage"}  # Page numbers, which are not RTF
# The other words never have a number
_WORDS_WITHOUT_NUMBER = _ALLOWED_WORDS - _SWITCHES - _PLACEHOLDER_WORDS
_FORMATS = _SWITCHES.union(_OTHER_FORMATS.split()) - {"hyphpar"}

# A space after a control word is part of it, and not displayed
_CONTROL_WORD = re.compile(r"\\([a-z]+)(?![A-Za-z])(-?[0-9]+)?( ?)")

# Escaped characters, special spaces and hyphens, and characters by code
_CONTROL_SYMBOL = re.compile(r"\\(?:[\\{}~_-]|'[0-9A-Fa-f]{2})")

_SPECIAL_CHARACTERS = re.compile(r"[\\{}^_<>\n]|[^\x00-\x7F]")

# Line ends between two words, which would be joined, because programs ignore line ends
# in RTF code. There is no word before them at the start of a group, and none after them
# at its end. The code of a picture is matched as well, because its line ends are not
# text
_LINE_END = re.compile(
    r"(\{\\pict(?![a-z])[^{}]*)"
    r"|(?<=[^ \t\r\n])(?<!(?<!\\)\{)[\r\n]*\n[\r\n]*(?=[^ \t\r\n}])"
)

# LaTeX accents are combining characters, which are displayed on the character before
# them, so `x` of `\bar{x}` must be first. The argument is one character or one command
_ACCENT = re.compile(r"(\\[A-Za-z]+)\{(?:[^\\{}^_ \t\r\n]|(?P<command>\\[A-Za-z]+))\}")
_COMBINING_CHARACTER = re.compile("[\u0300-\u036f\u20d0-\u20ff]")

# Tokens for page numbers, with the longest name first
_PAGE_TOKEN = re.compile(
    "(?:"
    + "|".join(
        re.escape(token)
        for token in sorted(RTFConstants.RTF_CHAR_MAPPING, key=len, reverse=True)
        if token.startswith("\\")
    )
    + ")(?![A-Za-z])"
)

# Placeholders for page numbers in encoded text, and the control word directly before
# them. An escaped backslash is matched as well, because the text after it is not a
# placeholder.
_PLACEHOLDER = r"\\(?:pgnhardcoding|totalpage)(?![A-Za-z])"
_PAGE_PLACEHOLDER = re.compile(
    rf"\\\\|((?!{_PLACEHOLDER})\\[a-z]+(?:-?\d+)?)?(-?{_PLACEHOLDER})"
)

# Page breaks, and the fields for the page and the number of pages. Escaped characters
# are matched as well
_PAGE_FIELD = re.compile(
    r"\\[^a-zA-Z]|\\page(?![a-zA-Z])|\\chpgn(?![a-zA-Z]) ?"
    r"|\{\\field\{\\\*\\fldinst NUMPAGES \}\}"
)

# Escaped characters, braces, and control words in encoded text
_RTF_TOKEN = re.compile(r"\\[^a-z]|[{}]|\\([a-z]+)(-?[0-9]+)?")

_converter = TextConverter()


def _encode_character(match: re.Match[str]) -> str:
    # Characters after U+FFFF have two code units
    code_units = match[0].encode("utf-16-le", "surrogatepass")
    return "".join(
        f"\\uc1\\u{int.from_bytes(code_units[i : i + 2], 'little', signed=True)}*"
        for i in range(0, len(code_units), 2)
    )


def encode_characters(rtf_text: str) -> str:
    """Encode the characters of RTF code that are not ASCII as 16-bit numbers."""
    return re.sub(r"[^\x00-\x7F]", _encode_character, rtf_text)


def _escape(text: str) -> str:
    """Escape backslashes, and characters that are not ASCII."""
    return encode_characters(text.replace("\\", "\\\\"))


_SHORTCUTS = {
    **RTFConstants.RTF_CHAR_MAPPING,
    ">=": _escape("\u2265"),
    "<=": _escape("\u2264"),
}


def encode_text(text: str, convert: bool = True) -> str:
    r"""Encode a text value for an RTF document.

    These parts of the text are markup:

    - RTF control words for characters, paragraphs, fields, and pictures, such as
      `\line` and `\fs18`, and the escaped characters `\\`, `\{`, and `\}`.
    - With `convert`, LaTeX commands such as `\alpha`, the shortcuts `^`, `_`, `>=`,
      `<=`, and line breaks, and the page numbers `\pagenumber`, `\pagefield`,
      `\pagenumber_hardcoding`, and `\totalpage`. An underscore or caret is written
      as `\_` or `\^`. Without `convert`, a line break is a space.
    - Balanced braces that start with markup, such as `{^a}`, that contain an RTF
      control word, or that follow markup, such as `x_{max}`.

    Other backslashes and braces are escaped, so `C:\data` and `{1, 2}` are displayed
    as they are. The result only has ASCII characters, and its braces are balanced.

    Args:
        text: Text value.
        convert: Whether to convert LaTeX commands and shortcuts.

    Returns:
        Text for an RTF document.
    """
    if not _SPECIAL_CHARACTERS.search(text):
        return text

    output: list[str] = []
    braces: list[tuple[int, bool]] = []  # Index in the output, and if it is a group
    is_markup = False  # Whether the last part of the text was markup
    accent = ""  # Accent for the group that starts with the next brace
    colors_end = 0  # End of the control words of `rich_text()`, such as `\cf<red>`
    position = 0

    while position < len(text):
        character = text[position]
        follows_markup, is_markup = is_markup, False

        if character == "{":
            braces.append((len(output), follows_markup))
            if span := COLOR_SPAN.match(text, position):
                colors_end = span.end()
            output.append("\\{")
            position += 1
            continue

        if character == "}":
            start, is_group = braces.pop() if braces else (0, False)
            if is_group:
                output[start] = "{"
                # The start of a group that programs ignore if they do not know it
                if output[start + 1 : start + 2] == ["\\\\*"]:
                    output[start + 1] = "\\*"
            output.append(f"{accent}}}" if is_group else "\\}")
            accent = ""
            position += 1
            continue

        starts_group = False
        follows_brace = bool(braces) and braces[-1][0] == len(output) - 1
        if convert and (match := _match_shortcut(text, position)):
            encoded, end = match
            is_markup = character in "\\^_" and text[position:end] not in ("\\_", "\\^")
            starts_group = follows_brace
            if _is_accent(text, position):
                accent, encoded = encoded, ""
        elif follows_brace and text.startswith("\\*\\", position):
            encoded, end = "\\\\*", position + 2
        elif character == "\\" and (symbol := _CONTROL_SYMBOL.match(text, position)):
            encoded, end = symbol.group(), symbol.end()
        elif character == "\\" and (
            match := _match_control_word(text, position, position < colors_end)
        ):
            encoded, end = match
            is_markup = starts_group = True
        else:
            encoded, end = _escape(character), position + 1

        if is_markup and starts_group and braces:
            braces[-1] = (braces[-1][0], True)
        output.append(encoded)
        position = end

    encoded = "".join(output)
    if convert:
        return encoded
    return _LINE_END.sub(lambda match: match[1] or " ", encoded)


def join_lines(lines: Sequence[str], start: str) -> str:
    r"""Join encoded lines with line breaks.

    The lines are in one group, so a format such as `\super` would continue in the lines
    below. A line is a group if it does not end with the formats at its start, unless a
    line below switches the format off, as in `["\\i a", "b\\i0"]`.

    Args:
        lines: Encoded lines of text.
        start: RTF code before the first line.

    Returns:
        RTF code of the lines.
    """
    *above, last = lines
    before = _get_end_format(start)
    result = []
    for i, line in enumerate(above, start=1):
        after = _get_end_format(f"{start} {line}")
        changed = {
            kind for kind in before | after if before.get(kind) != after.get(kind)
        }
        if changed and not any(
            kind in changed
            and word != after.get(kind, "")
            and word in ("", before.get(kind))
            for kind, word in _get_first_format(" ".join(lines[i:])).items()
        ):
            line = f"{{{line}}}"
        result.append(line)
    return "\\line ".join([*result, last])


def _get_format(token: re.Match[str]) -> tuple[str, str] | None:
    r"""Get the kind of a format, and its control word if it is not switched off."""
    word, number = token.groups()
    if word not in _FORMATS:
        return None
    # These words replace each other
    kind = "ul" if word.startswith("ul") else word
    kind = "super" if word in ("sub", "nosupersub") else kind
    # Not all programs switch the format off for `\super0`
    is_off = number == "0" and word not in ("f", "super", "sub")
    return kind, "" if is_off or word in ("ulnone", "nosupersub") else token[0]


def _get_end_format(rtf: str) -> dict[str, str]:
    r"""Get the control word of each kind of format at the end of RTF code.

    The formats of a group end with it. A format that is switched off, as in `\b0`, is
    left out.
    """
    groups: list[dict[str, str]] = [{}]
    for token in _RTF_TOKEN.finditer(rtf):
        if token[0] == "{":
            groups.append(groups[-1].copy())
        elif token[0] == "}":
            groups.pop()
        elif format_ := _get_format(token):
            groups[-1][format_[0]] = format_[1]
    return {kind: word for kind, word in groups[-1].items() if word}


def _get_first_format(rtf: str) -> dict[str, str]:
    r"""Get the first control word of each kind of format that is not in a group.

    It is empty if the format is switched off.
    """
    formats: dict[str, str] = {}
    depth = 0
    for token in _RTF_TOKEN.finditer(rtf):
        depth += (token[0] == "{") - (token[0] == "}")
        if depth == 0 and (format_ := _get_format(token)):
            formats.setdefault(*format_)
    return formats


def insert_page_numbers(rtf: str, page: int | str, total: int) -> str:
    r"""Replace the placeholders for page numbers in encoded text.

    Args:
        rtf: Encoded text with the placeholders `\pgnhardcoding` and `\totalpage`.
        page: Page number, or the RTF code for it.
        total: Number of pages.

    Returns:
        Encoded text with numbers.
    """
    values = {"\\pgnhardcoding": str(page), "\\totalpage": str(total)}
    if not any(placeholder in rtf for placeholder in values):
        return rtf

    def replace(match: re.Match[str]) -> str:
        word, placeholder = match.groups()
        if placeholder is None:
            return match.group()
        name = placeholder.removeprefix("-")
        value = placeholder.removesuffix(name) + values[name]
        # A number directly after a control word is a part of it, as in `\tab1`
        if word and re.match("-?[0-9]", value):
            return f"{word} {value}"
        return (word or "") + value

    return _PAGE_PLACEHOLDER.sub(replace, rtf)


def replace_page_fields(rtf: str) -> str:
    r"""Replace the fields for page numbers in a document by numbers.

    An HTML file has no pages, so LibreOffice displays numbers without a meaning for
    these fields. The page header and page footer are before the first page break, so
    they have the number of the first page.

    Args:
        rtf: RTF document.

    Returns:
        RTF document with the number of the page and the number of pages.
    """
    page = 1
    total = 1 + sum(match[0] == "\\page" for match in _PAGE_FIELD.finditer(rtf))

    def replace(match: re.Match[str]) -> str:
        nonlocal page
        if match[0] == "\\page":
            page += 1
        # The braces separate a number from a control word before it, such as `\tab`
        if match[0].startswith("\\chpgn"):
            return f"{{{page}}}"
        return f"{{{total}}}" if match[0].startswith("{") else match[0]

    return _PAGE_FIELD.sub(replace, rtf)


def _match_shortcut(text: str, position: int) -> tuple[str, int] | None:
    """Encode the LaTeX command or shortcut at a position of the text."""
    if text[position] != "\\":
        for key in (text[position], text[position : position + 2]):
            if key in _SHORTCUTS:
                return _SHORTCUTS[key], position + len(key)
        return None

    if text[position + 1 : position + 2] in ("_", "^"):
        return text[position + 1], position + 2

    if token := _PAGE_TOKEN.match(text, position):
        return _SHORTCUTS[token.group()], token.end()

    # For example `\lang1033`, where `\lang` is also the name of a symbol
    if (match := _CONTROL_WORD.match(text, position)) and _has_number(match):
        return None

    if symbol := _converter.symbol_mapper.match_command(text, position):
        return _escape(symbol[0]), symbol[1]
    return None


def _is_accent(text: str, position: int) -> bool:
    """Check if there is a LaTeX accent with its argument, such as `\\bar{x}`."""
    match = _ACCENT.match(text, position)
    if match is None:
        return False
    characters = _converter.symbol_mapper.latex_to_char
    return bool(_COMBINING_CHARACTER.match(characters.get(match[1], ""))) and (
        match["command"] is None or match["command"] in characters
    )


def _match_control_word(
    text: str, position: int, has_colors: bool
) -> tuple[str, int] | None:
    """Encode the RTF control word, or a reference to a color, at a position."""
    if has_colors and (color := match_color_reference(text, position)):
        return color

    match = _CONTROL_WORD.match(text, position)
    if match and (match[1] in _ALLOWED_WORDS or _has_number(match)):
        end = match.end()
        is_text = match[2] and match[1] in _WORDS_WITHOUT_NUMBER
        # Some programs switch the format off if the number is 0
        if match[1] in ("super", "sub") and match[2] == "0":
            is_text = text.startswith(".", match.end(2))
        # A hyphen is the start of a number for programs, also if there are no digits
        is_hyphen = end == match.end(1) and text.startswith("-", end)
        if is_text or (is_hyphen and match[1] not in _PLACEHOLDER_WORDS):
            # The number or hyphen is text. Without the space, programs read it as a
            # part of the control word
            return f"\\{match[1]} ", match.end(1)
        # The character that is displayed by programs without Unicode, as in `\u945*`
        if match[1] == "u" and not match[3] and text[end : end + 1] in ("*", "?"):
            end += 1
        return text[position:end], end
    return None


def _has_number(match: re.Match[str]) -> bool:
    """Check if a control word is allowed because it has a number."""
    return match[2] is not None and match[1] in _ALLOWED_WORDS_WITH_NUMBER
