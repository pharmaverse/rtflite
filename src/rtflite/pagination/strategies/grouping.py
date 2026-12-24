from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import polars as pl

from ...services.grouping_service import NO_LABEL
from .base import PageContext, PaginationContext
from .defaults import DefaultPaginationStrategy


class PageByStrategy(DefaultPaginationStrategy):
    """Pagination strategy with labels between the rows of a table (page_by).

    The options are the ones of r2rtf:

    - `new_page`: every group starts a new page.
    - `pageby_row`: the label is a row with the value of the column (`"column"`), or the
      first row of the group (`"first_row"`).
    - `pageby_header`: the label is repeated on every page of the group.
    """

    def _add_labels(
        self,
        context: PaginationContext,
        metadata: Mapping[str, Sequence[Any]],
        page: PageContext,
    ) -> None:
        body = context.rtf_body
        page_by = body.page_by
        if not page_by:
            return

        first = page.rows[0]

        def get_labels(row: int, level: int) -> dict[str, Any]:
            """Get the labels of a row for the columns starting at a level."""
            groups = {
                column: group_row
                for column, group_row in zip(
                    page_by[level:],
                    metadata["group_rows"][row][level:],
                    strict=True,
                )
                if context.df[column][row] != NO_LABEL
            }
            return {
                # A label has the attributes of the first row of its group
                "group_rows": groups,
                "group_values": self._get_group_values(context.df, groups, row),
            }

        repeated = get_labels(
            first, 0 if body.pageby_header else metadata["pageby_level"][first]
        )
        if body.pageby_row == "first_row":
            is_label = metadata["is_label"]
            if body.pageby_header:
                # A row can be the label of several groups
                labels = {row for row in repeated["group_rows"].values() if row < first}
                page.rows = [*sorted(labels), *page.rows]
                page.data = context.df[page.rows]
            page.label_rows = [i for i, row in enumerate(page.rows) if is_label[row]]
            return

        page.pageby_header_info = {"row": first, **repeated}
        page.group_boundaries = [
            {
                "absolute_row": row,
                "page_relative_row": i,
                **get_labels(row, metadata["pageby_level"][row]),
            }
            for i, row in enumerate(page.rows)
            if i > 0 and metadata["is_group_start"][row]
        ]

    @staticmethod
    def _get_group_values(
        df: pl.DataFrame, columns: Iterable[str], row: int
    ) -> dict[str, Any]:
        return {column: df[column][row] for column in columns}


class SublineStrategy(PageByStrategy):
    """Pagination strategy for subline_by (new page and header for each group)."""

    def _add_labels(
        self,
        context: PaginationContext,
        metadata: Mapping[str, Sequence[Any]],
        page: PageContext,
    ) -> None:
        super()._add_labels(context, metadata, page)
        # The label has the attributes of the first row of the group
        row = page.rows[-1]
        while not metadata["is_subline_start"][row]:
            row -= 1
        page.subline_header = {
            "row": row,
            "group_values": self._get_group_values(
                context.df,
                [
                    column
                    for column in context.rtf_body.subline_by or []
                    if context.df[column][row] != NO_LABEL
                ],
                row,
            ),
        }
