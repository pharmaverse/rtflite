from itertools import pairwise
from typing import Any

from ..pagination.processor import get_page_borders
from ..pagination.strategies.base import PageContext
from ..services import RTFEncodingService
from ..services.document_service import RTFDocumentService


class PageRenderer:
    """Renders the rows of a table on a page into RTF string chunks."""

    def __init__(self) -> None:
        self.encoding_service = RTFEncodingService()
        self.document_service = RTFDocumentService()

    def render(
        self, document: Any, page: PageContext, figure: str | None = None
    ) -> list[str]:
        """Render a page, or one of its tables, to RTF.

        The components above a table are part of the first table of a page, and the
        components below a table are part of the last one. If there is a figure, it is
        displayed instead of a table.
        """

        page_elements = []

        # 1. Page Break (except first page)
        if page.starts_page and not page.is_first_page:
            page_elements.append(self.document_service.generate_page_break(document))

        # 2. Title
        if (
            document.rtf_title
            and document.rtf_title.text
            and page.starts_page
            and self._should_show(document.rtf_page.page_title, page)
        ):
            title_content = self.encoding_service.encode_title(
                document.rtf_title, method="line", page_config=document.rtf_page
            )
            if title_content:
                page_elements.append(title_content)
                page_elements.append("\n")

        # 3. Subline
        if (
            document.rtf_subline
            and document.rtf_subline.text
            and page.starts_page
            and self._should_show(
                document.rtf_page.page_title, page
            )  # Using page_title rule for subline visibility as per original
        ):
            subline_content = self.encoding_service.encode_subline(
                document.rtf_subline, method="line", page_config=document.rtf_page
            )
            if subline_content:
                page_elements.append(subline_content)

        # 4. Figure or table
        if figure is None:
            page_elements.extend(self._render_table(document, page))
        else:
            page_elements.append(figure)

        # 5. Footnotes
        if (
            document.rtf_footnote
            and document.rtf_footnote.text
            and page.ends_page
            and self._should_show(document.rtf_page.page_footnote, page)
        ):
            footnote_content = self.encoding_service.encode_footnote(
                document.rtf_footnote,
                page.page_number,
                document.rtf_page.col_width,
                borders=page.component_borders.get("footnote"),
                page_config=document.rtf_page,
            )
            if footnote_content:
                page_elements.extend(footnote_content)

        # 6. Sources
        if (
            document.rtf_source
            and document.rtf_source.text
            and page.ends_page
            and self._should_show(document.rtf_page.page_source, page)
        ):
            source_content = self.encoding_service.encode_source(
                document.rtf_source,
                page.page_number,
                document.rtf_page.col_width,
                borders=page.component_borders.get("source"),
                page_config=document.rtf_page,
            )
            if source_content:
                page_elements.extend(source_content)

        return page_elements

    def _render_table(self, document: Any, page: PageContext) -> list[str]:
        """Render the rows of a page with the headers above them."""
        elements = []
        if page.subline_header:
            elements.extend(
                self._generate_subline_header(document, page.subline_header)
            )
        if document.rtf_column_header:
            elements.extend(self._render_column_headers(document, page))
        elements.extend(self._render_body(document, page))
        return elements

    def _should_show(self, location: str, page: PageContext) -> bool:
        if location == "all":
            return True
        if location == "first":
            return page.is_first_page
        if location == "last":
            return page.is_last_page
        return False

    def _generate_subline_header(self, document: Any, info: dict) -> list[str]:
        """Encode a paragraph for each `subline_by` column.

        Like in r2rtf, they have the attributes of the first cell of the group.
        """
        paragraphs = []
        for column, value in info.get("group_values", {}).items():
            content = document.rtf_body._text_content(
                str(value), info.get("row", 0), document.df.columns.index(column)
            )
            content.hyphenation = True
            paragraphs.append(content._as_rtf(method="paragraph"))
        return paragraphs

    def _render_column_headers(self, document: Any, page: PageContext) -> list[str]:
        header_elements: list[str] = []

        for i, header in enumerate(document.rtf_column_header):
            borders: dict[str, Any] = {}

            # The page border goes on the first row of the table
            if page.is_first_page and page.starts_page and i == 0:
                borders |= get_page_borders(document.rtf_page, "first")

            # The last row of the table is a header if there is no data
            if i == len(document.rtf_column_header) - 1:
                borders |= page.component_borders.get("column_header", {})

            if borders:
                header = header.model_copy(
                    update={
                        name: [value if isinstance(value, list) else [value]]
                        for name, value in borders.items()
                    }
                )

            header_elements.extend(
                self.encoding_service.encode_column_header(
                    header.text, header, document.rtf_page.col_width
                )
            )

        return header_elements

    def _render_body(self, document: Any, page: PageContext) -> list[str]:
        attributes = page.final_body_attrs or page.table_attrs or document.rtf_body
        labels = {
            label["page_relative_row"]: label for label in page.group_boundaries or []
        }
        if page.pageby_header_info:
            labels[0] = page.pageby_header_info

        elements: list[str] = []
        for start, stop in pairwise(sorted({0, *labels, page.data.height})):
            if start in labels:
                borders = page.component_borders.get("label") if start == 0 else None
                elements.extend(self._render_labels(document, labels[start], borders))
            elements.extend(
                attributes._encode(
                    page.data[start:stop], page.col_widths, row_offset=start
                )
            )
        return elements

    def _render_labels(
        self, document: Any, label: dict, borders: dict[str, str] | None = None
    ) -> list[str]:
        """Encode a table row for each `page_by` column with a label.

        The first row can have borders of the page.
        """
        elements: list[str] = []
        for i, (column, value) in enumerate(label["group_values"].items()):
            elements.extend(
                self.encoding_service.encode_spanning_row(
                    text=str(value),
                    page_width=document.rtf_page.col_width or 8.5,
                    rtf_body_attrs=document.rtf_body,
                    col_idx=document.df.columns.index(column),
                    row_idx=label["group_rows"][column],
                    borders=borders if i == 0 else None,
                )
            )
        return elements
