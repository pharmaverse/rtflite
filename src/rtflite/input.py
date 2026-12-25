from collections.abc import Mapping, Sequence
from contextlib import suppress
from numbers import Number
from pathlib import Path
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BeforeValidator, Field, field_validator, model_validator

from rtflite.attributes import (
    Boolean,
    CellAttributes,
    Float,
    NonNegativeFloats,
    PositiveFloat,
    PositiveFloats,
    PositiveInt,
    RTFComponent,
    TableAttributes,
    TextAttributes,
    check_choice,
    check_color,
    check_length,
    check_number,
    from_numpy,
    to_line_values,
)
from rtflite.core.constants import RTFConstants
from rtflite.dataframe import is_data_frame, to_polars
from rtflite.figure import get_image_format
from rtflite.paths import expand_user
from rtflite.row import BORDER_CODES, BORDER_STYLE_ALIASES

PagePlacement = Literal["first", "last", "all"]


def strip_spaces(text: str) -> str:
    """Remove the spaces around a header cell, but not no-break spaces, as in r2rtf."""
    return text.strip(" \t\r\n")


def _to_lines(text: Any) -> Any:
    """Convert a text, or a column of a data frame, to a list. Keep other types."""
    if isinstance(text, str):
        return [text]
    return _to_list(text)


def _to_list(values):
    """Convert a tuple, or a column of a data frame, to a list. Keep other types."""
    if isinstance(values, tuple):
        return list(values)
    # Series of polars and pandas, and arrays with one dimension
    if hasattr(values, "__array__") and len(getattr(values, "shape", ())) == 1:
        return values.to_list() if hasattr(values, "to_list") else values.tolist()
    return values


# "page" is an earlier name for "page_margin"
IndentReference = Annotated[
    Literal["table", "page_margin"],
    BeforeValidator(
        lambda value: (
            "page_margin" if isinstance(value, str) and value == "page" else value
        )
    ),
]

_INDENT_REFERENCE_DESCRIPTION = (
    "Reference point for the indentation of left- and right-aligned text: the edge of "
    "the table ('table'), or the margin of the page ('page_margin')"
)


class RTFTextComponent(TextAttributes):
    """Consolidated base class for text-based RTF components.

    This class unifies RTFPageHeader, RTFPageFooter, RTFSubline, and RTFTitle
    components which share nearly identical structure with only different defaults.

    An attribute can be a single value, or a list with one value for each line of text.
    """

    text: Sequence[str] | None = Field(default=None, description="Text content")
    text_indent_reference: IndentReference = Field(
        default="table", description=_INDENT_REFERENCE_DESCRIPTION
    )

    @classmethod
    def _normalize_shape(cls, v: Any) -> Any:
        return to_line_values(v)

    @field_validator("text", mode="before")
    @classmethod
    def convert_text(cls, v):
        return _to_lines(v)

    @classmethod
    def _get_defaults(cls, given: Mapping[str, Any]) -> dict[str, Any]:
        return DefaultsFactory.get_text_defaults()


class DefaultsFactory:
    """Factory class for creating common default configurations."""

    @staticmethod
    def get_text_defaults() -> dict[str, Any]:
        """Get common text attribute defaults."""
        return {
            "text_font": [1],
            "text_font_size": [9],
            "text_indent_first": [0],
            "text_indent_left": [0],
            "text_indent_right": [0],
            "text_space": [1.0],
            "text_space_before": [RTFConstants.DEFAULT_SPACE_BEFORE],
            "text_space_after": [RTFConstants.DEFAULT_SPACE_AFTER],
            "text_hyphenation": [True],
        }

    @staticmethod
    def get_page_header_defaults() -> dict[str, Any]:
        """Get page header specific defaults."""
        defaults = DefaultsFactory.get_text_defaults()
        # Like in r2rtf, there is no setting for hyphenation
        del defaults["text_hyphenation"]
        defaults.update(
            {
                "text": ["Page \\pagenumber of \\pagefield"],
                "text_font_size": [12],
                "text_justification": ["r"],
                "text_convert": [True],
                "text_indent_reference": "page_margin",
            }
        )
        return defaults

    @staticmethod
    def get_page_footer_defaults() -> dict[str, Any]:
        """Get page footer specific defaults."""
        defaults = DefaultsFactory.get_page_header_defaults()
        del defaults["text"]
        defaults["text_justification"] = ["c"]
        return defaults

    @staticmethod
    def get_title_defaults() -> dict[str, Any]:
        """Get title specific defaults."""
        defaults = DefaultsFactory.get_text_defaults()
        defaults.update(
            {
                "text_font_size": [12],
                "text_justification": ["c"],
                "text_space_before": [180],
                "text_space_after": [180],
                "text_convert": [True],  # Enable LaTeX conversion for titles
                "text_indent_reference": "table",
            }
        )
        return defaults

    @staticmethod
    def get_subline_defaults() -> dict[str, Any]:
        """Get subline specific defaults."""
        defaults = DefaultsFactory.get_text_defaults()
        defaults.update(
            {
                "text_font_size": [12],
                "text_justification": ["l"],
                "text_space_before": [180],
                "text_space_after": [180],
                "text_convert": [True],
                "text_indent_reference": "table",
            }
        )
        return defaults

    @staticmethod
    def get_table_defaults() -> dict[str, Any]:
        """Get common table attribute defaults."""
        return {
            "border_width": [[15]],
            "cell_height": [[0.15]],
            "cell_justification": [["c"]],
            "cell_vertical_justification": [["top"]],
            "text_font": [[1]],
            "text_format": [[""]],
            "text_font_size": [[9]],
            "text_justification": [["l"]],
            "text_indent_first": [[0]],
            "text_indent_left": [[0]],
            "text_indent_right": [[0]],
            "text_space": [[1]],
            "text_space_before": [[15]],
            "text_space_after": [[15]],
            "text_hyphenation": [[True]],
        }

    @staticmethod
    def get_border_defaults(as_table: bool) -> dict[str, Any]:
        """Get conditional defaults based on table rendering mode."""
        if as_table:
            # Table rendering: has borders (R2RTF as_table=TRUE behavior)
            return {
                "border_left": [["single"]],
                "border_right": [["single"]],
                # The line above is the bottom border of the last body row
                "border_top": [[""]],
                "border_bottom": [["single"]],
                "text_hyphenation": [[False]],
            }
        else:
            # Plain text rendering: no borders (R2RTF as_table=FALSE behavior)
            return {
                "border_left": [[""]],
                "border_right": [[""]],
                "border_top": [[""]],
                "border_bottom": [[""]],
            }


_PAGE_DEFAULTS: dict[str, dict[str, Any]] = {
    "portrait": {
        "width": 8.5,
        "height": 11,
        "margin": [1.25, 1, 1.75, 1.25, 1.75, 1.00625],
        "nrow": 40,
    },
    "landscape": {
        "width": 11,
        "height": 8.5,
        "margin": [1.0, 1.0, 2, 1.25, 1.25, 1.25],
        "nrow": 24,
    },
}

# Difference between the page width and the default width of the table
_PAGE_SIDE_SPACE = {"portrait": 2.25, "landscape": 2.5}


class RTFPage(RTFComponent):
    """Configure RTF page layout and pagination settings.

    The RTFPage component controls page dimensions, margins, orientation,
    and pagination behavior including rows per page and border styles for
    first/last rows across page boundaries.

    Examples:
        Basic portrait page with custom margins:
        ```python
        page = RTFPage(
            orientation="portrait",
            margin=[
                1.0,
                1.0,
                1.5,
                1.0,
                1.5,
                1.0,
            ],  # left, right, top, bottom, header, footer
        )
        ```

        Landscape layout for wide tables:
        ```python
        page = RTFPage(
            orientation="landscape",
            nrow=30,  # Fewer rows due to landscape
            border_first="double",  # Double border on first row
            border_last="single"    # Single border on last row
        )
        ```

    Attributes:
        nrow: Total number of rows per page including ALL components:
            - Title and subline
            - Column headers
            - Labels of `page_by` and `subline_by` groups
            - Data rows
            - Footnote and source
            This is NOT just data rows - it's the complete row budget. No page has
            more lines, unless one row is higher than a page. A value without space
            for one row is an error.

        border_first: Border style for the first row of the table.
            Defaults to "double" for emphasis.

        border_last: Border style for the last row of the table.
            Defaults to "double" for closure.

        border_color_first: Color of the border above the first row of the table.

        border_color_last: Color of the border below the last row of the table.

    Note:
        The `nrow` parameter represents the total row capacity of a page,
        not just data rows. Plan accordingly when setting this value.
    """

    orientation: Literal["portrait", "landscape"] = Field(
        default="portrait", description="Page orientation ('portrait' or 'landscape')"
    )
    width: PositiveFloat = Field(
        default=8.5,
        description="Page width in inches. Defaults to 11 for landscape pages.",
    )
    height: PositiveFloat = Field(
        default=11,
        description="Page height in inches. Defaults to 8.5 for landscape pages.",
    )
    margin: list[Float] = Field(
        default=_PAGE_DEFAULTS["portrait"]["margin"],
        description=(
            "Page margins [left, right, top, bottom, header, footer] in inches. "
            "Defaults to [1.0, 1.0, 2, 1.25, 1.25, 1.25] for landscape pages."
        ),
    )
    nrow: PositiveInt = Field(
        default=40,
        description=(
            "Total rows per page including headers, data, footnotes, and "
            "sources. NOT just data rows - this is the complete page row budget. "
            "Defaults to 24 for landscape pages."
        ),
    )

    border_first: str | None = Field(
        default="double", description="First row border style"
    )
    border_last: str | None = Field(
        default="double", description="Last row border style"
    )
    border_color_first: str | None = Field(
        default=None, description="Color of the border above the first row"
    )
    border_color_last: str | None = Field(
        default=None, description="Color of the border below the last row"
    )
    col_width: PositiveFloat = Field(
        default=6.25,
        description=(
            "Total width of table columns in inches. Defaults to the page width "
            "minus 2.25 for portrait and 2.5 for landscape pages."
        ),
    )
    use_color: Boolean = Field(
        default=False,
        description=(
            "Whether to write the table with all colors, with the same indices as in "
            "r2rtf. By default, the document has a table with the colors it uses."
        ),
    )

    page_title: PagePlacement = Field(
        default="all",
        description=(
            "Where to display titles in multi-page documents ('first', 'last', 'all')"
        ),
    )
    page_footnote: PagePlacement = Field(
        default="last",
        description=(
            "Where to display footnotes in multi-page documents ('first', "
            "'last', 'all')"
        ),
    )
    page_source: PagePlacement = Field(
        default="last",
        description=(
            "Where to display source in multi-page documents ('first', 'last', 'all')"
        ),
    )

    @field_validator("margin")
    @classmethod
    def validate_margin(cls, v):
        if len(v) != 6 or not all(0 <= margin < float("inf") for margin in v):
            raise ValueError(
                "Margin must be a sequence of 6 values that are not negative: "
                "left, right, top, bottom, header, footer"
            )
        return v

    @field_validator("border_first", "border_last")
    @classmethod
    def validate_border(cls, v):
        if v is None:
            return v
        return check_choice(v, "border style", BORDER_CODES, BORDER_STYLE_ALIASES)

    @field_validator("border_color_first", "border_color_last")
    @classmethod
    def validate_border_color(cls, v):
        return v if v is None else check_color(v, "border color")

    _CHANGES_DEFAULTS: ClassVar[frozenset[str]] = frozenset({"orientation", "width"})

    @classmethod
    def _get_defaults(cls, given: Mapping[str, Any]) -> dict[str, Any]:
        orientation = given.get("orientation")
        # An invalid orientation is reported by the validation
        if not isinstance(orientation, str) or orientation not in _PAGE_DEFAULTS:
            orientation = "portrait"
        defaults = dict(_PAGE_DEFAULTS[orientation])
        # An invalid width is reported by the validation
        with suppress(TypeError, ValueError):
            width = float(check_number(given.get("width", defaults["width"])))
            defaults["col_width"] = width - _PAGE_SIDE_SPACE[orientation]
        return defaults

    def __init__(self, **data: Any) -> None:
        super().__init__(**data)


class RTFPageHeader(RTFTextComponent):
    """RTF page header component for document headers.

    The RTFPageHeader appears at the top of every page, typically used for
    page numbering, document titles, or study identifiers. Right-aligned by
    default with automatic page numbering.

    Examples:
        Default page numbering:
        ```python
        header = RTFPageHeader()  # Shows "Page X of Y"
        ```

        Custom header text:
        ```python
        header = RTFPageHeader(
            text="Protocol ABC-123 | Confidential",
            text_justification=["c"]  # Center align
        )
        ```

        Header with page number:
        ```python
        header = RTFPageHeader(
            text="Study Report - Page \\\\pagenumber",  # Current page number
            text_format=["b"],  # Bold
            text_font_size=[10]
        )
        ```

    Note:
        - Default text is "Page \\\\pagenumber of \\\\pagefield"
        - `\\\\pagenumber` and `\\\\pagefield` are the page number and the number of
          pages in the program that displays the document. `\\\\totalpage` is the number
          of pages counted by rtflite.
        - Text conversion is enabled by default. RTF field codes are preserved.
        - Right-aligned by default
    """

    @classmethod
    def _get_defaults(cls, given: Mapping[str, Any]) -> dict[str, Any]:
        return DefaultsFactory.get_page_header_defaults()

    def __init__(self, **data: Any) -> None:
        super().__init__(**data)


class RTFPageFooter(RTFTextComponent):
    """RTF page footer component for document footers.

    The RTFPageFooter appears at the bottom of every page, typically used for
    confidentiality notices, timestamps, or file paths. Center-aligned by default.

    Examples:
        Simple footer:
        ```python
        footer = RTFPageFooter(
            text="Company Confidential"
        )
        ```

        Multi-line footer:
        ```python
        footer = RTFPageFooter(
            text=[
                "Proprietary and Confidential",
                "Do Not Distribute"
            ],
            text_font_size=[8, 8]
        )
        ```

        Footer with timestamp:
        ```python
        footer = RTFPageFooter(
            text="Generated: 2024-01-15 14:30:00 | program.py",
            text_justification=["l"],  # Left align
            text_font_size=[8]
        )
        ```

    Note:
        - Center-aligned by default
        - Text conversion is enabled by default
        - Appears on every page of the document
    """

    @classmethod
    def _get_defaults(cls, given: Mapping[str, Any]) -> dict[str, Any]:
        return DefaultsFactory.get_page_footer_defaults()

    def __init__(self, **data: Any) -> None:
        super().__init__(**data)


class RTFSubline(RTFTextComponent):
    """RTF subline component with left-aligned text below the title.

    Examples:
        ```python
        subline = RTFSubline(text="Population: age \\\\geq 65")
        ```

    Note:
        - Left-aligned with the edge of the table by default
        - Text conversion is enabled by default
    """

    @classmethod
    def _get_defaults(cls, given: Mapping[str, Any]) -> dict[str, Any]:
        return DefaultsFactory.get_subline_defaults()

    def __init__(self, **data: Any) -> None:
        super().__init__(**data)


class RTFTableTextComponent(CellAttributes):
    """Consolidated base class for table-based text components (footnotes and sources).

    This class unifies RTFFootnote and RTFSource which share nearly identical structure
    with only different default values for as_table and text justification.

    An attribute can be a single value, or a list with one value for each line of text.
    """

    text: Sequence[str] | None = Field(default=None, description="Text content")
    as_table: Boolean = Field(
        default=True,
        description=(
            "Whether to render as table (True) or plain text (False). The default "
            "values of the borders and of `text_hyphenation` depend on it: a table has "
            "single lines on the left, right, and bottom, and no hyphenation."
        ),
    )
    text_indent_reference: IndentReference = Field(
        default="table",
        description=f"{_INDENT_REFERENCE_DESCRIPTION}. Only used for plain text.",
    )

    @classmethod
    def _normalize_shape(cls, v: Any) -> Any:
        values = to_line_values(v)
        return values if values is None else [[value] for value in values]

    @field_validator("text", mode="before")
    @classmethod
    def convert_text(cls, v):
        # An empty text means that there is no footnote or source
        lines = _to_lines(v)
        return [] if isinstance(lines, list) and lines == [""] else lines

    _CHANGES_DEFAULTS: ClassVar[frozenset[str]] = frozenset({"as_table"})

    @classmethod
    def _get_defaults(cls, given: Mapping[str, Any]) -> dict[str, Any]:
        as_table = given.get("as_table", cls.model_fields["as_table"].default)
        return (
            DefaultsFactory.get_table_defaults()
            | DefaultsFactory.get_border_defaults(from_numpy(as_table) is True)
            | {"text_convert": [[True]]}
        )

    def _as_figure_text(self) -> "RTFTableTextComponent":
        """Get the component for a document with figures, which has no table."""
        if not self.as_table:
            return self
        if "as_table" in self.model_fields_set:
            raise ValueError(
                f"{type(self).__name__} cannot have as_table=True in a document with "
                "figures"
            )
        values = {name: getattr(self, name) for name in self.model_fields_set}
        # Like in r2rtf, there is no table that the text can be aligned with
        values |= {"as_table": False, "text_indent_reference": "page_margin"}
        return type(self)(**values)


class RTFFootnote(RTFTableTextComponent):
    """RTF footnote component for explanatory notes and citations.

    The RTFFootnote component displays footnote text at the bottom of tables.
    Supports multiple footnote lines and can be rendered as a table (with borders)
    or plain text. Text conversion is enabled by default.

    Examples:
        Single footnote:
        ```python
        footnote = RTFFootnote(
            text="CI = Confidence Interval; N = Number of subjects"
        )
        ```

        Multiple footnotes:
        ```python
        footnote = RTFFootnote(
            text=[
                "* p-value from ANCOVA model",
                "** Missing values were imputed using LOCF",
                "*** Baseline is defined as last value before first dose"
            ]
        )
        ```

        Footnote without table borders:
        ```python
        footnote = RTFFootnote(
            text="Data cutoff date: 2023-12-31",
            as_table=False  # No borders around footnote
        )
        ```

    Note:
        - Multiple footnote lines are written to one table cell. They are separate
          rows of the table if they are indented or have different attributes.
        - Text conversion is enabled by default (LaTeX symbols supported)
        - Default rendering includes table borders (as_table=True)
    """

    def __init__(self, **data: Any) -> None:
        super().__init__(**data)


class RTFSource(RTFTableTextComponent):
    """RTF source component for data source citations.

    The RTFSource component displays source information at the very bottom
    of the document. Typically used for dataset names, program references,
    or generation timestamps. Rendered as plain text without borders by default.

    Examples:
        Simple source citation:
        ```python
        source = RTFSource(
            text="Source: ADAE dataset, generated 2024-01-15"
        )
        ```

        Multiple source lines:
        ```python
        source = RTFSource(
            text=[
                "Dataset: ADAE version 3.0",
                "Program: ae_summary.py",
                "Generated: 2024-01-15 14:30:00"
            ]
        )
        ```

        Source with table borders:
        ```python
        source = RTFSource(
            text="Database lock: 2023-12-31",
            as_table=True,  # Add borders around source
            text_justification=[["l"]]  # Left align instead of center
        )
        ```

    Note:
        - Center-aligned by default
        - Rendered without borders by default (as_table=False)
        - Text conversion is enabled by default
    """

    as_table: Boolean = Field(
        default=False,
        description=(
            "Whether to render as table (True) or plain text (False). The default "
            "values of the borders and of `text_hyphenation` depend on it: a table has "
            "single lines on the left, right, and bottom, and no hyphenation."
        ),
    )

    @classmethod
    def _get_defaults(cls, given: Mapping[str, Any]) -> dict[str, Any]:
        return super()._get_defaults(given) | {"text_justification": [["c"]]}

    def __init__(self, **data: Any) -> None:
        super().__init__(**data)


class RTFTitle(RTFTextComponent):
    """RTF title component with center-aligned text and LaTeX conversion enabled.

    The RTFTitle component displays centered title text at the top of the document
    or table. It supports multiple title lines and LaTeX-style text conversion
    for mathematical symbols and formatting.

    Examples:
        Single line title:
        ```python
        title = RTFTitle(text="Adverse Events Summary")
        ```

        Multi-line title with formatting:
        ```python
        title = RTFTitle(
            text=["Clinical Study Report", "Safety Analysis Set"],
            text_format=["b", ""]  # First line bold, second normal
        )
        ```

        Title with LaTeX symbols:
        ```python
        title = RTFTitle(
            text="Efficacy Analysis (\\\\alpha = 0.05)"
        )
        # Renders as: Efficacy Analysis (alpha = 0.05) with Greek alpha symbol
        ```

    Note:
        Text conversion is enabled by default for titles, converting:
        - LaTeX symbols (e.g., \\\\alpha to Greek alpha, \\\\beta to Greek beta)
        - Subscripts (e.g., x_1 to x with subscript 1)
        - Other mathematical notation
    """

    @classmethod
    def _get_defaults(cls, given: Mapping[str, Any]) -> dict[str, Any]:
        return DefaultsFactory.get_title_defaults()

    def __init__(self, **data: Any) -> None:
        super().__init__(**data)


class RTFColumnHeader(CellAttributes):
    """Configure column headers for RTF tables.

    The RTFColumnHeader component defines column headers that appear at the
    top of tables and repeat on each page in multi-page documents. Supports
    multi-row headers and flexible column spanning.

    Examples:
        Simple column headers:
        ```python
        header = RTFColumnHeader(
            text=["Name", "Age", "Treatment", "Response"]
        )
        ```

        Headers with custom formatting:
        ```python
        header = RTFColumnHeader(
            text=["Subject", "Baseline", "Week 4", "Week 8"],
            text_format=["b", "b", "b", "b"],  # All bold
            text_justification=["l", "c", "c", "c"],  # Left, center, center, center
            border_bottom=["double", "double", "double", "double"]
        )
        ```

        Multi-row headers with col_rel_width:
        ```python
        # First row spans multiple columns
        header1 = RTFColumnHeader(
            text=["Patient Info", "Treatment Results"],
            col_rel_width=[2, 3]  # Spans 2 and 3 columns respectively
        )
        # Second row with individual columns
        header2 = RTFColumnHeader(
            text=["ID", "Age", "Drug A", "Drug B", "Placebo"],
            col_rel_width=[1, 1, 1, 1, 1]
        )
        ```

        Columns separated by `|`, as in r2rtf:
        ```python
        header = RTFColumnHeader(text="Name | Age | Treatment | Response")
        ```

    Note:
        - Headers automatically repeat on each page in multi-page documents
        - Use `col_rel_width` to create spanning headers. By default, a header with
          one cell for each column has the column widths of the table body, and any
          other header has cells of equal width.
        - Border styles from `RTFPage` are applied to the first row
    """

    text: Sequence[str] | None = Field(
        default=None,
        description=(
            "Column header text. List of strings, one per column, or a single "
            "string with the columns separated by `|`. By default, the column names "
            "of the data are used."
        ),
    )
    col_rel_width: NonNegativeFloats | None = Field(
        default=None, description="Relative widths of the header cells"
    )

    @classmethod
    def _normalize_shape(cls, v: Any) -> Any:
        # A header is a single row, so every sequence has one value for each column
        return super()._normalize_shape(list(v) if isinstance(v, tuple) else v)

    @field_validator("text", mode="before")
    @classmethod
    def convert_text(cls, v):
        if isinstance(v, str):
            # Like in r2rtf, an empty string gives no header, and nothing is added
            # after a separator at the end
            cells = v.removesuffix("|").split("|") if v else []
            return [strip_spaces(cell) for cell in cells]

        # A data frame has one row, or one column with a row for each cell
        if is_data_frame(v):
            df = to_polars(v)
            if df.height > 1 and df.width == 1:
                return df.to_series().to_list()
            if df.height != 1:
                raise ValueError(
                    "A data frame with the text of a header must have one row, or one "
                    f"column, got {df.height} rows and {df.width} columns. Use one "
                    "RTFColumnHeader for each row"
                )
            return list(df.row(0))

        return _to_lines(v)

    @classmethod
    def _get_defaults(cls, given: Mapping[str, Any]) -> dict[str, Any]:
        return {
            "border_left": [["single"]],
            "border_right": [["single"]],
            "border_top": [["single"]],
            "border_bottom": [[""]],
            "border_width": [[15]],
            "cell_height": [[0.15]],
            "cell_justification": [["c"]],
            "cell_vertical_justification": [["bottom"]],
            "text_font": [[1]],
            "text_format": [[""]],
            "text_font_size": [[9]],
            "text_justification": [["c"]],
            "text_indent_first": [[0]],
            "text_indent_left": [[0]],
            "text_indent_right": [[0]],
            "text_space": [[1]],
            "text_space_before": [[15]],
            "text_space_after": [[15]],
            "text_hyphenation": [[False]],
            "text_convert": [[True]],
        }

    def __init__(self, **data: Any) -> None:
        super().__init__(**data)


class RTFBody(TableAttributes):
    """Configure table body formatting and layout.

    The RTFBody component controls how data is displayed in the RTF table,
    including column widths, text formatting, borders, and advanced features
    like group_by for value suppression and subline_by for section headers.

    Examples:
        Basic table with custom column widths:
        ```python
        body = RTFBody(
            col_rel_width=[3, 2, 2, 2],
            text_justification=[["l", "c", "c", "c"]]
        )
        ```

        Using group_by to suppress duplicate values:
        ```python
        body = RTFBody(
            group_by=["SITE", "SUBJECT"],
            col_rel_width=[2, 2, 3, 1]
        )
        ```

        Using subline_by for section headers:
        ```python
        body = RTFBody(
            subline_by=["SITE", "STUDY"],  # Creates paragraph headers
            col_rel_width=[3, 2, 2]  # Note: subline_by columns are removed from table
        )
        ```

    Note:
        When using `subline_by`:

        - The specified columns are removed from the table display
        - Values appear as paragraph headers before each section
        - Each section starts a new page
        - Formatting attributes apply uniformly to the entire table
    """

    as_colheader: Boolean = Field(
        default=True, description="Whether to display column headers"
    )
    col_rel_width: NonNegativeFloats | None = Field(
        default=None,
        description=(
            "Relative widths of table columns. The widths of `page_by` and "
            "`subline_by` columns can be left out. If the width of a `page_by` column "
            "is 0, the row above each group with its value is not displayed (with "
            '`pageby_row="column"`), and the groups do not change.'
        ),
    )
    group_by: Sequence[str] | None = Field(
        default=None,
        description=(
            "Column names for hierarchical value suppression. Values appear "
            "only on the first occurrence within groups, with page context "
            "restoration for multi-page tables."
        ),
    )
    page_by: Sequence[str] | None = Field(
        default=None,
        description=(
            "Column names to group rows. The columns are removed from the table, and "
            'their values are displayed as rows above each group. The value "-----" is '
            "not displayed."
        ),
    )
    new_page: Boolean = Field(
        default=False,
        description=(
            "Start a new page for each group of `page_by`. Groups of `subline_by` "
            "always start a new page."
        ),
    )
    pageby_header: Boolean = Field(
        default=True,
        description=(
            "Repeat the labels of `page_by` groups that continue on a new page. Column "
            "headers are always repeated."
        ),
    )
    pageby_row: Literal["column", "first_row"] = Field(
        default="column",
        description=(
            "Label of `page_by` groups: 'column' (a row with the value of the column) "
            "or 'first_row' (the first row of the group, which needs at least two rows)"
        ),
    )
    subline_by: Sequence[str] | None = Field(
        default=None,
        description=(
            "Column names to create paragraph headers. These columns are "
            "removed from the table and their values appear as section headers "
            "above each group. Forces pagination."
        ),
    )
    rows_per_page: Sequence[PositiveInt] | None = Field(
        default=None,
        min_length=1,
        description=(
            "Number of table rows on each page. For example, `[5, 6]` displays the "
            "first 5 rows on page 1 and the next 6 rows on page 2. The last value is "
            "used for all other pages. A page also ends at the end of a `subline_by` "
            "group, and of a `page_by` group with `new_page=True`. Labels of groups "
            "are not counted. By default, `nrow` of `RTFPage` defines the pages. With "
            "`rows_per_page`, there is only a warning if a page has more lines than "
            "`nrow`. In a list of tables, it can only be used if one table is "
            "displayed. Tables without rows and column header are not displayed."
        ),
    )
    last_row: Boolean = Field(
        default=True,
        description="Whether the table contains the last row of the final table",
    )

    @field_validator("group_by", "page_by", "subline_by", mode="before")
    @classmethod
    def convert_text(cls, v):
        return _to_lines(v)

    @field_validator("rows_per_page", mode="before")
    @classmethod
    def convert_rows_per_page(cls, v):
        if isinstance(v, Number):
            return [v]
        return _to_list(v)

    @model_validator(mode="after")
    def validate_page_by_logic(self):
        """Validate that page_by and new_page settings are consistent."""
        if self.page_by is None and self.new_page:
            raise ValueError("`new_page` must be `False` if `page_by` is not specified")
        if 0 in (self.col_rel_width or []) and not (self.page_by or self.subline_by):
            raise ValueError(
                "`col_rel_width` must be greater than 0 if `page_by` and `subline_by` "
                "are not specified"
            )
        return self

    @classmethod
    def _get_defaults(cls, given: Mapping[str, Any]) -> dict[str, Any]:
        return {
            "border_left": [["single"]],
            "border_right": [["single"]],
            "border_top": [[""]],
            "border_bottom": [[""]],
            "border_first": [["single"]],
            "border_last": [["single"]],
            "border_width": [[15]],
            "cell_height": [[0.15]],
            "cell_justification": [["c"]],
            "cell_vertical_justification": [["top"]],
            "text_font": [[1]],
            "text_font_size": [[9]],
            "text_justification": [["c"]],
            "text_indent_first": [[0]],
            "text_indent_left": [[0]],
            "text_indent_right": [[0]],
            "text_space": [[1]],
            "text_space_before": [[15]],
            "text_space_after": [[15]],
            "text_hyphenation": [[False]],
            "text_convert": [[True]],
        }

    def _displayed_columns(self, columns: Sequence[str]) -> list[str]:
        """Get the columns of the data that are columns of the table."""
        hidden = {*(self.subline_by or []), *(self.page_by or [])}
        return [column for column in columns if column not in hidden]

    def _hidden_labels(self, columns: Sequence[str]) -> set[str]:
        """Get the `page_by` columns without rows for their values."""
        widths = self.col_rel_width or []
        if self.pageby_row == "first_row" or len(widths) != len(columns):
            return set()
        return {
            column
            for column, width in zip(columns, widths, strict=True)
            if width == 0 and column in (self.page_by or [])
        }

    def __init__(self, **data: Any) -> None:
        super().__init__(**data)


class RTFFigure(RTFComponent):
    """RTF Figure component for embedding images in RTF documents.

    This class handles figure embedding with support for multiple images,
    custom sizing, and proper RTF encoding.
    """

    # Figure data
    figures: list[str | Path] = Field(
        min_length=1,
        description=(
            "Image file path(s)-single path or list of paths to PNG, JPEG, or EMF files"
        ),
    )

    # Figure dimensions
    fig_height: PositiveFloats = Field(
        default=[5.0],
        description="Height in inches: one value, or one value for each figure",
    )
    fig_width: PositiveFloats = Field(
        default=[5.0],
        description="Width in inches: one value, or one value for each figure",
    )

    # Figure positioning
    fig_align: Literal["left", "center", "right"] = Field(
        default="center",
        description="Horizontal alignment of figures ('left', 'center', 'right')",
    )

    @field_validator("figures", mode="before")
    @classmethod
    def convert_to_list(cls, v):
        """Convert single value to list if needed."""
        return [v] if isinstance(v, (str, Path)) else v

    @model_validator(mode="after")
    def validate_figure_data(self):
        """Validate that the files exist and have a size."""
        for file in self.figures:
            path = expand_user(file)
            if not path.is_file():
                raise FileNotFoundError(f"Figure file not found: {path}")
            if path.stat().st_size == 0:
                raise ValueError(f"The image file is empty: {path}")
            get_image_format(path)

        for name in ("fig_height", "fig_width"):
            check_length(
                name, len(getattr(self, name)), (1, len(self.figures)), "figure"
            )
        return self

    def __init__(self, **data: Any) -> None:
        super().__init__(**data)
