"""rtflite: A Python library for creating RTF documents."""

from importlib.metadata import PackageNotFoundError, version

from .assemble import assemble_docx, assemble_rtf, concatenate_docx
from .attributes import TableAttributes
from .convert import LibreOfficeConverter
from .core.config import RTFConfiguration
from .core.constants import RTFConstants
from .encode import RTFDocument
from .encoding import RTFEncodingEngine
from .figure import rtf_read_figure
from .input import (
    RTFBody,
    RTFColumnHeader,
    RTFFigure,
    RTFFootnote,
    RTFPage,
    RTFPageFooter,
    RTFPageHeader,
    RTFSource,
    RTFSubline,
    RTFTitle,
)
from .pagination import PageBreakCalculator, RTFPagination
from .rich_text import rich_text
from .strwidth import get_string_width

try:
    __version__ = version("rtflite")
except PackageNotFoundError:  # Running from a source tree that is not installed
    __version__ = "0+unknown"

__all__ = [
    "RTFDocument",
    "RTFEncodingEngine",
    "RTFConfiguration",
    "RTFConstants",
    "RTFBody",
    "RTFPage",
    "RTFTitle",
    "RTFColumnHeader",
    "RTFFootnote",
    "RTFSource",
    "RTFFigure",
    "RTFPageHeader",
    "RTFPageFooter",
    "RTFSubline",
    "TableAttributes",
    "RTFPagination",
    "PageBreakCalculator",
    "get_string_width",
    "rich_text",
    "rtf_read_figure",
    "LibreOfficeConverter",
    "assemble_rtf",
    "assemble_docx",
    "concatenate_docx",
]
