from typing import Any

import polars as pl

from ..pagination.strategies.base import PageContext
from ..services import RTFEncodingService
from ..services.document_service import RTFDocumentService
from ..services.figure_service import RTFFigureService
from ..type_guards import is_single_body


class PageRenderer:
    """Renders a single PageContext into RTF string chunks."""

    def __init__(self):
        self.encoding_service = RTFEncodingService()
        self.document_service = RTFDocumentService()
        self.figure_service = RTFFigureService()

    def render(self, document: Any, page: PageContext) -> list[str]:
        """Render a single page to RTF."""

        page_elements = []

        # 1. Page Break (except first page)
        if not page.is_first_page:
            page_elements.append(self.document_service.generate_page_break(document))

        # 2. Title
        if (
            document.rtf_title
            and document.rtf_title.text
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
        ):
            figure_content = self.figure_service.encode_figure(document.rtf_figure)
            if figure_content:
                page_elements.append(figure_content)
                page_elements.append("\n")

        # 6. Column Headers
        if page.needs_header and document.rtf_column_header:
            header_elements = self._render_column_headers(document, page)
            page_elements.extend(header_elements)

        # 7. Page By Spanning Row (Header)
        if (
            is_single_body(document.rtf_body)
            and page.pageby_header_info
            and (
                not document.rtf_body.new_page
                or document.rtf_body.pageby_row != "column"
            )
            and "group_values" in page.pageby_header_info
        ):
            for col_name, val in page.pageby_header_info["group_values"].items():
                if val is None:
                    continue

                # Find col index for attributes
                current_col_idx = 0
                if isinstance(document.df, pl.DataFrame):
                    try:
                        current_col_idx = document.df.columns.index(col_name)
                    except ValueError:
                        current_col_idx = 0

                header_text = str(val)
                spanning_row = self.encoding_service.encode_spanning_row(
                    text=header_text,
                    page_width=document.rtf_page.col_width or 8.5,
                    rtf_body_attrs=document.rtf_body,
                    col_idx=current_col_idx,
                )
                page_elements.extend(spanning_row)

        # 8. Body (with potential internal group boundaries)
        body_elements = self._render_body(document, page)
        page_elements.extend(body_elements)

        # 9. Footnotes
        if (
            document.rtf_footnote
            and document.rtf_footnote.text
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

        # 10. Sources
        if (
            document.rtf_source
            and document.rtf_source.text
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

        # 11. Figures (Position: After)
        if (
            document.rtf_figure
            and document.rtf_figure.figures
            and document.rtf_figure.fig_pos == "after"
            and page.is_last_page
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
            if page.is_first_page and i == 0 and border_first is not None:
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
        page_attrs = page.final_body_attrs or page.table_attrs or document.rtf_body
        page_df = page.data
        col_widths = page.col_widths

        elements: list[str] = []

        # Check for internal group boundaries
        if (
            is_single_body(document.rtf_body)
            and page.group_boundaries
            and (
                not document.rtf_body.new_page
                or document.rtf_body.pageby_row != "column"
            )
        ):
            # Find col idx for spanning
            if document.rtf_body.page_by and isinstance(document.df, pl.DataFrame):
                # Just check if column exists, index not strictly needed here
                # as we iterate page_by_cols later
                pass

            # Initialize last_values from page header info to track state
            last_values = {}
            if page.pageby_header_info and "group_values" in page.pageby_header_info:
                last_values = page.pageby_header_info["group_values"].copy()

            prev_row = 0
            for boundary in page.group_boundaries:
                page_rel_row = boundary["page_relative_row"]

                if page_rel_row > prev_row:
                    segment = page_df[prev_row:page_rel_row]
                    # Use internal _encode method (attributes already finalized).
                    # Note: We need to ensure page_attrs is the TableAttributes object
                    elements.extend(
                        page_attrs._encode(segment, col_widths, row_offset=prev_row)
                    )

                # Spanning Row (Nested)
                if "group_values" in boundary:
                    new_values = boundary["group_values"]
                    force_render = False

                    # Iterate in order of page_by columns to handle hierarchy
                    page_by_cols = document.rtf_body.page_by or []

                    for col_name in page_by_cols:
                        val = new_values.get(col_name)
                        last_val = last_values.get(col_name)

                        if val is None:
                            continue

                        # Check for change
                        # If a higher level changed (force_render),
                        # we must render this level too.
                        if str(val) != str(last_val) or force_render:
                            force_render = True

                            # Find col index for attributes
                            current_col_idx = 0
                            if isinstance(document.df, pl.DataFrame):
                                try:
                                    current_col_idx = document.df.columns.index(
                                        col_name
                                    )
                                except ValueError:
                                    current_col_idx = 0

                            header_text = str(val)
                            spanning = self.encoding_service.encode_spanning_row(
                                text=header_text,
                                page_width=document.rtf_page.col_width or 8.5,
                                rtf_body_attrs=document.rtf_body,
                                col_idx=current_col_idx,
                            )
                            elements.extend(spanning)

                    # Update state
                    last_values.update(new_values)

                prev_row = page_rel_row

            if prev_row < len(page_df):
                segment = page_df[prev_row:]
                elements.extend(
                    page_attrs._encode(segment, col_widths, row_offset=prev_row)
                )
        else:
            # Simple body render
            elements.extend(page_attrs._encode(page_df, col_widths, row_offset=0))

        return elements
