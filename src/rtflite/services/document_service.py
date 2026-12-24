"""RTF Document Service - handles all document-level operations."""

from typing import Any

from ..core.constants import RTFConstants


class RTFDocumentService:
    """Service for handling RTF document operations including pagination and layout."""

    def __init__(self):
        from .encoding_service import RTFEncodingService

        self.encoding_service = RTFEncodingService()

    def count_component_lines(self, document: Any) -> dict[str, int]:
        """Count the lines of the title, subline, footnote, and source of a document."""
        from ..pagination.core import count_text_lines

        page = document.rtf_page
        page_width = page.width - sum(page.margin[:2])

        def count(component: Any) -> int:
            if component is not None and getattr(component, "as_table", False):
                return count_text_lines(component, page.col_width)
            if not hasattr(component, "as_table"):
                return count_text_lines(component, page_width)
            is_aligned = component.text_justification[0] in ("l", "r")
            indent = (
                self.encoding_service._get_table_indent(component, page)
                if is_aligned
                else 0
            )
            return count_text_lines(
                component, page_width, indent / RTFConstants.TWIPS_PER_INCH
            )

        return {
            name: count(getattr(document, f"rtf_{name}"))
            for name in ("title", "subline", "footnote", "source")
        }

    def generate_page_break(self, document) -> str:
        """Generate proper RTF page break sequence."""
        return self.encoding_service.encode_page_break(document.rtf_page)
