"""Tests for data frames of different types as input."""

import datetime as dt
import math
import os
import re
import subprocess
import sys
import uuid
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest
from pydantic import ValidationError

import rtflite as rtf
from rtflite.dataframe import format_data, to_polars

from .conftest import import_module
from .utils_snapshot import assert_parity

DATA = {"a": [1, 2], "b": ["x", None], "c": [0.5, 1.25]}


def make_frame(kind: str, data: dict):
    if kind == "polars":
        return pl.DataFrame(data)
    if kind == "polars lazy":
        return pl.LazyFrame(data)
    if kind == "pandas":
        return import_module("pandas").DataFrame(data)
    return import_module("pyarrow").table(data)


all_kinds = pytest.mark.parametrize("kind", ["polars lazy", "pandas", "pyarrow"])


@all_kinds
def test_output_is_the_same_as_for_polars(kind):
    expected = rtf.RTFDocument(df=pl.DataFrame(DATA)).rtf_encode()
    assert rtf.RTFDocument(df=make_frame(kind, DATA)).rtf_encode() == expected


@all_kinds
@pytest.mark.parametrize("name", [None, "page_by", "subline_by", "group_by"])
def test_column_without_name(kind, name):
    data = {"": ["A", "B"], "column_0": ["1", "2"], "x": ["3", "4"]}
    body = rtf.RTFBody(**({} if name is None else {name: [""]}))
    expected = rtf.RTFDocument(df=pl.DataFrame(data), rtf_body=body).rtf_encode()
    document = rtf.RTFDocument(df=make_frame(kind, data), rtf_body=body)
    assert document.df.columns == ["", "column_0", "x"]
    assert document.rtf_encode() == expected


@all_kinds
def test_multi_section_document(kind):
    def encode(frames):
        return rtf.RTFDocument(
            df=frames, rtf_body=[rtf.RTFBody(), rtf.RTFBody()]
        ).rtf_encode()

    frame = make_frame(kind, DATA)
    polars_frame = pl.DataFrame(DATA)
    assert encode([polars_frame, frame]) == encode([polars_frame, polars_frame])


@all_kinds
def test_data_frame_as_attribute(kind):
    values = {"a": ["l", "r"], "b": ["c", "c"]}
    body = rtf.RTFBody(text_justification=make_frame(kind, values))
    assert body.text_justification == [["l", "c"], ["r", "c"]]


@pytest.mark.parametrize("kind", ["polars", "polars lazy", "pandas", "pyarrow"])
def test_data_frame_as_column_header(kind):
    header = rtf.RTFColumnHeader(text=make_frame(kind, {"x": ["A"], "y": ["B"]}))
    assert header.text == ["A", "B"]


@pytest.mark.parametrize(("height", "width"), [(2, 2), (0, 1), (0, 2)])
def test_data_frame_with_several_header_rows(height, width):
    text = pl.DataFrame({f"c{i}": ["a"] * height for i in range(width)})
    message = (
        f"(?s)text.*must have one row, or one column, got {height} rows and {width} col"
    )
    with pytest.raises(ValidationError, match=message):
        rtf.RTFColumnHeader(text=text)


def test_pandas_index_is_dropped():
    pd = import_module("pandas")
    frame = pd.DataFrame({"a": [1, 2]}, index=["row 1", "row 2"])
    assert to_polars(frame).columns == ["a"]


def test_dates_are_preserved():
    pd = import_module("pandas")
    dates = [dt.date(2024, 1, 31), dt.date(2024, 2, 29)]
    assert to_polars(pd.DataFrame({"d": dates}))["d"].to_list() == dates


@pytest.mark.parametrize("value", ["text", {"a": [1]}, 1])
def test_other_input_is_rejected(value):
    message = rf"Expected a polars or pandas DataFrame.* got {type(value).__name__}"
    with pytest.raises(ValueError, match=message):
        rtf.RTFDocument(df=value)
    with pytest.raises(ValueError, match=rf"`df` at index 1: {message}"):
        rtf.RTFDocument(
            df=[pl.DataFrame({"a": [1]}), value],
            rtf_body=[rtf.RTFBody(), rtf.RTFBody()],
        )


@pytest.mark.parametrize("value", [[], ()])
def test_empty_list_is_rejected(value):
    with pytest.raises(ValidationError, match="The list of data frames is empty"):
        rtf.RTFDocument(df=value, rtf_body=[])


class TestTypes:
    """Values are never displayed as Python code, or as the numbers that are stored."""

    # The second message is from old versions of polars
    MESSAGE = (
        r"(Column 'x' has the type|Cannot convert the values of column 'x').*"
        "Convert the column to text first"
    )

    @pytest.mark.parametrize(
        ("values", "dtype"),
        [
            ([{"a": 1}], None),
            ([[1, 2]], None),
            ([[1, 2]], pl.Array(pl.Int64, 2)),
            ([Path("a")], pl.Object),
            ([b"a"], pl.Binary),
        ],
    )
    def test_types_of_polars(self, values, dtype):
        df = pl.DataFrame({"y": ["a"], "x": pl.Series(values, dtype=dtype)})
        for frame in (df, df.lazy()):
            with pytest.raises(ValidationError, match=self.MESSAGE):
                rtf.RTFDocument(df=frame)

    @staticmethod
    def make_pandas(kind: str):
        pd = import_module("pandas")
        periods = pd.period_range("2024-01", periods=2, freq="M")
        values = {
            "period": periods,
            "interval": pd.interval_range(0, 2),
            "category": pd.Categorical(periods),
            "uuid": [uuid.UUID(int=1), uuid.UUID(int=2)],
            "list": [[1], [2]],
        }
        return pd.DataFrame({"y": ["a", "b"], "x": values[kind]})

    @pytest.mark.parametrize("kind", ["period", "interval", "category", "uuid", "list"])
    def test_types_of_pandas(self, kind):
        df = self.make_pandas(kind)
        with pytest.raises(ValidationError, match=self.MESSAGE):
            rtf.RTFDocument(df=df)
        assert to_polars(df.astype(str))["x"].to_list() == [str(x) for x in df["x"]]

    def test_types_of_pyarrow(self):
        """narwhals does not know some types that polars has."""
        pa = import_module("pyarrow")
        table = pa.table(
            {
                "date": pa.array([dt.date(2024, 1, 2)], pa.date64()),
                "time": pa.array([dt.time(1, 2)], pa.time64("us")),
                "null": pa.nulls(1),
            }
        )
        df = format_data(to_polars(table))
        assert df.rows() == [("2024-01-02", "01:02:00", None)]

    @pytest.mark.parametrize("names", [[0, "0"], ["a", "a"]])
    def test_equal_names(self, names):
        pd = import_module("pandas")
        with pytest.raises(ValidationError, match="(?s)Several|unique"):
            rtf.RTFDocument(df=pd.DataFrame([[1, 2]], columns=names))

    def test_internal_values_of_polars(self):
        """polars can be configured to load the numbers of a type of pandas."""
        import_module("pandas")
        code = (
            "import pandas as pd; from rtflite.dataframe import to_polars; "
            "to_polars(pd.DataFrame({'x': pd.period_range('2024', periods=2)}))"
        )
        # polars reads the variable only once
        env = os.environ | {"POLARS_UNKNOWN_EXTENSION_TYPE_BEHAVIOR": "load_as_storage"}
        result = subprocess.run(
            [sys.executable, "-c", code], env=env, capture_output=True, text=True
        )
        assert re.search(self.MESSAGE, result.stderr)

    @pytest.mark.parametrize("values", [["a", 1, 2.5], [1, "a"], [True, "a"]])
    def test_mixed_values(self, values):
        df = import_module("pandas").DataFrame({"y": values, "x": values})
        df["y"] = 1
        message = (
            "Cannot convert the values of column 'x': .*Convert the column to text"
        )
        with pytest.raises(ValidationError, match=message):
            rtf.RTFDocument(df=df)
        assert to_polars(df.astype(str))["x"].to_list() == [str(x) for x in values]

    def test_long_decimal_numbers(self):
        """polars has at most 38 digits."""
        import_module("pyarrow")
        values = [Decimal(1) / Decimal(3), Decimal(123456789012)]
        df = import_module("pandas").DataFrame({"x": values})
        with pytest.raises(ValidationError, match=self.MESSAGE):
            rtf.RTFDocument(df=df)

    def test_mixed_numbers(self):
        import_module("pyarrow")
        df = import_module("pandas").DataFrame({"x": [1, 2.5]}, dtype=object)
        assert to_polars(df)["x"].to_list() == [1, 2.5]


class TestPandasWithoutPyarrow:
    """pandas does not install pyarrow, which polars needs for most of its columns."""

    @pytest.fixture(autouse=True)
    def without_pyarrow(self, monkeypatch):
        def to_polars(self):
            raise ModuleNotFoundError("pyarrow is required")

        monkeypatch.setattr("narwhals.Series.to_polars", to_polars)

    @pytest.mark.parametrize(
        ("values", "dtype", "expected"),
        [
            (["a", None, "caf\u00e9"], None, ["a", None, "caf\u00e9"]),
            (["a", float("nan")], object, ["a", None]),
            (["b", "a", None], "category", ["b", "a", None]),
            ([1, None], "Int64", ["1", None]),
            ([True, None], "boolean", ["True", None]),
            ([dt.date(2024, 1, 31), None], object, ["2024-01-31", None]),
            ([None, None], object, [None, None]),
            ([], object, []),
        ],
    )
    def test_values(self, values, dtype, expected):
        pd = import_module("pandas")
        frame = pd.DataFrame({"x": pd.Series(values, dtype=dtype)})
        df = format_data(to_polars(frame))
        assert df["x"].dtype == pl.String
        assert df["x"].to_list() == expected

    @pytest.mark.parametrize(
        "values",
        [
            [dt.datetime(2024, 1, 2, 3, tzinfo=dt.timezone.utc)],
            [dt.time(1, 2)],
            [Decimal("1.50")],
            [1.5],
        ],
    )
    def test_other_values(self, values):
        """The conversion of these values can change them, or is not possible."""
        pd = import_module("pandas")
        df = pd.DataFrame({"x": pd.Series(values, dtype=object)})
        message = (
            "column 'x': pyarrow is not installed.*Convert the column to text first.*"
            ", or install pyarrow"
        )
        with pytest.raises(ValidationError, match=message):
            rtf.RTFDocument(df=df)
        assert to_polars(df.astype(str))["x"].to_list() == [str(x) for x in values]

    def test_text_of_other_types(self):
        """pandas keeps the values of numpy, also after `astype(str)`."""
        pd, np = import_module("pandas"), import_module("numpy")
        frame = pd.DataFrame({"x": [np.str_("a"), None, np.str_("b")]})
        values = to_polars(frame)["x"].to_list()
        assert values == ["a", None, "b"]
        assert [type(value) for value in values] == [str, type(None), str]

    def test_text_and_numbers(self):
        """pyarrow does not help for these values."""
        df = import_module("pandas").DataFrame({"x": [1, "a"]})
        message = r"column 'x': the values have different types \(int, str\).*pandas$"
        with pytest.raises(ValueError, match=message):
            to_polars(df)
        assert to_polars(df.astype(str))["x"].to_list() == ["1", "a"]

    def test_rich_text(self):
        column = import_module("pandas").Series(["{.emph a}", None])
        assert rtf.rich_text(column) == rtf.rich_text(["{.emph a}", None])


@pytest.mark.parametrize("columns", [[0, 1], ["a", 1]])
def test_column_names_of_pandas_are_text(columns):
    frame = import_module("pandas").DataFrame([[1, 2]], columns=columns)
    assert to_polars(frame).columns == [str(name) for name in columns]


def test_input_dictionary_is_not_modified():
    frame = pl.LazyFrame(DATA)
    values = {"df": frame}
    rtf.RTFDocument.model_validate(values)
    assert values["df"] is frame


class TestFormatData:
    @pytest.mark.parametrize(
        ("values", "dtype", "expected"),
        [
            ([3.0, 0.1 + 0.2, 1e5, None], pl.Float64, ["3", "0.3", "100000", None]),
            ([float("nan"), -0.0, 2.50], pl.Float64, [None, "0", "2.5"]),
            ([1e-4, 1e-5, float("inf")], pl.Float64, ["0.0001", "1e-05", "inf"]),
            (
                [1e15, 2.0**53, -1234567890123456.0, 123456789012345680.0],
                pl.Float64,
                [
                    "1000000000000000",
                    "9007199254740992",
                    "-1234567890123456",
                    "123456789012345680",
                ],
            ),
            ([1e18, 1.5e300], pl.Float64, ["1e+18", "1.5e+300"]),
            (
                [0.1, 3.3, 1 / 3, 16777216, 20000002, 123456789, 1e11, None, -math.inf],
                pl.Float32,
                ["0.1", "3.3", "0.3333333", "16777216", "20000002", "123456790"]
                + ["100000000000", None, "-inf"],
            ),
            ([2**53 + 1, -1], pl.Int64, ["9007199254740993", "-1"]),
            ([True, False, None], pl.Boolean, ["True", "False", None]),
            ([Decimal("1.50")], pl.Decimal(10, 2), ["1.50"]),
            (
                [Decimal("0E-8"), Decimal("-1.0E-7"), Decimal("1.25000000"), None],
                pl.Decimal(12, 8),
                ["0.00000000", "-0.00000010", "1.25000000", None],
            ),
            (["b", "a"], pl.Categorical, ["b", "a"]),
            ([dt.date(2024, 1, 15)], pl.Date, ["2024-01-15"]),
            (
                [dt.datetime(2024, 1, 15), dt.datetime(2024, 1, 15, 9, 30)],
                pl.Datetime,
                ["2024-01-15", "2024-01-15 09:30:00"],
            ),
            (
                [
                    dt.datetime(2024, 1, 15, 9, 30, 15, 500000),
                    dt.datetime(2024, 1, 15, 9, 30, 10),
                ],
                pl.Datetime,
                ["2024-01-15 09:30:15.5", "2024-01-15 09:30:10"],
            ),
            (
                [
                    dt.datetime(2024, 1, 15, 14, 30, tzinfo=dt.timezone.utc),
                    dt.datetime(2024, 1, 15, 5, tzinfo=dt.timezone.utc),
                ],
                pl.Datetime(time_zone="America/New_York"),
                ["2024-01-15 09:30:00", "2024-01-15"],
            ),
            (
                [dt.time(9, 30), dt.time(9, 30, 10, 20)],
                pl.Time,
                ["09:30:00", "09:30:10.00002"],
            ),
            ([None, None], pl.Null, [None, None]),
            (
                [dt.timedelta(hours=26), dt.timedelta(seconds=0.5)],
                pl.Duration,
                ["1 day, 2:00:00", "0:00:00.500000"],
            ),
            (["b"], pl.Enum(["b"]), ["b"]),
        ],
    )
    def test_values_of_each_type(self, values, dtype, expected):
        df = format_data(pl.DataFrame({"x": pl.Series(values, dtype=dtype)}))
        assert df["x"].dtype == pl.String
        assert df["x"].to_list() == expected

    def test_values_match_r2rtf(self, r_snapshot):
        # ```{r, values}
        # library(r2rtf)
        # utc <- paste("2024-01-15", c("09:30:15.5", "09:30:10", "00:00:00"))
        # new_york <- paste("2024-01-15", c("09:30:00", "00:00:00"))
        # data.frame(
        #   number = c(3, 0.1 + 0.2, -0.0012, 123456.75),
        #   long = c(1234567890123456, 123456789012345680, 1234567890123456.5, -2^53),
        #   integer = c(1L, NA, 30000L, 123456789L),
        #   date = as.Date("2024-01-15"),
        #   utc = as.POSIXct(c(utc, NA), tz = "UTC", format = "%Y-%m-%d %H:%M:%OS"),
        #   new_york = as.POSIXct(c(new_york, NA, NA), tz = "America/New_York")
        # ) |>
        #   rtf_body() |>
        #   rtf_encode() |>
        #   write_rtf(tempfile()) |>
        #   readLines() |>
        #   cat(sep = "\n")
        # ```
        times = [
            dt.datetime(2024, 1, 15, 9, 30, 15, 500000),
            dt.datetime(2024, 1, 15, 9, 30, 10),
            dt.datetime(2024, 1, 15),
            None,
        ]
        new_york = [dt.datetime(2024, 1, 15, 9, 30), times[2], None, None]
        long = [1234567890123456, 123456789012345680, 1234567890123456.5, -(2**53)]
        df = pl.DataFrame(
            {
                "number": [3.0, 0.1 + 0.2, -0.0012, 123456.75],
                "long": [float(value) for value in long],
                "integer": [1, None, 30000, 123456789],
                "date": [dt.date(2024, 1, 15)] * 4,
                "utc": times,
                "new_york": pl.Series(new_york).dt.replace_time_zone(
                    "America/New_York"
                ),
            }
        )
        assert_parity(r_snapshot, rtf.RTFDocument(df=df), "values")

    def test_whole_numbers_of_pandas(self):
        """A column of integers with a missing value has floating-point numbers."""
        df = import_module("pandas").DataFrame({"id": [1234567890123456, None]})
        assert format_data(to_polars(df))["id"].to_list() == ["1234567890123456", None]

    def test_values_of_document(self):
        df = pl.DataFrame(
            {"page": [1.0, 1.0, 2.5], "group": [0.1 + 0.2] * 3, "x": [1.0, None, 2.0]}
        )
        body = rtf.RTFBody(page_by="page", group_by="group")
        document = rtf.RTFDocument(df=df, rtf_body=body, rtf_column_header=[])
        cells = re.findall(r"\{\\f0 ([^}]*)\}\\cell", document.rtf_encode())
        assert cells == ["1", "0.3", "1", "", "", "2.5", "0.3", "2"]
        assert document.df.equals(df)
