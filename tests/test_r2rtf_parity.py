"""Documents that must match the output of r2rtf."""

import polars as pl

import rtflite as rtf

from .utils_snapshot import normalize_rtf_semantic


def assert_parity(r_snapshot, document: rtf.RTFDocument, name: str) -> None:
    r_snapshot.assert_match_text(
        document.rtf_encode(), name=name, ext=".rtf", normalize=normalize_rtf_semantic
    )


def test_no_column_header(r_snapshot):
    # ```{r, no_column_header}
    # library(r2rtf)
    # data.frame(a = c("1", "2"), b = c("x", "y")) |>
    #   rtf_body(as_colheader = FALSE) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1", "2"], "b": ["x", "y"]}),
        rtf_body=rtf.RTFBody(as_colheader=False),
    )
    assert_parity(r_snapshot, document, "no_column_header")


def test_footnote_and_source_tables_on_all_pages(r_snapshot):
    # ```{r, footnote_and_source_tables_on_all_pages}
    # library(r2rtf)
    # data.frame(a = c("1", "2", "3"), b = c("x", "y", "z")) |>
    #   rtf_page(nrow = 4) |>
    #   rtf_colheader("A | B") |>
    #   rtf_body() |>
    #   rtf_footnote("Footnote") |>
    #   rtf_source("Source", as_table = TRUE) |>
    #   rtf_encode(page_footnote = "all", page_source = "all") |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1", "2", "3"], "b": ["x", "y", "z"]}),
        rtf_page=rtf.RTFPage(nrow=4, page_footnote="all", page_source="all"),
        rtf_column_header=rtf.RTFColumnHeader(text=["A", "B"]),
        rtf_footnote=rtf.RTFFootnote(text="Footnote"),
        rtf_source=rtf.RTFSource(text="Source", as_table=True),
    )
    assert_parity(r_snapshot, document, "footnote_and_source_tables_on_all_pages")


def test_line_breaks(r_snapshot):
    # ```{r, line_breaks}
    # library(r2rtf)
    # data.frame(a = c("line 1\nline 2", "3"), b = c("x", "y")) |>
    #   rtf_title("Title 1\nTitle 2") |>
    #   rtf_colheader("A\n(1) | B") |>
    #   rtf_body() |>
    #   rtf_footnote("Footnote 1\nFootnote 2") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["line 1\nline 2", "3"], "b": ["x", "y"]}),
        rtf_title=rtf.RTFTitle(text="Title 1\nTitle 2"),
        rtf_column_header=rtf.RTFColumnHeader(text=["A\n(1)", "B"]),
        rtf_footnote=rtf.RTFFootnote(text="Footnote 1\nFootnote 2"),
    )
    assert_parity(r_snapshot, document, "line_breaks")


def test_attributes_for_each_line(r_snapshot):
    # ```{r, attributes_for_each_line}
    # library(r2rtf)
    # data.frame(a = c("1", "2"), b = c("x", "y")) |>
    #   rtf_title(
    #     c("Title 1", "Title 2"),
    #     text_justification = c("l", "r"), text_format = c("b", "i")
    #   ) |>
    #   rtf_colheader("A | B") |>
    #   rtf_body() |>
    #   rtf_footnote(c("Footnote 1", "Footnote 2"), text_indent_left = 100) |>
    #   rtf_source(c("Source 1", "Source 2"), text_format = c("b", "i")) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1", "2"], "b": ["x", "y"]}),
        rtf_title=rtf.RTFTitle(
            text=["Title 1", "Title 2"],
            text_justification=["l", "r"],
            text_format=["b", "i"],
        ),
        rtf_column_header=rtf.RTFColumnHeader(text="A | B"),
        rtf_footnote=rtf.RTFFootnote(
            text=["Footnote 1", "Footnote 2"], text_indent_left=100
        ),
        rtf_source=rtf.RTFSource(text=["Source 1", "Source 2"], text_format=["b", "i"]),
    )
    assert_parity(r_snapshot, document, "attributes_for_each_line")


def test_fractional_values(r_snapshot):
    # ```{r, fractional_values}
    # library(r2rtf)
    # data.frame(a = c("1", "2"), b = c("x", "y")) |>
    #   rtf_title("Title", text_font_size = 11.5, text_space = 1.5) |>
    #   rtf_colheader("A | B") |>
    #   rtf_body(text_font_size = 9.5) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1", "2"], "b": ["x", "y"]}),
        rtf_title=rtf.RTFTitle(text="Title", text_font_size=11.5, text_space=1.5),
        rtf_column_header=rtf.RTFColumnHeader(text="A | B"),
        rtf_body=rtf.RTFBody(text_font_size=9.5),
    )
    assert_parity(r_snapshot, document, "fractional_values")


def test_header_cells(r_snapshot):
    # ```{r, header_cells}
    # library(r2rtf)
    # data.frame(a = c("1", "2"), b = c("x", "y"), c = c("p", "q")) |>
    #   rtf_colheader("Span") |>
    #   rtf_colheader(" | Group", col_rel_width = c(3, 3)) |>
    #   rtf_colheader("A | B | C", col_rel_width = c(3, 1, 2)) |>
    #   rtf_body(
    #     col_rel_width = c(3, 1, 2),
    #     border_left = "dash", cell_vertical_justification = "middle"
    #   ) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1", "2"], "b": ["x", "y"], "c": ["p", "q"]}),
        rtf_column_header=[
            rtf.RTFColumnHeader(text="Span"),
            rtf.RTFColumnHeader(text=" | Group", col_rel_width=[3, 3]),
            rtf.RTFColumnHeader(text="A | B | C"),
        ],
        rtf_body=rtf.RTFBody(
            col_rel_width=[3, 1, 2],
            border_left="dash",
            cell_vertical_justification="middle",
        ),
    )
    assert_parity(r_snapshot, document, "header_cells")


def test_symbols(r_snapshot):
    # ```{r, symbols}
    # library(r2rtf)
    # data.frame(x = c(
    #   "X_1 = \\alpha{^2} + \\beta{^\\dagger}", "5 \\mug/mL", "5 \\mu{g}/mL",
    #   "\\sqrt[3]{x}", "N>=65", "a >= b", "a\nb", "x^{2}", "a \\| b"
    # )) |>
    #   rtf_colheader("x") |>
    #   rtf_body() |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    text = [
        "X_1 = \\alpha{^2} + \\beta{^\\dagger}",
        "5 \\mug/mL",
        "5 \\mu{g}/mL",
        "\\sqrt[3]{x}",
        "N>=65",
        "a >= b",
        "a\nb",
        "x^{2}",
        "a \\| b",
    ]
    document = rtf.RTFDocument(df=pl.DataFrame({"x": text}))
    assert_parity(r_snapshot, document, "symbols")
