"""Inline rich text formatting for a single text value.

`rich_text()` turns markup such as `"n=50 {.strong (75%)}"` into RTF groups that
can be used anywhere rtflite accepts text. Each group only sets the properties
defined by its style, so everything else is inherited from the surrounding text.

Colors are written as references by name (`{\\cf<red> text}`) because the index of a
color is only known once the color table of the document has been assembled. References
at the start of a group are replaced with indices when the text is encoded.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, NamedTuple, get_args, overload

import narwhals as nw
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .core.constants import RTFConstants
from .dataframe import column_to_polars
from .fonts_mapping import FontNumber

if TYPE_CHECKING:
    from narwhals.typing import IntoSeries

    Texts = Sequence[str | None] | IntoSeries

# The values are mappings. For styles with different keys, mypy infers `object`.
Theme = Mapping[str, Any]

DEFAULT_THEME: Theme = {
    ".emph": {"format": "i"},
    ".strong": {"format": "b"},
}

_TAG_NAME = r"\.[A-Za-z][\w-]*"

# Escaped characters are matched first so that `\{` and `\}` are never treated as
# braces. A brace not followed by a tag name, as in `{^a}` or `\mathbb{R}`, has no tag.
_MARKUP = re.compile(
    rf"\\[\\{{}}]|\{{(?:(?P<tag>{_TAG_NAME})(?P<space>\s)?)?|\}}", re.ASCII
)

# A space after a control word is part of it, and not displayed
_COLOR_REFERENCE = re.compile(
    r"\\(?P<control>cf|chcbpat|cb)<(?P<color>[a-z]+\d*)>(?P<space> ?)"
)

_FORMAT_CONTROLS = "|".join(
    re.escape(code) for code in RTFConstants.FORMAT_CODES.values() if code
)
# A control word without an effect, for groups with an empty style
_NO_FORMAT = r"\uc1"

# Opening of a formatted group, such as `{\b ` or `{\cf<red>\super `. There can be no
# space before a symbol, as in `{\super\dagger}`.
_SPAN_START = (
    rf"\{{(?:(?:(?:{_FORMAT_CONTROLS}|\\fs?\d+|{re.escape(_NO_FORMAT)}"
    r"|\\(?:cf|cb|chcbpat|chshdng|highlight)\d+)(?![a-zA-Z0-9])"
    r"|\\(?:cf|cb|chcbpat|chshdng|highlight)<[a-z]+\d*>) ?)+"
)
COLOR_SPAN = re.compile(_SPAN_START)
_SPAN_TOKEN = re.compile(rf"\\[\\{{}}]|(?P<span>{_SPAN_START})|[{{}}]")


class RichTextStyle(BaseModel):
    """Formatting applied to the text inside a rich text tag."""

    model_config = ConfigDict(extra="forbid")

    font: FontNumber | None = Field(default=None, description="Font number (1-11)")
    font_size: float | None = Field(
        default=None,
        ge=0.5,  # RTF stores sizes in half points
        allow_inf_nan=False,
        description="Font size in points",
    )
    format: str | None = Field(
        default=None,
        description=(
            "Text formatting codes: b=bold, i=italic, u=underline, "
            "s=strikethrough, ^=superscript, _=subscript"
        ),
    )
    color: str | None = Field(default=None, description="Text color")
    background_color: str | None = Field(default=None, description="Background color")

    @field_validator("font", mode="before")
    def validate_font(cls, v):
        # `True == 1`, so a boolean would otherwise be accepted as font number 1
        if isinstance(v, bool):
            raise ValueError("Font number must be an integer, not a boolean")
        return v

    @field_validator("font_size", mode="before")
    def validate_font_size(cls, v):
        from .attributes import check_number

        return v if v is None else check_number(v)

    @field_validator("format")
    def validate_format(cls, v):
        for fmt in v or "":
            if fmt not in RTFConstants.FORMAT_CODES:
                raise ValueError(f"Invalid text format: {fmt}")
        return v

    @field_validator("color", "background_color")
    def validate_color(cls, v):
        from .services.color_service import color_service

        if v:
            color_service.get_color_index(v)  # Raises with suggestions if invalid
        return v

    def _as_rtf(self) -> str:
        """Get the RTF control words for this style."""
        rtf = []

        if self.font is not None:
            rtf.append(f"\\f{self.font - 1}")

        if self.font_size is not None:
            rtf.append(f"\\fs{round(self.font_size * 2)}")

        # The order of the formats does not depend on the order in the style
        rtf.extend(
            code
            for name, code in RTFConstants.FORMAT_CODES.items()
            if name and name in (self.format or "")
        )

        if self.color:
            rtf.append(f"\\cf<{self.color}>")

        if color := self.background_color:
            rtf.append(f"\\chshdng0\\chcbpat<{color}>\\cb<{color}>")

        return "".join(rtf)


@overload
def rich_text(text: None, theme: Theme | None = None) -> None: ...
@overload
def rich_text(  # type: ignore[overload-overlap]
    text: str, theme: Theme | None = None
) -> str: ...
@overload
def rich_text(text: Texts, theme: Theme | None = None) -> list[str | None]: ...
def rich_text(
    text: str | Texts | None, theme: Theme | None = None
) -> str | list[str | None] | None:
    """Format parts of a text value with inline markup.

    Wrap text in `{.tag text}` to apply the style that `theme` defines for `.tag`.
    Tags can be nested. Braces without a tag, such as `{^a}` or `\\mathbb{R}`, are left
    unchanged. A text without tags is not changed at all. In a text with a tag, use
    `\\{` and `\\}` for single braces, and for braces directly after a tag, as in
    `{.emph \\{1, 2\\}}`. Without the backslashes, they are a part of the format, and
    are not displayed.

    The result can be used anywhere rtflite accepts text, including DataFrame
    cells, column headers, titles, and footnotes. Formatting not set by a style is
    inherited from the surrounding text.

    Args:
        text: Text with inline markup, or several texts, for example a list or a column
            of a data frame. None is a missing value.
        theme: Styles by tag name. Tag names start with a dot. Each style is a
            mapping with any of the keys `font`, `font_size`, `format`, `color`,
            and `background_color`. Styles are added to the default theme, which
            defines `.emph` (italic) and `.strong` (bold), and replace default
            styles with the same name.

    Returns:
        Text with RTF formatting, to be used as text in an `RTFDocument`. The result is
            a list if `text` has several values, and None for missing values.

    Raises:
        TypeError: If a value of `text` is not a string or None.
        ValueError: If a text with a tag has a brace that is not closed or not opened,
            if a tag has no text or is not defined in the theme, or if the theme is
            invalid.

    Examples:
        ```python
        import rtflite as rtf

        rtf.rich_text("n=50 {.strong (75%)}")

        rtf.rich_text(
            "ALT {.alert 3.2 x ULN}",
            theme={".alert": {"color": "red", "format": "b"}},
        )

        rtf.rich_text(["{.emph a}", "b", None])
        ```
    """
    controls: dict[str, str] = {}
    for tag, style in {**DEFAULT_THEME, **(theme or {})}.items():
        if not re.fullmatch(_TAG_NAME, tag, re.ASCII):
            raise ValueError(
                f"Invalid tag name '{tag}' in theme. Tag names must start with a dot "
                "followed by a letter, for example '.strong'"
            )
        controls[tag] = RichTextStyle.model_validate(style)._as_rtf()

    column = nw.from_native(text, series_only=True, pass_through=True)
    values = (
        column_to_polars(column).to_list() if isinstance(column, nw.Series) else text
    )
    if isinstance(values, Sequence) and not isinstance(values, (str, bytes)):
        return [_replace_tags(value, controls) for value in values]
    return _replace_tags(values, controls)


def _replace_tags(text: Any, controls: Mapping[str, str]) -> str | None:
    """Replace the tags in a text by RTF groups with the control words of the tags."""
    if text is None:
        return None
    if not isinstance(text, str):
        raise TypeError(
            "text must be a string, a list or column of strings, or None, "
            f"not {type(text).__name__}"
        )
    if not any(match["tag"] for match in _MARKUP.finditer(text)):
        return text

    open_tags: list[str | None] = []  # One entry for every brace that is open
    hint = "Write a brace that is part of the text as '\\{' or '\\}'"

    def replace_markup(match: re.Match[str]) -> str:
        token, tag = match.group(), match["tag"]
        if token == "}":
            if not open_tags:
                raise ValueError(f"Unmatched '}}' in the text {text!r}. {hint}")
            open_tags.pop()
        if not token.startswith("{"):
            return token

        open_tags.append(tag)
        if tag is None:
            return token
        if tag not in controls:
            raise ValueError(
                f"Tag '{tag}' is not defined in the theme. "
                f"Available tags: {', '.join(controls)}"
            )
        if match["space"] is None:
            raise ValueError(
                f"Tag '{tag}' must be followed by a space and the text to format"
            )
        return f"{{{controls[tag] or _NO_FORMAT} "

    result = _MARKUP.sub(replace_markup, text)
    if open_tags:
        name = f"Tag '{open_tags[-1]}'" if open_tags[-1] else "A '{'"
        raise ValueError(f"{name} has no closing brace in the text {text!r}. {hint}")
    return result


def match_color_reference(text: str, position: int) -> tuple[str, int] | None:
    """Get the control word for a reference to a color, and the end of the reference.

    Args:
        text: Text with a reference at the position, such as `\\cf<red>`.
        position: Start of the reference.

    Returns:
        The control word with the index in the color table of the document, or None if
        there is no reference with the name of a color.
    """
    from .services.color_service import color_service

    match = _COLOR_REFERENCE.match(text, position)
    if match is None or not color_service.validate_color(match["color"]):
        return None
    index = color_service.get_rtf_color_index(match["color"])
    return f"\\{match['control']}{index}{match['space']}", match.end()


def find_rich_text_colors(text: str) -> set[str]:
    """Get the names of colors referenced in the result of `rich_text()`."""
    from .services.color_service import color_service

    return {
        color
        for token in _SPAN_TOKEN.finditer(text)
        for _, color, _ in _COLOR_REFERENCE.findall(token["span"] or "")
        if color_service.validate_color(color)
    }


class TextStyle(NamedTuple):
    """Formatting that changes the width of a text."""

    font: int
    font_size: float
    bold: bool
    italic: bool


def split_rich_text(text: str, style: TextStyle) -> list[tuple[str, TextStyle]]:
    """Get the visible parts of a text and their styles.

    Args:
        text: A text with the formatting of `rich_text()`.
        style: The style of text without this formatting. A group changes the style of
            the group around it.
    """
    parts = []
    # The style of every group that is open, and if it is formatted
    groups = [(False, style)]
    start = 0
    for match in _SPAN_TOKEN.finditer(text):
        token = match.group()
        style = groups[-1][1]
        if match["span"]:
            groups.append((True, _change_style(style, token)))
        elif token == "{":
            groups.append((False, style))
            continue
        elif token != "}" or len(groups) == 1 or not groups.pop()[0]:
            continue
        parts.append((text[start : match.start()], style))
        start = match.end()
    parts.append((text[start:], groups[-1][1]))
    return [part for part in parts if part[0]]


def _change_style(style: TextStyle, span: str) -> TextStyle:
    """Add the control words at the start of a group to a style."""
    for word, number in re.findall(r"\\([a-z]+)(\d*)", span):
        if word == "b":
            style = style._replace(bold=True)
        elif word == "i":
            style = style._replace(italic=True)
        elif word == "f" and int(number) + 1 in get_args(FontNumber):
            style = style._replace(font=int(number) + 1)
        elif word == "fs":
            style = style._replace(font_size=int(number) / 2)
    return style
