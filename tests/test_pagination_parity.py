"""Page breaks and groups that must match the output of r2rtf."""

import re

import polars as pl

import rtflite as rtf

from .utils_snapshot import assert_parity, normalize_rtf_semantic

HEADER = rtf.RTFColumnHeader(text=["ID", "X"])


def table_rows(output: str) -> str:
    """Get only the table rows and page breaks."""
    pattern = r"\\trowd.*?\\row|\\page(?![a-z])"
    return "\n".join(re.findall(pattern, normalize_rtf_semantic(output), re.DOTALL))


def test_page_by(r_snapshot):
    # ```{r, page_by}
    # library(r2rtf)
    # data.frame(g = c("G1", "G1", "G2", "G2"), id = 1:4, x = c("a", "b", "c", "d")) |>
    #   rtf_colheader("ID | X") |>
    #   rtf_body(page_by = "g") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {"g": ["G1", "G1", "G2", "G2"], "id": range(1, 5), "x": list("abcd")}
        ),
        rtf_column_header=HEADER,
        rtf_body=rtf.RTFBody(page_by="g"),
    )
    assert_parity(r_snapshot, document, "page_by")


def test_page_by_new_page(r_snapshot):
    # ```{r, page_by_new_page}
    # library(r2rtf)
    # data.frame(g = c("G1", "G1", "G2", "G2"), id = 1:4, x = c("a", "b", "c", "d")) |>
    #   rtf_colheader("ID | X") |>
    #   rtf_body(page_by = "g", new_page = TRUE) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {"g": ["G1", "G1", "G2", "G2"], "id": range(1, 5), "x": list("abcd")}
        ),
        rtf_column_header=HEADER,
        rtf_body=rtf.RTFBody(page_by="g", new_page=True),
    )
    assert_parity(r_snapshot, document, "page_by_new_page")


def test_page_by_first_row(r_snapshot):
    # ```{r, page_by_first_row}
    # library(r2rtf)
    # data.frame(g = c("G1", "G1", "G2", "G2"), id = 1:4, x = c("a", "b", "c", "d")) |>
    #   rtf_colheader("ID | X") |>
    #   rtf_body(page_by = "g", pageby_row = "first_row") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {"g": ["G1", "G1", "G2", "G2"], "id": range(1, 5), "x": list("abcd")}
        ),
        rtf_column_header=HEADER,
        rtf_body=rtf.RTFBody(page_by="g", pageby_row="first_row"),
    )
    assert_parity(r_snapshot, document, "page_by_first_row")


def test_page_by_first_row_new_page(r_snapshot):
    # ```{r, page_by_first_row_new_page}
    # library(r2rtf)
    # data.frame(g = c("G1", "G1", "G2", "G2"), id = 1:4, x = c("a", "b", "c", "d")) |>
    #   rtf_colheader("ID | X") |>
    #   rtf_body(page_by = "g",
    #     new_page = TRUE, pageby_row = "first_row"
    #   ) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {"g": ["G1", "G1", "G2", "G2"], "id": range(1, 5), "x": list("abcd")}
        ),
        rtf_column_header=HEADER,
        rtf_body=rtf.RTFBody(page_by="g", new_page=True, pageby_row="first_row"),
    )
    assert_parity(r_snapshot, document, "page_by_first_row_new_page")


def test_page_by_continued(r_snapshot):
    # ```{r, page_by_continued}
    # library(r2rtf)
    # data.frame(g = "G1", id = 1:12, x = "a") |>
    #   rtf_page(nrow = 8) |>
    #   rtf_colheader("ID | X") |>
    #   rtf_body(page_by = "g") |>
    #   rtf_footnote("Footnote") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"g": ["G1"] * 12, "id": range(1, 13), "x": ["a"] * 12}),
        rtf_page=rtf.RTFPage(nrow=8),
        rtf_column_header=HEADER,
        rtf_body=rtf.RTFBody(page_by="g"),
        rtf_footnote=rtf.RTFFootnote(text="Footnote"),
    )
    assert_parity(r_snapshot, document, "page_by_continued")


def test_page_by_continued_without_label(r_snapshot):
    # ```{r, page_by_continued_without_label}
    # library(r2rtf)
    # data.frame(g = "G1", id = 1:12, x = "a") |>
    #   rtf_page(nrow = 8) |>
    #   rtf_colheader("ID | X") |>
    #   rtf_body(page_by = "g", pageby_header = FALSE) |>
    #   rtf_footnote("Footnote") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"g": ["G1"] * 12, "id": range(1, 13), "x": ["a"] * 12}),
        rtf_page=rtf.RTFPage(nrow=8),
        rtf_column_header=HEADER,
        rtf_body=rtf.RTFBody(page_by="g", pageby_header=False),
        rtf_footnote=rtf.RTFFootnote(text="Footnote"),
    )
    assert_parity(r_snapshot, document, "page_by_continued_without_label")


def test_page_by_continued_first_row(r_snapshot):
    # ```{r, page_by_continued_first_row}
    # library(r2rtf)
    # data.frame(g = "G1", id = 1:12, x = "a") |>
    #   rtf_page(nrow = 8) |>
    #   rtf_colheader("ID | X") |>
    #   rtf_body(page_by = "g", pageby_row = "first_row") |>
    #   rtf_footnote("Footnote") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"g": ["G1"] * 12, "id": range(1, 13), "x": ["a"] * 12}),
        rtf_page=rtf.RTFPage(nrow=8),
        rtf_column_header=HEADER,
        rtf_body=rtf.RTFBody(page_by="g", pageby_row="first_row"),
        rtf_footnote=rtf.RTFFootnote(text="Footnote"),
    )
    assert_parity(r_snapshot, document, "page_by_continued_first_row")


def test_page_by_two_columns(r_snapshot):
    # ```{r, page_by_two_columns}
    # library(r2rtf)
    # data.frame(
    #   g = rep(c("G1", "G2"), each = 8),
    #   h = rep(c("H1", "H2", "H1", "H2"), each = 4), id = 1:16
    # ) |>
    #   rtf_page(nrow = 10) |>
    #   rtf_body(page_by = c("g", "h")) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {
                "g": ["G1"] * 8 + ["G2"] * 8,
                "h": (["H1"] * 4 + ["H2"] * 4) * 2,
                "id": range(1, 17),
            }
        ),
        rtf_page=rtf.RTFPage(nrow=10),
        rtf_body=rtf.RTFBody(page_by=["g", "h"]),
    )
    assert_parity(r_snapshot, document, "page_by_two_columns")


def test_page_by_group_without_label(r_snapshot):
    # ```{r, page_by_group_without_label}
    # library(r2rtf)
    # data.frame(g = c("G1", "G1", "-----", "-----", "G2"), id = 1:5) |>
    #   rtf_body(page_by = "g") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"g": ["G1", "G1", "-----", "-----", "G2"], "id": range(1, 6)}),
        rtf_body=rtf.RTFBody(page_by="g"),
    )
    assert_parity(r_snapshot, document, "page_by_group_without_label")


def test_group_by_in_page_by(r_snapshot):
    # ```{r, group_by_in_page_by}
    # library(r2rtf)
    # data.frame(
    #   g = rep(c("G1", "G2"), each = 8),
    #   h = rep(c("H1", "H2", "H2", "H3"), each = 4), id = 1:16
    # ) |>
    #   rtf_page(nrow = 8) |>
    #   rtf_body(page_by = "g", group_by = "h") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {
                "g": ["G1"] * 8 + ["G2"] * 8,
                "h": [h for h in ("H1", "H2", "H2", "H3") for _ in range(4)],
                "id": range(1, 17),
            }
        ),
        rtf_page=rtf.RTFPage(nrow=8),
        rtf_body=rtf.RTFBody(page_by="g", group_by="h"),
    )
    assert_parity(r_snapshot, document, "group_by_in_page_by")


def test_wrapped_rows(r_snapshot):
    # ```{r, wrapped_rows}
    # library(r2rtf)
    # data.frame(
    #   id = 1:12,
    #   x = strrep("Upper respiratory tract infection ", rep(1:4, 3))
    # ) |>
    #   rtf_page(nrow = 12) |>
    #   rtf_title(c("Title 1", "Title 2")) |>
    #   rtf_colheader(paste(
    #     "ID | A column header with several lines because the text is long, for",
    #     "example the name of the parameter, the unit, and the time"
    #   )) |>
    #   rtf_body(text_font_size = 14) |>
    #   rtf_footnote("Footnote") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    header = (
        "A column header with several lines because the text is long, for "
        "example the name of the parameter, the unit, and the time"
    )
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {
                "id": range(1, 13),
                "x": [
                    "Upper respiratory tract infection " * n for n in [1, 2, 3, 4] * 3
                ],
            }
        ),
        rtf_page=rtf.RTFPage(nrow=12),
        rtf_title=rtf.RTFTitle(text=["Title 1", "Title 2"]),
        rtf_column_header=rtf.RTFColumnHeader(text=["ID", header]),
        rtf_body=rtf.RTFBody(text_font_size=14),
        rtf_footnote=rtf.RTFFootnote(text="Footnote"),
    )
    assert_parity(r_snapshot, document, "wrapped_rows")


def test_footnote_table_and_source_below_last_page(r_snapshot):
    # ```{r, footnote_table_and_source_below_last_page}
    # library(r2rtf)
    # data.frame(a = 1:7) |>
    #   rtf_page(nrow = 6) |>
    #   rtf_colheader("A") |>
    #   rtf_body() |>
    #   rtf_footnote("Footnote") |>
    #   rtf_source("Source") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": range(1, 8)}),
        rtf_page=rtf.RTFPage(nrow=6),
        rtf_column_header=rtf.RTFColumnHeader(text=["A"]),
        rtf_footnote=rtf.RTFFootnote(text="Footnote"),
        rtf_source=rtf.RTFSource(text="Source"),
    )
    assert_parity(r_snapshot, document, "footnote_table_and_source_below_last_page")


def test_several_tables(r_snapshot):
    # ```{r, several_tables}
    # library(r2rtf)
    # tables <- lapply(1:3, function(i) data.frame(table = i, row = 1:5))
    # tables[[1]] <- tables[[1]] |>
    #   rtf_page(nrow = 9) |>
    #   rtf_title("Title") |>
    #   rtf_colheader("Table | Row") |>
    #   rtf_body() |>
    #   rtf_footnote("Footnote")
    # tables[-1] <- lapply(tables[-1], rtf_body, as_colheader = FALSE)
    # tables |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=[pl.DataFrame({"table": [i] * 5, "row": range(1, 6)}) for i in range(1, 4)],
        rtf_page=rtf.RTFPage(nrow=9),
        rtf_title=rtf.RTFTitle(text="Title"),
        rtf_column_header=[
            [rtf.RTFColumnHeader(text=["Table", "Row"])],
            [None],
            [None],
        ],
        rtf_body=[rtf.RTFBody() for _ in range(3)],
        rtf_footnote=rtf.RTFFootnote(text="Footnote"),
    )
    # r2rtf repeats the page setup, and has titles only above some tables
    assert_parity(r_snapshot, document, "several_tables", normalize=table_rows)
