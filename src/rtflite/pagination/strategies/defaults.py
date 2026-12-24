from collections.abc import Mapping, Sequence
from itertools import groupby
from typing import Any

import polars as pl

from ..core import PageBreakCalculator, RTFPagination
from .base import PageContext, PaginationContext, PaginationStrategy, number_pages


class DefaultPaginationStrategy(PaginationStrategy):
    """Pagination strategy based on the number of lines, for tables without groups."""

    def paginate(self, context: PaginationContext) -> list[PageContext]:
        metadata = self._calculate_metadata(context).to_dict(as_series=False)
        pages = []
        for page_number, group in groupby(
            metadata["row_index"], key=metadata["page"].__getitem__
        ):
            rows = list(group)
            page = PageContext(
                page_number=page_number,
                data=context.df[rows],
                rows=rows,
                col_widths=context.col_widths,
                table_attrs=context.table_attrs,
            )
            self._add_labels(context, metadata, page)
            pages.append(page)

        if context.position is None:
            # Otherwise the pages of all tables are numbered together
            number_pages(pages)
        return pages

    def _calculate_metadata(self, context: PaginationContext) -> pl.DataFrame:
        page, body = context.rtf_page, context.rtf_body
        if page.width is None or page.height is None or page.margin is None:
            raise ValueError("The page has no width, height, or margin")
        if page.nrow is None or page.orientation is None:
            raise ValueError("The page has no number of rows or orientation")

        calculator = PageBreakCalculator(
            pagination=RTFPagination(
                page_width=page.width,
                page_height=page.height,
                margin=page.margin,
                nrow=page.nrow,
                orientation=page.orientation,
            )
        )
        return calculator.calculate_row_metadata(
            df=context.df,
            col_widths=context.col_widths,
            page_by=body.page_by,
            subline_by=body.subline_by,
            table_attrs=context.table_attrs,
            removed_column_indices=context.removed_column_indices,
            additional_rows_per_page=context.additional_rows_per_page,
            new_page=body.new_page,
            first_row_header=body.pageby_row == "first_row",
            repeat_labels=body.pageby_header,
            label_attrs=body,
            rows_per_page=body.rows_per_page,
            space=context.space,
            position=context.position,
        )

    def _add_labels(
        self,
        context: PaginationContext,
        metadata: Mapping[str, Sequence[Any]],
        page: PageContext,
    ) -> None:
        """Add the labels of the groups on a page."""
