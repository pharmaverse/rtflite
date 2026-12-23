"""RTF Document Service - handles all document-level operations."""

from typing import Any

from ..core.constants import RTFConstants


class RTFDocumentService:
    """Service for handling RTF document operations including pagination and layout."""

    def __init__(self):
        from .encoding_service import RTFEncodingService

        self.encoding_service = RTFEncodingService()

    def count_additional_rows(self, document: Any, header_rows: int) -> tuple[int, int]:
        """Count the lines on a page that are not rows of the data.

        These are the lines of titles, column headers, footnotes, and sources. Like in
        r2rtf, a component that is not on all pages is counted only for the last page,
        and the labels of `subline_by` are not counted.

        Args:
            document: Document with resolved components
            header_rows: Lines of the column headers and labels that are repeated

        Returns:
            The number of lines for every page, and for the last page
        """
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

        every_page = last_page = header_rows + count(document.rtf_subline)
        for component, location in (
            (document.rtf_title, page.page_title),
            (document.rtf_footnote, page.page_footnote),
            (document.rtf_source, page.page_source),
        ):
            n_lines = count(component)
            last_page += n_lines
            if location == "all":
                every_page += n_lines
        return every_page, last_page

    def generate_page_break(self, document) -> str:
        """Generate proper RTF page break sequence."""
        return self.encoding_service.encode_page_break(document.rtf_page)
