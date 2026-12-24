"""RTF syntax generation utilities."""

import re
from collections.abc import Sequence

from ..core.constants import RTFConstants


def has_control_word(text: str, word: str) -> bool:
    """Check if RTF text has a control word, and not only its displayed name.

    Args:
        text: RTF text, where two backslashes are a displayed backslash
        word: Regular expression of the control word without the backslash
    """
    return re.search(rf"(?<!\\)(?:\\\\)*\\{word}", text) is not None


class RTFSyntaxGenerator:
    """Central RTF syntax generator for common RTF operations."""

    @staticmethod
    def generate_font_table(content: str = "") -> str:
        """Generate the RTF font table.

        Args:
            content: The RTF content of the document. Like in r2rtf, the font SimSun is
                only in the table if the content uses it.

        Returns:
            RTF font table string
        """
        from ..row import Utils

        font_types = Utils._font_type()
        fonts = [
            f"{{{code}{style}{charset}\\fprq2 {name};}}\n"
            for code, style, charset, name in zip(
                font_types["rtf_code"],
                font_types["style"],
                font_types["charset"],
                font_types["name"],
                strict=True,
            )
            if name != "SimSun"
            or (code in content and has_control_word(content, rf"{code[1:]}(?![0-9])"))
        ]
        return f"{RTFConstants.Control.FONT_TABLE_START}{''.join(fonts)}}}"

    @staticmethod
    def generate_color_table(used_colors: Sequence[str] | None = None) -> str:
        """Generate RTF color table using comprehensive 657-color support.

        Args:
            used_colors: List of color names used in the document.
                If None, includes all 657 colors.

        Returns:
            RTF color table string
        """
        from ..services.color_service import color_service

        return color_service.generate_rtf_color_table(used_colors)

    @staticmethod
    def generate_page_settings(
        width: float,
        height: float,
        margins: Sequence[float],
        orientation: str = "portrait",
    ) -> str:
        """Generate RTF page settings.

        Args:
            width: Page width in inches
            height: Page height in inches
            margins: Margins [left, right, top, bottom, header, footer] in inches
            orientation: Page orientation ('portrait' or 'landscape')

        Returns:
            RTF page settings string
        """
        from ..row import Utils

        # Convert to twips
        width_twips = int(Utils._inch_to_twip(width))
        height_twips = int(Utils._inch_to_twip(height))

        margin_twips = [int(Utils._inch_to_twip(m)) for m in margins]

        # Add landscape command if needed
        landscape_cmd = "\\landscape " if orientation == "landscape" else ""

        return (
            f"\\paperw{width_twips}\\paperh{height_twips}{landscape_cmd}\n"
            f"\\margl{margin_twips[0]}\\margr{margin_twips[1]}"
            f"\\margt{margin_twips[2]}\\margb{margin_twips[3]}"
            f"\\headery{margin_twips[4]}\\footery{margin_twips[5]}"
        )

    @staticmethod
    def generate_page_break() -> str:
        """Generate RTF page break."""
        return "\\page"
