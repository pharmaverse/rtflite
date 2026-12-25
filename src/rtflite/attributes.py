"""Attributes shared by the components of a document."""

import math
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from numbers import Number
from typing import Annotated, Any, ClassVar

import polars as pl
from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    GetJsonSchemaHandler,
    SerializerFunctionWrapHandler,
    field_validator,
    model_serializer,
)
from pydantic_core import CoreSchema

from rtflite.core.constants import RTFConstants
from rtflite.dataframe import is_data_frame, to_polars

# The documentation uses `rtf.attributes.BORDER_CODES`
from rtflite.row import BORDER_CODES as BORDER_CODES
from rtflite.row import (
    BORDER_STYLE_ALIASES,
    FORMAT_CODES,
    ROW_JUSTIFICATION_CODES,
    TEXT_JUSTIFICATION_CODES,
    VERTICAL_ALIGNMENT_ALIASES,
    VERTICAL_ALIGNMENT_CODES,
    Border,
    Cell,
    Row,
    TextContent,
    Utils,
)
from rtflite.strwidth import measure_lines
from rtflite.text_conversion import replace_carriage_returns


def _to_nested_list(v):
    """Convert a value to a list of rows.

    A list has one value for each column, and a tuple one value for each row.
    """
    if v is None:
        return None

    if isinstance(v, (int, str, float, bool)):
        return [[v]]

    if is_data_frame(v):
        return [list(row) for row in to_polars(v).rows()]

    # Convert numpy arrays or array-like objects to lists
    if hasattr(v, "__array__") and hasattr(v, "tolist"):
        return _to_nested_list(v.tolist())

    if isinstance(v, (pl.Series, range)):
        return _to_nested_list(list(v))

    if not isinstance(v, (list, tuple)):
        raise ValueError(
            "Expected a single value, a list, a tuple, a nested list, or a data "
            f"frame, got {type(v).__name__}"
        )

    if v and all(isinstance(row, (list, tuple)) for row in v):
        lengths = {len(row) for row in v}
        if len(lengths) > 1:
            raise ValueError(
                "All rows must have the same number of values, got rows with "
                f"{' and '.join(map(str, sorted(lengths)))} values"
            )
        return [list(row) for row in v]

    if isinstance(v, tuple):
        return [[item] for item in v]
    return [v] if v else []


def to_line_values(v):
    """Convert a value to a list with one value for each line of text."""
    rows = _to_nested_list(v)
    if not rows:
        return rows
    if any(isinstance(item, (list, tuple)) for row in rows for item in row):
        raise ValueError(
            "Expected a single value or a list of values, got nested lists"
        )
    if len(rows) == 1:
        return rows[0]
    if len(rows[0]) != 1:
        raise ValueError("Expected a single value or a list of values, not of rows")
    return [row[0] for row in rows]


def lookup_value(value: Sequence[Any] | None, row: int, column: int = 0) -> Any:
    """Get the value of an attribute for a cell or a line of text."""
    if not value:
        return None
    item = value[row % len(value)]
    if isinstance(item, (list, tuple)):
        return item[column % len(item)] if item else None
    return item


def _iter_values(value: Sequence[Any]) -> Iterator[Any]:
    for item in value:
        if isinstance(item, list):
            yield from item
        else:
            yield item


def _map_values(value: Sequence[Any], function: Callable[[Any], Any]) -> list[Any]:
    return [
        [function(item) for item in row] if isinstance(row, list) else function(row)
        for row in value
    ]


def from_numpy(value: Any) -> Any:
    """Convert a scalar of NumPy to a type of Python."""
    return value.item() if getattr(value, "ndim", None) == 0 else value


def check_number(value: Any) -> Any:
    value = from_numpy(value)
    if isinstance(value, bool) or not isinstance(value, Number):
        raise ValueError(f"Expected a number, got {value!r}")
    return value


def check_boolean(value: Any) -> Any:
    value = from_numpy(value)
    if not isinstance(value, bool):
        raise ValueError(f"Expected True or False, got {value!r}")
    return value


# Without the checks, Pydantic converts strings and booleans to numbers, and strings
# and numbers to booleans.
Float = Annotated[float, BeforeValidator(check_number)]
Boolean = Annotated[bool, BeforeValidator(check_boolean)]
PositiveInt = Annotated[int, Field(gt=0), BeforeValidator(check_number)]
PositiveFloat = Annotated[
    float, Field(gt=0, allow_inf_nan=False), BeforeValidator(check_number)
]
PositiveFloats = Annotated[list[PositiveFloat], BeforeValidator(to_line_values)]
NonNegativeFloat = Annotated[
    float, Field(ge=0, allow_inf_nan=False), BeforeValidator(check_number)
]
NonNegativeFloats = Annotated[list[NonNegativeFloat], BeforeValidator(to_line_values)]

# Attributes with one value for each line of text or for each cell
_check_numbers = BeforeValidator(lambda values: _map_values(values, check_number))
_check_booleans = BeforeValidator(lambda values: _map_values(values, check_boolean))
IntegerValues = Annotated[list[int] | list[list[int]], _check_numbers]
FloatValues = Annotated[list[float] | list[list[float]], _check_numbers]
BooleanValues = Annotated[list[bool] | list[list[bool]], _check_booleans]


def check_choice(
    value: Any,
    label: str,
    choices: Iterable[Any],
    aliases: Mapping[Any, Any] | None = None,
) -> Any:
    """Check a value and convert the spelling used by r2rtf, if it is different."""
    value = (aliases or {}).get(value, value)
    if value not in choices:
        allowed = ", ".join(repr(choice) for choice in choices)
        raise ValueError(f"Invalid {label}: {value!r}. Must be one of: {allowed}")
    return value


def check_length(name: str, length: int, expected: Sequence[int], unit: str) -> None:
    """Check the number of values of an argument."""
    if length not in expected:
        raise ValueError(
            f"{name} has length {length}, expected {describe_lengths(expected)}"
            + (f" (one value for each {unit})" if max(expected) > 1 else "")
        )


def describe_lengths(lengths: Sequence[int]) -> str:
    """Get the text for the expected number of values, for example "1 or 3"."""
    return " or ".join(str(length) for length in sorted(set(lengths)))


def check_color(color: str, label: str) -> str:
    # The other services depend on this module
    from rtflite.services.color_service import color_service

    # An empty string means no color
    if color and not color_service.validate_color(color):
        suggestions = color_service.get_color_suggestions(color, 3)
        hint = f" Did you mean: {', '.join(suggestions)}?" if suggestions else ""
        raise ValueError(f"Invalid {label}: '{color}'.{hint}")
    return color


@contextmanager
def keep_values_after_error(model: BaseModel) -> Iterator[None]:
    """Keep the values of a model if an assignment fails.

    Validators of the model run after the value is assigned.
    """
    values, names = dict(model.__dict__), set(model.model_fields_set)
    try:
        yield
    except Exception:
        model.__dict__.update(values)
        model.model_fields_set.intersection_update(names)
        raise


class RTFComponent(BaseModel):
    """Base class for the components of a document.

    Unknown arguments are errors, and None is the default value of each argument. An
    assignment has the result of the same value in the constructor.

    Each component defines `__init__()` again. Type checkers would use the types of the
    fields otherwise, which are the types after the conversion of a single value. For an
    assignment, they still use these types, so `body.text_format = "b"` is an error of
    the type checker. Pydantic and the API reference need the types of the fields. A
    subclass in the program of a user needs its own `__init__()` for this as well.
    """

    model_config = ConfigDict(
        arbitrary_types_allowed=True, extra="forbid", validate_assignment=True
    )

    # The arguments that change default values of other arguments
    _CHANGES_DEFAULTS: ClassVar[frozenset[str]] = frozenset()

    @classmethod
    def _get_defaults(cls, given: Mapping[str, Any]) -> dict[str, Any]:
        """Get the defaults that depend on the class or on the given values.

        They have the same form as the values of a component.
        """
        return {}

    @classmethod
    def __get_pydantic_json_schema__(
        cls, core_schema: CoreSchema, handler: GetJsonSchemaHandler
    ) -> dict[str, Any]:
        """Use the defaults of the class, not those of the fields, in the schema.

        The API reference displays the schema.
        """
        schema = handler(core_schema)
        # The schema of the output has no properties
        properties = handler.resolve_ref_schema(schema).get("properties", {})
        for name, value in cls._get_defaults({}).items():
            if name in properties:
                properties[name]["default"] = value
        return schema

    def __init__(self, **data: Any) -> None:
        given = {
            name: value
            for name, value in data.items()
            if value is not None or name not in type(self).model_fields
        }
        super().__init__(**(self._get_defaults(given) | given))
        # Default values do not count as set by the user
        self.model_fields_set.intersection_update(given)

    def __setattr__(self, name: str, value: Any) -> None:
        if (
            name not in type(self).model_fields
            or not (value is None or name in self._CHANGES_DEFAULTS)
            or self.model_config.get("frozen")  # This is an error
        ):
            with keep_values_after_error(self):
                super().__setattr__(name, value)
            return

        component = type(self).__new__(type(self))
        # A subclass can have other arguments in its constructor
        RTFComponent.__init__(component, **(self._get_set_values() | {name: value}))
        self.__dict__.update(component.__dict__)
        self.model_fields_set.clear()
        self.model_fields_set.update(component.model_fields_set)

    def _get_set_values(self) -> dict[str, Any]:
        """Get the values of the user, and the default values that were modified."""
        values = {name: getattr(self, name) for name in self.model_fields_set}
        defaults = {
            name: field.get_default(call_default_factory=True)
            for name, field in type(self).model_fields.items()
        } | self._get_defaults(values)
        return values | {
            name: getattr(self, name)
            for name in defaults.keys() - values.keys()
            if getattr(self, name) != defaults[name]
        }

    @model_serializer(mode="wrap")
    def _serialize(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        """Get the values that are set, which create the same component."""
        # Pydantic 2.1 tries other types here, which the handler rejects
        values = handler(self)
        names = self._get_set_values()
        return {name: value for name, value in values.items() if name in names}


# Attributes of a paragraph, which can have several lines
_PARAGRAPH_ATTRIBUTES = (
    "justification",
    "indent_first",
    "indent_left",
    "indent_right",
    "space",
    "space_before",
    "space_after",
    "hyphenation",
)


class TextAttributes(RTFComponent):
    """Base class for text-related attributes in RTF components"""

    text_font: IntegerValues | None = Field(
        default=None, description="Font number for text"
    )
    text_format: list[str] | list[list[str]] | None = Field(
        default=None,
        description="Text formatting (e.g. 'b' for 'bold', 'i' for'italic')",
    )
    text_font_size: FloatValues | None = Field(
        default=None, description="Font size in points"
    )
    text_color: list[str] | list[list[str]] | None = Field(
        default=None, description="Name of the text color, such as 'red'"
    )
    text_background_color: list[str] | list[list[str]] | None = Field(
        default=None, description="Name of the background color, such as 'red'"
    )
    text_justification: list[str] | list[list[str]] | None = Field(
        default=None,
        description=(
            "Text alignment ('l'=left, 'c'=center, 'r'=right, 'j'=justified, "
            "'d'=justified too, like in r2rtf)"
        ),
    )
    text_indent_first: IntegerValues | None = Field(
        default=None, description="First line indent in twips"
    )
    text_indent_left: IntegerValues | None = Field(
        default=None, description="Left indent in twips"
    )
    text_indent_right: IntegerValues | None = Field(
        default=None, description="Right indent in twips"
    )
    text_space: FloatValues | None = Field(
        default=None, description="Line spacing multiplier (1, 1.5, or 2)"
    )
    text_space_before: IntegerValues | None = Field(
        default=None, description="Space before paragraph in twips"
    )
    text_space_after: IntegerValues | None = Field(
        default=None, description="Space after paragraph in twips"
    )
    text_hyphenation: BooleanValues | None = Field(
        default=None, description="Enable automatic hyphenation"
    )
    text_convert: BooleanValues | None = Field(
        default=[True], description="Convert LaTeX commands to Unicode characters"
    )

    def __init__(self, **data: Any) -> None:
        super().__init__(**data)

    @classmethod
    def _normalize_shape(cls, v: Any) -> Any:
        """Convert the values of an attribute to the shape used by the component."""
        if isinstance(v, (int, str, float, bool)):
            return [v]
        return v

    @field_validator(
        "text_font",
        "text_format",
        "text_font_size",
        "text_color",
        "text_background_color",
        "text_justification",
        "text_indent_first",
        "text_indent_left",
        "text_indent_right",
        "text_space",
        "text_space_before",
        "text_space_after",
        "text_hyphenation",
        "text_convert",
        mode="before",
    )
    @classmethod
    def normalize_text_attribute(cls, v):
        return cls._normalize_shape(v)

    @field_validator("text_font")
    @classmethod
    def validate_text_font(cls, v):
        for font in _iter_values(v or []):
            check_choice(font, "font number", Utils._font_type()["type"])
        return v

    @field_validator("text_format")
    @classmethod
    def validate_text_format(cls, v):
        for text_format in _iter_values(v or []):
            for code in text_format:
                check_choice(code, "text format", FORMAT_CODES)
        return v

    @field_validator("text_font_size")
    @classmethod
    def validate_text_font_size(cls, v):
        for size in _iter_values(v or []):
            if not 0 < size < math.inf:
                raise ValueError(f"Invalid font size: {size}. Must be greater than 0")
        return v

    @field_validator("text_space")
    @classmethod
    def validate_text_space(cls, v):
        for space in _iter_values(v or []):
            check_choice(space, "line spacing", (1, 1.5, 2))
        return v

    @field_validator("text_color")
    @classmethod
    def validate_text_color(cls, v):
        for color in _iter_values(v or []):
            check_color(color, "text color")
        return v

    @field_validator("text_background_color")
    @classmethod
    def validate_text_background_color(cls, v):
        for color in _iter_values(v or []):
            check_color(color, "text background color")
        return v

    @field_validator("text_justification")
    @classmethod
    def validate_text_justification(cls, v):
        for justification in _iter_values(v or []):
            check_choice(justification, "text justification", TEXT_JUSTIFICATION_CODES)
        return v

    def _text_content(
        self, text: str, row: int, column: int = 0, is_rtf: bool = False
    ) -> TextContent:
        """Create the content of a cell or a line with its attributes."""
        attributes = {
            "font": self.text_font,
            "size": self.text_font_size,
            "format": self.text_format,
            "color": self.text_color,
            "background_color": self.text_background_color,
            "justification": self.text_justification,
            "indent_first": self.text_indent_first,
            "indent_left": self.text_indent_left,
            "indent_right": self.text_indent_right,
            "space": self.text_space,
            "space_before": self.text_space_before,
            "space_after": self.text_space_after,
            "convert": self.text_convert,
            "hyphenation": self.text_hyphenation,
        }
        values = {
            name: lookup_value(attribute, row, column)
            for name, attribute in attributes.items()
        }
        # Text without a value for hyphenation uses the setting of the document
        return TextContent(
            text=text,
            is_rtf=is_rtf,
            hyphenation=values.pop("hyphenation"),
            **{k: value for k, value in values.items() if value is not None},
        )

    def _encode_text(
        self, text: Sequence[str], method: str, indent: int = 0
    ) -> str | list[str]:
        """Convert lines of text into RTF syntax.

        Args:
            text: Lines of text.
            method: "paragraph" for a list with one paragraph for each line, or
                "line" for a single paragraph with line breaks. If the lines have
                different paragraph formatting, "line" writes separate paragraphs.
            indent: Additional indentation in twips for the side of the page that the
                text is aligned with.
        """
        lines = [self._text_content(str(line), i) for i, line in enumerate(text)]
        for line in lines:
            if line.justification == "l":
                line.indent_left += indent
            elif line.justification == "r":
                line.indent_right += indent

        if method == "paragraph":
            return [line._as_rtf(method="paragraph") for line in lines]

        if method == "line":
            # The values are compared, because "d" and "j" have the same control word
            formatting = {
                tuple(getattr(line, name) for name in _PARAGRAPH_ATTRIBUTES)
                for line in lines
            }
            if len(formatting) > 1:
                return "".join(line._as_rtf(method="paragraph") for line in lines)

            content = "\\line".join(line._as_rtf(method="plain") for line in lines)
            return f"{{\\pard{lines[0]._get_paragraph_formatting()}{content}\\par}}"

        raise ValueError(f"Invalid method: {method}")

    def calculate_lines(
        self, text: str, available_width: float, row_idx: int = 0, col_idx: int = 0
    ) -> int:
        """
        Calculate number of lines needed for text given available width.

        Args:
            text: Text content to measure
            available_width: Available width in inches
            row_idx: Row index for attribute lookup (default: 0)
            col_idx: Column index for attribute lookup (default: 0)

        Returns:
            Number of lines needed (minimum 1)
        """
        if not text or available_width <= 0:
            return 1

        if self.text_font is None:
            raise ValueError("text_font must be set to calculate lines")
        if self.text_font_size is None:
            raise ValueError("text_font_size must be set to calculate lines")
        font = lookup_value(self.text_font, row_idx, col_idx)
        font_size = lookup_value(self.text_font_size, row_idx, col_idx)

        # Simple approximation: divide the width of each line by the available
        # width and round up
        text_format = lookup_value(self.text_format, row_idx, col_idx) or ""
        text = replace_carriage_returns(text)
        lines = measure_lines(text, font, font_size, text_format)
        return sum(max(1, math.ceil(width / available_width)) for _, width in lines)


class CellAttributes(TextAttributes):
    """Base class for components that are displayed as cells of a table

    An attribute can be a single value, a list with one value for each column, a tuple
    with one value for each row, or a nested list or data frame with one value for each
    cell.
    """

    border_left: list[list[str]] = Field(
        default=[[""]], description="Left border style"
    )
    border_right: list[list[str]] = Field(
        default=[[""]], description="Right border style"
    )
    border_top: list[list[str]] = Field(default=[[""]], description="Top border style")
    border_bottom: list[list[str]] = Field(
        default=[[""]], description="Bottom border style"
    )
    border_color_left: list[list[str]] = Field(
        default=[[""]], description="Left border color"
    )
    border_color_right: list[list[str]] = Field(
        default=[[""]], description="Right border color"
    )
    border_color_top: list[list[str]] = Field(
        default=[[""]], description="Top border color"
    )
    border_color_bottom: list[list[str]] = Field(
        default=[[""]], description="Bottom border color"
    )
    border_width: list[list[PositiveInt]] = Field(
        default=[[15]], description="Border width in twips"
    )
    cell_height: list[list[PositiveFloat]] = Field(
        default=[[0.15]],
        description=(
            "Space between the text of neighboring cells in inches, with one half on "
            "each side of a cell. It is not the height of the row, which is defined by "
            "its text. Use `text_space_before` and `text_space_after` for higher rows, "
            "and `cell_nrow`, because page breaks do not count this space"
        ),
    )
    cell_justification: list[list[str]] = Field(
        default=[["c"]],
        description="Table row alignment ('l'=left, 'c'=center, 'r'=right)",
    )
    cell_vertical_justification: list[list[str]] = Field(
        default=[["center"]],
        description=(
            "Cell vertical alignment ('top', 'center', 'bottom', 'merge_first', "
            "'merge_rest')"
        ),
    )
    cell_nrow: list[list[PositiveInt]] | None = Field(
        default=None,
        description=(
            "Number of lines of each row of the table body, or of the footnote or "
            "source, which is used for page breaks. By default, it is estimated from "
            "the text"
        ),
    )

    def __init__(self, **data: Any) -> None:
        super().__init__(**data)

    @classmethod
    def _normalize_shape(cls, v: Any) -> Any:
        return _to_nested_list(v)

    @field_validator(
        "border_left",
        "border_right",
        "border_top",
        "border_bottom",
        "border_color_left",
        "border_color_right",
        "border_color_top",
        "border_color_bottom",
        "border_width",
        "cell_height",
        "cell_justification",
        "cell_vertical_justification",
        "cell_nrow",
        mode="before",
    )
    @classmethod
    def normalize_cell_attribute(cls, v):
        return cls._normalize_shape(v)

    @field_validator("border_left", "border_right", "border_top", "border_bottom")
    @classmethod
    def validate_border(cls, v):
        return _map_values(
            v,
            lambda style: check_choice(
                style, "border style", BORDER_CODES, BORDER_STYLE_ALIASES
            ),
        )

    @field_validator(
        "border_color_left",
        "border_color_right",
        "border_color_top",
        "border_color_bottom",
    )
    @classmethod
    def validate_border_colors(cls, v):
        for color in _iter_values(v):
            check_color(color, "border color")
        return v

    @field_validator("cell_height", "cell_justification")
    @classmethod
    def validate_row_attribute(cls, v):
        if any(len(set(row)) > 1 for row in v):
            raise ValueError(
                "All cells of a row must have the same value. Use a tuple for one "
                "value for each row"
            )
        return v

    @field_validator("cell_justification")
    @classmethod
    def validate_cell_justification(cls, v):
        for justification in _iter_values(v):
            check_choice(justification, "cell justification", ROW_JUSTIFICATION_CODES)
        return v

    @field_validator("cell_vertical_justification")
    @classmethod
    def validate_cell_vertical_justification(cls, v):
        return _map_values(
            v,
            lambda justification: check_choice(
                justification,
                "cell vertical justification",
                VERTICAL_ALIGNMENT_CODES,
                VERTICAL_ALIGNMENT_ALIASES,
            ),
        )

    def _encode_cell(
        self,
        text: str,
        width: float,
        row: int,
        column: int,
        border_right: bool = True,
        is_rtf: bool = False,
    ) -> Cell:
        """Create a table cell with the attributes at a position."""

        border_width = lookup_value(self.border_width, row, column)

        def border(style: list[list[str]], color: list[list[str]]) -> Border:
            return Border(
                style=lookup_value(style, row, column) or "",
                width=border_width or RTFConstants.DEFAULT_BORDER_WIDTH,
                color=lookup_value(color, row, column) or None,
            )

        return Cell(
            text=self._text_content(text, row, column, is_rtf),
            width=width,
            border_left=border(self.border_left, self.border_color_left),
            border_right=(
                border(self.border_right, self.border_color_right)
                if border_right
                else None
            ),
            border_top=border(self.border_top, self.border_color_top),
            border_bottom=border(self.border_bottom, self.border_color_bottom),
            vertical_justification=lookup_value(
                self.cell_vertical_justification, row, column
            ),
        )

    def _encode(
        self,
        df: pl.DataFrame,
        col_widths: Sequence[float],
        row_offset: int = 0,
        is_rtf: bool = False,
    ) -> list[str]:
        """Convert rows of data into RTF syntax.

        Args:
            df: Data with one column for each table column.
            col_widths: Position of the right edge of each column in inches.
            row_offset: Row of the attributes that belongs to the first data row.
            is_rtf: Whether the data is RTF code.
        """
        rows: list[str] = []
        for i, values in enumerate(df.iter_rows(), start=row_offset):
            cells = [
                self._encode_cell(
                    # Null values are displayed as empty cells
                    text="" if value is None else str(value),
                    width=col_widths[j],
                    row=i,
                    column=j,
                    border_right=j == df.width - 1,
                    is_rtf=is_rtf,
                )
                for j, value in enumerate(values)
            ]
            row = Row(
                row_cells=cells,
                justification=lookup_value(self.cell_justification, i),
                height=lookup_value(self.cell_height, i),
            )
            rows.extend(row._as_rtf())

        return rows


class TableAttributes(CellAttributes):
    """Base class for the attributes of a table with rows and columns."""

    col_rel_width: PositiveFloats | None = Field(
        default=None, description="Relative widths of table columns"
    )
    border_first: list[list[str]] = Field(
        default=[[""]], description="Top border style of the first row on each page"
    )
    border_last: list[list[str]] = Field(
        default=[[""]], description="Bottom border style of the last row on each page"
    )
    border_color_first: list[list[str]] = Field(
        default=[[""]], description="Top border color of the first row on each page"
    )
    border_color_last: list[list[str]] = Field(
        default=[[""]], description="Bottom border color of the last row on each page"
    )

    def __init__(self, **data: Any) -> None:
        super().__init__(**data)

    @field_validator(
        "border_first",
        "border_last",
        "border_color_first",
        "border_color_last",
        mode="before",
    )
    @classmethod
    def normalize_table_attribute(cls, v):
        return cls._normalize_shape(v)

    @field_validator("border_first", "border_last")
    @classmethod
    def validate_table_border(cls, v):
        return cls.validate_border(v)

    @field_validator("border_color_first", "border_color_last")
    @classmethod
    def validate_table_border_colors(cls, v):
        return cls.validate_border_colors(v)


class BroadcastValue(BaseModel):
    """Expand a value to the dimensions of a table."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    value: Any = Field(
        ...,
        description="The value of the table, can be various types including DataFrame.",
    )

    dimension: tuple[int, int] | None = Field(
        None, description="Dimensions of the table (rows, columns)"
    )

    @field_validator("value", mode="before")
    @classmethod
    def convert_value(cls, v):
        return _to_nested_list(v)

    @field_validator("dimension")
    @classmethod
    def validate_dimension(cls, v):
        if v is None:
            return v

        rows, cols = v
        if rows < 0 or cols <= 0:
            raise ValueError("rows must be non-negative and cols must be positive")

        return v

    def iloc(self, row_index: int, column_index: int) -> Any:
        if self.value is None:
            return None

        try:
            return self.value[row_index % len(self.value)][
                column_index % len(self.value[0])
            ]
        except IndexError as e:
            raise ValueError(f"Invalid DataFrame index or slice: {e}") from e

    def to_list(self) -> list | None:
        if self.value is None:
            return None

        if self.dimension is None:
            return self.value

        row_count, col_count = len(self.value), len(self.value[0])

        row_repeats = max(1, (self.dimension[0] + row_count - 1) // row_count)
        col_repeats = max(1, (self.dimension[1] + col_count - 1) // col_count)

        value = [column * col_repeats for column in self.value] * row_repeats
        return [row[: self.dimension[1]] for row in value[: self.dimension[0]]]

    def update_row(self, row_index: int, row_value: list):
        if self.value is None:
            return None

        self.value = self.to_list()
        self.value[row_index] = row_value
        return self.value

    def update_column(self, column_index: int, column_value: list):
        if self.value is None:
            return None

        self.value = self.to_list()
        for i, row in enumerate(self.value):
            row[column_index] = column_value[i]
        return self.value

    def update_cell(self, row_index: int, column_index: int, cell_value: Any):
        if self.value is None:
            return None

        self.value = self.to_list()
        self.value[row_index][column_index] = cell_value
        return self.value
