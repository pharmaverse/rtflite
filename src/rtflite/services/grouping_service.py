"""
Groups of rows defined by `group_by`, `page_by`, and `subline_by`.

Like in r2rtf, the variables are a hierarchy in the order `subline_by`, `page_by`, and
`group_by`. A variable starts a new group if its value, or the value of a variable
before it, is not the same as in the row above.
"""

from collections.abc import Collection, Sequence
from itertools import pairwise
from typing import Any

import polars as pl

from ..dataframe import format_data

# Value of a `page_by` column for rows without a label
NO_LABEL = "-----"


def get_group_starts(df: pl.DataFrame, columns: Sequence[str]) -> list[int]:
    """Get the number of the first column with a new value for each row.

    The result is the number of columns if all values are the same as in the row above.
    Null is a value like any other.
    """
    if not columns:
        return [0] * df.height
    rows = df.select(columns).rows()
    return [0] * min(1, len(rows)) + [
        next(
            (i for i, (a, b) in enumerate(zip(last, row, strict=True)) if a != b),
            len(columns),
        )
        for last, row in pairwise(rows)
    ]


def get_label_rows(
    df: pl.DataFrame, page_by: Sequence[str], subline_by: Sequence[str]
) -> list[bool]:
    """Find the rows that are labels with `pageby_row="first_row"`.

    These are the first rows of all `page_by` groups with a label.

    Raises:
        ValueError: If a group has no row below its label.
    """
    n_all = len(subline_by) + len(page_by)
    starts = get_group_starts(df, [*subline_by, *page_by])
    is_label = [False] * df.height
    for row, start in enumerate(starts):
        for column in page_by[max(0, start - len(subline_by)) :]:
            if df[column][row] == NO_LABEL:
                continue
            if row == df.height - 1 or starts[row + 1] < n_all:
                raise ValueError(
                    '`pageby_row="first_row"` uses the first row of each group as its '
                    f"label, but the group {df[column][row]!r} of '{column}' has no "
                    'row below its label. Use `pageby_row="column"` to display the '
                    "values of the column."
                )
            is_label[row] = True
    return is_label


class GroupingService:
    """Service to validate groups, and to hide repeated values of `group_by` columns"""

    def enhance_group_by(
        self,
        df: pl.DataFrame,
        group_by: Sequence[str] | None = None,
        parents: Sequence[str] | None = None,
        first_rows: Collection[int] = (),
    ) -> pl.DataFrame:
        """Replace repeated values of `group_by` columns with null

        A value is displayed if it is not the same as in the row above, or if there is a
        new group of a column with a higher level. The rows of each group must be
        together in the table, see `validate_data_sorting()`. This is not checked here,
        because groups that are not next to each other can be on the same page.

        Args:
            df: Rows of a table on one page
            group_by: Columns with repeated values in hierarchical order
            parents: Columns with a higher level than all `group_by` columns
            first_rows: Rows that display all values

        Returns:
            Data frame with values only in the first row of each group
        """
        if not group_by or df.is_empty():
            return df

        parents = parents or []
        starts = get_group_starts(df, [*parents, *group_by])
        return df.with_columns(
            pl.Series(
                column,
                [
                    value if start <= level or row in first_rows else None
                    for row, (value, start) in enumerate(
                        zip(df[column], starts, strict=True)
                    )
                ],
                dtype=df[column].dtype,
            )
            for level, column in enumerate(group_by, start=len(parents))
        )

    def validate_data_sorting(
        self,
        df: pl.DataFrame,
        group_by: Sequence[str] | None = None,
        page_by: Sequence[str] | None = None,
        subline_by: Sequence[str] | None = None,
        first_row_header: bool = False,
    ) -> None:
        """Validate that the rows of each group are together

        Values of a variable can be repeated in different groups of the variables before
        it, and there can be several `page_by` groups without a label. The groups do not
        need to be in alphabetical order.

        Args:
            df: Input DataFrame to validate
            group_by: List of group_by columns (optional)
            page_by: List of page_by columns (optional)
            subline_by: List of subline_by columns (optional)
            first_row_header: Whether the first row of each `page_by` group is its label

        Raises:
            ValueError: If columns are missing or used twice, if rows of a group are not
                together, if a label is null, or if a group has only a label
        """
        columns = [*(subline_by or []), *(page_by or []), *(group_by or [])]
        if not columns:
            return

        self._validate_no_overlapping_grouping_vars(group_by, page_by, subline_by)

        missing_cols = [col for col in columns if col not in df.columns]
        if missing_cols:
            raise ValueError(f"Grouping columns not found in DataFrame: {missing_cols}")
        if df.is_empty():
            return

        # Like in r2rtf, the text of the values defines the groups, so 0.3 and 0.1 + 0.2
        # are the same group. NaN has no text.
        df = format_data(df.select(columns))
        for name, names in (("page_by", page_by), ("subline_by", subline_by)):
            for column in names or []:
                if df[column].null_count():
                    raise ValueError(
                        f"`{name}` column '{column}' has missing values, which cannot "
                        "be the label of a group. Please replace them"
                        + (
                            f', for example with "{NO_LABEL}" for rows without a label.'
                            if name == "page_by"
                            else "."
                        )
                    )

        starts = get_group_starts(df, columns)
        for level, column in enumerate(columns):
            seen: set[Any] = set()
            for row, (value, start) in enumerate(zip(df[column], starts, strict=True)):
                if start < level:
                    seen.clear()
                if start > level or (column in (page_by or []) and value == NO_LABEL):
                    continue
                if value in seen:
                    values = ", ".join(
                        f"{name} is missing" if text is None else f"{name}={text!r}"
                        for name in columns[: level + 1]
                        for text in [df[name][row]]
                    )
                    raise ValueError(
                        f"Data is not properly grouped by '{column}'. Row {row + 1} "
                        f"has the same values as an earlier group ({values}). Please "
                        "reorder the data so that the rows of each group are together."
                    )
                seen.add(value)

        if first_row_header and page_by:
            get_label_rows(df, page_by, subline_by or [])

    def _validate_no_overlapping_grouping_vars(
        self,
        group_by: Sequence[str] | None = None,
        page_by: Sequence[str] | None = None,
        subline_by: Sequence[str] | None = None,
    ) -> None:
        """Validate that grouping variables don't overlap between different types

        Based on r2rtf validation logic to prevent conflicts between
        group_by, page_by, and subline_by parameters.

        Args:
            group_by: List of group_by columns (optional)
            page_by: List of page_by columns (optional)
            subline_by: List of subline_by columns (optional)

        Raises:
            ValueError: If there are overlapping variables between grouping types, or
                if a variable is more than once in one of them
        """
        # Convert None to empty lists for easier processing
        group_by = group_by or []
        page_by = page_by or []
        subline_by = subline_by or []

        for name, names in (
            ("subline_by", subline_by),
            ("page_by", page_by),
            ("group_by", group_by),
        ):
            if repeated := sorted({x for x in names if list(names).count(x) > 1}):
                raise ValueError(f"`{name}` has columns more than once: {repeated}")

        # Check for overlaps between each pair
        overlaps = []

        # group_by vs page_by
        group_page_overlap = set(group_by) & set(page_by)
        if group_page_overlap:
            overlaps.append(f"group_by and page_by: {sorted(group_page_overlap)}")

        # group_by vs subline_by
        group_subline_overlap = set(group_by) & set(subline_by)
        if group_subline_overlap:
            overlaps.append(f"group_by and subline_by: {sorted(group_subline_overlap)}")

        # page_by vs subline_by
        page_subline_overlap = set(page_by) & set(subline_by)
        if page_subline_overlap:
            overlaps.append(f"page_by and subline_by: {sorted(page_subline_overlap)}")

        if overlaps:
            overlap_details = "; ".join(overlaps)
            raise ValueError(
                "Overlapping variables found between grouping parameters: "
                f"{overlap_details}. Each variable can only be used in one "
                "grouping parameter (group_by, page_by, or subline_by)."
            )


# Create a singleton instance for easy access
grouping_service = GroupingService()
