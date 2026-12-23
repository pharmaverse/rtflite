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
