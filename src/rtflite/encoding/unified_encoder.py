from __future__ import annotations

from typing import Any, NamedTuple

import polars as pl

from rtflite import RTFDocument

from ..dataframe import format_data
from ..input import RTFBody, RTFColumnHeader
from ..pagination.core import (
    PAGE_BY_LABELS,
    PagePosition,
    PageSpace,
    count_header_lines,
    count_subline_by_lines,
    warn_long_pages,
)
from ..pagination.processor import PageFeatureProcessor
from ..pagination.strategies import PageContext, PaginationContext, StrategyRegistry
from ..pagination.strategies.base import number_pages
from ..pagination.strategies.defaults import DefaultPaginationStrategy
from ..pagination.strategies.grouping import PageByStrategy, SublineStrategy
from ..resolve import resolve_document, select_rows
from ..row import Utils
from ..rtf.syntax import has_control_word
from ..services import RTFEncodingService
from ..services.color_service import color_service
from ..services.document_service import RTFDocumentService
from ..services.figure_service import RTFFigureService
from ..services.grouping_service import grouping_service
from ..text_conversion import insert_page_numbers
from .base import EncodingStrategy
from .renderer import PageRenderer

# Names of the lines that are not rows of a table
_COLUMN_HEADER = "column header"
_SUBLINE_BY_LABELS = "subline_by labels"


class _Table(NamedTuple):
    """A table of a document that can have several tables."""

    document: RTFDocument  # The document with only this table
    df: pl.DataFrame
    body: RTFBody
    headers: list[RTFColumnHeader]


class UnifiedRTFEncoder(EncodingStrategy):
    """Unified RTF Encoder using the strategy pattern for pagination and rendering."""

    def __init__(self) -> None:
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

        The tables are below each other, so the page breaks of a table depend on the
        lines of the tables before it.

        Args:
            document: Document with one or several data frames

        Returns:
            List of RTF strings
        """
        tables = self._get_tables(document)
        component_lines = self.document_service.count_component_lines(document)
        position = PagePosition()

        pages: list[tuple[RTFDocument, PageContext]] = []
        for i, table in enumerate(tables):
            if table.body.subline_by or table.body.new_page:
                position.start_page()
            space = self._get_space(table, component_lines, i == len(tables) - 1)
            pages.extend(
                (table.document, page)
                for page in self._paginate(table, space, position)
            )
            # The next table is below the header and rows of this table
            position.lines += (
                space.components[_COLUMN_HEADER] + space.components[_SUBLINE_BY_LABELS]
            )
        number_pages([page for _, page in pages])

        chunks = []
        for table_document, page in pages:
            page = self.feature_processor.process(table_document, page)
            chunks.extend(self.renderer.render(table_document, page))
        return chunks

    @staticmethod
    def _get_space(
        table: _Table, component_lines: dict[str, int], is_last_table: bool
    ) -> PageSpace:
        """Get the lines on the pages of a table that are not available for its rows."""
        body, page = table.body, table.document.rtf_page
        locations: dict[str, str] = {
            "title": page.page_title,
            "subline": page.page_title,
            "footnote": page.page_footnote,
            "source": page.page_source,
        }

        def count(*names: str) -> dict[str, int]:
            # The components of the last page do not belong to the other tables
            return {
                name: component_lines[name]
                for name in names
                if is_last_table or locations[name] != "last"
            }

        lines = {
            **count("title", "subline"),
            _SUBLINE_BY_LABELS: count_subline_by_lines(
                table.df,
                body.subline_by or [],
                body,
                page.width - sum(page.margin[:2]),
            ),
            _COLUMN_HEADER: sum(
                count_header_lines(header, page.col_width) for header in table.headers
            ),
            # Like in r2rtf, there is space for repeated labels on every page
            PAGE_BY_LABELS: len(body.page_by or [])
            - len(body._hidden_labels(table.df.columns)),
            **count("footnote", "source"),
        }
        return PageSpace(nrow=page.nrow, components=lines, locations=locations)

    def _paginate(
        self, table: _Table, space: PageSpace, position: PagePosition
    ) -> list[PageContext]:
        """Divide a table into pages."""
        body, rtf_page = table.body, table.document.rtf_page
        displayed_df, df, attributes = (
            self.encoding_service.prepare_dataframe_for_body_encoding(table.df, body)
        )
        rel_widths = attributes.col_rel_width or []
        cell_positions = Utils._cell_positions(rel_widths, rtf_page.col_width)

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
                col_widths=Utils._col_widths(rel_widths, rtf_page.col_width),
                table_attrs=attributes,
                removed_column_indices=[
                    i
                    for i, column in enumerate(df.columns)
                    if column not in displayed_df.columns
                ],
                space=space,
                position=position,
            )
        )
        if not pages:
            # The title and other components are displayed without data and labels
            def count_available() -> int:
                is_first = position.page == 1
                return space.available(first=is_first, last=True) + space.reserved

            if position.lines > count_available():
                position.start_page()
            # Pages that are defined by the user can have more lines
            if not body.rows_per_page:
                space.check(count_available(), n_rows=0)
            elif count_available() < 0:
                warn_long_pages([str(position.page)], space.nrow)
            return [
                PageContext(
                    page_number=position.page,
                    data=displayed_df,
                    col_widths=cell_positions,
                    table_attrs=attributes,
                )
            ]

        for page in pages:
            page.data = self._select_rows(page, df, body).select(displayed_df.columns)
            page.table_attrs = select_rows(attributes, page.rows, df.height)
            page.col_widths = cell_positions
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
        with color_service.document_context(document):
            return self._encode_document(document)

    def _encode_document(self, document: Any) -> str:
        """Encode the document based on its content type."""
        if document.df is None:
            chunks = self._encode_figures(document)
        else:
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
        areas = "\n".join(
            [
                self.encoding_service.encode_page_header(
                    document.rtf_page_header, document.rtf_page
                ),
                self.encoding_service.encode_page_footer(
                    document.rtf_page_footer, document.rtf_page
                ),
            ]
        )
        page_settings = [self.encoding_service.encode_page_settings(document.rtf_page)]
        # The page header and footer are the same for all pages, so the page number is a
        # field. It starts again for each file of `assemble_rtf()`.
        if has_control_word(areas, "pgnhardcoding(?![A-Za-z])"):
            page_settings.append("\\pgnrestart\\pgnstarts1")
        text = "\n".join(
            [insert_page_numbers(areas, "\\chpgn ", n_pages), *page_settings, *content]
        )
        return "\n".join(
            [
                self.encoding_service.encode_document_start(),
                self.encoding_service.encode_font_table(text),
                self.encoding_service.encode_color_table(document),
                "\n",
                text,
                "\n\n",
                "}",
            ]
        )

    def _encode_figures(self, document: RTFDocument) -> list[str]:
        """Encode the pages of a document with figures."""
        if document.rtf_figure is None:
            raise ValueError("Either 'df' or 'rtf_figure' must be provided")

        figures = self.figure_service.encode_figures(document.rtf_figure)
        chunks = []
        for i, figure in enumerate(figures, 1):
            page = PageContext(
                page_number=i,
                total_pages=len(figures),
                data=pl.DataFrame(),
                is_first_page=i == 1,
                is_last_page=i == len(figures),
                col_widths=[],
            )
            chunks.extend(self.renderer.render(document, page, figure=figure))
        return chunks
