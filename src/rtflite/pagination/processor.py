from copy import deepcopy
from typing import Any

from ..attributes import BroadcastValue
from ..type_guards import rendered_column_headers
from .strategies.base import PageContext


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
        return logic.get(element_location, False)

    def _apply_pagination_borders(self, document, page: PageContext) -> Any:
        """Apply proper borders for paginated context following r2rtf design."""

        # Start with a deep copy of the page's table attributes (processed/sliced)
        # or document's body attributes if not available
        base_attrs = page.table_attrs or document.rtf_body
        page_attrs = deepcopy(base_attrs)

        page_shape = (page.data.height, page.data.width)
        if page.data.height == 0:
            return page_attrs

        # `border_first` and `border_last` are applied to single rows below
        page_attrs.border_first = None
        page_attrs.border_last = None

        # Ensure border_top and border_bottom are properly sized for this page
        if not page_attrs.border_top:
            page_attrs.border_top = [[""]]
        if not page_attrs.border_bottom:
            page_attrs.border_bottom = [[""]]

        # Top border: the page border goes on the first row of the table, which is
        # a column header if there is one.
        page_border_first = document.rtf_page.border_first
        if (
            page.is_first_page
            and page_border_first is not None
            and not rendered_column_headers(document)
        ):
            self._apply_border_to_row(
                page_attrs, 0, "top", [[page_border_first]], page_shape
            )
        elif base_attrs.border_first:
            self._apply_border_to_row(
                page_attrs, 0, "top", base_attrs.border_first, page_shape
            )

        # Bottom border: every page ends with the body border. The page border goes
        # on the last row of the table, which can be a footnote or source.
        last_row = page.data.height - 1
        if base_attrs.border_last:
            self._apply_border_to_row(
                page_attrs, last_row, "bottom", base_attrs.border_last, page_shape
            )

        page_border_last = document.rtf_page.border_last
        if page.is_last_page and page_border_last is not None:
            component = self._last_table_component(document, page)
            if component is None:
                self._apply_border_to_row(
                    page_attrs, last_row, "bottom", [[page_border_last]], page_shape
                )
            else:
                page.component_borders[component] = page_border_last

        return page_attrs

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

    def _apply_border_to_row(
        self,
        page_attrs,
        row_idx: int,
        border_side: str,
        border_style: list[list[str]],
        page_shape: tuple[int, int],
    ) -> None:
        """Apply border styles, one for each column, to a row of the page."""
        styles = BroadcastValue(value=border_style, dimension=None)
        for col_idx in range(page_shape[1]):
            self._apply_border_to_cell(
                page_attrs,
                row_idx,
                col_idx,
                border_side,
                styles.iloc(0, col_idx),
                page_shape,
            )

    def _apply_border_to_cell(
        self,
        page_attrs,
        row_idx: int,
        col_idx: int,
        border_side: str,
        border_style: str,
        page_shape: tuple,
    ):
        """Apply specified border style to a specific cell using BroadcastValue"""
        border_attr = f"border_{border_side}"

        if not hasattr(page_attrs, border_attr):
            return page_attrs

        current_borders = getattr(page_attrs, border_attr)
        border_broadcast = BroadcastValue(value=current_borders, dimension=page_shape)
        border_broadcast.update_cell(row_idx, col_idx, border_style)
        setattr(page_attrs, border_attr, border_broadcast.value)
        return page_attrs
