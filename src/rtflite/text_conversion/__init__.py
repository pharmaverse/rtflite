"""
Text conversion module for LaTeX to Unicode conversion.

This module provides functionality to convert LaTeX mathematical symbols
and commands to their Unicode equivalents, matching the behavior of the
r2rtf package.

The main entry point is the `convert_text` function which handles the
text_convert parameter found throughout RTF components.
"""

from .converter import TextConverter
from .encoder import (
    encode_characters,
    encode_text,
    insert_page_numbers,
    replace_carriage_returns,
    replace_page_fields,
)
from .symbols import LaTeXSymbolMapper


# Main public interface
def convert_text(text: str | None, enable_conversion: bool = True) -> str | None:
    r"""
    Convert LaTeX symbols in text to Unicode characters.

    This function provides the main text conversion interface used throughout
    the RTF encoding pipeline. It respects the enable_conversion flag to
    allow selective enabling/disabling of conversion.

    Args:
        text: Input text that may contain LaTeX commands
        enable_conversion: Whether to perform LaTeX to Unicode conversion

    Returns:
        Text with LaTeX commands converted to Unicode (if enabled)

    Examples:
        >>> print(ascii(convert_text(r"Area: \pm 0.05", True)))
        'Area: \xb1 0.05'

        >>> print(convert_text(r"\alpha + \beta", False))
        \alpha + \beta
    """
    if not enable_conversion or not text:
        return text

    converter = TextConverter()
    return converter.convert_latex_to_unicode(text)


__all__ = [
    "convert_text",
    "encode_characters",
    "encode_text",
    "insert_page_numbers",
    "replace_carriage_returns",
    "replace_page_fields",
    "TextConverter",
    "LaTeXSymbolMapper",
]
