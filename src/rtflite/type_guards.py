"""Type guards for RTF components to handle Union types safely."""

from collections.abc import Sequence
from typing import Any, TypeGuard

from .input import RTFBody, RTFColumnHeader


def is_single_header(
    header: RTFColumnHeader | Sequence[RTFColumnHeader | None] | None,
) -> TypeGuard[RTFColumnHeader]:
    """Check if header is a single RTFColumnHeader instance."""
    return header is not None and not isinstance(header, (list, tuple))


def is_single_body(body: RTFBody | list[RTFBody] | None) -> TypeGuard[RTFBody]:
    """Check if body is a single RTFBody instance."""
    return isinstance(body, RTFBody)


def is_list_header(
    header: RTFColumnHeader | Sequence[RTFColumnHeader | None] | None,
) -> TypeGuard[Sequence[RTFColumnHeader | None]]:
    """Check if header is a sequence of RTFColumnHeader instances."""
    return isinstance(header, (list, tuple))


def is_list_body(body: RTFBody | list[RTFBody] | None) -> TypeGuard[list[RTFBody]]:
    """Check if body is a list of RTFBody instances."""
    return isinstance(body, list)


def is_nested_header_list(
    header: Any,
) -> TypeGuard[list[list[RTFColumnHeader | None]]]:
    """Check if header is a nested list of RTFColumnHeader instances."""
    return isinstance(header, list) and len(header) > 0 and isinstance(header[0], list)


def rendered_column_headers(document: Any) -> list[RTFColumnHeader]:
    """Get the column headers that produce a table row on each page.

    A header without text is filled with the column names of the data. It is not
    rendered if the body sets `as_colheader=False`.
    """
    headers = document.rtf_column_header
    if not headers:
        return []

    if is_single_header(headers):
        headers = [headers]
    elif is_nested_header_list(headers):
        headers = [header for section in headers for header in section or []]

    body = document.rtf_body
    fill_text = not is_single_body(body) or body.as_colheader
    return [
        header
        for header in headers
        if header is not None and (header.text or (header.text is None and fill_text))
    ]


def is_flat_header_list(
    header: Any,
) -> TypeGuard[list[RTFColumnHeader | None]]:
    """Check if header is a flat list of RTFColumnHeader instances."""
    return isinstance(header, list) and (
        len(header) == 0 or not isinstance(header[0], list)
    )
