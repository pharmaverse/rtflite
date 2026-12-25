"""Page breaks and groups that must match the output of r2rtf."""

import polars as pl

import rtflite as rtf

from .utils_snapshot import assert_parity

HEADER = rtf.RTFColumnHeader(text=["ID", "X"])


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
    # tables <- lapply(tables, function(x) rtf_title(rtf_page(x, nrow = 9), "Title"))
    # tables[[1]] <- tables[[1]] |>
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
    assert_parity(r_snapshot, document, "several_tables")


def test_several_tables_with_default_headers(r_snapshot):
    """Each table has the names of its columns, and the title is on all pages."""
    # ```{r, several_tables_with_default_headers}
    # library(r2rtf)
    # tables <- lapply(1:2, function(i) rtf_page(data.frame(x = 1:10), nrow = 6))
    # tables[[1]] <- tables[[1]] |>
    #   rtf_title("Title") |>
    #   rtf_subline("Subline") |>
    #   rtf_footnote("Footnote")
    # lapply(tables, rtf_body) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=[pl.DataFrame({"x": range(1, 11)})] * 2,
        rtf_page=rtf.RTFPage(nrow=6),
        rtf_title=rtf.RTFTitle(text="Title"),
        rtf_subline=rtf.RTFSubline(text="Subline"),
        rtf_body=[rtf.RTFBody(), rtf.RTFBody()],
        rtf_footnote=rtf.RTFFootnote(text="Footnote"),
    )
    assert_parity(r_snapshot, document, "several_tables_with_default_headers")


def test_rows_with_line_breaks(r_snapshot):
    # ```{r, rows_with_line_breaks}
    # library(r2rtf)
    # data.frame(id = 1:14, x = c(rep("a\nb", 5), "1\n2\n3\n4", rep("a", 8))) |>
    #   rtf_page(nrow = 10) |>
    #   rtf_colheader("ID | X") |>
    #   rtf_body() |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {"id": range(1, 15), "x": ["a\nb"] * 5 + ["1\n2\n3\n4"] + ["a"] * 8}
        ),
        rtf_page=rtf.RTFPage(nrow=10),
        rtf_column_header=HEADER,
    )
    assert_parity(r_snapshot, document, "rows_with_line_breaks")


def test_table_without_rows(r_snapshot):
    """The last border of the body is below the column header."""
    # ```{r, table_without_rows}
    # library(r2rtf)
    # data.frame(g = character(), a = character(), b = character()) |>
    #   rtf_page(nrow = 4, use_color = TRUE, border_color_first = "") |>
    #   rtf_title("Title", "Subtitle") |>
    #   rtf_colheader("A | B", border_color_top = "red") |>
    #   rtf_body(
    #     page_by = "g", border_last = c("single", "dash", "dot"),
    #     border_color_last = c("red", "blue", "gold")
    #   ) |>
    #   rtf_footnote("No data") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(schema={"g": pl.String, "a": pl.String, "b": pl.String}),
        rtf_page=rtf.RTFPage(nrow=4, use_color=True, border_color_first=""),
        rtf_title=rtf.RTFTitle(text=["Title", "Subtitle"]),
        rtf_column_header=rtf.RTFColumnHeader(text="A | B", border_color_top="red"),
        rtf_body=rtf.RTFBody(
            page_by="g",
            border_last=["single", "dash", "dot"],
            border_color_last=["red", "blue", "gold"],
        ),
        rtf_footnote=rtf.RTFFootnote(text="No data"),
    )
    assert_parity(r_snapshot, document, "table_without_rows")


def test_rows_with_latex_commands(r_snapshot):
    """The width of a command is that of its character."""
    # ```{r, rows_with_latex_commands}
    # library(r2rtf)
    # x <- strrep("\\succeq ", c(12, 40))
    # x <- c(rep(x[1], 6), rep(x[2], 4), rep("a", 6))
    # data.frame(id = 1:16, x = x) |>
    #   rtf_page(nrow = 12) |>
    #   rtf_colheader("ID | X") |>
    #   rtf_body(col_rel_width = c(3, 1), text_convert = c(TRUE, TRUE)) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    values = ["\\succeq " * 12] * 6 + ["\\succeq " * 40] * 4 + ["a"] * 6
    document = rtf.RTFDocument(
        df=pl.DataFrame({"id": range(1, 17), "x": values}),
        rtf_page=rtf.RTFPage(nrow=12),
        rtf_column_header=rtf.RTFColumnHeader(text=["ID", "X"]),
        rtf_body=rtf.RTFBody(col_rel_width=[3, 1]),
    )
    assert_parity(r_snapshot, document, "rows_with_latex_commands")


def test_components_with_line_breaks(r_snapshot):
    # ```{r, components_with_line_breaks}
    # library(r2rtf)
    # data.frame(id = 1:20, x = "a") |>
    #   rtf_page(nrow = 20) |>
    #   rtf_title(c("Title\nPopulation", "Subtitle")) |>
    #   rtf_subline("Line 1\\line Line 2") |>
    #   rtf_colheader("ID | Drug\n(N=86)") |>
    #   rtf_body() |>
    #   rtf_footnote("a: x\nb: y\nc: z") |>
    #   rtf_source("Source: a\nProgram: b") |>
    #   rtf_encode(page_footnote = "all", page_source = "all") |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"id": range(1, 21), "x": ["a"] * 20}),
        rtf_page=rtf.RTFPage(nrow=20, page_footnote="all", page_source="all"),
        rtf_title=rtf.RTFTitle(text=["Title\nPopulation", "Subtitle"]),
        rtf_subline=rtf.RTFSubline(text="Line 1\\line Line 2"),
        rtf_column_header=rtf.RTFColumnHeader(text=["ID", "Drug\n(N=86)"]),
        rtf_footnote=rtf.RTFFootnote(text="a: x\nb: y\nc: z"),
        rtf_source=rtf.RTFSource(text="Source: a\nProgram: b"),
    )
    assert_parity(r_snapshot, document, "components_with_line_breaks")


def test_moved_rows(r_snapshot):
    # ```{r, moved_rows}
    # library(r2rtf)
    # data.frame(id = 1:16) |>
    #   rtf_page(nrow = 10) |>
    #   rtf_colheader("ID") |>
    #   rtf_body() |>
    #   rtf_footnote(as.character(1:7)) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"id": range(1, 17)}),
        rtf_page=rtf.RTFPage(nrow=10),
        rtf_column_header=rtf.RTFColumnHeader(text=["ID"]),
        rtf_footnote=rtf.RTFFootnote(text=[str(i) for i in range(1, 8)]),
    )
    assert_parity(r_snapshot, document, "moved_rows")


def test_subline_by_labels_with_line_breaks(r_snapshot):
    # ```{r, subline_by_labels_with_line_breaks}
    # library(r2rtf)
    # data.frame(
    #   s = rep(c("Site 1\nPart A", "Site 2"), c(9, 3)),
    #   t = rep(c("-----", "", "T3"), c(9, 2, 1)), id = 1:12
    # ) |>
    #   rtf_page(nrow = 10) |>
    #   rtf_colheader("ID") |>
    #   rtf_body(subline_by = c("s", "t")) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {
                "s": ["Site 1\nPart A"] * 9 + ["Site 2"] * 3,
                "t": ["-----"] * 9 + ["", "", "T3"],
                "id": range(1, 13),
            }
        ),
        rtf_page=rtf.RTFPage(nrow=10),
        rtf_column_header=rtf.RTFColumnHeader(text=["ID"]),
        rtf_body=rtf.RTFBody(subline_by=["s", "t"]),
    )
    assert_parity(r_snapshot, document, "subline_by_labels_with_line_breaks")


def test_page_by_labels_with_several_lines(r_snapshot):
    # ```{r, page_by_labels_with_several_lines}
    # library(r2rtf)
    # data.frame(
    #   g = rep(c("Parameter: A\nUnit: mg", strrep("Long label ", 20)), c(9, 6)),
    #   id = 1:15
    # ) |>
    #   rtf_page(nrow = 9) |>
    #   rtf_colheader("ID") |>
    #   rtf_body(page_by = "g") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    labels = ["Parameter: A\nUnit: mg"] * 9 + ["Long label " * 20] * 6
    document = rtf.RTFDocument(
        df=pl.DataFrame({"g": labels, "id": range(1, 16)}),
        rtf_page=rtf.RTFPage(nrow=9),
        rtf_column_header=rtf.RTFColumnHeader(text=["ID"]),
        rtf_body=rtf.RTFBody(page_by="g"),
    )
    assert_parity(r_snapshot, document, "page_by_labels_with_several_lines")


def test_first_row_labels_with_several_lines(r_snapshot):
    # ```{r, first_row_labels_with_several_lines}
    # library(r2rtf)
    # data.frame(
    #   g = rep(c("G1", "G2"), each = 9), x = rep(c("a\nb\nc", rep("d", 8)), 2),
    #   id = 1:18
    # ) |>
    #   rtf_page(nrow = 9) |>
    #   rtf_colheader("X | ID") |>
    #   rtf_body(page_by = "g", pageby_row = "first_row") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {
                "g": ["G1"] * 9 + ["G2"] * 9,
                "x": ["a\nb\nc", *["d"] * 8] * 2,
                "id": range(1, 19),
            }
        ),
        rtf_page=rtf.RTFPage(nrow=9),
        rtf_column_header=rtf.RTFColumnHeader(text=["X", "ID"]),
        rtf_body=rtf.RTFBody(page_by="g", pageby_row="first_row"),
    )
    assert_parity(r_snapshot, document, "first_row_labels_with_several_lines")


def test_line_breaks_that_are_not_displayed(r_snapshot):
    # ```{r, line_breaks_that_are_not_displayed}
    # library(r2rtf)
    # data.frame(id = 1:12, x = "a\nb\nc") |>
    #   rtf_page(nrow = 10) |>
    #   rtf_colheader("ID | X") |>
    #   rtf_body(text_convert = FALSE) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"id": range(1, 13), "x": ["a\nb\nc"] * 12}),
        rtf_page=rtf.RTFPage(nrow=10),
        rtf_column_header=HEADER,
        rtf_body=rtf.RTFBody(text_convert=False),
    )
    assert_parity(r_snapshot, document, "line_breaks_that_are_not_displayed")


def test_cell_nrow(r_snapshot):
    # ```{r, cell_nrow}
    # library(r2rtf)
    # data.frame(id = 1:12, x = "a\nb\nc") |>
    #   rtf_page(nrow = 10) |>
    #   rtf_colheader("ID | X") |>
    #   rtf_body(cell_nrow = 2) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"id": range(1, 13), "x": ["a\nb\nc"] * 12}),
        rtf_page=rtf.RTFPage(nrow=10),
        rtf_column_header=HEADER,
        rtf_body=rtf.RTFBody(cell_nrow=2),
    )
    assert_parity(r_snapshot, document, "cell_nrow")


def test_rows_per_page(r_snapshot):
    # ```{r, rows_per_page}
    # library(r2rtf)
    # data.frame(id = 1:20) |>
    #   rtf_colheader("ID") |>
    #   rtf_body(rows_per_page = c(5, 6)) |>
    #   rtf_footnote("Footnote") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"id": range(1, 21)}),
        rtf_column_header=rtf.RTFColumnHeader(text=["ID"]),
        rtf_body=rtf.RTFBody(rows_per_page=[5, 6]),
        rtf_footnote=rtf.RTFFootnote(text="Footnote"),
    )
    assert_parity(r_snapshot, document, "rows_per_page")


def test_rows_per_page_with_a_table_without_rows(r_snapshot):
    """A table without rows and column header is not displayed."""
    # ```{r, rows_per_page_with_a_table_without_rows}
    # library(r2rtf)
    # tables <- list(data.frame(id = character()), data.frame(id = 1:5))
    # tables[[1]] <- rtf_body(tables[[1]], as_colheader = FALSE)
    # tables[[2]] <- tables[[2]] |>
    #   rtf_colheader("ID") |>
    #   rtf_body(rows_per_page = c(2, 3))
    # tables |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    df = pl.DataFrame({"id": range(1, 6)})
    document = rtf.RTFDocument(
        df=[df.clear(), df],
        rtf_column_header=[[None], [rtf.RTFColumnHeader(text=["ID"])]],
        rtf_body=[rtf.RTFBody(), rtf.RTFBody(rows_per_page=[2, 3])],
    )
    assert_parity(r_snapshot, document, "rows_per_page_with_a_table_without_rows")


def test_rows_per_page_with_page_by(r_snapshot):
    # ```{r, rows_per_page_with_page_by}
    # library(r2rtf)
    # data.frame(g = rep(c("G1", "G2"), each = 7), id = 1:14) |>
    #   rtf_colheader("ID") |>
    #   rtf_body(page_by = "g", rows_per_page = c(5, 4)) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"g": ["G1"] * 7 + ["G2"] * 7, "id": range(1, 15)}),
        rtf_column_header=rtf.RTFColumnHeader(text=["ID"]),
        rtf_body=rtf.RTFBody(page_by="g", rows_per_page=[5, 4]),
    )
    assert_parity(r_snapshot, document, "rows_per_page_with_page_by")


def test_rows_per_page_with_new_page(r_snapshot):
    # ```{r, rows_per_page_with_new_page}
    # library(r2rtf)
    # data.frame(g = rep(c("G1", "G2"), each = 7), id = 1:14) |>
    #   rtf_colheader("ID") |>
    #   rtf_body(page_by = "g", new_page = TRUE, rows_per_page = 4) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"g": ["G1"] * 7 + ["G2"] * 7, "id": range(1, 15)}),
        rtf_column_header=rtf.RTFColumnHeader(text=["ID"]),
        rtf_body=rtf.RTFBody(page_by="g", new_page=True, rows_per_page=4),
    )
    assert_parity(r_snapshot, document, "rows_per_page_with_new_page")


def test_rows_per_page_with_first_row(r_snapshot):
    # ```{r, rows_per_page_with_first_row}
    # library(r2rtf)
    # data.frame(g = rep(c("G1", "G2"), each = 7), id = 1:14) |>
    #   rtf_colheader("ID") |>
    #   rtf_body(page_by = "g", pageby_row = "first_row", rows_per_page = 5) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"g": ["G1"] * 7 + ["G2"] * 7, "id": range(1, 15)}),
        rtf_column_header=rtf.RTFColumnHeader(text=["ID"]),
        rtf_body=rtf.RTFBody(page_by="g", pageby_row="first_row", rows_per_page=5),
    )
    assert_parity(r_snapshot, document, "rows_per_page_with_first_row")


def test_rows_per_page_with_subline_by(r_snapshot):
    # ```{r, rows_per_page_with_subline_by}
    # library(r2rtf)
    # data.frame(g = rep(c("G1", "G2"), each = 7), id = 1:14) |>
    #   rtf_colheader("ID") |>
    #   rtf_body(subline_by = "g", rows_per_page = 5) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"g": ["G1"] * 7 + ["G2"] * 7, "id": range(1, 15)}),
        rtf_column_header=rtf.RTFColumnHeader(text=["ID"]),
        rtf_body=rtf.RTFBody(subline_by="g", rows_per_page=5),
    )
    assert_parity(r_snapshot, document, "rows_per_page_with_subline_by")


def test_page_by_without_label_with_group_by(r_snapshot):
    # ```{r, page_by_without_label_with_group_by}
    # library(r2rtf)
    # data.frame(g = rep(c("-----", "G2", "-----"), each = 4),
    #            k = rep(c("K1", "K2", "K3", "K4", "K5", "K6"), each = 2), x = 1:12) |>
    #   rtf_page(nrow = 12) |>
    #   rtf_colheader("ID | X") |>
    #   rtf_body(page_by = "g", group_by = "k") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {
                "g": ["-----"] * 4 + ["G2"] * 4 + ["-----"] * 4,
                "k": [f"K{i // 2 + 1}" for i in range(12)],
                "x": range(1, 13),
            }
        ),
        rtf_page=rtf.RTFPage(nrow=12),
        rtf_column_header=HEADER,
        rtf_body=rtf.RTFBody(page_by="g", group_by="k"),
    )
    assert_parity(r_snapshot, document, "page_by_without_label_with_group_by")


def test_page_by_first_row_with_group_by(r_snapshot):
    # The repeated label of a page and the first group are together, without the group
    # between them
    # ```{r, page_by_first_row_with_group_by}
    # library(r2rtf)
    # data.frame(g = "A", h = rep(c("-----", "B", "-----"), each = 2),
    #            k = c("K1", "K1", "K2", "K2", "K2", "K1"), x = 1:6) |>
    #   rtf_page(nrow = 7) |>
    #   rtf_colheader("ID | X") |>
    #   rtf_body(page_by = c("g", "h"), group_by = "k", pageby_row = "first_row") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {
                "g": ["A"] * 6,
                "h": ["-----"] * 2 + ["B"] * 2 + ["-----"] * 2,
                "k": ["K1", "K1", "K2", "K2", "K2", "K1"],
                "x": range(1, 7),
            }
        ),
        rtf_page=rtf.RTFPage(nrow=7),
        rtf_column_header=HEADER,
        rtf_body=rtf.RTFBody(page_by=["g", "h"], group_by="k", pageby_row="first_row"),
    )
    assert_parity(r_snapshot, document, "page_by_first_row_with_group_by")


def test_groups_of_numbers(r_snapshot):
    """Values that are displayed in the same way are in the same group."""
    # ```{r, groups_of_numbers}
    # library(r2rtf)
    # data.frame(
    #   s = c(0.3, 0.1 + 0.2, 0.3, 0.7, 0.1 * 7, 0.7),
    #   p = c(1.1 * 3, 3.3, 3.3, 3.3, 3.3, 1.1 * 3),
    #   g = c(1 / 3, 1 - 2 / 3, NA, 0.6, 0.2 * 3, NA),
    #   x = c(0.1 + 0.2, 1, 2, NA, 2.5, 1e-10)
    # ) |>
    #   rtf_colheader("G | X") |>
    #   rtf_body(subline_by = "s", page_by = "p", group_by = "g") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {
                "s": [0.3, 0.1 + 0.2, 0.3, 0.7, 0.1 * 7, 0.7],
                "p": [1.1 * 3, 3.3, 3.3, 3.3, 3.3, 1.1 * 3],
                "g": [1 / 3, 1 - 2 / 3, None, 0.6, 0.2 * 3, None],
                "x": [0.1 + 0.2, 1, 2, None, 2.5, 1e-10],
            }
        ),
        rtf_column_header=rtf.RTFColumnHeader(text=["G", "X"]),
        rtf_body=rtf.RTFBody(subline_by="s", page_by="p", group_by="g"),
    )
    assert_parity(r_snapshot, document, "groups_of_numbers")


def test_cell_height(r_snapshot):
    """The space between the text of neighboring cells is used for page breaks."""
    # ```{r, cell_height}
    # library(r2rtf)
    # term <- "Participants with event"
    # data.frame(g = rep(c(strrep("Group ", 23), "G2"), c(5, 4)), a = term, b = "1") |>
    #   rtf_page(nrow = 16) |>
    #   rtf_colheader(paste(term, "| B"), cell_height = 0.5, col_rel_width = c(1, 3)) |>
    #   rtf_body(
    #     page_by = "g", col_rel_width = c(1, 3),
    #     cell_height = rep(c(0.5, 0.15, 0.5), c(4, 2, 3))
    #   ) |>
    #   rtf_footnote(strrep("Footnote ", 14), cell_height = 0.8) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    term = "Participants with event"
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {"g": ["Group " * 23] * 5 + ["G2"] * 4, "a": [term] * 9, "b": ["1"] * 9}
        ),
        rtf_page=rtf.RTFPage(nrow=16),
        rtf_column_header=rtf.RTFColumnHeader(
            text=[term, "B"], cell_height=0.5, col_rel_width=[1, 3]
        ),
        rtf_body=rtf.RTFBody(
            page_by="g",
            col_rel_width=[1, 3],
            cell_height=(0.5,) * 4 + (0.15,) * 2 + (0.5,) * 3,
        ),
        rtf_footnote=rtf.RTFFootnote(text="Footnote " * 14, cell_height=0.8),
    )
    assert_parity(r_snapshot, document, "cell_height")


def test_line_space_of_text(r_snapshot):
    # ```{r, line_space_of_text}
    # library(r2rtf)
    # data.frame(s = rep(c("Site 1", "Site 2"), c(20, 5)), a = 1:25) |>
    #   rtf_page(nrow = 24) |>
    #   rtf_title(c("Title 1", "Title 2"), text_space = c(1, 1.5)) |>
    #   rtf_subline("Subline", text_space = 2) |>
    #   rtf_colheader("A", text_space = 1.5) |>
    #   rtf_body(subline_by = "s", text_space = 1.5) |>
    #   rtf_footnote(c("Footnote 1", "Footnote 2"), text_space = 1.5) |>
    #   rtf_source("Source", text_space = 2) |>
    #   rtf_encode(page_footnote = "all", page_source = "first") |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"s": ["Site 1"] * 20 + ["Site 2"] * 5, "a": range(1, 26)}),
        rtf_page=rtf.RTFPage(nrow=24, page_footnote="all", page_source="first"),
        rtf_title=rtf.RTFTitle(text=["Title 1", "Title 2"], text_space=[1, 1.5]),
        rtf_subline=rtf.RTFSubline(text="Subline", text_space=2),
        rtf_column_header=rtf.RTFColumnHeader(text=["A"], text_space=1.5),
        rtf_body=rtf.RTFBody(subline_by="s", text_space=1.5),
        rtf_footnote=rtf.RTFFootnote(text=["Footnote 1", "Footnote 2"], text_space=1.5),
        rtf_source=rtf.RTFSource(text="Source", text_space=2),
    )
    assert_parity(r_snapshot, document, "line_space_of_text")


def test_page_by_without_width(r_snapshot):
    """The rows of the labels are not displayed, and not counted for page breaks."""
    # ```{r, page_by_without_width}
    # library(r2rtf)
    # data.frame(g = rep(c("P1", "P2"), c(7, 5)), h = rep(c("A", "B", "C"), each = 4),
    #            id = 1:12, x = 1:12) |>
    #   rtf_page(nrow = 7) |>
    #   rtf_colheader("ID | X") |>
    #   rtf_body(page_by = c("g", "h"), col_rel_width = c(0, 1, 2, 1)) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {
                "g": ["P1"] * 7 + ["P2"] * 5,
                "h": ["A"] * 4 + ["B"] * 4 + ["C"] * 4,
                "id": range(1, 13),
                "x": range(1, 13),
            }
        ),
        rtf_page=rtf.RTFPage(nrow=7),
        rtf_column_header=HEADER,
        rtf_body=rtf.RTFBody(page_by=["g", "h"], col_rel_width=[0, 1, 2, 1]),
    )
    assert_parity(r_snapshot, document, "page_by_without_width")


def test_page_by_new_page_without_width(r_snapshot):
    """The column only defines the pages."""
    # ```{r, page_by_new_page_without_width}
    # library(r2rtf)
    # data.frame(s = rep(c("S1", "S2"), c(4, 5)),
    #            g = rep(c("P1", "P2", "P3"), each = 3), id = 1:9, x = 1:9) |>
    #   rtf_page(nrow = 5) |>
    #   rtf_colheader("ID | X") |>
    #   rtf_body(subline_by = "s", page_by = "g", new_page = TRUE,
    #            col_rel_width = c(0, 0, 2, 1)) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {
                "s": ["S1"] * 4 + ["S2"] * 5,
                "g": ["P1"] * 3 + ["P2"] * 3 + ["P3"] * 3,
                "id": range(1, 10),
                "x": range(1, 10),
            }
        ),
        rtf_page=rtf.RTFPage(nrow=5),
        rtf_column_header=HEADER,
        rtf_body=rtf.RTFBody(
            subline_by="s", page_by="g", new_page=True, col_rel_width=[0, 0, 2, 1]
        ),
    )
    assert_parity(r_snapshot, document, "page_by_new_page_without_width")


def test_page_by_first_row_without_width(r_snapshot):
    """The label has the other columns, so the width has no effect."""
    # ```{r, page_by_first_row_without_width}
    # library(r2rtf)
    # data.frame(g = c("G1", "G1", "G2", "G2"), id = 1:4, x = c("a", "b", "c", "d")) |>
    #   rtf_colheader("ID | X") |>
    #   rtf_body(page_by = "g", pageby_row = "first_row", col_rel_width = c(0, 2, 1)) |>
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
        rtf_body=rtf.RTFBody(
            page_by="g", pageby_row="first_row", col_rel_width=[0, 2, 1]
        ),
    )
    assert_parity(r_snapshot, document, "page_by_first_row_without_width")
