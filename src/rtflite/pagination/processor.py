from typing import Any

from ..attributes import BroadcastValue, lookup_value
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

        # Attributes of the rows on the page, or of the whole body if not available
        attrs = page.table_attrs or document.rtf_body

        n_rows, n_cols = page.data.shape
        if n_rows == 0:
            return attrs

        # Expand the borders to one value for each cell of the page
        border_top, border_bottom = (
            BroadcastValue(value=border or [[""]], dimension=(n_rows, n_cols)).to_list()
            for border in (attrs.border_top, attrs.border_bottom)
        )
        assert border_top is not None and border_bottom is not None

        # Top border: the page border goes on the first row of the table, which is
        # a column header if there is one.
        page_border_first = document.rtf_page.border_first
        if (
            page.is_first_page
            and page_border_first is not None
            and not document.rtf_column_header
        ):
            border_top[0] = [page_border_first] * n_cols
        elif attrs.border_first:
            border_top[0] = [
                lookup_value(attrs.border_first, 0, column) for column in range(n_cols)
            ]

        # Bottom border: every page ends with the body border. The page border goes
        # on the last row of the table, which can be a footnote or source.
        if attrs.border_last:
            border_bottom[-1] = [
                lookup_value(attrs.border_last, n_rows - 1, column)
                for column in range(n_cols)
            ]

        page_border_last = document.rtf_page.border_last
        if page.is_last_page and page_border_last is not None:
            component = self._last_table_component(document, page)
            if component is None:
                border_bottom[-1] = [page_border_last] * n_cols
            else:
                page.component_borders[component] = page_border_last

        return attrs.model_copy(
            update={"border_top": border_top, "border_bottom": border_bottom}
        )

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
