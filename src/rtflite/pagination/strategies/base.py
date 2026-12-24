from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Any

import polars as pl
from pydantic import BaseModel, ConfigDict, Field

from ...attributes import TableAttributes
from ...input import RTFBody, RTFPage
from ..core import PagePosition, PageSpace


class PageContext(BaseModel):
    """Holds all data and metadata required to render the rows of a table on a page.

    A page can have rows of several tables if the document has a list of data frames.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    # Core Data
    page_number: int
    total_pages: int = 1
    data: pl.DataFrame
    rows: list[int] = Field(
        default_factory=list, description="Rows of the data frame on this page"
    )

    # Page State
    is_first_page: bool = True
    is_last_page: bool = True
    starts_page: bool = Field(
        default=True, description="Whether this is the first table of the page"
    )
    ends_page: bool = Field(
        default=True, description="Whether this is the last table of the page"
    )

    # Layout
    col_widths: list[float]

    # Base attributes for the table body (sliced/processed)
    table_attrs: TableAttributes | None = None

    # Feature-specific Metadata (populated by strategies or processors)
    subline_header: dict[str, Any] | None = None
    pageby_header_info: dict[str, Any] | None = Field(
        default=None, description="Group labels at the top of the page"
    )
    group_boundaries: list[dict[str, Any]] | None = Field(
        default=None, description="Group labels between the rows of the page"
    )
    label_rows: list[int] = Field(
        default_factory=list, description="Rows of the page that are group labels"
    )

    # Finalized Attributes (populated by PageProcessor)
    # These override the document-level attributes for this specific page
    final_body_attrs: TableAttributes | None = None
    component_borders: dict[str, Any] = Field(default_factory=dict)


class PaginationContext(BaseModel):
    """Context passed to the strategy to perform pagination."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    df: pl.DataFrame
    rtf_body: RTFBody
    rtf_page: RTFPage
    col_widths: list[float]
    table_attrs: TableAttributes | None
    additional_rows_per_page: int = Field(
        default=0, description="Lines on every page that are not rows, without `space`"
    )
    removed_column_indices: list[int] | None = None
    space: PageSpace | None = Field(
        default=None, description="Lines of each component on a page"
    )
    position: PagePosition | None = Field(
        default=None, description="End of the tables before this one"
    )


class PaginationStrategy(ABC):
    """Abstract base class for pagination strategies."""

    @abstractmethod
    def paginate(self, context: PaginationContext) -> list[PageContext]:
        """Split the document into pages based on the strategy."""
        pass


def number_pages(pages: Sequence[PageContext]) -> None:
    """Number the pages of a document, and find the first and last table of each."""
    numbers = {
        page_number: i
        for i, page_number in enumerate(sorted({page.page_number for page in pages}), 1)
    }
    for page in pages:
        page.page_number = numbers[page.page_number]
        page.total_pages = len(numbers)
        page.is_first_page = page.page_number == 1
        page.is_last_page = page.page_number == len(numbers)

    for i, page in enumerate(pages):
        page.starts_page = i == 0 or pages[i - 1].page_number != page.page_number
        page.ends_page = (
            i == len(pages) - 1 or pages[i + 1].page_number != page.page_number
        )
