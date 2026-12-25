"""Check and complete the settings of a document that depend on its data."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, cast

import polars as pl

from .attributes import check_length, describe_lengths
from .input import RTFBody, RTFColumnHeader, strip_spaces

if TYPE_CHECKING:
    from .encode import RTFDocument

_TEXT_COMPONENTS = (
    "rtf_page_header",
    "rtf_page_footer",
    "rtf_title",
    "rtf_subline",
    "rtf_footnote",
    "rtf_source",
)


def resolve_document(document: RTFDocument) -> RTFDocument:
    """Resolve column widths, headers, and attributes for the data of a document.

    The result is a copy, so that components can be used in several documents. In the
    copy, every body and header has a width for each of its columns, headers have text,
    and `rtf_column_header` has the format that belongs to `df`: a list of headers, or
    a list with the headers of each section.

    Args:
        document: Document with the settings of the user.

    Returns:
        A copy of the document to be encoded.

    Raises:
        ValueError: If the number of values of an argument does not match the data.
    """
    document._check_components()
    for name in _TEXT_COMPONENTS:
        _check_line_attributes(getattr(document, name), name)

    if document.df is None:
        return document.model_copy(
            update={
                name: component._as_figure_text()
                for name in ("rtf_footnote", "rtf_source")
                if (component := getattr(document, name)) is not None
            }
        )
    if isinstance(document.df, pl.DataFrame):
        body = cast(RTFBody, document.rtf_body)
        (headers,) = _group_headers(document.rtf_column_header, 1)
        body, headers = _resolve_section(
            document.df, body, headers, "rtf_body", "rtf_column_header"
        )
        return document.model_copy(
            update={"rtf_body": body, "rtf_column_header": headers}
        )

    bodies = cast(list[RTFBody], document.rtf_body)
    sections = [
        _resolve_section(df, body, headers, f"rtf_body[{i}]", f"rtf_column_header[{i}]")
        for i, (df, body, headers) in enumerate(
            zip(document.df, bodies, _get_section_headers(document), strict=True)
        )
    ]
    return document.model_copy(
        update={
            "rtf_body": [body for body, _ in sections],
            "rtf_column_header": [headers for _, headers in sections],
        }
    )


def find_displayed_tables(document: RTFDocument) -> list[int]:
    """Find the tables of a document with a list of data frames that are displayed.

    Like in r2rtf, a table without rows and column header is not displayed.
    """
    dfs = cast(list[pl.DataFrame], document.df)
    bodies = cast(list[RTFBody], document.rtf_body)
    return [
        i
        for i, (df, body, headers) in enumerate(
            zip(dfs, bodies, _get_section_headers(document), strict=True)
        )
        if df.height or any(_has_text(header, body, df.columns) for header in headers)
    ]


def _get_cell_attributes(component: Any) -> list[str]:
    """Get the names of the attributes that can be different for each cell."""
    return [
        name
        for name in type(component).model_fields
        if name.startswith(("text_", "border_", "cell_"))
    ]


def select_columns(attributes: Any, columns: Sequence[int], n_columns: int) -> Any:
    """Copy the attributes of a table with some of its columns."""

    def select(value: list[Any]) -> list[Any]:
        return [value[i] for i in columns] if len(value) == n_columns else value

    update = {
        name: [select(row) for row in getattr(attributes, name) or []] or None
        for name in _get_cell_attributes(attributes)
    }
    if attributes.col_rel_width is not None:
        update["col_rel_width"] = select(attributes.col_rel_width)
    return attributes.model_copy(update=update)


def select_rows(attributes: Any, rows: Sequence[int], n_rows: int) -> Any:
    """Copy the attributes of a table with some of its rows."""
    return attributes.model_copy(
        update={
            name: [value[row] for row in rows]
            for name in _get_cell_attributes(attributes)
            if (value := getattr(attributes, name)) and len(value) == n_rows > 1
        }
    )


def _get_section_headers(document: RTFDocument) -> list[list[RTFColumnHeader]]:
    """Get the headers of each table of a document with a list of data frames."""
    n_sections = len(cast(list[pl.DataFrame], document.df))
    headers: Any = document.rtf_column_header
    if "rtf_column_header" not in document.model_fields_set:
        # Each table has the names of its columns
        headers = [headers] * n_sections
    return _group_headers(headers, n_sections)


def _group_headers(headers: Any, n_sections: int) -> list[list[RTFColumnHeader]]:
    """Get the headers of each section of a document."""
    if not any(isinstance(item, list) for item in headers):
        # The headers belong to the first section
        headers = [header for header in headers if header is not None]
        return [headers, *([] for _ in range(n_sections - 1))]

    sections = [
        [header for header in section or [] if header is not None]
        for section in headers
    ]
    if n_sections == 1:
        return [[header for section in sections for header in section]]
    return sections


def _has_text(header: RTFColumnHeader, body: RTFBody, columns: Sequence[str]) -> bool:
    """Check if a header is displayed, which can have the names of the columns."""
    if header.text is not None:
        return bool(header.text)
    # The column names are not a header if the body sets `as_colheader=False`. Like in
    # r2rtf, there is no header if no column has a name.
    return body.as_colheader and any(body._displayed_columns(columns))


def _resolve_section(
    df: pl.DataFrame,
    body: RTFBody,
    headers: Sequence[RTFColumnHeader],
    body_name: str,
    header_name: str,
) -> tuple[RTFBody, list[RTFColumnHeader]]:
    from .services.grouping_service import grouping_service

    grouping_service.validate_data_sorting(
        df,
        group_by=body.group_by,
        page_by=body.page_by,
        subline_by=body.subline_by,
        first_row_header=body.pageby_row == "first_row",
    )
    displayed = body._displayed_columns(df.columns)
    is_displayed = [column in displayed for column in df.columns]
    body = _resolve_group_defaults(body, df.columns)
    is_subline = [column in (body.subline_by or []) for column in df.columns]
    body = _resolve_body(body, df.height, is_displayed, is_subline, body_name)

    col_rel_width = cast(list[float], body.col_rel_width)
    body_widths = [
        width for width, show in zip(col_rel_width, is_displayed, strict=True) if show
    ]
    resolved_headers = [
        _resolve_header(
            header, displayed, body_widths, is_displayed, f"{header_name}[{i}]"
        )
        for i, header in enumerate(headers)
        if _has_text(header, body, df.columns)
    ]
    return body, resolved_headers


def _resolve_group_defaults(body: RTFBody, columns: Sequence[str]) -> RTFBody:
    """Set the default attributes of the grouping columns, which are the ones of r2rtf.

    Group labels are left-aligned, and the rows of `page_by` groups have borders.
    """
    page_by, subline_by = body.page_by or [], body.subline_by or []
    if not page_by and not subline_by:
        return body

    group_defaults: dict[str, tuple[str, Sequence[str]]] = {
        "text_justification": ("l", [*subline_by, *page_by])
    }
    if body.pageby_row == "column":
        group_defaults["border_top"] = ("single", page_by)
        group_defaults["border_bottom"] = ("single", page_by)

    values = body._get_set_values()
    update = {
        name: [[default if column in group else row[0] for column in columns]]
        for name, (default, group) in group_defaults.items()
        if name not in values and (row := getattr(body, name)[0])
    }
    return body.model_copy(update=update)


def _resolve_body(
    body: RTFBody,
    n_rows: int,
    is_displayed: Sequence[bool],
    is_subline: Sequence[bool],
    name: str,
) -> RTFBody:
    """Check the attributes of the body.

    Attributes can have a value for each column of the data, or for each column of the
    table. In the result, the values belong to the columns of the data. Like in r2rtf,
    the widths can also leave out the `subline_by` columns only.
    """
    n_columns, n_displayed = len(is_displayed), sum(is_displayed)
    lengths = (1, n_columns, n_displayed)

    def add_hidden(
        values: list[Any], default: Any, has_value: Sequence[bool] = is_displayed
    ) -> list[Any]:
        if len(values) == n_columns or len(values) != sum(has_value):
            return values
        remaining = iter(values)
        return [next(remaining) if value else default for value in has_value]

    update: dict[str, Any] = {}
    for attribute in _get_cell_attributes(body):
        value = getattr(body, attribute)
        if value is None:
            continue
        if len(value) != 1 and len(value) != n_rows:
            raise ValueError(
                f"{name}.{attribute} has {len(value)} rows, expected "
                f"{describe_lengths((1, n_rows))} (a tuple has one value for each "
                "row, a list has one value for each column)"
            )
        if value:
            check_length(f"{name}.{attribute}", len(value[0]), lengths, "column")
            update[attribute] = [add_hidden(row, row[0]) for row in value]

    widths = [1.0] if body.col_rel_width is None else body.col_rel_width
    without_subline = [not subline for subline in is_subline]
    check_length(
        f"{name}.col_rel_width",
        len(widths),
        (*lengths, sum(without_subline)),
        "column",
    )
    if len(widths) == 1:
        widths = widths * n_columns
    widths = add_hidden(add_hidden(widths, 1.0, without_subline), 1.0)
    _check_widths(
        [width for width, show in zip(widths, is_displayed, strict=True) if show], name
    )
    return body.model_copy(update={**update, "col_rel_width": widths})


def _check_widths(widths: Sequence[float], name: str) -> None:
    """Check that the displayed columns have a width."""
    if 0 in widths:
        raise ValueError(
            f"{name}.col_rel_width must be greater than 0 for the columns of the "
            "table. Only `page_by` and `subline_by` columns can have the width 0"
        )


def _resolve_header(
    header: RTFColumnHeader,
    column_names: Sequence[str],
    body_widths: Sequence[float],
    is_displayed: Sequence[bool],
    name: str,
) -> RTFColumnHeader:
    text = header.text
    if text is None:
        text = [strip_spaces(name) for name in column_names]
    n_cells = len(text)
    lengths = [1, n_cells]

    # The values can include those of columns that are not displayed
    if n_cells == len(column_names) and n_cells != len(is_displayed):
        lengths.append(len(is_displayed))

    for attribute in (*_get_cell_attributes(header), "col_rel_width"):
        value = getattr(header, attribute)
        if value is None:
            continue
        if attribute != "col_rel_width":
            if len(value) != 1:
                raise ValueError(
                    f"{name}.{attribute} has {len(value)} rows, expected 1"
                )
            value = value[0]
        check_length(f"{name}.{attribute}", len(value), lengths, "cell")

    if len(lengths) == 3:
        columns = [i for i, show in enumerate(is_displayed) if show]
        header = select_columns(header, columns, len(is_displayed))

    if header.col_rel_width is None:
        # Like in r2rtf, cells have equal widths if they do not match the body
        widths = list(body_widths) if n_cells == len(body_widths) else [1.0] * n_cells
    elif len(header.col_rel_width) == 1:
        widths = header.col_rel_width * n_cells
    else:
        widths = header.col_rel_width
    _check_widths(widths, name)
    return header.model_copy(update={"text": text, "col_rel_width": widths})


def _check_line_attributes(component: Any, name: str) -> None:
    """Check that attributes have a single value or one value for each line."""
    # Like in r2rtf, an empty text can have any number of values
    if component is None or (component.text or [""]) == [""]:
        return

    n_lines = len(component.text)
    for attribute in type(component).model_fields:
        value = getattr(component, attribute)
        if attribute == "text" or not isinstance(value, list):
            continue
        check_length(f"{name}.{attribute}", len(value), (1, n_lines), "line of text")
