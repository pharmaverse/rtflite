from collections.abc import Mapping, MutableSequence, Sequence
from math import fsum

from pydantic import BaseModel, Field

from .core.constants import RTFConstants, RTFMeasurements
from .fonts_mapping import FontMapping
from .text_conversion import encode_text

# Import constants from centralized location for backwards compatibility
FORMAT_CODES = RTFConstants.FORMAT_CODES

TEXT_JUSTIFICATION_CODES = RTFConstants.TEXT_JUSTIFICATION_CODES

ROW_JUSTIFICATION_CODES = RTFConstants.ROW_JUSTIFICATION_CODES

BORDER_CODES = RTFConstants.BORDER_CODES

VERTICAL_ALIGNMENT_CODES = RTFConstants.VERTICAL_ALIGNMENT_CODES

# Names used by r2rtf
BORDER_STYLE_ALIASES = RTFConstants.BORDER_STYLE_ALIASES

VERTICAL_ALIGNMENT_ALIASES = RTFConstants.VERTICAL_ALIGNMENT_ALIASES


class Utils:
    @staticmethod
    def _font_type() -> Mapping:
        """Define font types"""
        return FontMapping.get_font_table()

    @staticmethod
    def _inch_to_twip(inch: float) -> int:
        """Convert inches to twips."""
        return RTFMeasurements.inch_to_twip(inch)

    @staticmethod
    def _col_widths(rel_widths: Sequence[float], col_width: float) -> list[float]:
        """Get the position of the right edge of each column in inches."""
        total_width = sum(rel_widths)
        cumulative_sum = 0.0
        return [
            cumulative_sum := cumulative_sum + (width * col_width / total_width)
            for width in rel_widths
        ]

    @staticmethod
    def _cell_positions(rel_widths: Sequence[float], col_width: float) -> list[float]:
        """Get the position of the right edge of each cell in inches.

        Like in r2rtf, the width of the table and the positions are rounded to twips.
        """
        table_width = Utils._inch_to_twip(col_width)
        # `fsum()` is as precise as the sums of R
        positions = [fsum(rel_widths[: i + 1]) for i in range(len(rel_widths))]
        return [
            round(table_width * position / positions[-1]) / RTFConstants.TWIPS_PER_INCH
            for position in positions
        ]

    @staticmethod
    def _get_color_index(color: str, used_colors=None) -> int:
        """Get the index of a color in the color table."""
        if not color:
            return 0  # Default color

        from .services.color_service import ColorValidationError, color_service

        try:
            # If no explicit used_colors provided, the color service
            # will uses document context
            return color_service.get_rtf_color_index(color, used_colors)
        except ColorValidationError:
            # Invalid color name - return default
            return 0


class TextContent(BaseModel):
    """Represents RTF text with formatting."""

    text: str = Field(..., description="The text content")
    font: int = Field(default=1, description="Font index")
    size: float = Field(default=9, description="Font size in points")
    format: str | None = Field(
        default=None,
        description=(
            "Text formatting codes: b=bold, i=italic, u=underline, "
            "s=strikethrough, ^=superscript, _=subscript"
        ),
    )
    color: str | None = Field(default=None, description="Text color")
    background_color: str | None = Field(default=None, description="Background color")
    justification: str = Field(
        default="l", description="Text justification (l, c, r, d, j)"
    )
    indent_first: int = Field(default=0, description="First line indent")
    indent_left: int = Field(default=0, description="Left indent")
    indent_right: int = Field(default=0, description="Right indent")
    space: float = Field(default=1, description="Line spacing")
    space_before: int = Field(
        default=RTFConstants.DEFAULT_SPACE_BEFORE, description="Space before paragraph"
    )
    space_after: int = Field(
        default=RTFConstants.DEFAULT_SPACE_AFTER, description="Space after paragraph"
    )
    convert: bool = Field(
        default=True, description="Enable LaTeX to Unicode conversion"
    )
    hyphenation: bool | None = Field(
        default=True, description="Enable hyphenation, or None to not set it"
    )

    def _get_paragraph_formatting(self) -> str:
        """Get RTF paragraph formatting codes."""
        rtf = []

        # Hyphenation
        if self.hyphenation is not None:
            rtf.append("\\hyphpar" if self.hyphenation else "\\hyphpar0")

        # Spacing
        if self.space != 1:
            line_spacing = round(self.space * RTFConstants.LINE_SPACING_FACTOR)
            rtf.append(f"\\sl{line_spacing}\\slmult1")
        rtf.append(f"\\sb{self.space_before}")
        rtf.append(f"\\sa{self.space_after}")

        # Indentation
        rtf.append(f"\\fi{self.indent_first}")
        rtf.append(f"\\li{self.indent_left}")
        rtf.append(f"\\ri{self.indent_right}")

        # Justification
        if self.justification not in TEXT_JUSTIFICATION_CODES:
            allowed = ", ".join(TEXT_JUSTIFICATION_CODES.keys())
            raise ValueError(
                "Text: Invalid justification "
                f"'{self.justification}'. Must be one of: {allowed}"
            )
        rtf.append(TEXT_JUSTIFICATION_CODES[self.justification])

        return "".join(rtf)

    def _get_text_formatting(self) -> str:
        """Get RTF text formatting codes."""
        rtf = []

        # Size (RTF uses half-points)
        rtf.append(f"\\fs{round(self.size * 2)}")

        # Font
        rtf.append(f"{{\\f{int(self.font - 1)}")

        # Format (bold, italic, etc), where the last one of sub- and superscript is used
        if self.format:
            for fmt in dict.fromkeys(self.format):
                if fmt in FORMAT_CODES:
                    rtf.append(FORMAT_CODES[fmt])
                else:
                    allowed = ", ".join(FORMAT_CODES.keys())
                    raise ValueError(
                        "Text: Invalid format character "
                        f"'{fmt}' in '{self.format}'. Must be one of: {allowed}"
                    )

        # Text is black by default, also on a background with a dark color
        color = self.color or ("black" if self.background_color else None)
        if color:
            rtf.append(f"\\cf{Utils._get_color_index(color)}")

        # Background color
        if self.background_color:
            bp_color = Utils._get_color_index(self.background_color)
            rtf.append(f"\\chshdng0\\chcbpat{bp_color}\\cb{bp_color}")

        return "".join(rtf)

    def _convert_special_chars(self) -> str:
        """Convert special characters to RTF codes."""
        return encode_text(self.text, self.convert)

    def _as_rtf(self, method: str) -> str:
        """Format source as RTF."""
        formatted_text = self._convert_special_chars()
        if method == "paragraph":
            return (
                "{\\pard"
                f"{self._get_paragraph_formatting()}"
                f"{self._get_text_formatting()} "
                f"{formatted_text}}}\\par}}"
            )
        if method == "cell":
            return (
                "\\pard"
                f"{self._get_paragraph_formatting()}"
                f"{self._get_text_formatting()} "
                f"{formatted_text}}}\\cell"
            )

        if method == "plain":
            return f"{self._get_text_formatting()} {formatted_text}}}"

        if method == "paragraph_format":
            return f"{{\\pard{self._get_paragraph_formatting()}{self.text}\\par}}"

        if method == "cell_format":
            return f"\\pard{self._get_paragraph_formatting()}{self.text}\\cell"

        raise ValueError(f"Invalid method: {method}")


class Border(BaseModel):
    """Represents a single border's style, color, and width."""

    style: str = Field(
        default="single", description="Border style (single, double, dashed, etc)"
    )
    width: int = Field(
        default=RTFConstants.DEFAULT_BORDER_WIDTH, description="Border width in twips"
    )
    color: str | None = Field(default=None, description="Border color")

    def _as_rtf(self) -> str:
        """Get RTF border style codes."""
        if self.style not in BORDER_CODES:
            raise ValueError(f"Invalid border type: {self.style}")

        rtf = f"{BORDER_CODES[self.style]}\\brdrw{self.width}"

        # Add color if specified
        if self.color is not None:
            rtf = rtf + f"\\brdrcf{Utils._get_color_index(self.color)}"

        return rtf


class Cell(BaseModel):
    """Represents a cell in an RTF table."""

    text: TextContent
    width: float = Field(..., description="Cell width")
    vertical_justification: str | None = Field(
        default="bottom", description="Vertical alignment"
    )
    border_top: Border | None = Field(default=Border(), description="Top border")
    border_right: Border | None = Field(default=Border(), description="Right border")
    border_bottom: Border | None = Field(default=Border(), description="Bottom border")
    border_left: Border | None = Field(default=Border(), description="Left border")

    def _as_rtf(self) -> str:
        """Format a single table cell in RTF."""
        # Cell Border
        rtf = []

        if self.border_left is not None:
            rtf.append("\\clbrdrl" + self.border_left._as_rtf())

        if self.border_top is not None:
            rtf.append("\\clbrdrt" + self.border_top._as_rtf())

        if self.border_right is not None:
            rtf.append("\\clbrdrr" + self.border_right._as_rtf())

        if self.border_bottom is not None:
            rtf.append("\\clbrdrb" + self.border_bottom._as_rtf())

        # Cell background
        if self.text.background_color:
            index = Utils._get_color_index(self.text.background_color)
            rtf.append(f"\\clcbpat{index}")

        # Cell vertical alignment
        if self.vertical_justification is not None:
            rtf.append(VERTICAL_ALIGNMENT_CODES[self.vertical_justification])

        # Cell width
        rtf.append(f"\\cellx{Utils._inch_to_twip(self.width)}")

        return "".join(rtf)


class Row(BaseModel):
    """Represents a row in an RTF table."""

    row_cells: Sequence[Cell] = Field(..., description="List of cells in the row")
    justification: str = Field(default="c", description="Row justification (l, c, r)")
    height: float = Field(default=0.15, description="Row height")

    def _as_rtf(self) -> MutableSequence[str]:
        """Format a row of cells in RTF.
        Returns mutable list since we are building it."""
        # Justification
        if self.justification not in ROW_JUSTIFICATION_CODES:
            allowed = ", ".join(ROW_JUSTIFICATION_CODES.keys())
            raise ValueError(
                "Row: Invalid justification "
                f"'{self.justification}'. Must be one of: {allowed}"
            )

        row_height = round(Utils._inch_to_twip(self.height) / 2)
        justification_code = ROW_JUSTIFICATION_CODES[self.justification]
        rtf = [(f"\\trowd\\trgaph{row_height}\\trleft0{justification_code}")]
        rtf.extend(cell._as_rtf() for cell in self.row_cells)
        rtf.extend(cell.text._as_rtf(method="cell") for cell in self.row_cells)
        rtf.append("\\intbl\\row\\pard")
        return rtf
