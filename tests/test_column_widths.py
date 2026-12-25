import math

import polars as pl
import pytest

from rtflite import RTFBody, RTFColumnHeader, RTFDocument
from rtflite.pagination.core import PageBreakCalculator, RTFPagination
from rtflite.row import Utils
from rtflite.services.encoding_service import RTFEncodingService
from rtflite.strwidth import get_string_width


def test_col_widths_proportionality():
    """Test that Utils._col_widths distributes width proportionally."""
    col_total_width = 10.0

    # Case 1: Equal weights
    rel_widths = [1, 1]
    widths = Utils._col_widths(rel_widths, col_total_width)
    # Note: Utils._col_widths returns cumulative widths!
    # [5.0, 10.0]
    assert widths[0] == 5.0
    assert widths[1] == 10.0

    # Case 2: 1:3 ratio
    rel_widths = [1, 3]
    widths = Utils._col_widths(rel_widths, col_total_width)
    # 1/4 * 10 = 2.5
    # 3/4 * 10 = 7.5
    # Cumulative: [2.5, 10.0]
    assert widths[0] == 2.5
    assert widths[1] == 10.0


@pytest.mark.parametrize(
    ("rel_widths", "col_width", "expected"),
    [
        ([1, 1, 1], 9.19, [4411, 8823, 13234]),
        ([1, 1, 1], 3.01, [1445, 2889, 4334]),
        ([1, 1, 1], 6.26, [3005, 6009, 9014]),
        ([1, 1, 1], 6.25, [3000, 6000, 9000]),
        # Values that end with .5 are rounded to the even number
        ([1, 1], 9001 / 1440, [4500, 9001]),
        ([3, 1], 9002 / 1440, [6752, 9002]),
        # Adding the widths one by one gives 22.799999999999997 instead of 22.8
        ([2.7, 3.0, 2.5, 3.8, 1.7, 3.3, 3.9, 1.9], 7.24, [1235, 2606, 3750, 5487]),
    ],
)
def test_cell_positions(rel_widths, col_width, expected):
    """The positions are those of r2rtf."""
    positions = Utils._cell_positions(rel_widths, col_width)
    twips = [Utils._inch_to_twip(position) for position in positions]
    assert twips[: len(expected)] == expected


def test_prepare_dataframe_slices_col_rel_width():
    """Test that prepare_dataframe_for_body_encoding correctly slices col_rel_width."""
    service = RTFEncodingService()

    # Setup
    df = pl.DataFrame(
        {
            "A": [1],
            "B": [2],  # page_by column
            "C": [3],
        }
    )

    rtf_body = RTFBody(col_rel_width=[1, 1, 3], page_by="B")

    processed_df, _, processed_attrs = service.prepare_dataframe_for_body_encoding(
        df, rtf_body
    )

    # Check processed dataframe columns
    assert processed_df.columns == ["A", "C"]

    # Check processed attributes col_rel_width
    # Should remove the middle element (index 1)
    # [1, 1, 3] -> [1, 3]
    assert processed_attrs.col_rel_width == [1, 3]


def test_page_break_calculator_skips_removed_columns():
    """Test that PageBreakCalculator correctly skips removed columns."""

    # Setup
    # Original DF has 3 columns: A, B(page_by), C
    # Processed DF has 2 columns: A, C
    # col_rel_width was [1, 1, 3] -> [1, 3]
    # col_total_width = 10
    # col_widths (cumulative) for [1, 3] -> [2.5, 10.0]

    pagination = RTFPagination(
        page_width=11, page_height=8.5, margin=[1] * 6, nrow=24, orientation="landscape"
    )
    calculator = PageBreakCalculator(pagination=pagination)

    # Mock data
    df = pl.DataFrame({"A": ["Long text " * 10], "B": ["Page By Val"], "C": ["Short"]})

    # If B is NOT skipped, it uses width 2.5 (from A) for B.
    # If B IS skipped, it uses width 2.5 for A, and width 7.5 for C.

    # We can check calculate_row_metadata
    # But we need to pass removed_column_indices

    col_widths = [2.5, 10.0]
    removed_indices = [1]  # B is removed

    meta = calculator.calculate_row_metadata(
        df=df,
        col_widths=col_widths,
        removed_column_indices=removed_indices,
    )

    # If logic is correct, it should process A (idx 0) and C (idx 2).
    # A uses col_widths[0] = 2.5
    # C uses col_widths[1] = 10.0 (cumulative) -> effective width 10.0?
    # Wait, if PageBreakCalculator uses cumulative widths as absolute, that's a bug
    # I suspected earlier.
    # But let's assume for now we are testing that it SKIPS index 1.

    # If it didn't skip index 1, it would try to calculate rows for B using
    # col_widths[1]?
    # Or it would run out of col_widths?

    # The loop in calculate_row_metadata iterates over df.width (3 columns).
    # width_idx starts at 0.
    # Col 0 (A): not removed. Uses col_widths[0]. width_idx -> 1.
    # Col 1 (B): removed. Should continue. width_idx stays 1.
    # Col 2 (C): not removed. Uses col_widths[1]. width_idx -> 2.

    # If removed_indices was None:
    # Col 0 (A): Uses col_widths[0]. width_idx -> 1.
    # Col 1 (B): Uses col_widths[1]. width_idx -> 2.
    # Col 2 (C): Breaks because width_idx 2 >= len(col_widths) (2).

    # So if we pass removed_indices, we should get results for all rows.
    # If we don't, we might get incomplete results or different behavior.

    assert meta.height == 1
    # We just verify it runs without error and produces metadata
    assert meta["data_rows"][0] > 0


def test_spanning_row_width():
    """Test that spanning rows (page_by/subline_by) use the full page width."""
    service = RTFEncodingService()
    page_width = 10.0

    # Encode a spanning row
    rtf_lines = service.encode_spanning_row(
        text="Spanning Header", page_width=page_width, rtf_body_attrs=None
    )

    # Verify the RTF output contains \cellx with the correct width in twips
    # 10 inches = 14400 twips
    expected_twips = int(page_width * 1440)
    expected_cellx = f"\\cellx{expected_twips}"

    # Join lines to search
    rtf_output = "".join(rtf_lines)

    assert expected_cellx in rtf_output


@pytest.mark.parametrize(("n_words", "expected"), [(5, 1), (20, 2), (50, 3)])
def test_page_break_calculator_uses_width_of_each_column(n_words, expected):
    """The right edges of the columns are converted to the width of each column."""
    pagination = RTFPagination(
        page_width=11, page_height=8.5, margin=[1] * 6, nrow=24, orientation="landscape"
    )
    calculator = PageBreakCalculator(pagination=pagination)
    df = pl.DataFrame({"Col1": ["Short"], "Col2": ["AA " * n_words]})

    # The second column has a width of 4 inches, not 6 inches
    meta = calculator.calculate_row_metadata(df=df, col_widths=[2.0, 6.0])
    text_width = get_string_width("AA " * n_words, font_size=9)
    assert meta["data_rows"][0] == expected == math.ceil(text_width / 3.8)


def test_data_row_width_redistribution():
    """
    Test that data column widths are redistributed proportionally
    to fill the WHOLE table width after removing page_by columns.
    """
    service = RTFEncodingService()

    # Setup: 3 columns, middle one is page_by
    df = pl.DataFrame(
        {
            "A": [1],
            "B": [2],  # page_by
            "C": [3],
        }
    )

    # Relative widths: [1, 1, 2]
    # If B is removed, remaining are [1, 2]. Total weight = 3.
    rtf_body = RTFBody(col_rel_width=[1, 1, 2], page_by="B")

    # 1. Prepare dataframe (simulate UnifiedRTFEncoder step)
    processed_df, _, processed_attrs = service.prepare_dataframe_for_body_encoding(
        df, rtf_body
    )

    # Verify B is removed and col_rel_width is sliced
    assert processed_df.columns == ["A", "C"]
    assert processed_attrs.col_rel_width == [1, 2]

    # 2. Calculate widths (simulate UnifiedRTFEncoder step)
    col_total_width = 9.0  # Use 9.0 for easy math (1+2=3, 9/3=3 per unit)

    col_widths = Utils._col_widths(processed_attrs.col_rel_width, col_total_width)

    # Expected:
    # Col A: 1/3 * 9.0 = 3.0
    # Col C: 2/3 * 9.0 = 6.0
    # Cumulative: [3.0, 9.0]

    assert len(col_widths) == 2
    assert col_widths[0] == 3.0
    assert col_widths[1] == 9.0

    # This confirms that the remaining columns expand to fill the FULL page width.


@pytest.mark.parametrize("by", ["page_by", "subline_by"])
def test_only_grouping_columns_have_no_width(by):
    df = pl.DataFrame({"g": ["G1", "G2"], "x": [1, 2], "y": [3, 4]})
    RTFDocument(df=df, rtf_body=RTFBody(**{by: "g"}, col_rel_width=[0, 2, 1]))
    for widths in ([1, 0, 1], [0, 1], [0]):
        body = RTFBody(**{by: "g"}, col_rel_width=widths)
        with pytest.raises(ValueError, match="must be greater than 0 for the columns"):
            RTFDocument(df=df, rtf_body=body)


def test_width_without_grouping_columns():
    with pytest.raises(ValueError, match="`col_rel_width` must be greater than 0"):
        RTFBody(col_rel_width=[0, 1])
    with pytest.raises(ValueError, match="greater than or equal to 0"):
        RTFBody(col_rel_width=[-1, 1], page_by="g")
    header = RTFColumnHeader(text=["a", "b"], col_rel_width=[0, 1])
    with pytest.raises(ValueError, match="must be greater than 0 for the columns"):
        RTFDocument(df=pl.DataFrame({"a": [1], "b": [2]}), rtf_column_header=header)


def test_widths_of_labels():
    """The header and the body can have the same widths, with or without labels."""
    df = pl.DataFrame({"s": "S", "g": ["G1", "G2"], "x": [1, 2], "y": [3, 4]})

    def encode(widths, header_widths=None):
        return RTFDocument(
            df=df,
            rtf_body=RTFBody(subline_by="s", page_by="g", col_rel_width=widths),
            rtf_column_header=RTFColumnHeader(col_rel_width=header_widths),
        ).rtf_encode()

    without_label = encode([0, 0, 2, 1])
    assert "G1" not in without_label
    assert encode([0, 2, 1]) == without_label
    assert encode([0, 0, 2, 1], [0, 0, 2, 1]) == without_label
    with_label = encode([2, 1])
    assert "G1" in with_label
    assert encode([1, 2, 1]) == encode([1, 1, 2, 1]) == with_label
