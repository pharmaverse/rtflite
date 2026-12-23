"""Tests for column widths and headers that depend on the data."""

import re

import polars as pl
import pytest

from rtflite import RTFBody, RTFColumnHeader, RTFDocument, RTFPage


@pytest.fixture
def df():
    return pl.DataFrame({"a": ["1", "2"], "b": ["x", "y"], "c": ["p", "q"]})


def table_rows(**kwargs) -> list[tuple[list[int], list[str]]]:
    """Get the cell boundaries and the text of each table row."""
    rows = RTFDocument(**kwargs).rtf_encode().split("\\intbl\\row")
    return [
        (
            [int(position) for position in re.findall(r"\\cellx(\d+)", row)],
            re.findall(r"\{\\f0\S* ([^{}]*)\}\\cell", row),
        )
        for row in rows[:-1]
    ]


class TestHeaderWidths:
    def test_header_has_widths_of_body(self, df):
        rows = table_rows(df=df, rtf_body=RTFBody(col_rel_width=[3, 1, 2]))
        assert rows[0] == ([4500, 6000, 9000], ["a", "b", "c"])
        assert rows[1] == ([4500, 6000, 9000], ["1", "x", "p"])

    def test_header_with_own_widths(self, df):
        rows = table_rows(
            df=df,
            rtf_body=RTFBody(col_rel_width=[3, 1, 2]),
            rtf_column_header=[
                RTFColumnHeader(text=["A", "B"], col_rel_width=[4, 2]),
                RTFColumnHeader(),
            ],
        )
        assert rows[0] == ([6000, 9000], ["A", "B"])
        assert rows[1] == ([4500, 6000, 9000], ["a", "b", "c"])

    @pytest.mark.parametrize(
        ("text", "boundaries"),
        [
            (["Span"], [9000]),
            (["A", "B"], [4500, 9000]),
            (["A", "B", "C"], [4500, 6000, 9000]),
            (["A", "B", "C", "D"], [2250, 4500, 6750, 9000]),
        ],
    )
    def test_number_of_cells(self, df, text, boundaries):
        rows = table_rows(
            df=df,
            rtf_body=RTFBody(col_rel_width=[3, 1, 2]),
            rtf_column_header=RTFColumnHeader(text=text),
        )
        assert rows[0] == (boundaries, text)

    @pytest.mark.parametrize("header_widths", [None, [9, 3, 1], [3, 1], 1])
    def test_removed_columns(self, df, header_widths):
        """Widths can include columns that are not displayed."""
        rows = table_rows(
            df=df,
            rtf_body=RTFBody(col_rel_width=[9, 3, 1], subline_by="a"),
            rtf_column_header=RTFColumnHeader(
                text=["B", "C"], col_rel_width=header_widths
            ),
        )
        expected = [4500, 9000] if header_widths == 1 else [6750, 9000]
        assert rows[0] == (expected, ["B", "C"])
        assert rows[1] == ([6750, 9000], ["x", "p"])

    def test_widths_of_displayed_columns(self, df):
        kwargs = {"df": df, "rtf_column_header": RTFColumnHeader(text=["B", "C"])}
        assert table_rows(
            rtf_body=RTFBody(col_rel_width=[3, 1], page_by="a"), **kwargs
        ) == table_rows(
            rtf_body=RTFBody(col_rel_width=[7, 3, 1], page_by="a"), **kwargs
        )

    def test_error_for_wrong_length(self, df):
        for widths in ([1, 2], [1, 2, 3, 4]):
            with pytest.raises(
                ValueError,
                match=f"rtf_body.col_rel_width has length {len(widths)}, "
                "expected 1 or 3",
            ):
                RTFDocument(df=df, rtf_body=RTFBody(col_rel_width=widths))

        header = RTFColumnHeader(text=["A", "B"], col_rel_width=[1, 2, 3])
        with pytest.raises(
            ValueError, match=r"rtf_column_header\[1\].col_rel_width has length 3"
        ):
            RTFDocument(df=df, rtf_column_header=[RTFColumnHeader(), header])


class TestHeaderText:
    @pytest.mark.parametrize(
        ("text", "cells"),
        [
            ("A | B|C", ["A", "B", "C"]),
            (" | B | ", ["", "B", ""]),
            ("A | B |", ["A", "B"]),
            ("Span", ["Span"]),
            ("", []),
            (["A | B", "C"], ["A | B", "C"]),
            (("A", "B"), ["A", "B"]),
        ],
    )
    def test_separator(self, text, cells):
        assert RTFColumnHeader(text=text).text == cells

    def test_empty_text_gives_no_header(self, df):
        rows = table_rows(df=df, rtf_column_header=RTFColumnHeader(text=""))
        assert [text for _, text in rows] == [["1", "x", "p"], ["2", "y", "q"]]


class TestComponentsAreNotModified:
    def test_components_can_be_reused(self, df):
        components = {
            "rtf_page": RTFPage(nrow=3),
            "rtf_body": RTFBody(),
            "rtf_column_header": RTFColumnHeader(),
        }
        before = {name: value.model_copy() for name, value in components.items()}

        for data in (df, df.select("a", "b"), df):
            output = RTFDocument(df=data, **components).rtf_encode()
            assert output == RTFDocument(df=data, rtf_page=RTFPage(nrow=3)).rtf_encode()
        assert components == before

    def test_multi_section_document_can_be_encoded_again(self, df):
        document = RTFDocument(df=[df, df], rtf_body=[RTFBody(), RTFBody()])
        assert document.rtf_encode() == document.rtf_encode()
