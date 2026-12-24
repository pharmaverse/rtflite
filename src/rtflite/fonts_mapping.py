from collections.abc import Mapping
from typing import Literal

FontName = Literal[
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
    "SimSun",
]

FontNumber = Literal[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]


class FontMapping:
    """Centralized font mapping for RTF document generation."""

    @staticmethod
    def get_font_table() -> Mapping:
        """Get complete font table with all properties."""
        return {
            "type": list(range(1, 12)),
            "name": [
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
                "SimSun",
            ],
            "style": [
                "\\froman",
                "\\froman",
                "\\fswiss",
                "\\fswiss",
                "\\fswiss",
                "\\fswiss",
                "\\froman",
                "\\froman",
                "\\fmodern",
                "\\ftech",
                "\\fnil",
            ],
            "rtf_code": [f"\\f{i}" for i in range(11)],
            "family": [
                "Times",
                "Times",
                "ArialMT",
                "ArialMT",
                "Helvetica",
                "Calibri",
                "Georgia",
                "Cambria",
                "Courier",
                "Times",
                "SimSun",
            ],
            "charset": [
                "\\fcharset1",
                "\\fcharset161",
                "\\fcharset161",
                "\\fcharset0",
                "\\fcharset1",
                "\\fcharset1",
                "\\fcharset1",
                "\\fcharset1",
                "\\fcharset0",
                "\\fcharset2",
                "\\fcharset134",
            ],
        }

    @staticmethod
    def get_font_name_to_number_mapping() -> Mapping[FontName, int]:
        """Get mapping from font names to font numbers."""
        return {
            "Times New Roman": 1,
            "Times New Roman Greek": 2,
            "Arial Greek": 3,
            "Arial": 4,
            "Helvetica": 5,
            "Calibri": 6,
            "Georgia": 7,
            "Cambria": 8,
            "Courier New": 9,
            "Symbol": 10,
            "SimSun": 11,
        }

    @staticmethod
    def get_font_number_to_name_mapping() -> Mapping[int, FontName]:
        """Get mapping from font numbers to font names."""
        name_to_number = FontMapping.get_font_name_to_number_mapping()
        return {v: k for k, v in name_to_number.items()}

    @staticmethod
    def get_font_paths() -> Mapping[FontName, str]:
        """Get mapping from font names to font file paths."""
        return {
            "Times New Roman": "liberation/LiberationSerif-Regular.ttf",
            "Times New Roman Greek": "liberation/LiberationSerif-Regular.ttf",
            "Arial Greek": "liberation/LiberationSans-Regular.ttf",
            "Arial": "liberation/LiberationSans-Regular.ttf",
            "Helvetica": "liberation/LiberationSans-Regular.ttf",
            "Calibri": "cros/Carlito-Regular.ttf",
            "Georgia": "cros/Gelasio-Regular.ttf",
            "Cambria": "cros/Caladea-Regular.ttf",
            "Courier New": "liberation/LiberationMono-Regular.ttf",
            "Symbol": "liberation/LiberationSerif-Regular.ttf",
            "SimSun": "liberation/LiberationSerif-Regular.ttf",
        }

    @staticmethod
    def get_font_path(name: FontName, bold: bool, italic: bool) -> str:
        """Get the font file that has the width of bold or italic characters.

        Latin characters of Arial have the same width if they are italic. There are no
        files for the styles of Calibri, Georgia, Cambria, and Courier New.
        """
        path = FontMapping.get_font_paths()[name]
        styles = {
            "liberation/LiberationSans-Regular.ttf": ("Regular", "Bold"),
            "liberation/LiberationSerif-Regular.ttf": ("Italic", "BoldItalic"),
        }.get(path)
        if styles is None or not (bold or italic):
            return path
        style = styles[bold] if italic else "Bold"
        return path.replace("Regular", style)
