"""Tests for data frames of different types as input."""

import datetime

import polars as pl
import pytest

import rtflite as rtf
from rtflite.dataframe import to_polars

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
    dates = [datetime.date(2024, 1, 31), datetime.date(2024, 2, 29)]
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
