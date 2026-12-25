"""Files of `assemble_rtf()` that must match the output of r2rtf."""

import re

import polars as pl

import rtflite as rtf

from .known_differences import apply_known_differences
from .utils_snapshot import normalize_whitespace, resolve_colors

SETTING = re.compile(r"\\(?:pg[wh]sxn|lndscpsxn|marg[lrtb]sxn|headery|footery)\d*")


def read_sections(rtf_text: str) -> list[tuple[list[str], str]]:
    """Get the page settings and the other RTF code of each section.

    r2rtf repeats the page settings on each page of a section.
    """
    rtf_text = normalize_whitespace(resolve_colors(rtf_text))
    # The first item has the font table
    return [
        (
            list(dict.fromkeys(SETTING.findall(section))),
            normalize_whitespace(SETTING.sub("", section)),
        )
        for section in re.split(r"\\sectd(?![a-z])", rtf_text)
    ]


def assert_same_sections(r_snapshot, path, name: str) -> None:
    actual = read_sections(path.read_text(encoding="utf-8"))
    snapshot = r_snapshot.read_text(name, ext=".rtf")
    expected = read_sections(
        apply_known_differences(snapshot, f"test_assemble_parity/{name}")
    )
    assert actual[1:] == expected[1:]

    # rtflite also writes the page settings of the document, and r2rtf a line break
    # after the start of the font table
    start = re.sub(r"\n\\paperw\S+$", "", actual[0][1])
    assert start == expected[0][1].replace("{\\fonttbl\n", "{\\fonttbl")


def test_tables_and_figure(r_snapshot, tmp_path):
    # ```{r, assembled_tables_and_figure}
    # library(r2rtf)
    # files <- replicate(4, tempfile(fileext = ".rtf"))
    # data.frame(a = c("1", "2"), b = "x") |>
    #   rtf_page_header() |>
    #   rtf_title("Title") |>
    #   rtf_body(text_color = c("red", "blue")) |>
    #   rtf_encode() |>
    #   write_rtf(files[1])
    # data.frame(a = c("1", "2", "3", "4")) |>
    #   rtf_page(orientation = "landscape", nrow = 4) |>
    #   rtf_body() |>
    #   rtf_encode() |>
    #   write_rtf(files[2])
    # data.frame(a = "1") |>
    #   rtf_page(border_color_first = "green") |>
    #   rtf_page_footer("Footer") |>
    #   rtf_body(text_font = 4, text_background_color = "blue") |>
    #   rtf_encode() |>
    #   write_rtf(files[3])
    # figure <- tempfile(fileext = ".png")
    # writeBin(as.raw(c(0, 1, 254, 255)), figure)
    # rtf_read_figure(figure) |>
    #   rtf_title("Figure") |>
    #   rtf_figure() |>
    #   rtf_encode(doc_type = "figure") |>
    #   write_rtf(files[4])
    # output <- tempfile(fileext = ".rtf")
    # assemble_rtf(files, output)
    # cat(readLines(output), sep = "\n")
    # ```
    files = [tmp_path / f"{number}.rtf" for number in range(4)]
    rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1", "2"], "b": ["x", "x"]}),
        rtf_page_header=rtf.RTFPageHeader(),
        rtf_title=rtf.RTFTitle(text="Title"),
        rtf_body=rtf.RTFBody(text_color=["red", "blue"]),
    ).write_rtf(files[0])
    rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1", "2", "3", "4"]}),
        rtf_page=rtf.RTFPage(orientation="landscape", nrow=4),
    ).write_rtf(files[1])
    rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1"]}),
        rtf_page=rtf.RTFPage(border_color_first="green"),
        rtf_page_footer=rtf.RTFPageFooter(text="Footer"),
        rtf_body=rtf.RTFBody(text_font=4, text_background_color="blue"),
    ).write_rtf(files[2])
    figure = tmp_path / "figure.png"
    figure.write_bytes(bytes([0, 1, 254, 255]))
    rtf.RTFDocument(
        rtf_figure=rtf.RTFFigure(figures=figure),
        rtf_title=rtf.RTFTitle(text="Figure"),
    ).write_rtf(files[3])

    output = rtf.assemble_rtf(files, tmp_path / "output.rtf")
    assert_same_sections(r_snapshot, output, "assembled_tables_and_figure")


def test_page_numbers(r_snapshot, tmp_path):
    # ```{r, assembled_page_numbers}
    # library(r2rtf)
    # files <- replicate(2, tempfile(fileext = ".rtf"))
    # for (file in files) {
    #   data.frame(a = c("1", "2", "3", "4")) |>
    #     rtf_page(nrow = 4) |>
    #     rtf_page_header("Page \\pagenumber_hardcoding of \\totalpage") |>
    #     rtf_page_footer("Page \\chpgn") |>
    #     rtf_body(text_color = "red") |>
    #     rtf_encode() |>
    #     write_rtf(file)
    # }
    # output <- tempfile(fileext = ".rtf")
    # assemble_rtf(files, output)
    # cat(readLines(output), sep = "\n")
    # ```
    files = [tmp_path / f"{number}.rtf" for number in range(2)]
    for path in files:
        rtf.RTFDocument(
            df=pl.DataFrame({"a": ["1", "2", "3", "4"]}),
            rtf_page=rtf.RTFPage(nrow=4),
            rtf_page_header=rtf.RTFPageHeader(
                text="Page \\pagenumber_hardcoding of \\totalpage"
            ),
            rtf_page_footer=rtf.RTFPageFooter(text="Page \\chpgn"),
            rtf_body=rtf.RTFBody(text_color="red"),
        ).write_rtf(path)

    output = rtf.assemble_rtf(files, tmp_path / "output.rtf")
    assert_same_sections(r_snapshot, output, "assembled_page_numbers")


def test_saved_files(r_snapshot, tmp_path):
    # ```{r, assembled_saved_files}
    # library(r2rtf)
    # # The code of LibreOffice for a table, and for a section without page break
    # table <- "\\trowd\\trqc\\cellx100\\pard\\intbl\\cf1 a\\cell\\row"
    # text <- c(
    #   "{\\rtf1\\ansi", "\\deff0\\deflang1033", "{\\fonttbl{\\f0\\froman Times;}}",
    #   "{\\colortbl;\\red255\\green0\\blue0;}",
    #   "\\deftab720\\sectd\\sbknone\\pgndec{\\*\\ftnsep\\chftnsep}",
    #   table, "\\sect\\sectd\\sbknone", table, "}"
    # )
    # file <- tempfile(fileext = ".rtf")
    # writeLines(text, file)
    # output <- tempfile(fileext = ".rtf")
    # assemble_rtf(c(file, file), output)
    # cat(readLines(output), sep = "\n")
    # ```
    table = r"\trowd\trqc\cellx100\pard\intbl\cf1 a\cell\row"
    lines = [
        *(r"{\rtf1\ansi", r"\deff0\deflang1033", r"{\fonttbl{\f0\froman Times;}}"),
        r"{\colortbl;\red255\green0\blue0;}",
        r"\deftab720\sectd\sbknone\pgndec{\*\ftnsep\chftnsep}",
        *(table, r"\sect\sectd\sbknone", table, "}"),
    ]
    path = tmp_path / "saved.rtf"
    path.write_text("\n".join(lines))
    output = rtf.assemble_rtf([path, path], tmp_path / "output.rtf")
    assert_same_sections(r_snapshot, output, "assembled_saved_files")
