"""Conversion of user-supplied data frames to polars."""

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
