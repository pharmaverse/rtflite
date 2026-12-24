"""Tests for data frames of different types as input."""

import datetime as dt
import re
from decimal import Decimal

import polars as pl
import pytest

import rtflite as rtf
from rtflite.dataframe import format_data, to_polars

DATA = {"a": [1, 2], "b": ["x", None], "c": [0.5, 1.25]}


def make_frame(kind: str, data: dict):
    if kind == "polars":
        return pl.DataFrame(data)
    if kind == "polars lazy":
        return pl.LazyFrame(data)
    if kind == "pandas":
        return pytest.importorskip("pandas").DataFrame(data)
    return pytest.importorskip("pyarrow").table(data)


all_kinds = pytest.mark.parametrize("kind", ["polars lazy", "pandas", "pyarrow"])


@all_kinds
def test_output_is_the_same_as_for_polars(kind):
    expected = rtf.RTFDocument(df=pl.DataFrame(DATA)).rtf_encode()
    assert rtf.RTFDocument(df=make_frame(kind, DATA)).rtf_encode() == expected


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


def test_pandas_index_is_dropped():
    pd = pytest.importorskip("pandas")
    frame = pd.DataFrame({"a": [1, 2]}, index=["row 1", "row 2"])
    assert to_polars(frame).columns == ["a"]


def test_dates_are_preserved():
    pd = pytest.importorskip("pandas")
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
            ([1e15, 1e-5, float("inf")], pl.Float64, ["1e+15", "1e-05", "inf"]),
            ([0.1, 3.3], pl.Float32, ["0.1", "3.3"]),
            ([2**53 + 1, -1], pl.Int64, ["9007199254740993", "-1"]),
            ([True, False, None], pl.Boolean, ["True", "False", None]),
            ([Decimal("1.50")], pl.Decimal(10, 2), ["1.50"]),
            (["b", "a"], pl.Categorical, ["b", "a"]),
            ([dt.date(2024, 1, 15)], pl.Date, ["2024-01-15"]),
            (
                [dt.datetime(2024, 1, 15), dt.datetime(2024, 1, 15, 9, 30)],
                pl.Datetime,
                ["2024-01-15", "2024-01-15 09:30:00"],
            ),
            ([dt.time(9, 30)], pl.Time, ["09:30:00"]),
            ([None, None], pl.Null, [None, None]),
            ([[1, 2]], pl.List(pl.Int64), ["[1, 2]"]),
        ],
    )
    def test_values_of_each_type(self, values, dtype, expected):
        df = format_data(pl.DataFrame({"x": pl.Series(values, dtype=dtype)}))
        assert df["x"].dtype == pl.String
        assert df["x"].to_list() == expected

    def test_values_of_document(self):
        df = pl.DataFrame(
            {"page": [1.0, 1.0, 2.5], "group": [0.1 + 0.2] * 3, "x": [1.0, None, 2.0]}
        )
        body = rtf.RTFBody(page_by="page", group_by="group")
        document = rtf.RTFDocument(df=df, rtf_body=body, rtf_column_header=[])
        cells = re.findall(r"\{\\f0 ([^}]*)\}\\cell", document.rtf_encode())
        assert cells == ["1", "0.3", "1", "", "", "2.5", "0.3", "2"]
        assert document.df.equals(df)
