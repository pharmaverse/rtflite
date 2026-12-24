"""Conversion of user-supplied data frames to polars, and of their values to text."""

import math
from datetime import datetime, time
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
        ValueError: If `data` is not a supported data frame.
    """
    if isinstance(data, pl.DataFrame):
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
    return frame.to_polars()


def format_data(df: pl.DataFrame) -> pl.DataFrame:
    """Convert all values of a data frame to the text that is displayed in a table.

    See `format_value()` for the rules.
    """
    return df.with_columns(
        pl.Series(
            column.name,
            [
                # Numbers with single precision have 7 significant digits
                format_value(value, digits=7 if column.dtype == pl.Float32 else 15)
                for value in column.to_list()
            ],
            dtype=pl.String,
        )
        for column in df.iter_columns()
        if column.dtype != pl.String
    )


def format_value(value: Any, digits: int = 15) -> str | None:
    """Convert a value to the text that is displayed in a table.

    - Floating-point numbers have up to 15 significant digits and no zeros at the end,
      for example `3` instead of `3.0`, and `0.3` instead of `0.30000000000000004`.
    - Dates with a time have no time if it is midnight.
    - Missing values, including NaN, have no text.
    - Other values are converted with `str()`.
    """
    if value is None:
        return None
    if isinstance(value, float):
        # Adding zero removes the sign of a negative zero
        return None if math.isnan(value) else f"{value + 0.0:.{digits}g}"
    if isinstance(value, datetime) and value.time() == time():
        return str(value.date())
    return str(value)
