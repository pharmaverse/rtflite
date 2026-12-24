from typing import Any, Literal

from ..attributes import lookup_value
from ..input import RTFPage
from .strategies.base import PageContext


def get_page_borders(
    rtf_page: RTFPage, position: Literal["first", "last"]
) -> dict[str, str]:
    """Get the attributes for the border above the first or below the last table row.

    Like in r2rtf, the color is only used if there is a border. An empty color does not
    replace the color of the table row.
    """
    side = "top" if position == "first" else "bottom"
    style = getattr(rtf_page, f"border_{position}")
    color = getattr(rtf_page, f"border_color_{position}")
    if style is None:
        return {}
    borders = {f"border_{side}": style}
    if color:
        borders[f"border_color_{side}"] = color
    return borders


class PageFeatureProcessor:
    """Processes page features like borders, headers, and footers for each page."""

    def process(self, document: Any, page: PageContext) -> PageContext:
        """Process a single page to apply all feature-specific logic."""

        # Calculate final attributes for the table body on this page
        # (This includes applying top/bottom borders correctly)
        page.final_body_attrs = self._apply_pagination_borders(document, page)

        return page

    def _should_show_element(self, element_location: str, page: PageContext) -> bool:
        """Determine if an element should be shown on a specific page."""
        logic = {
            "all": True,
            "first": page.is_first_page,
            "last": page.is_last_page,
        }
        # Footnotes and sources are below the last table of the page
        return page.ends_page and logic.get(element_location, False)

    def _apply_pagination_borders(self, document, page: PageContext) -> Any:
        """Apply proper borders for paginated context following r2rtf design."""

        # Attributes of the rows on the page, or of the whole body if not available
        attrs = page.table_attrs or document.rtf_body

        n_rows, n_cols = page.data.shape
        page_borders_last = (
            get_page_borders(document.rtf_page, "last")
            if page.is_last_page and page.ends_page
            else {}
        )
        last_component = self._last_table_component(document, page)
        if page_borders_last and last_component is not None:
            page.component_borders[last_component] = page_borders_last

        if n_rows == 0:
            # The borders below the body go on the last column header
            if document.rtf_column_header:
                header_borders: dict[str, Any] = self._get_header_borders(
                    attrs, n_cols, document.rtf_column_header[-1]
                )
                if last_component is None:
                    header_borders |= page_borders_last
                page.component_borders["column_header"] = header_borders
            return attrs

        # Expand the borders to one value for each cell of the page
        border_top, border_bottom, border_color_top, border_color_bottom = (
            [
                [lookup_value(border, row, column) or "" for column in range(n_cols)]
                for row in range(n_rows)
            ]
            for border in (
                attrs.border_top,
                attrs.border_bottom,
                attrs.border_color_top,
                attrs.border_color_bottom,
            )
        )

        # Every page starts and ends with the body borders. Like in r2rtf, this includes
        # each group of rows on a page if there are `subline_by` and `page_by` columns.
        # Tables with rows as labels have no border at the start.
        starts = [] if self._has_label_rows(document) else [0]
        ends = [n_rows - 1]
        if self._has_group_borders(document):
            starts += [
                group["page_relative_row"] for group in page.group_boundaries or []
            ]
            ends += [start - 1 for start in starts[1:]]

        for rows, styles, colors, body_styles, body_colors in (
            (
                starts,
                border_top,
                border_color_top,
                attrs.border_first,
                attrs.border_color_first,
            ),
            (
                ends,
                border_bottom,
                border_color_bottom,
                attrs.border_last,
                attrs.border_color_last,
            ),
        ):
            for row in rows:
                for column in range(n_cols):
                    # An empty style removes the border, but an empty color is not set
                    if body_styles:
                        styles[row][column] = lookup_value(body_styles, row, column)
                    if color := lookup_value(body_colors, row, column):
                        colors[row][column] = color

        # The page borders go on the first and last row of the table, which can be a
        # column header, `page_by` label, footnote, or source.
        borders = {
            "border_top": border_top,
            "border_bottom": border_bottom,
            "border_color_top": border_color_top,
            "border_color_bottom": border_color_bottom,
        }
        if page.is_first_page and page.starts_page and not document.rtf_column_header:
            page_borders_first = get_page_borders(document.rtf_page, "first")
            if (page.pageby_header_info or {}).get("group_values"):
                # The first row is a `page_by` label
                page.component_borders["label"] = page_borders_first
                page_borders_first = {}
            for name, value in page_borders_first.items():
                borders[name][0] = [value] * n_cols
        if last_component is None:
            for name, value in page_borders_last.items():
                borders[name][-1] = [value] * n_cols

        return attrs.model_copy(update=borders)

    @staticmethod
    def _get_header_borders(attrs, n_cols: int, header) -> dict[str, Any]:
        """Get the last border of the body for the header of a table without rows.

        The header keeps its own color if the body has no color for the last border.
        """
        n_header_cols = len(header.text)

        def lookup_last(name: str, column: int) -> str:
            # A header with other columns has the border of the first column
            body_column = column if n_header_cols == n_cols else 0
            return lookup_value(getattr(attrs, name), 0, body_column) or ""

        return {
            "border_bottom": [
                lookup_last("border_last", column) for column in range(n_header_cols)
            ],
            "border_color_bottom": [
                lookup_last("border_color_last", column)
                or lookup_value(header.border_color_bottom, 0, column)
                or ""
                for column in range(n_header_cols)
            ],
        }

    @staticmethod
    def _has_label_rows(document) -> bool:
        body = document.rtf_body
        return bool(body.page_by and body.pageby_row == "first_row")

    @staticmethod
    def _has_group_borders(document) -> bool:
        body = document.rtf_body
        return bool(body.subline_by and body.page_by and body.pageby_row == "column")

    def _last_table_component(self, document, page: PageContext) -> str | None:
        """Get the component below the body that ends the table, if there is one."""
        for name in ("source", "footnote"):
            component = getattr(document, f"rtf_{name}")
            if (
                component
                and component.text
                and component.as_table
                and self._should_show_element(
                    getattr(document.rtf_page, f"page_{name}"), page
                )
            ):
                return name
        return None
