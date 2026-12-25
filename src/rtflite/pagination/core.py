from __future__ import annotations

import math
import sys
import warnings
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from functools import cache, partial
from types import FrameType
from typing import Any

import polars as pl
from pydantic import BaseModel, ConfigDict, Field

from ..attributes import TableAttributes, lookup_value
from ..core.constants import RTFConstants
from ..services.grouping_service import NO_LABEL, get_group_starts, get_label_rows
from ..strwidth import FREE_WIDTH, get_line_count, measure_lines
from ..text_conversion import convert_text, replace_carriage_returns

# Width that is not available for text in inches, on both sides together
_PADDING = 0.2

# Name of the lines that are reserved for labels at the top of a page
PAGE_BY_LABELS = "page_by labels"

# Packages with code that is not the location of a warning
_INTERNAL_PACKAGES = ("rtflite", "pydantic")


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


class PageSpace(BaseModel):
    """Lines of a page, and the lines that are not available for rows of a table"""

    nrow: int = Field(..., description="Lines of a page")
    components: dict[str, int] = Field(
        default_factory=dict,
        description=(
            "Lines of each component that is not a row of the table, such as titles "
            "and column headers"
        ),
    )
    locations: dict[str, str] = Field(
        default_factory=dict,
        description="Pages with a component: 'all' (the default), 'first', or 'last'",
    )

    @property
    def reserved(self) -> int:
        """Lines for the labels that are repeated at the top of a page."""
        return self.components.get(PAGE_BY_LABELS, 0)

    def available(self, first: bool = False, last: bool = False) -> int:
        """Get the lines for the rows of a table on a page of the document."""
        displayed = {"all": True, "first": first, "last": last}
        return self.nrow - sum(
            lines
            for name, lines in self.components.items()
            if displayed[self.locations.get(name, "all")]
        )

    def check(self, available: int, n_rows: int = 1) -> None:
        """Check that there is space for a row, or for a table without rows.

        Raises:
            ValueError: If there are not enough lines for the rows of a table.
        """
        if available < n_rows:
            components = ", ".join(
                f"{name} ({lines})"
                for name, lines in self.components.items()
                if lines and (n_rows or name != PAGE_BY_LABELS)
            )
            row = "one row of the table and " if n_rows else ""
            raise ValueError(
                f"Increase `nrow` of `RTFPage`. It is {self.nrow}, but at least "
                f"{self.nrow + n_rows - available} lines are required for {row}"
                f"{components}"
            )


@dataclass
class PagePosition:
    """Page of a document, and the lines of the tables that are already on it"""

    page: int = 1
    lines: int = 0

    def start_page(self) -> None:
        """Start a new page, unless the current page is empty."""
        if self.lines:
            self.page += 1
            self.lines = 0


@dataclass
class RowLines:
    """Number of lines of a row, and of the `page_by` labels above it"""

    row: int
    labels: list[int]  # Labels of the groups that start with this row
    repeated: int  # Other labels that are displayed if a page starts with this row
    starts_section: bool  # Whether the row is always on a new page

    @property
    def total(self) -> int:
        return self.row + sum(self.labels)


def assign_pages(
    rows: Sequence[RowLines], space: PageSpace, position: PagePosition
) -> list[int]:
    """Assign rows to pages like r2rtf.

    A row is on a new page if it does not fit on the current page with its labels. No
    page has more lines than `nrow`, unless a row is higher than a page.

    Args:
        rows: Rows of a table
        space: Lines of the pages
        position: Page where the table starts. If the first row does not fit there, the
            position is changed to the next page.

    Returns:
        Page of each row

    Raises:
        ValueError: If a page has no space for a row
    """
    every_page = space.available()
    first_page = space.available(first=position.page == 1)
    lines = [every_page, first_page, space.available(last=True)]
    if len(rows) == 1 and position.page == 1 and not position.lines:
        lines.append(space.available(first=True, last=True))
    space.check(min(lines))

    def start_page(row: RowLines, available: int, unused: int = 0) -> int:
        """Count the lines of the first row of a page that are not reserved lines.

        Labels that do not fit in the unused lines of the page before use the reserved
        lines, so the page has space for the same number of rows as other pages.
        """
        movable = max(0, min(sum(row.labels), space.reserved - row.repeated))
        used = row.total + max(0, row.repeated - space.reserved)
        moved = max(0, min(movable, unused))
        if used - moved > available:
            moved = min(movable, moved + available)
        return used - moved

    available = first_page - position.lines
    used = start_page(rows[0], available)
    if position.lines and used > available:
        position.start_page()
        available = every_page
        used = start_page(rows[0], available)

    pages = [position.page]
    for row in rows[1:]:
        if row.starts_section:
            used = start_page(row, every_page)
            pages.append(pages[-1] + 1)
            available = every_page
        elif used + row.total > available:
            used = start_page(row, every_page, unused=available - used)
            pages.append(pages[-1] + 1)
            available = every_page
        else:
            used += row.total
            pages.append(pages[-1])

    n_moved = _count_moved_rows(rows, pages, space, position)
    return [page + (i >= len(rows) - n_moved) for i, page in enumerate(pages)]


def _count_moved_rows(
    rows: Sequence[RowLines],
    pages: Sequence[int],
    space: PageSpace,
    position: PagePosition,
) -> int:
    """Count the rows that are moved to a new page if the last page has too many lines.

    Up to three rows, including labels, are moved together.
    """
    page = pages[-1]
    is_first = page == 1
    lines_before = position.lines if page == position.page else 0
    last_rows = [row for row, number in zip(rows, pages, strict=True) if number == page]

    # Like in r2rtf, the reserved lines are not used to check the space
    used = sum(row.total for row in last_rows)
    used += max(0, last_rows[0].repeated - space.reserved)
    if used + lines_before <= space.available(first=is_first, last=True):
        return 0

    n_moved, lines, n_rows = 1, 0, 0
    for n, row in enumerate(reversed(last_rows), 1):
        # If all rows are moved from the first page, the new page is the first page
        is_same_page = is_first and not lines_before and n == len(last_rows)
        available = space.available(first=is_same_page, last=True) + space.reserved
        lines += row.total
        if lines + row.repeated <= available:
            n_moved = n
        n_rows += 1 + len(row.labels)
        if n_rows >= 3:
            break
    if n_moved == len(last_rows) and not lines_before:
        # The page would be empty, and the new page has the same space
        return 0
    return n_moved


def assign_fixed_pages(
    rows: Sequence[RowLines],
    rows_per_page: Sequence[int],
    space: PageSpace,
) -> list[int]:
    """Assign a fixed number of rows to each page.

    Args:
        rows: Rows of a table
        rows_per_page: Number of rows on each page. The last number is used for all
            other pages.
        space: Lines of the pages, for a warning if a page has more lines

    Returns:
        Page of each row
    """
    pages: list[int] = []
    page, n_rows = 1, 0
    for row in rows:
        is_full = n_rows == rows_per_page[min(page, len(rows_per_page)) - 1]
        if n_rows and (is_full or row.starts_section):
            page, n_rows = page + 1, 0
        n_rows += 1
        pages.append(page)

    too_long = [
        str(page)
        for page, lines in count_page_lines(rows, pages).items()
        if lines
        > space.available(first=page == 1, last=page == pages[-1]) + space.reserved
    ]
    if too_long:
        warn_long_pages(too_long, space.nrow)
    return pages


def warn_long_pages(pages: Sequence[str], nrow: int) -> None:
    """Warn that pages defined by the user have too many lines.

    The location of the warning is the line of the user's program that encodes the
    document. The default filter of Python displays the same warning for the same line
    only once. Without a registry, it is displayed for each document, also in a loop.
    """
    frame = sys._getframe(1)
    while frame.f_back and _get_module(frame).split(".")[0] in _INTERNAL_PACKAGES:
        frame = frame.f_back
    warnings.warn_explicit(
        f"Page {', '.join(pages)} defined by `rows_per_page` has more lines than "
        f"`nrow` of `RTFPage` ({nrow})",
        category=UserWarning,
        filename=frame.f_code.co_filename,
        lineno=frame.f_lineno,
        module=_get_module(frame),
    )


def _get_module(frame: FrameType) -> str:
    """Get the name of the module of a frame, like `warnings.warn()`."""
    return frame.f_globals.get("__name__") or "<string>"


def count_page_lines(rows: Sequence[RowLines], pages: Sequence[int]) -> dict[int, int]:
    """Count the lines of the rows and labels on each page."""
    lines: dict[int, int] = {}
    for row, page in zip(rows, pages, strict=True):
        lines[page] = lines.get(page, row.repeated) + row.total
    return lines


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

        The estimate uses the font, font size, indentation, and line spacing of the
        cells. There is no estimate if the attributes have a value for `cell_nrow`.

        Args:
            df: Data of the columns that are displayed in the table
            col_widths: Width of each column in inches
            table_attrs: Attributes of the table
            font_size: Font size in points if there are no attributes

        Returns:
            Number of lines for each row
        """
        return [
            _count_row_lines(values, col_widths, table_attrs, row, font_size=font_size)
            for row, values in enumerate(df.iter_rows())
        ]

    def calculate_row_metadata(
        self,
        df: pl.DataFrame,
        col_widths: Sequence[float],
        page_by: Sequence[str] | None = None,
        subline_by: Sequence[str] | None = None,
        table_attrs: TableAttributes | None = None,
        removed_column_indices: Sequence[int] | None = None,
        font_size: float = 9,
        new_page: bool = False,
        first_row_header: bool = False,
        repeat_labels: bool = True,
        label_attrs: TableAttributes | None = None,
        hidden_labels: Collection[str] = (),
        rows_per_page: Sequence[int] | None = None,
        space: PageSpace | None = None,
        position: PagePosition | None = None,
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
            new_page: Whether `page_by` groups start a new page
            first_row_header: Whether the first row is the label of a `page_by` group
            repeat_labels: Whether labels are repeated if a group continues on a page
            label_attrs: Attributes of all columns of the data, for the labels
            hidden_labels: `page_by` columns without rows for their values
            rows_per_page: Number of rows on each page, without rows that are labels.
                By default, `nrow` defines the pages.
            space: Lines of each component on a page. By default, all lines are rows.
            position: Page where the table starts. It is changed to the page where the
                table ends.

        Returns:
            Data frame with these columns for each row of the data:

            - `row_index`: number of the row
            - `data_rows`: lines of the row
            - `pageby_header_rows`: lines of the group labels above the row
            - `total_rows`: lines of the row and the labels
            - `page`: page number
            - `pageby_level`: index of the first `page_by` column with a new group in
                this row, or the number of `page_by` columns
            - `group_rows`: first row of the current group of each `page_by` column
            - `is_group_start`, `is_subline_start`: whether a new group starts here
            - `is_label`: whether the row is the label of its group

        Raises:
            ValueError: If a page has no space for a row
        """
        page_by, subline_by = page_by or [], subline_by or []
        space = space or PageSpace(nrow=self.pagination.nrow)
        position = position or PagePosition()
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
        levels = [max(0, start - n_subline) for start in starts]
        is_label = [False] * df.height
        if first_row_header:
            is_label = get_label_rows(df, page_by, subline_by)

        group_rows: list[list[int]] = []
        for row, level in enumerate(levels):
            outer = group_rows[-1][:level] if row else []
            group_rows.append(outer + [row] * (len(page_by) - level))

        if label_attrs is not None:
            # `cell_nrow` is the height of the rows below the labels
            label_attrs = label_attrs.model_copy(update={"cell_nrow": None})

        @cache
        def count_label_lines(row: int, level: int) -> int:
            """Count the lines of a label that starts in a row."""
            if first_row_header:
                return lines[row]
            column = df.columns.index(page_by[level])
            return _count_row_lines(
                [df[row, column]], col_widths[-1:], label_attrs, row, column, font_size
            )

        rows: list[RowLines] = []
        labels = [0] * df.height
        for row, groups in enumerate(group_rows):
            if is_label[row]:
                continue
            # First row and lines of each label that belongs to the row
            shown = [
                (first, count_label_lines(first, i))
                for i, first in enumerate(groups)
                if df[row, page_by[i]] != NO_LABEL and page_by[i] not in hidden_labels
            ]
            if first_row_header:
                # A row can be the label of several groups
                shown = list(dict.fromkeys(shown))
            start = row - 1 if row and is_label[row - 1] else row
            own = [n_lines for first, n_lines in shown if first == start]
            if not first_row_header:
                labels[row] = sum(own)
            rows.append(
                RowLines(
                    row=lines[row],
                    labels=own,
                    repeated=sum(n_lines for first, n_lines in shown if first != start)
                    if repeat_labels
                    else 0,
                    starts_section=starts[start] < (n_all if new_page else n_subline),
                )
            )

        pages: list[int] = []
        if rows:
            if rows_per_page:
                row_pages = assign_fixed_pages(rows, rows_per_page, space)
            else:
                row_pages = assign_pages(rows, space, position)
            if row_pages[-1] != position.page:
                position.page, position.lines = row_pages[-1], 0
            position.lines += count_page_lines(rows, row_pages)[position.page]

            # A label is on the page of the row below it
            remaining = iter(row_pages)
            pages = [0 if label else next(remaining) for label in is_label]
            pages = [page or pages[row + 1] for row, page in enumerate(pages)]

        return pl.DataFrame(
            {
                "row_index": range(df.height),
                "data_rows": lines,
                "pageby_header_rows": labels,
                "total_rows": [a + b for a, b in zip(lines, labels, strict=True)],
                "page": pages,
                "pageby_level": levels,
                "group_rows": group_rows,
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
                "group_rows": pl.List(pl.Int64),
                "is_group_start": pl.Boolean,
                "is_subline_start": pl.Boolean,
                "is_label": pl.Boolean,
            },
        )


def _get_attribute(
    attributes: Any, name: str, row: int, column: int, default: Any
) -> Any:
    value = lookup_value(getattr(attributes, name, None), row, column)
    return default if value is None else value


def _get_text_width(width: float, indent: float, cell_height: float | None) -> float:
    """Get the width of a cell that is available for its text in inches.

    `cell_height` is the space between the text of neighboring cells. If the cell is not
    wider than this space, the width is calculated without it.
    """
    padding = (cell_height or 0) + FREE_WIDTH
    text_width = width - padding - indent
    if padding > _PADDING and text_width + FREE_WIDTH > 1e-6:
        return max(text_width, 0.01)
    return width - _PADDING - indent


def _count_cell_lines(
    value: Any,
    width: float,
    attributes: Any,
    row: int,
    column: int,
    font_size: float = 9,
) -> float:
    """Estimate the lines of a value with the attributes of a cell.

    The line space `text_space` is a multiple of the height of a line.
    """
    get = partial(_get_attribute, attributes, row=row, column=column)
    return max(1, get("text_space", default=1)) * get_line_count(
        _get_text(value, get("text_convert", default=True)),
        width,
        font=get("text_font", default=1),
        font_size=get("text_font_size", default=font_size),
        indent=get("text_indent_first", default=0) / RTFConstants.TWIPS_PER_INCH,
        text_format=get("text_format", default=""),
    )


def _count_row_lines(
    values: Sequence[Any],
    widths: Sequence[float],
    attributes: Any,
    row: int = 0,
    first_column: int = 0,
    font_size: float = 9,
) -> int:
    """Estimate the lines of a table row, which are the lines of its highest cell.

    Args:
        values: Values of the cells
        widths: Width of each cell in inches
        attributes: Attributes of the table, or None
        row: Row of the attributes
        first_column: Column of the attributes for the first cell
        font_size: Font size in points if there are no attributes
    """
    get = partial(_get_attribute, attributes, row=row, default=0)
    columns = range(first_column, first_column + len(values))
    if cell_nrow := max((get("cell_nrow", column=i) for i in columns), default=0):
        return cell_nrow

    n_lines: float = 1
    for column, value, width in zip(columns, values, widths, strict=False):
        indent = get("text_indent_left", column=column) + get(
            "text_indent_right", column=column
        )
        space = _get_text_width(
            width,
            indent / RTFConstants.TWIPS_PER_INCH,
            get("cell_height", column=column),
        )
        n_lines = max(
            n_lines,
            _count_cell_lines(value, space, attributes, row, column, font_size),
        )
    return math.ceil(n_lines)


def _get_text(value: Any, convert: bool) -> str:
    """Get the text of a value with the line breaks and symbols that are displayed."""
    text = "" if value is None else replace_carriage_returns(str(value))
    if not convert:
        return text.replace("\n", " ")
    return (convert_text(text) or "") if "\\" in text else text


def count_text_lines(component: Any, width: float, indent: float = 0) -> int:
    """Estimate the lines of a title, subline, footnote, or source.

    Args:
        component: Text component of a document
        width: Width of the page without margins in inches, or of the table for text in
            a table
        indent: Space between the page margin and the table in inches, for text that is
            aligned with the side of the table, but not in a table

    Returns:
        Number of lines, 0 without text
    """
    if component is None or not component.text:
        return 0
    if cell_nrow := getattr(component, "cell_nrow", None):
        return sum(value for row in cell_nrow for value in row)

    n_lines: float = 0
    for i, value in enumerate(component.text):
        line_space = max(1, lookup_value(component.text_space, i) or 1)
        text = _get_text(value, lookup_value(component.text_convert, i))
        font, font_size, text_format = (
            lookup_value(getattr(component, name), i)
            for name in ("text_font", "text_font_size", "text_format")
        )
        first, left, right = (
            (lookup_value(getattr(component, f"text_indent_{name}"), i) or 0)
            / RTFConstants.TWIPS_PER_INCH
            for name in ("first", "left", "right")
        )
        if getattr(component, "as_table", False):
            space = _get_text_width(
                width, left + right, lookup_value(component.cell_height, i)
            )
            n_lines += line_space * get_line_count(
                text, space, font, font_size, first, text_format or ""
            )
            continue
        space = width - _PADDING
        if hasattr(component, "as_table"):
            space -= left + right
            if lookup_value(component.text_justification, i) in ("l", "r"):
                space -= indent
        n_lines += line_space * sum(
            max(1, math.ceil(line_width / space)) if space > 0 else 1
            for _, line_width in measure_lines(
                text, font, font_size, text_format or "", first
            )
        )
    return math.ceil(n_lines)


def count_header_lines(header: Any, width: float) -> int:
    """Estimate the lines of a column header in a table with a width in inches."""
    if not header.text:
        return 0
    widths = header.col_rel_width or [1.0]
    if len(widths) == 1:
        widths = widths * len(header.text)
    return _count_row_lines(
        header.text,
        [width * relative / sum(widths) for relative in widths],
        header,
    )


def count_subline_by_lines(
    df: pl.DataFrame, columns: Sequence[str], attributes: Any, width: float
) -> int:
    """Estimate the lines of the `subline_by` labels, which are the same on each page.

    Args:
        df: Data of the table
        columns: Columns with the labels
        attributes: Attributes of all columns
        width: Width of the page without margins in inches

    Returns:
        Lines of the group that has the most lines
    """
    return max(
        (
            math.ceil(
                sum(
                    _count_cell_lines(
                        df[row, name],
                        width - _PADDING,
                        attributes,
                        row,
                        df.columns.index(name),
                    )
                    for name in columns
                )
            )
            for row, start in enumerate(get_group_starts(df, columns))
            if start < len(columns)
        ),
        default=0,
    )
