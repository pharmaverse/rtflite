from __future__ import annotations

from typing import Any, NamedTuple

import polars as pl

from rtflite import RTFDocument

from ..dataframe import format_data
from ..input import RTFBody, RTFColumnHeader
from ..pagination.core import PageCounter, count_header_lines
from ..pagination.processor import PageFeatureProcessor
from ..pagination.strategies import PageContext, PaginationContext, StrategyRegistry
from ..pagination.strategies.base import number_pages
from ..pagination.strategies.defaults import DefaultPaginationStrategy
from ..pagination.strategies.grouping import PageByStrategy, SublineStrategy
from ..resolve import resolve_document, select_rows
from ..row import Utils
from ..services import RTFEncodingService
from ..services.color_service import color_service
from ..services.document_service import RTFDocumentService
from ..services.figure_service import RTFFigureService
from ..services.grouping_service import grouping_service
from ..text_conversion import insert_page_numbers
from .base import EncodingStrategy
from .renderer import PageRenderer


class _Table(NamedTuple):
    """A table of a document that can have several tables."""

    document: RTFDocument  # The document with only this table
    df: pl.DataFrame
    body: RTFBody
    headers: list[RTFColumnHeader]


class UnifiedRTFEncoder(EncodingStrategy):
    """Unified RTF Encoder using the strategy pattern for pagination and rendering."""

    def __init__(self):
        self.encoding_service = RTFEncodingService()
        self.document_service = RTFDocumentService()
        self.figure_service = RTFFigureService()
        self.feature_processor = PageFeatureProcessor()
        self.renderer = PageRenderer()

        # Register strategies (if not already registered elsewhere)
        # Ideally this happens at app startup, but for now we ensure they are available
        StrategyRegistry.register("default", DefaultPaginationStrategy)
        StrategyRegistry.register("page_by", PageByStrategy)
        StrategyRegistry.register("subline", SublineStrategy)

    def _get_tables(self, document: Any) -> list[_Table]:
        """Get the tables of a document."""
        df, body, headers = document.df, document.rtf_body, document.rtf_column_header
        if not isinstance(df, list):
            return [_Table(document, format_data(df), body, headers)]

        tables = [
            _Table(
                document.model_copy(
                    update={"df": df, "rtf_body": body, "rtf_column_header": headers}
                ),
                format_data(df),
                body,
                headers,
            )
            for df, body, headers in zip(df, body, headers, strict=True)
        ]
        # A table without rows and headers is not displayed
        return [
            table for table in tables if table.df.height or table.headers
        ] or tables[:1]

    def _encode_tables(self, document: RTFDocument) -> list[str]:
        """Encode the tables of a document.

        The tables are below each other, so the rows of all tables are counted together
        to find the page breaks.

        Args:
            document: Document with one or several data frames

        Returns:
            List of RTF strings
        """
        tables = self._get_tables(document)
        header_rows = [
            sum(
                count_header_lines(header, document.rtf_page.col_width or 0)
                for header in table.headers
            )
            for table in tables
        ]
        additional_rows, last_page_rows = self.document_service.count_additional_rows(
            document,
            # Like in r2rtf, there is space for repeated labels on every page
            max(
                n_rows + len(table.body.page_by or [])
                for n_rows, table in zip(header_rows, tables, strict=True)
            ),
        )
        counter = PageCounter((document.rtf_page.nrow or 0) - additional_rows)

        pages: list[tuple[RTFDocument, PageContext]] = []
        for i, table in enumerate(tables):
            if table.body.subline_by or table.body.new_page:
                counter.start_page()
            if not counter.is_new_page:
                # The space for column headers at the top of a page is reserved
                counter.record(counter.add(header_rows[i]), header_rows[i])
            pages.extend(
                (table.document, page)
                for page in self._paginate(
                    table,
                    counter,
                    additional_rows,
                    last_page_rows if i == len(tables) - 1 else None,
                )
            )
        number_pages([page for _, page in pages])

        chunks = []
        for table_document, page in pages:
            page = self.feature_processor.process(table_document, page)
            chunks.extend(self.renderer.render(table_document, page))
        return chunks

    def _paginate(
        self,
        table: _Table,
        counter: PageCounter,
        additional_rows: int,
        last_page_rows: int | None,
    ) -> list[PageContext]:
        """Divide a table into pages."""
        body, rtf_page = table.body, table.document.rtf_page
        displayed_df, df, attributes = (
            self.encoding_service.prepare_dataframe_for_body_encoding(table.df, body)
        )
        col_widths = Utils._col_widths(
            attributes.col_rel_width or [], rtf_page.col_width
        )

        strategy_name = "default"
        if body.subline_by:
            strategy_name = "subline"
        elif body.page_by:
            strategy_name = "page_by"

        pages = StrategyRegistry.get(strategy_name)().paginate(
            PaginationContext(
                df=df,
                rtf_body=body,
                rtf_page=rtf_page,
                col_widths=col_widths,
                table_attrs=attributes,
                additional_rows_per_page=additional_rows,
                additional_rows_last_page=last_page_rows,
                removed_column_indices=[
                    i
                    for i, column in enumerate(df.columns)
                    if column not in displayed_df.columns
                ],
                counter=counter,
            )
        )
        if not pages:
            # The title and other components are displayed without data
            return [
                PageContext(
                    page_number=counter.page,
                    data=displayed_df,
                    col_widths=col_widths,
                    table_attrs=attributes,
                )
            ]

        for page in pages:
            page.data = self._select_rows(page, df, body).select(displayed_df.columns)
            page.table_attrs = select_rows(attributes, page.rows, df.height)
        return pages

    @staticmethod
    def _select_rows(
        page: PageContext, df: pl.DataFrame, body: RTFBody
    ) -> pl.DataFrame:
        """Get the data of a page, where `group_by` values are not repeated."""
        return grouping_service.enhance_group_by(
            df[page.rows],
            body.group_by,
            parents=[*(body.subline_by or []), *(body.page_by or [])],
            # The groups start again below a row that is the label of the group
            first_rows={*page.label_rows, *(row + 1 for row in page.label_rows)},
        )

    def encode(self, document: Any) -> str:
        """Encode the document using the unified pipeline."""
        document = resolve_document(document)

        # Color indices depend on the color table of the document being encoded
        color_service.set_document_context(document)
        try:
            return self._encode_document(document)
        finally:
            color_service.clear_document_context()

    def _encode_document(self, document: Any) -> str:
        """Encode the document based on its content type."""

        # 1. Figure-only handling
        if document.df is None:
            return self._encode_figure_only(document)

        # 2. Tables
        chunks = self._encode_tables(document)
        return self._assemble(document, *self._number_pages(document, chunks))

    def _number_pages(self, document: Any, chunks: list[str]) -> tuple[list[str], int]:
        """Insert the page numbers in the content of a document.

        Returns:
            The content with page numbers, and the number of pages
        """
        page_break = self.document_service.generate_page_break(document)
        n_pages = chunks.count(page_break) + 1
        page = 1
        numbered = []
        for chunk in chunks:
            page += chunk == page_break
            numbered.append(insert_page_numbers(chunk, page, n_pages))
        return numbered, n_pages

    def _assemble(self, document: Any, content: list[str], n_pages: int) -> str:
        """Combine the content of the pages with the settings of the document."""
        header, footer = (
            # The header and footer are the same for all pages, so they have a field
            insert_page_numbers(area, "\\chpgn ", n_pages)
            for area in (
                self.encoding_service.encode_page_header(
                    document.rtf_page_header, document.rtf_page
                ),
                self.encoding_service.encode_page_footer(
                    document.rtf_page_footer, document.rtf_page
                ),
            )
        )
        return "\n".join(
            [
                self.encoding_service.encode_document_start(),
                self.encoding_service.encode_font_table(),
                self.encoding_service.encode_color_table(document),
                "\n",
                header,
                footer,
                self.encoding_service.encode_page_settings(document.rtf_page),
                "\n".join(content),
                "\n\n",
                "}",
            ]
        )

    def _encode_figure_only(self, document: RTFDocument):
        """Encode a figure-only document."""
        from ..figure import rtf_read_figure

        if document.rtf_figure is None:
            raise ValueError("Either 'df' or 'rtf_figure' must be provided")

        figs, formats = rtf_read_figure(document.rtf_figure.figures)
        num = len(figs)

        # Pre-calculate shared elements
        title = self.encoding_service.encode_title(
            document.rtf_title, method="line", page_config=document.rtf_page
        )

        # Determine which elements should show on each page
        show_title_on_all = document.rtf_page.page_title == "all"
        show_footnote_on_all = document.rtf_page.page_footnote == "all"
        show_source_on_all = document.rtf_page.page_source == "all"

        # Build
        pages = []
        for i in range(num):
            parts: list[str] = []
            is_first = i == 0
            is_last = i == num - 1

            # Title
            if (
                show_title_on_all
                or (document.rtf_page.page_title == "first" and is_first)
                or (document.rtf_page.page_title == "last" and is_last)
            ):
                parts.append(title)
                parts.append("\n")

            # Subline
            if is_first and document.rtf_subline:
                parts.append(
                    self.encoding_service.encode_subline(
                        document.rtf_subline,
                        method="line",
                        page_config=document.rtf_page,
                    )
                )

            # Figure
            w = self.figure_service._get_dimension(document.rtf_figure.fig_width, i)
            h = self.figure_service._get_dimension(document.rtf_figure.fig_height, i)
            parts.append(
                self.figure_service._encode_single_figure(
                    figs[i], formats[i], w, h, document.rtf_figure.fig_align
                )
            )
            parts.append(r"\par ")

            # Footnote based on page settings
            if document.rtf_footnote is not None and (
                show_footnote_on_all
                or (document.rtf_page.page_footnote == "first" and is_first)
                or (document.rtf_page.page_footnote == "last" and is_last)
            ):
                footnote_content = "\n".join(
                    self.encoding_service.encode_footnote(
                        document.rtf_footnote,
                        page_number=i + 1,
                        page_col_width=document.rtf_page.col_width,
                        page_config=document.rtf_page,
                    )
                )
                if footnote_content:
                    parts.append(footnote_content)

            # Source based on page settings
            if document.rtf_source is not None and (
                show_source_on_all
                or (document.rtf_page.page_source == "first" and is_first)
                or (document.rtf_page.page_source == "last" and is_last)
            ):
                source_content = "\n".join(
                    self.encoding_service.encode_source(
                        document.rtf_source,
                        page_number=i + 1,
                        page_col_width=document.rtf_page.col_width,
                        page_config=document.rtf_page,
                    )
                )
                if source_content:
                    parts.append(source_content)

            if not is_last:
                parts.append(r"\page ")

            pages.append(insert_page_numbers("".join(parts), i + 1, num))

        return self._assemble(document, ["".join(pages)], num)
