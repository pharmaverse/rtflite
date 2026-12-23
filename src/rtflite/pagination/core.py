from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from typing import Any

import polars as pl
from pydantic import BaseModel, ConfigDict, Field

from ..attributes import TableAttributes, lookup_value
from ..core.constants import RTFConstants
from ..services.grouping_service import NO_LABEL, get_group_starts
from ..strwidth import get_line_count, get_string_width, get_wrapped_line_count

# Space between the borders and the text of a cell in inches, on both sides together
_CELL_PADDING = 0.2


class RTFPagination(BaseModel):
    """Page settings for the calculation of page breaks"""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    page_width: float = Field(..., description="Page width in inches")
    page_height: float = Field(..., description="Page height in inches")
    margin: Sequence[float] = Field(
        ..., description="Page margins [left, right, top, bottom, header, footer]"
    )
    nrow: int = Field(..., description="Maximum rows per page")
    orientation: str = Field(..., description="Page orientation")


class PageCounter:
    """Assigns pages to rows in the order of a document.

    Like in r2rtf, the page is the total number of lines divided by the lines per page.
    A row with several lines at the end of a page is on the page of its last line.
    """

    def __init__(self, lines_per_page: int) -> None:
        self.lines_per_page = max(1, lines_per_page)
        self.lines_of_pages: dict[int, int] = {}
        self._first_page = 1
        self._lines = 0

    @property
    def page(self) -> int:
        """Page of the last row."""
        return self._first_page + max(0, self._lines - 1) // self.lines_per_page

    @property
    def is_new_page(self) -> bool:
        """Whether there are no rows on the current page."""
        return self._lines == 0

    def start_page(self) -> None:
        """Start a new page, unless the current page is empty."""
        if not self.is_new_page:
            self._first_page = self.page + 1
            self._lines = 0

    def add(self, lines: int) -> int:
        """Add a row and get its page."""
        self._lines += lines
        return self.page

    def record(self, page: int, lines: int) -> None:
        """Record the lines that are displayed on a page."""
        self.lines_of_pages[page] = self.lines_of_pages.get(page, 0) + lines


class PageBreakCalculator(BaseModel):
    """Calculates the number of lines and the page of each row of a table"""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    pagination: RTFPagination = Field(..., description="Pagination configuration")

    def calculate_content_rows(
        self,
        df: pl.DataFrame,
        col_widths: Sequence[float],
        table_attrs: TableAttributes | None = None,
        font_size: float = 9,
    ) -> list[int]:
        """Estimate the number of lines of each row

        The estimate uses the font, font size, and indentation of each cell. It is at
        least the value of `cell_nrow`.

        Args:
            df: Data of the columns that are displayed in the table
            col_widths: Width of each column in inches
            table_attrs: Attributes of the table
            font_size: Font size in points if there are no attributes

        Returns:
            Number of lines for each row
        """
        lines = [1] * df.height
        for column, (series, width) in enumerate(zip(df, col_widths, strict=False)):
            for row, value in enumerate(series):
                lines[row] = max(
                    lines[row],
                    _count_cell_lines(
                        "" if value is None else str(value),
                        width,
                        table_attrs,
                        row,
                        column,
                        font_size,
                    ),
                )
        return lines

    def calculate_row_metadata(
        self,
        df: pl.DataFrame,
        col_widths: Sequence[float],
        page_by: Sequence[str] | None = None,
        subline_by: Sequence[str] | None = None,
        table_attrs: TableAttributes | None = None,
        removed_column_indices: Sequence[int] | None = None,
        font_size: float = 9,
        additional_rows_per_page: int = 0,
        new_page: bool = False,
        first_row_header: bool = False,
        additional_rows_last_page: int | None = None,
        counter: PageCounter | None = None,
    ) -> pl.DataFrame:
        """Assign a page to each row of the data, like r2rtf.

        Args:
            df: Data of the table, including the columns that are not displayed
            col_widths: Position of the right edge of each displayed column in inches
            page_by: Columns with the labels of groups
            subline_by: Columns with the labels of groups that start a new page
            table_attrs: Attributes of the displayed columns
            removed_column_indices: Columns that are not displayed
            font_size: Font size in points if there are no attributes
            additional_rows_per_page: Lines on every page that are not table rows, for
                example titles and column headers
            new_page: Whether `page_by` groups start a new page
            first_row_header: Whether the first row is the label of a `page_by` group
            additional_rows_last_page: Lines on the last page that are not table rows,
                if this is the last table of the document
            counter: Lines and pages before this table, if there are any

        Returns:
            Data frame with these columns for each row of the data:

            - `row_index`: number of the row
            - `data_rows`: lines of the row
            - `pageby_header_rows`: lines of the group labels above the row
            - `total_rows`: lines of the row and the labels
            - `page`: page number. Numbers can be missing if a row has more lines than
              fit on a page.
            - `pageby_level`: number of the first `page_by` column that starts a new
              group at this row, or the number of `page_by` columns
            - `is_group_start`, `is_subline_start`: whether a new group starts here
            - `is_label`: whether the row is the label of its group
        """
        page_by, subline_by = page_by or [], subline_by or []
        counter = counter or PageCounter(
            self.pagination.nrow - additional_rows_per_page
        )
        removed = set(removed_column_indices or [])
        lines = self.calculate_content_rows(
            df.select(name for i, name in enumerate(df.columns) if i not in removed),
            [
                right - left
                for left, right in zip([0, *col_widths], col_widths, strict=False)
            ],
            table_attrs,
            font_size,
        )

        starts = get_group_starts(df, [*subline_by, *page_by])
        n_subline, n_all = len(subline_by), len(subline_by) + len(page_by)
        is_label = [False] * df.height
        if first_row_header and page_by:
            is_label = [
                start < n_all and label != NO_LABEL
                for start, label in zip(starts, df[page_by[-1]], strict=True)
            ]

        pages: list[int] = []
        labels: list[int] = []
        first_row = 0
        for row, start in enumerate(starts):
            if start < n_subline or (new_page and start < n_all):
                counter.start_page()
                first_row = row
            if is_label[row]:
                # Like in r2rtf, a label has one line
                lines[row] = 1
            labels.append(
                0 if first_row_header else max(0, n_all - max(start, n_subline))
            )
            # Labels are on the page of the row below them
            pages.append(counter.add(labels[row] + lines[row]))
        for row in range(df.height - 2, -1, -1):
            if is_label[row]:
                pages[row] = pages[row + 1]

        if additional_rows_last_page is not None and pages:
            n_lines = counter.lines_of_pages.get(pages[-1], 0) + sum(
                labels[row] + lines[row]
                for row, page in enumerate(pages)
                if page == pages[-1]
            )
            if n_lines > self.pagination.nrow - additional_rows_last_page:
                # Like in r2rtf, three rows are moved to make space for a footnote
                n_moved = 0
                for row in range(df.height - 1, first_row - 1, -1):
                    # Labels stay with the rows below them
                    if n_moved >= 3 and not is_label[row]:
                        break
                    pages[row] += 1
                    n_moved += 1 + labels[row]

        for page, n_labels, n_lines in zip(pages, labels, lines, strict=True):
            counter.record(page, n_labels + n_lines)

        return pl.DataFrame(
            {
                "row_index": range(df.height),
                "data_rows": lines,
                "pageby_header_rows": labels,
                "total_rows": [a + b for a, b in zip(lines, labels, strict=True)],
                "page": pages,
                "pageby_level": [max(0, start - n_subline) for start in starts],
                "is_group_start": [bool(page_by) and start < n_all for start in starts],
                "is_subline_start": [start < n_subline for start in starts],
                "is_label": is_label,
            },
            schema={
                "row_index": pl.Int64,
                "data_rows": pl.Int64,
                "pageby_header_rows": pl.Int64,
                "total_rows": pl.Int64,
                "page": pl.Int64,
                "pageby_level": pl.Int64,
                "is_group_start": pl.Boolean,
                "is_subline_start": pl.Boolean,
                "is_label": pl.Boolean,
            },
        )


def _count_cell_lines(
    text: str,
    width: float,
    attributes: Any,
    row: int,
    column: int,
    font_size: float = 9,
    count: Callable[..., int] = get_line_count,
) -> int:
    """Estimate the lines of a table cell with a width in inches."""

    def get(name: str, default: Any) -> Any:
        value = lookup_value(getattr(attributes, name, None), row, column)
        return default if value is None else value

    indent = get("text_indent_left", 0) + get("text_indent_right", 0)
    n_lines = count(
        text,
        width - _CELL_PADDING - indent / RTFConstants.TWIPS_PER_INCH,
        font=get("text_font", 1),
        font_size=get("text_font_size", font_size),
    )
    return max(n_lines, get("cell_nrow", 1))


def count_text_lines(component: Any, width: float, indent: float = 0) -> int:
    """Estimate the lines of a title, subline, footnote, or source.

    Args:
        component: Text component of a document
        width: Width of the page without margins in inches
        indent: Space between the page margin and the table in inches, for text that is
            not in a table

    Returns:
        Number of lines, 0 without text
    """
    if component is None or not component.text:
        return 0

    n_lines = 0
    for i, text in enumerate(component.text):
        values: list[Any] = [
            lookup_value(getattr(component, name), i) or 0
            for name in (
                "text_font",
                "text_font_size",
                "text_indent_first",
                "text_indent_left",
                "text_indent_right",
            )
        ]
        font, font_size, first, left, right = values
        first /= RTFConstants.TWIPS_PER_INCH
        space = width - _CELL_PADDING
        if hasattr(component, "as_table"):
            space -= indent + (left + right) / RTFConstants.TWIPS_PER_INCH
            if component.as_table:
                n_lines += get_wrapped_line_count(text, space, font, font_size, first)
                continue
        text_width = get_string_width(text, font, font_size) + first
        n_lines += math.ceil(text_width / space) if space > 0 else 1
    return max(1, n_lines)


def count_header_lines(header: Any, width: float) -> int:
    """Estimate the lines of a column header in a table with a width in inches."""
    if not header.text:
        return 0
    widths = header.col_rel_width or [1.0]
    if len(widths) == 1:
        widths = widths * len(header.text)
    return max(
        _count_cell_lines(
            text or "",
            width * relative / sum(widths),
            header,
            0,
            column,
            count=get_wrapped_line_count,
        )
        for column, (text, relative) in enumerate(zip(header.text, widths, strict=True))
    )
