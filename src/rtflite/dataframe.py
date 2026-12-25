"""Conversion of user-supplied data frames to polars, and of their values to text."""

import math
import struct
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

import narwhals as nw
import polars as pl


def is_data_frame(value: Any) -> bool:
    """Check if a value is a data frame that `to_polars()` may be able to convert."""
    return (
        isinstance(value, (pl.DataFrame, pl.LazyFrame))
        or hasattr(value, "__dataframe__")
        or hasattr(value, "columns")
    )


def column_to_polars(column: nw.Series) -> pl.Series:
    """Convert a column to polars.

    polars needs pyarrow for most columns of pandas, such as text, but pandas does not
    install it. Without pyarrow, only types that have the same values in Python are
    converted. For example, a time zone can be lost for a date with a time.

    Args:
        column: Column to convert.

    Returns:
        The column as a polars Series.

    Raises:
        ImportError: If pyarrow is not installed and is needed for the values.
        ValueError: If a column that needs pyarrow has text and other values.
    """
    try:
        return column.to_polars()
    except ImportError:
        missing = column.is_null().to_list()

    values: list[Any] = []
    for value, is_missing in zip(column.to_list(), missing, strict=True):
        if isinstance(value, str):
            value = str.__str__(value)  # For example, text of numpy
        values.append(None if is_missing else value)
    types = {type(value) for value in values if value is not None}
    names = ", ".join(sorted(x.__name__ for x in types))
    if len(types) > 1 and str in types:
        raise ValueError(f"the values have different types ({names})")
    if len(types) > 1 or not types <= {str, int, bool, date}:
        raise ImportError(
            f"pyarrow is not installed, and polars needs it for these values ({names})"
        )
    return pl.Series(values, dtype=None if types else pl.String)


def to_polars(data: Any) -> pl.DataFrame:
    """Convert a data frame to an eager polars DataFrame.

    Accepts every data frame that narwhals supports, such as pandas and polars
    data frames and pyarrow tables. Lazy frames are collected. A pandas index is
    not part of the data and is dropped.

    Args:
        data: Data frame to convert.

    Returns:
        The data as a polars DataFrame.

    Raises:
        ValueError: If `data` is not a supported data frame, or if a column has values
            that cannot be displayed as text.
    """
    if isinstance(data, pl.DataFrame):
        for name, dtype in data.schema.items():
            _check_type(name, dtype)
        return data

    try:
        frame = nw.from_native(data)
    except TypeError as e:
        raise ValueError(
            "Expected a polars or pandas DataFrame, a pyarrow Table, or another "
            f"data frame supported by narwhals, got {type(data).__name__}"
        ) from e

    if isinstance(frame, nw.LazyFrame):
        frame = frame.collect()

    columns: list[pl.Series] = []
    for name in frame.columns:
        source = frame.get_column(name)
        try:
            column = column_to_polars(source).alias(str(source.name))
        # The error of polars for numbers with more than 38 digits is not an `Exception`
        except (Exception, pl.exceptions.PanicException) as e:
            install = ", or install pyarrow" if isinstance(e, ImportError) else ""
            raise ValueError(
                f"Cannot convert the values of column '{source.name}': {e}. "
                f"{_CONVERT_TO_TEXT}{install}"
            ) from e
        _check_type(column.name, column.dtype)
        # polars can load the internal numbers of a type that it does not have, such as
        # periods of pandas
        if source.dtype == nw.Unknown and column.dtype.is_integer():
            raise _get_type_error(column.name, source.dtype)
        columns.append(column)

    names = [column.name for column in columns]
    if duplicates := sorted({name for name in names if names.count(name) > 1}):
        raise ValueError(f"Several columns have the name {', '.join(duplicates)}")
    # polars gives a column without a name another name in a list of columns
    return pl.DataFrame({column.name: column for column in columns})


_CONVERT_TO_TEXT = (
    "Convert the column to text first, for example with `astype(str)` in pandas"
)


def _get_type_error(name: str, dtype: Any) -> ValueError:
    return ValueError(
        f"Column '{name}' has the type {dtype}, which cannot be displayed. "
        f"{_CONVERT_TO_TEXT}"
    )


def _check_type(name: str, dtype: pl.DataType) -> None:
    """Check that `format_value()` has a rule for the type of a column."""
    if not (
        dtype.is_numeric()
        or dtype.is_temporal()
        or dtype in (pl.String, pl.Boolean, pl.Null, pl.Categorical, pl.Enum)
    ):
        raise _get_type_error(name, dtype)


def format_data(df: pl.DataFrame) -> pl.DataFrame:
    """Convert all values of a data frame to the text that is displayed in a table.

    See `format_value()` for the rules.
    """
    return df.with_columns(
        pl.Series(
            column.name,
            [
                format_value(
                    _round_single_precision(value)
                    if column.dtype == pl.Float32 and value is not None
                    else value
                )
                for value in column.to_list()
            ],
            dtype=pl.String,
        )
        for column in df.iter_columns()
        if column.dtype != pl.String
    )


def _round_single_precision(value: float) -> float:
    """Round a number with single precision to its 7 significant digits.

    Whole numbers can have up to 9 digits, if the number is not the same with 7 digits.
    """
    for digits in (7, 8, 9):
        rounded = float(f"{value:.{digits}g}")
        if not value.is_integer() or struct.pack("f", rounded) == struct.pack(
            "f", value
        ):
            break
    return rounded


def format_value(value: Any) -> str | None:
    """Convert a value to the text that is displayed in a table.

    - Floating-point numbers have up to 15 significant digits and no zeros at the end,
      for example `3` instead of `3.0`, and `0.3` instead of `0.30000000000000004`.
      Numbers with 16 to 18 digits before the decimal point are whole numbers without
      an exponent, like in r2rtf.
    - Dates with a time have no time if it is midnight. They are in their time zone,
      without its name or offset.
    - Seconds have no zeros at the end, for example `09:30:15.5`.
    - Decimal numbers have all digits and no exponent, for example `0.00000000`.
    - Missing values, including NaN, have no text.
    - Other values are converted with `str()`.
    """
    if value is None:
        return None
    if isinstance(value, float):
        if math.isnan(value):
            return None
        if abs(value) < 1e18 and (value.is_integer() or abs(value) >= 1e15):
            return str(round(value))
        return f"{value:.15g}"
    if isinstance(value, Decimal):
        return f"{value:f}"
    if isinstance(value, datetime):
        if value.time() == time():
            return str(value.date())
        value = value.replace(tzinfo=None)
    if isinstance(value, (datetime, time)) and value.microsecond:
        return str(value).rstrip("0")
    return str(value)
