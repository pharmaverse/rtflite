from itertools import pairwise
from typing import Any

from ..pagination.strategies.base import PageContext
from ..services import RTFEncodingService
from ..services.document_service import RTFDocumentService
from ..services.figure_service import RTFFigureService


class PageRenderer:
    """Renders the rows of a table on a page into RTF string chunks."""

    def __init__(self):
        self.encoding_service = RTFEncodingService()
        self.document_service = RTFDocumentService()
        self.figure_service = RTFFigureService()

    def render(self, document: Any, page: PageContext) -> list[str]:
        """Render a page, or one of its tables, to RTF.

        The components above a table are part of the first table of a page, and the
        components below a table are part of the last one.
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

        # 4. Subline Header (from Strategy)
        if page.subline_header:
            page_elements.extend(
                self._generate_subline_header(document, page.subline_header)
            )

        # 5. Figures (Position: Before)
        if (
            document.rtf_figure
            and document.rtf_figure.figures
            and document.rtf_figure.fig_pos == "before"
            and page.is_first_page
            and page.starts_page
        ):
            figure_content = self.figure_service.encode_figure(document.rtf_figure)
            if figure_content:
                page_elements.append(figure_content)
                page_elements.append("\n")

        # 6. Column Headers
        if document.rtf_column_header:
            header_elements = self._render_column_headers(document, page)
            page_elements.extend(header_elements)

        # 7. Body with the labels of page_by groups
        page_elements.extend(self._render_body(document, page))

        # 8. Footnotes
        if (
            document.rtf_footnote
            and document.rtf_footnote.text
            and page.ends_page
            and self._should_show(document.rtf_page.page_footnote, page)
        ):
            # Check for border override from processor
            border_style = page.component_borders.get("footnote")

            footnote_content = self.encoding_service.encode_footnote(
                document.rtf_footnote,
                page.page_number,
                document.rtf_page.col_width,
                border_style=border_style,
                page_config=document.rtf_page,
            )
            if footnote_content:
                page_elements.extend(footnote_content)

        # 9. Sources
        if (
            document.rtf_source
            and document.rtf_source.text
            and page.ends_page
            and self._should_show(document.rtf_page.page_source, page)
        ):
            # Check for border override from processor
            border_style = page.component_borders.get("source")

            source_content = self.encoding_service.encode_source(
                document.rtf_source,
                page.page_number,
                document.rtf_page.col_width,
                border_style=border_style,
                page_config=document.rtf_page,
            )
            if source_content:
                page_elements.extend(source_content)

        # 10. Figures (Position: After)
        if (
            document.rtf_figure
            and document.rtf_figure.figures
            and document.rtf_figure.fig_pos == "after"
            and page.is_last_page
            and page.ends_page
        ):
            figure_content = self.figure_service.encode_figure(document.rtf_figure)
            if figure_content:
                page_elements.append(figure_content)

        return page_elements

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
            if value is None or value == "":
                continue
            content = document.rtf_body._text_content(
                str(value), info.get("row", 0), document.df.columns.index(column)
            )
            content.hyphenation = True
            paragraphs.append(content._as_rtf(method="paragraph"))
        return paragraphs

    def _render_column_headers(self, document: Any, page: PageContext) -> list[str]:
        header_elements: list[str] = []

        for i, header in enumerate(document.rtf_column_header):
            borders = {}

            # The page border goes on the first row of the table
            border_first = document.rtf_page.border_first
            if (
                page.is_first_page
                and page.starts_page
                and i == 0
                and border_first is not None
            ):
                borders["border_top"] = [[border_first]]

            # The last row of the table is a header if there is no data
            border_last = page.component_borders.get("column_header")
            if i == len(document.rtf_column_header) - 1 and border_last is not None:
                borders["border_bottom"] = [[border_last]]

            if borders:
                header = header.model_copy(update=borders)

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
                elements.extend(self._render_labels(document, labels[start]))
            elements.extend(
                attributes._encode(
                    page.data[start:stop], page.col_widths, row_offset=start
                )
            )
        return elements

    def _render_labels(self, document: Any, label: dict) -> list[str]:
        """Encode a table row for each `page_by` column with a label."""
        elements: list[str] = []
        for column, value in label["group_values"].items():
            elements.extend(
                self.encoding_service.encode_spanning_row(
                    text=str(value),
                    page_width=document.rtf_page.col_width or 8.5,
                    rtf_body_attrs=document.rtf_body,
                    col_idx=document.df.columns.index(column),
                    row_idx=label.get("row", label.get("absolute_row", 0)),
                )
            )
        return elements
