from collections.abc import Mapping, Sequence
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
        if not body.page_by:
            return

        first = page.rows[0]
        if body.pageby_row == "first_row":
            is_label = metadata["is_label"]
            if body.pageby_header and not metadata["is_group_start"][first]:
                label = first
                while not metadata["is_group_start"][label]:
                    label -= 1
                if is_label[label]:
                    page.rows = [label, *page.rows]
                    page.data = context.df[page.rows]
            page.label_rows = [i for i, row in enumerate(page.rows) if is_label[row]]
            return

        def get_labels(row: int, level: int) -> dict[str, Any]:
            return self._get_group_values(context.df, body.page_by or [], row, level)

        level = 0 if body.pageby_header else metadata["pageby_level"][first]
        page.pageby_header_info = {
            "row": first,
            "group_values": get_labels(first, level),
        }
        page.group_boundaries = [
            {
                "absolute_row": row,
                "page_relative_row": i,
                "group_values": get_labels(row, metadata["pageby_level"][row]),
            }
            for i, row in enumerate(page.rows)
            if i > 0 and metadata["is_group_start"][row]
        ]

    @staticmethod
    def _get_group_values(
        df: pl.DataFrame, columns: Sequence[str], row: int, level: int = 0
    ) -> dict[str, Any]:
        """Get the labels of a row for the columns starting at a level."""
        return {
            column: value
            for column in columns[level:]
            if (value := df[column][row]) != NO_LABEL
        }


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
                context.df, context.rtf_body.subline_by or [], row
            ),
        }
