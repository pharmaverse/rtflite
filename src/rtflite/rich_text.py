"""Inline rich text formatting for a single text value.

`rich_text()` turns markup such as `"n=50 {.strong (75%)}"` into RTF groups that
can be used anywhere rtflite accepts text. Each group only sets the properties
defined by its style, so everything else is inherited from the surrounding text.

Colors are written as references by name (`\\cf<red>`) because the index of a color
is only known once the color table of the document has been assembled. References
are replaced with indices when the text is encoded.
"""

import re
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .core.constants import RTFConstants
from .fonts_mapping import FontNumber

DEFAULT_THEME: Mapping[str, Mapping[str, Any]] = {
    ".emph": {"format": "i"},
    ".strong": {"format": "b"},
}

_TAG_NAME = r"\.[A-Za-z][\w-]*"

# Escaped characters are matched first so that `\{` and `\}` are never treated as
# braces. A brace not followed by a tag name, as in `{^a}` or `\mathbb{R}`, has no tag.
_MARKUP = re.compile(rf"\\[\\{{}}]|\{{(?:(?P<tag>{_TAG_NAME})(?P<space>\s)?)?|\}}")

_COLOR_REFERENCE = re.compile(r"\\(?P<control>cf|chcbpat|cb)<(?P<color>[a-z]+\d*)>")

_FORMAT_CONTROLS = "|".join(
    re.escape(code) for code in RTFConstants.FORMAT_CODES.values() if code
)
# Opening of a formatted group, such as `{\b ` or `{\cf<red>\super `. It has no
# capturing groups because it is embedded in the pattern for LaTeX commands.
SPAN_START = re.compile(
    rf"\{{(?:{_FORMAT_CONTROLS}|\\fs?\d+|\\chshdng0|\\(?:cf|chcbpat|cb)<[a-z]+\d*>)+ "
)
_UNESCAPED_BRACE = re.compile(r"(?<!\\)[{}]")


class RichTextStyle(BaseModel):
    """Formatting applied to the text inside a rich text tag."""

    model_config = ConfigDict(extra="forbid")

    font: FontNumber | None = Field(default=None, description="Font number (1-10)")
    font_size: float | None = Field(
        default=None, gt=0, description="Font size in points"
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

        if self.color:
            rtf.append(f"\\cf<{self.color}>")

        if self.background_color:
            # "black" resolves to index 0, which means "no fill" for a background.
            # "gray0" is the same RGB value with its own color table entry.
            color = (
                "gray0" if self.background_color == "black" else self.background_color
            )
            rtf.append(f"\\chshdng0\\chcbpat<{color}>\\cb<{color}>")

        rtf.extend(
            RTFConstants.FORMAT_CODES[fmt] for fmt in sorted(set(self.format or ""))
        )

        return "".join(rtf)


def rich_text(text: str, theme: Mapping[str, Mapping[str, Any]] | None = None) -> str:
    """Format parts of a text value with inline markup.

    Wrap text in `{.tag text}` to apply the style that `theme` defines for `.tag`.
    Tags can be nested. Braces without a tag, such as `{^a}` or `\\mathbb{R}`, are
    left unchanged. Use `\\{` and `\\}` for literal braces.

    The result can be used anywhere rtflite accepts text, including DataFrame
    cells, column headers, titles, and footnotes. Formatting not set by a style is
    inherited from the surrounding text.

    Args:
        text: Text with inline markup.
        theme: Styles by tag name. Tag names start with a dot. Each style is a
            mapping with any of the keys `font`, `font_size`, `format`, `color`,
            and `background_color`. Styles are added to the default theme, which
            defines `.emph` (italic) and `.strong` (bold), and replace default
            styles with the same name.

    Returns:
        Text with RTF formatting, to be used as text in an `RTFDocument`.

    Raises:
        ValueError: If braces are not balanced, a tag is not defined in the theme,
            or the theme is invalid.

    Examples:
        ```python
        import rtflite as rtf

        rtf.rich_text("n=50 {.strong (75%)}")

        rtf.rich_text(
            "ALT {.alert 3.2 x ULN}",
            theme={".alert": {"color": "red", "format": "b"}},
        )
        ```
    """
    controls: dict[str, str] = {}
    for tag, style in {**DEFAULT_THEME, **(theme or {})}.items():
        if not re.fullmatch(_TAG_NAME, tag):
            raise ValueError(
                f"Invalid tag name '{tag}' in theme. Tag names must start with a dot "
                "followed by a letter, for example '.strong'"
            )
        controls[tag] = RichTextStyle.model_validate(style)._as_rtf()

    depth = 0

    def replace_markup(match: re.Match[str]) -> str:
        nonlocal depth
        token = match.group()

        if token.startswith("\\"):
            return token

        if token == "}":
            depth -= 1
            if depth < 0:
                raise ValueError(f"Unmatched '}}' in rich text: {text!r}")
            return token

        depth += 1
        tag = match["tag"]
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
        return f"{{{controls[tag]} " if controls[tag] else "{"

    result = _MARKUP.sub(replace_markup, text)
    if depth > 0:
        raise ValueError(f"Unmatched '{{' in rich text: {text!r}")
    return result


def resolve_rich_text_colors(text: str) -> str:
    """Replace color references with indices into the document color table."""
    from .services.color_service import color_service

    def replace_reference(match: re.Match[str]) -> str:
        index = color_service.get_rtf_color_index(match["color"])
        return f"\\{match['control']}{index}"

    return _COLOR_REFERENCE.sub(replace_reference, text)


def find_rich_text_colors(text: str) -> set[str]:
    """Get the names of all colors referenced in text."""
    return {match["color"] for match in _COLOR_REFERENCE.finditer(text)}


def strip_rich_text(text: str) -> str:
    """Remove rich text formatting so that only visible text is measured."""
    if not SPAN_START.search(text):
        return text
    return _UNESCAPED_BRACE.sub("", SPAN_START.sub("", text))
