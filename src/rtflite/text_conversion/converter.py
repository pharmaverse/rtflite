"""
Text conversion engine for LaTeX to Unicode conversion.

This module implements the core conversion logic that processes text containing
LaTeX commands and converts them to Unicode characters. It focuses on
readability and maintainability rather than performance.
"""

import re
from collections.abc import Iterator

from .symbols import LATEX_COMMAND, LaTeXSymbolMapper

# These do not start a command: an escaped backslash, and `\lang1033`, which is an RTF
# control word, although `\lang` is the name of a symbol
_LATEX_PATTERN = re.compile(rf"\\[\\{{}}]|\\lang-?\d|{LATEX_COMMAND.pattern}")


class TextConverter:
    """
    Converts LaTeX commands in text to Unicode characters.

    This class handles the parsing and conversion of LaTeX mathematical
    commands within text strings. It's designed for clarity and ease of
    maintenance rather than maximum performance.
    """

    def __init__(self) -> None:
        """Initialize the converter with symbol mapping."""
        self.symbol_mapper = LaTeXSymbolMapper()
        self._latex_pattern = _LATEX_PATTERN

    def _find_commands(self, text: str) -> Iterator[tuple[int, int, str | None]]:
        """
        Find the LaTeX commands in a text.

        Yields:
            Start and end of each command, and its Unicode character or None if
            there is no mapping
        """
        position = 0
        while match := self._latex_pattern.search(text, position):
            position = match.end()
            if match["name"] is None:
                continue
            symbol = self.symbol_mapper.match_command(text, match.start())
            character, position = symbol or (None, match.end("name"))
            yield match.start(), position, character

    def convert_latex_to_unicode(self, text: str) -> str:
        r"""
        Convert all LaTeX commands in text to Unicode characters.

        This method processes the input text and replaces any LaTeX commands
        with their Unicode equivalents. Commands without mappings are left
        unchanged.

        Args:
            text: Input text potentially containing LaTeX commands

        Returns:
            Text with LaTeX commands converted to Unicode

        Examples:
            >>> converter = TextConverter()
            >>> print(ascii(converter.convert_latex_to_unicode(r"\alpha + \beta")))
            '\u03b1 + \u03b2'

            >>> print(ascii(converter.convert_latex_to_unicode(r"Mean \pm SD")))
            'Mean \xb1 SD'

            >>> print(ascii(converter.convert_latex_to_unicode(r"Set \mathbb{R}")))
            'Set \u211d'
        """
        if not text:
            return text

        converted_text = []
        position = 0
        for start, end, character in self._find_commands(text):
            converted_text.append(text[position:start])
            converted_text.append(character or text[start:end])
            position = end
        return "".join(converted_text) + text[position:]

    def get_conversion_statistics(self, text: str) -> dict:
        """
        Get statistics about LaTeX commands in the text.

        This is useful for debugging and understanding conversion coverage.

        Args:
            text: Text to analyze

        Returns:
            Dictionary with conversion statistics
        """
        if not text:
            return {"total_commands": 0, "converted": 0, "unconverted": []}

        converted: list[str] = []
        unconverted: list[str] = []
        for start, end, character in self._find_commands(text):
            (converted if character else unconverted).append(text[start:end])

        n_commands = len(converted) + len(unconverted)
        return {
            "total_commands": n_commands,
            "converted": len(converted),
            "converted_commands": converted,
            "unconverted": unconverted,
            "conversion_rate": len(converted) / n_commands if n_commands else 0,
        }
