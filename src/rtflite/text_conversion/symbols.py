"""
LaTeX symbol mapping functionality.

This module provides a clean interface for mapping LaTeX commands to Unicode
characters. It organizes the symbols into logical categories for better
maintainability and readability.
"""

import re
from collections.abc import Mapping, Sequence

from ..dictionary.unicode_latex import latex_to_char, latex_to_unicode, unicode_to_int

# A command can have one argument, as in `\mathbb{R}` and `\sqrt[3]`
LATEX_COMMAND = re.compile(
    r"(?P<name>\\(?:[A-Za-z]+|[|:]))(?:\{[^{}]*\}|\[[^\[\]]*\])?"
)

# Units that can directly follow the micro sign, as in `\mug`
_MICRO_UNIT = re.compile(
    r"\\mu(?=(?:g|[lL]|m|mol|M|s|U|IU|A|V|W|F|H|J|N|Pa|Gy|Sv|Bq|Ci|kat|[eE]q|[oO]sm)"
    r"(?![A-Za-z]))"
)


class LaTeXSymbolMapper:
    """
    Manages LaTeX to Unicode symbol mappings.

    This class provides a clean interface for converting individual LaTeX
    commands to their Unicode equivalents. It encapsulates the symbol
    lookup logic and provides helpful methods for symbol management.
    """

    def __init__(self) -> None:
        """Initialize the symbol mapper with the standard LaTeX mappings."""
        self.latex_to_unicode = latex_to_unicode
        self.unicode_to_int = unicode_to_int
        self.latex_to_char = latex_to_char  # Optimized single-lookup mapping

    def get_unicode_char(self, latex_command: str) -> str:
        r"""
        Convert a single LaTeX command to its Unicode character.

        Args:
            latex_command: LaTeX command (e.g., "\alpha", "\pm", "\mathbb{R}")

        Returns:
            Unicode character if the command is found, otherwise the original command

        Examples:
            >>> mapper = LaTeXSymbolMapper()
            >>> print(ascii(mapper.get_unicode_char(r"\alpha")))
            '\u03b1'
            >>> print(ascii(mapper.get_unicode_char(r"\pm")))
            '\xb1'
            >>> print(mapper.get_unicode_char(r"\unknown"))
            \unknown
        """
        # Optimized: single dictionary lookup instead of double lookup
        return self.latex_to_char.get(latex_command, latex_command)

    def has_mapping(self, latex_command: str) -> bool:
        """
        Check if a LaTeX command has a Unicode mapping.

        Args:
            latex_command: LaTeX command to check

        Returns:
            True if the command has a mapping, False otherwise
        """
        # Optimized: use the single-lookup dictionary for consistency
        return latex_command in self.latex_to_char

    def match_command(self, text: str, position: int = 0) -> tuple[str, int] | None:
        """
        Convert the LaTeX command at a position of a text.

        An argument that does not belong to the command is not converted, for
        example `{g}` in `\\mu{g}`.

        Args:
            text: Text with LaTeX commands
            position: Position of the backslash of the command

        Returns:
            Unicode character and the position after the command, or None if there
            is no command with a mapping
        """
        match = LATEX_COMMAND.match(text, position)
        if match is None:
            return None

        for group in (0, "name"):
            if character := self.latex_to_char.get(match[group]):
                return character, match.end(group)

        if match := _MICRO_UNIT.match(text, position):
            return self.latex_to_char[match[0]], match.end()
        return None

    def get_all_supported_commands(self) -> Sequence[str]:
        """
        Get a list of all supported LaTeX commands.

        Returns:
            List of all LaTeX commands that can be converted
        """
        # Optimized: use the single-lookup dictionary
        return list(self.latex_to_char.keys())

    def get_commands_by_category(self) -> Mapping[str, Sequence[str]]:
        """
        Organize LaTeX commands by category for better understanding.

        Returns:
            Dictionary mapping categories to lists of commands
        """
        # Optimized categorization with pre-defined sets for O(1) lookup
        greek_letters = {
            "\\alpha",
            "\\beta",
            "\\gamma",
            "\\delta",
            "\\epsilon",
            "\\varepsilon",
            "\\zeta",
            "\\eta",
            "\\theta",
            "\\vartheta",
            "\\iota",
            "\\kappa",
            "\\varkappa",
            "\\lambda",
            "\\mu",
            "\\nu",
            "\\xi",
            "\\pi",
            "\\varpi",
            "\\rho",
            "\\varrho",
            "\\sigma",
            "\\varsigma",
            "\\tau",
            "\\upsilon",
            "\\phi",
            "\\varphi",
            "\\chi",
            "\\psi",
            "\\omega",
            "\\Gamma",
            "\\Delta",
            "\\Theta",
            "\\Lambda",
            "\\Xi",
            "\\Pi",
            "\\Sigma",
            "\\Upsilon",
            "\\Phi",
            "\\Psi",
            "\\Omega",
        }

        operators = {
            "\\pm",
            "\\mp",
            "\\times",
            "\\div",
            "\\cdot",
            "\\sum",
            "\\prod",
            "\\int",
            "\\oint",
            "\\partial",
            "\\nabla",
            "\\infty",
            "\\propto",
            "\\approx",
            "\\equiv",
            "\\neq",
            "\\leq",
            "\\geq",
            "\\ll",
            "\\gg",
            "\\subset",
            "\\supset",
            "\\in",
            "\\notin",
            "\\cup",
            "\\cap",
            "\\setminus",
            "\\oplus",
            "\\otimes",
        }

        accents = {
            "\\hat",
            "\\bar",
            "\\dot",
            "\\ddot",
            "\\dddot",
            "\\ddddot",
            "\\tilde",
            "\\grave",
            "\\acute",
            "\\check",
            "\\breve",
            "\\vec",
            "\\overline",
            "\\underline",
        }

        categories: dict[str, list[str]] = {
            "Greek Letters": [],
            "Mathematical Operators": [],
            "Blackboard Bold": [],
            "Accents": [],
            "Other": [],
        }

        # Optimized: use single dictionary and set lookups
        for command in self.latex_to_char:
            if command in greek_letters:
                categories["Greek Letters"].append(command)
            elif command in operators:
                categories["Mathematical Operators"].append(command)
            elif "\\mathbb{" in command:
                categories["Blackboard Bold"].append(command)
            elif command in accents:
                categories["Accents"].append(command)
            else:
                categories["Other"].append(command)

        return categories
