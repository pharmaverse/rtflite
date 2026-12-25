"""Documents that must match the output of r2rtf."""

import polars as pl

import rtflite as rtf

from .utils_snapshot import assert_parity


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
    #   "\\sqrt[3]{x}", "N>=65", "a >= b", "a\nb", "x^{2}", "a \\| b",
    #   "20.0{<=}23.0 {>=}", "{<=5} {>= 5} {a<=}"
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
        "20.0{<=}23.0 {>=}",
        "{<=5} {>= 5} {a<=}",
    ]
    document = rtf.RTFDocument(df=pl.DataFrame({"x": text}))
    assert_parity(r_snapshot, document, "symbols")


def test_control_words(r_snapshot):
    # ```{r, control_words}
    # library(r2rtf)
    # data.frame(x = c(
    #   "{\\lang1033 English} text", "\\lang x", "a\\par\\pard\\intbl\\qr b",
    #   "{\\field{\\*\\fldinst PAGE}}", "{\\*\\name x}", "3 \\times 2", "6 \\div 2"
    # )) |>
    #   rtf_body() |>
    #   rtf_footnote(
    #     c(
    #       "\\tqr\\tx9000 Left\\tab Right", "\\tqc\\tx4500 \\tab Centre",
    #       "\\tqdec\\tx3000 \\tab 12.5", "\\tx3000 \\tab Left"
    #     ),
    #     as_table = FALSE
    #   ) |>
    #   rtf_source("{\\lang1033 English} \\alpha", text_convert = FALSE) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    text = [
        "{\\lang1033 English} text",
        "\\lang x",
        "a\\par\\pard\\intbl\\qr b",
        "{\\field{\\*\\fldinst PAGE}}",
        "{\\*\\name x}",
        "3 \\times 2",
        "6 \\div 2",
    ]
    document = rtf.RTFDocument(
        df=pl.DataFrame({"x": text}),
        rtf_footnote=rtf.RTFFootnote(
            text=[
                "\\tqr\\tx9000 Left\\tab Right",
                "\\tqc\\tx4500 \\tab Centre",
                "\\tqdec\\tx3000 \\tab 12.5",
                "\\tx3000 \\tab Left",
            ],
            as_table=False,
        ),
        rtf_source=rtf.RTFSource(
            text="{\\lang1033 English} \\alpha", text_convert=False
        ),
    )
    assert_parity(r_snapshot, document, "control_words")


def test_numbers_after_control_words(r_snapshot):
    # ```{r, numbers_after_control_words}
    # library(r2rtf)
    # text <- c(
    #   "LS mean\\line-0.53", "Drug A\\line10 mg", "18\\endash64 years", "10\\super9/L",
    #   "Week\\tab12", "\\b1 a\\b0 b", "\\line 10",
    #   "\\line1\\totalpage\\line\\totalpage", "x\\line-.5", "x\\tab-NA",
    #   "10\\super 9\\super0 L", "a\\sub0.5"
    # )
    # data.frame(x = text) |>
    #   rtf_title(text) |>
    #   rtf_body() |>
    #   rtf_footnote(text, text_convert = FALSE) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    text = [
        "LS mean\\line-0.53",
        "Drug A\\line10 mg",
        "18\\endash64 years",
        "10\\super9/L",
        "Week\\tab12",
        "\\b1 a\\b0 b",
        "\\line 10",
        "\\line1\\totalpage\\line\\totalpage",
        "x\\line-.5",
        "x\\tab-NA",
        "10\\super 9\\super0 L",
        "a\\sub0.5",
    ]
    document = rtf.RTFDocument(
        df=pl.DataFrame({"x": text}),
        rtf_title=rtf.RTFTitle(text=text),
        rtf_footnote=rtf.RTFFootnote(text=text, text_convert=False),
    )
    assert_parity(r_snapshot, document, "numbers_after_control_words")


def test_accents(r_snapshot):
    # ```{r, accents}
    # library(r2rtf)
    # data.frame(x = c(
    #   "Mean \\bar{x}", "\\hat{\\beta}_1", "\\tilde{\u03b2}{1}", "a \\not{=} b",
    #   "x\\bar", "\\underline{ab}", "\\mu{g}"
    # )) |>
    #   rtf_title("\\hat{p} and \\bar{\\unknown}") |>
    #   rtf_body() |>
    #   rtf_footnote("\\bar{x}", text_convert = FALSE) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    text = [
        "Mean \\bar{x}",
        "\\hat{\\beta}_1",
        "\\tilde{\u03b2}{1}",
        "a \\not{=} b",
        "x\\bar",
        "\\underline{ab}",
        "\\mu{g}",
    ]
    document = rtf.RTFDocument(
        df=pl.DataFrame({"x": text}),
        rtf_title=rtf.RTFTitle(text="\\hat{p} and \\bar{\\unknown}"),
        rtf_footnote=rtf.RTFFootnote(text="\\bar{x}", text_convert=False),
    )
    assert_parity(r_snapshot, document, "accents")


def test_line_breaks_without_conversion(r_snapshot):
    # ```{r, line_breaks_without_conversion}
    # library(r2rtf)
    # text <- "first\nsecond"
    # a <- c(text, "a \nb\n", "\\b\na\r\nb\n\nc", "a{\n\\b b\n}c")
    # data.frame(g = text, a = a) |>
    #   rtf_page_header(text, text_convert = FALSE) |>
    #   rtf_title(text, text_convert = FALSE) |>
    #   rtf_subline(text, text_convert = FALSE) |>
    #   rtf_colheader(text, text_convert = FALSE) |>
    #   rtf_body(page_by = "g", text_convert = FALSE) |>
    #   rtf_footnote(c(text, "third"), text_convert = FALSE) |>
    #   rtf_source(text, text_convert = FALSE) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    text = "first\nsecond"
    components = {
        f"rtf_{name}": getattr(rtf, component)(text=text, text_convert=False)
        for name, component in {
            "page_header": "RTFPageHeader",
            "title": "RTFTitle",
            "subline": "RTFSubline",
            "column_header": "RTFColumnHeader",
            "source": "RTFSource",
        }.items()
    }
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {
                "g": text,
                "a": [text, "a \nb\n", "\\b\na\r\nb\n\nc", "a{\n\\b b\n}c"],
            },
        ),
        rtf_body=rtf.RTFBody(page_by="g", text_convert=False),
        rtf_footnote=rtf.RTFFootnote(text=[text, "third"], text_convert=False),
        **components,
    )
    assert_parity(r_snapshot, document, "line_breaks_without_conversion")


def test_table_row_in_text(r_snapshot):
    """The RTF code of a table row in a page header has text on both sides."""
    # ```{r, table_row_in_text}
    # library(r2rtf)
    # text <- paste0(
    #   "\\pard\\ql{\\f8 Protocol \\line Population \\cell}\\cellx5000 ",
    #   "\\pard\\qr{\\f8 Page \\chpgn \\cell}\\cellx9000 {\\row}"
    # )
    # row <- "{\\trowd\\clbrdrb\\brdrth\\cellx4500\n\\pard\\intbl{a \\cell}\n{\\row}}"
    # data.frame(a = c("C:\\cells", "\\cellx", "\\trowd")) |>
    #   rtf_page_header(text, text_convert = FALSE) |>
    #   rtf_page_footer(row, text_convert = FALSE) |>
    #   rtf_body() |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    text = (
        "\\pard\\ql{\\f8 Protocol \\line Population \\cell}\\cellx5000 "
        "\\pard\\qr{\\f8 Page \\chpgn \\cell}\\cellx9000 {\\row}"
    )
    row = "{\\trowd\\clbrdrb\\brdrth\\cellx4500\n\\pard\\intbl{a \\cell}\n{\\row}}"
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["C:\\cells", "\\cellx", "\\trowd"]}),
        rtf_page_header=rtf.RTFPageHeader(text=text, text_convert=False),
        rtf_page_footer=rtf.RTFPageFooter(text=row, text_convert=False),
    )
    assert_parity(r_snapshot, document, "table_row_in_text")


def test_carriage_returns(r_snapshot):
    """Only a carriage return between two words is a line break."""
    # ```{r, carriage_returns}
    # library(r2rtf)
    # text <- "first\rsecond"
    # a <- c(
    #   text, "a\r\rb\r", "a\r b", "a \rb", "a\r\nb", "\\alpha\r\\beta", "C:\\data\rb",
    #   "a\\line\rb\r\\line c", "\\b\ra\r\\b0 b", "{\\b a}\r{^b}\rc",
    #   "10{\r\\super 9\r}", "{\\field{\\*\\fldinst PAGE}\r{\\fldrslt 1}}\rb",
    #   "Page \\totalpage\rb"
    # )
    # data.frame(s = text, g = text, a = rep(a, 3), b = rep(a, 3)) |>
    #   rtf_page(nrow = 28) |>
    #   rtf_page_header(text) |>
    #   rtf_page_footer(text) |>
    #   rtf_title(text, "Subtitle\r") |>
    #   rtf_colheader("first\rsecond\r | B") |>
    #   rtf_body(
    #     page_by = "g", subline_by = "s", text_convert = c(TRUE, FALSE, TRUE, FALSE)
    #   ) |>
    #   rtf_footnote(c(text, "{.strong a}\r{.emph b}") |> rtf_rich_text()) |>
    #   rtf_source(text) |>
    #   rtf_encode(page_footnote = "all", page_source = "all") |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    text = "first\rsecond"
    values = [
        text,
        "a\r\rb\r",
        "a\r b",
        "a \rb",
        "a\r\nb",
        "\\alpha\r\\beta",
        "C:\\data\rb",
        "a\\line\rb\r\\line c",
        "\\b\ra\r\\b0 b",
        "{\\b a}\r{^b}\rc",
        "10{\r\\super 9\r}",
        "{\\field{\\*\\fldinst PAGE}\r{\\fldrslt 1}}\rb",
        "Page \\totalpage\rb",
    ] * 3
    document = rtf.RTFDocument(
        df=pl.DataFrame({"s": text, "g": text, "a": values, "b": values}),
        rtf_page=rtf.RTFPage(nrow=28, page_footnote="all", page_source="all"),
        rtf_page_header=rtf.RTFPageHeader(text=text),
        rtf_page_footer=rtf.RTFPageFooter(text=text),
        rtf_title=rtf.RTFTitle(text=[text, "Subtitle\r"]),
        rtf_column_header=rtf.RTFColumnHeader(text="first\rsecond\r | B"),
        rtf_body=rtf.RTFBody(
            page_by="g", subline_by="s", text_convert=[True, False, True, False]
        ),
        rtf_footnote=rtf.RTFFootnote(
            text=rtf.rich_text([text, "{.strong a}\r{.emph b}"])
        ),
        rtf_source=rtf.RTFSource(text=text),
    )
    # `readLines()` in the R code reads a carriage return as a line end
    output = document.rtf_encode().replace("\r", "\n")
    assert_parity(r_snapshot, output, "carriage_returns")


def test_characters(r_snapshot):
    # ```{r, characters}
    # library(r2rtf)
    # data.frame(x = c(
    #   "caf\u00e9", "\u2265 65", "\\geq 65", ">= 65", "\u00b5g/mL", "\u4e2d\u6587",
    #   "\U0001f600", "\u2020{^\u00b0}"
    # )) |>
    #   rtf_title("25\u00b0C", "\u201cQuotes\u201d") |>
    #   rtf_colheader("Dose \u00b1 SD") |>
    #   rtf_body() |>
    #   rtf_footnote("Na\u00efve") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    text = [
        "caf\u00e9",
        "\u2265 65",
        "\\geq 65",
        ">= 65",
        "\u00b5g/mL",
        "\u4e2d\u6587",
        "\U0001f600",
        "\u2020{^\u00b0}",
    ]
    document = rtf.RTFDocument(
        df=pl.DataFrame({"x": text}),
        rtf_title=rtf.RTFTitle(text=["25\u00b0C", "\u201cQuotes\u201d"]),
        rtf_column_header=rtf.RTFColumnHeader(text=["Dose \u00b1 SD"]),
        rtf_footnote=rtf.RTFFootnote(text="Na\u00efve"),
    )
    assert_parity(r_snapshot, document, "characters")


def test_rich_text(r_snapshot):
    # ```{r, rich_text}
    # library(r2rtf)
    # theme <- list(
    #   .emph = list(format = "i"), .strong = list(format = "b"),
    #   .alert = list(color = "red", format = "b"),
    #   .mark = list(font_size = 12, background_color = "yellow")
    # )
    # text <- c(
    #   "n=50 {.strong (75%)}", "{.alert 3.2 x ULN}{^a}", "{.mark a {.emph b} {1, 2}}",
    #   "\\alpha{.emph 1} >= 2", "BMI }25 {", NA
    # )
    # data.frame(x = rtf_rich_text(text, theme)) |>
    #   rtf_page(use_color = TRUE) |>
    #   rtf_title(rtf_rich_text("Title {.strong bold}")) |>
    #   rtf_colheader(rtf_rich_text("{.emph Response} (%)")) |>
    #   rtf_body() |>
    #   rtf_footnote(rtf_rich_text("{^a} {.strong Note:} text")) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    theme = {
        ".alert": {"color": "red", "format": "b"},
        ".mark": {"font_size": 12, "background_color": "yellow"},
    }
    text = [
        "n=50 {.strong (75%)}",
        "{.alert 3.2 x ULN}{^a}",
        "{.mark a {.emph b} {1, 2}}",
        "\\alpha{.emph 1} >= 2",
        "BMI }25 {",
        None,
    ]
    document = rtf.RTFDocument(
        df=pl.DataFrame({"x": rtf.rich_text(text, theme)}),
        rtf_page=rtf.RTFPage(use_color=True),
        rtf_title=rtf.RTFTitle(text=rtf.rich_text("Title {.strong bold}")),
        rtf_column_header=rtf.RTFColumnHeader(
            text=[rtf.rich_text("{.emph Response} (%)")]
        ),
        rtf_footnote=rtf.RTFFootnote(text=rtf.rich_text("{^a} {.strong Note:} text")),
    )
    assert_parity(r_snapshot, document, "rich_text")


def test_rich_text_with_braces(r_snapshot):
    # ```{r, rich_text_with_braces}
    # library(r2rtf)
    # theme <- list(
    #   .big = list(font_size = 12), .blue = list(color = "blue"),
    #   .mark = list(color = "blue", background_color = "yellow", format = "b")
    # )
    # text <- c(
    #   "{.strong {1, 2}}", "{.big {1, 2}}", "{.blue {1, 2}}", "{.mark {1, 2}}",
    #   "{.blue \\{1, 2\\}}", "{.blue x {1, 2}}", "{.blue  a}"
    # )
    # data.frame(x = rtf_rich_text(text, theme)) |>
    #   rtf_page(use_color = TRUE) |>
    #   rtf_body() |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    theme = {
        ".big": {"font_size": 12},
        ".blue": {"color": "blue"},
        ".mark": {"color": "blue", "background_color": "yellow", "format": "b"},
    }
    text = [
        "{.strong {1, 2}}",
        "{.big {1, 2}}",
        "{.blue {1, 2}}",
        "{.mark {1, 2}}",
        "{.blue \\{1, 2\\}}",
        "{.blue x {1, 2}}",
        "{.blue  a}",
    ]
    document = rtf.RTFDocument(
        df=pl.DataFrame({"x": rtf.rich_text(text, theme)}),
        rtf_page=rtf.RTFPage(use_color=True),
    )
    assert_parity(r_snapshot, document, "rich_text_with_braces")


def test_page_header_and_footer(r_snapshot):
    # ```{r, page_header_and_footer}
    # library(r2rtf)
    # data.frame(a = c("1", "2")) |>
    #   rtf_page_header() |>
    #   rtf_page_footer(
    #     c("Page \\pagenumber of \\totalpage", "Footer 2"),
    #     text_format = c("b", "")
    #   ) |>
    #   rtf_body() |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1", "2"]}),
        rtf_page_header=rtf.RTFPageHeader(),
        rtf_page_footer=rtf.RTFPageFooter(
            text=["Page \\pagenumber of \\totalpage", "Footer 2"],
            text_format=["b", ""],
        ),
    )
    assert_parity(r_snapshot, document, "page_header_and_footer")


def test_page_numbers(r_snapshot):
    # ```{r, page_numbers}
    # library(r2rtf)
    # data.frame(g = c("G1", "G2"), a = "Cell \\pagenumber_hardcoding/\\totalpage") |>
    #   rtf_title("Page \\pagenumber_hardcoding of \\totalpage") |>
    #   rtf_subline("(\\pagenumber/\\pagefield)") |>
    #   rtf_body(subline_by = "g") |>
    #   rtf_footnote("Footnote \\pagenumber_hardcoding") |>
    #   rtf_source("Source \\totalpage") |>
    #   rtf_encode(page_footnote = "all", page_source = "all") |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {"g": ["G1", "G2"], "a": "Cell \\pagenumber_hardcoding/\\totalpage"}
        ),
        rtf_page=rtf.RTFPage(page_footnote="all", page_source="all"),
        rtf_title=rtf.RTFTitle(text="Page \\pagenumber_hardcoding of \\totalpage"),
        rtf_subline=rtf.RTFSubline(text="(\\pagenumber/\\pagefield)"),
        rtf_body=rtf.RTFBody(subline_by="g"),
        rtf_footnote=rtf.RTFFootnote(text="Footnote \\pagenumber_hardcoding"),
        rtf_source=rtf.RTFSource(text="Source \\totalpage"),
    )
    assert_parity(r_snapshot, document, "page_numbers")


def test_subline(r_snapshot):
    # ```{r, subline}
    # library(r2rtf)
    # data.frame(a = "1") |>
    #   rtf_subline("Population: \\alpha >= 65") |>
    #   rtf_body() |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1"]}),
        rtf_subline=rtf.RTFSubline(text="Population: \\alpha >= 65"),
    )
    assert_parity(r_snapshot, document, "subline")


def indented_document(reference, orientation):
    return rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1"]}),
        rtf_page=rtf.RTFPage(orientation=orientation),
        rtf_title=rtf.RTFTitle(
            text=["Title 1", "Title 2", "Title 3"],
            text_justification=["l", "c", "r"],
            text_indent_reference=reference,
        ),
        rtf_subline=rtf.RTFSubline(text="Subline", text_indent_reference=reference),
        rtf_footnote=rtf.RTFFootnote(
            text="Footnote",
            as_table=False,
            text_indent_left=100,
            text_indent_reference=reference,
        ),
        rtf_source=rtf.RTFSource(
            text="Source", text_justification="r", text_indent_reference=reference
        ),
    )


def test_text_indent_reference_table_portrait(r_snapshot):
    # ```{r, text_indent_reference_table_portrait}
    # library(r2rtf)
    # data.frame(a = "1") |>
    #   rtf_page(orientation = "portrait") |>
    #   rtf_title(
    #     c("Title 1", "Title 2", "Title 3"),
    #     text_justification = c("l", "c", "r"), text_indent_reference = "table"
    #   ) |>
    #   rtf_subline("Subline", text_indent_reference = "table") |>
    #   rtf_body() |>
    #   rtf_footnote(
    #     "Footnote",
    #     as_table = FALSE, text_indent_left = 100,
    #     text_indent_reference = "table"
    #   ) |>
    #   rtf_source(
    #     "Source",
    #     text_justification = "r", text_indent_reference = "table"
    #   ) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = indented_document("table", "portrait")
    assert_parity(r_snapshot, document, "text_indent_reference_table_portrait")


def test_text_indent_reference_table_landscape(r_snapshot):
    # ```{r, text_indent_reference_table_landscape}
    # library(r2rtf)
    # data.frame(a = "1") |>
    #   rtf_page(orientation = "landscape") |>
    #   rtf_title(
    #     c("Title 1", "Title 2", "Title 3"),
    #     text_justification = c("l", "c", "r"), text_indent_reference = "table"
    #   ) |>
    #   rtf_subline("Subline", text_indent_reference = "table") |>
    #   rtf_body() |>
    #   rtf_footnote(
    #     "Footnote",
    #     as_table = FALSE, text_indent_left = 100,
    #     text_indent_reference = "table"
    #   ) |>
    #   rtf_source(
    #     "Source",
    #     text_justification = "r", text_indent_reference = "table"
    #   ) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = indented_document("table", "landscape")
    assert_parity(r_snapshot, document, "text_indent_reference_table_landscape")


def test_text_indent_reference_page_margin_portrait(r_snapshot):
    # ```{r, text_indent_reference_page_margin_portrait}
    # library(r2rtf)
    # data.frame(a = "1") |>
    #   rtf_page(orientation = "portrait") |>
    #   rtf_title(
    #     c("Title 1", "Title 2", "Title 3"),
    #     text_justification = c("l", "c", "r"), text_indent_reference = "page_margin"
    #   ) |>
    #   rtf_subline("Subline", text_indent_reference = "page_margin") |>
    #   rtf_body() |>
    #   rtf_footnote(
    #     "Footnote",
    #     as_table = FALSE, text_indent_left = 100,
    #     text_indent_reference = "page_margin"
    #   ) |>
    #   rtf_source(
    #     "Source",
    #     text_justification = "r", text_indent_reference = "page_margin"
    #   ) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = indented_document("page_margin", "portrait")
    assert_parity(r_snapshot, document, "text_indent_reference_page_margin_portrait")


def test_text_indent_reference_page_margin_landscape(r_snapshot):
    # ```{r, text_indent_reference_page_margin_landscape}
    # library(r2rtf)
    # data.frame(a = "1") |>
    #   rtf_page(orientation = "landscape") |>
    #   rtf_title(
    #     c("Title 1", "Title 2", "Title 3"),
    #     text_justification = c("l", "c", "r"), text_indent_reference = "page_margin"
    #   ) |>
    #   rtf_subline("Subline", text_indent_reference = "page_margin") |>
    #   rtf_body() |>
    #   rtf_footnote(
    #     "Footnote",
    #     as_table = FALSE, text_indent_left = 100,
    #     text_indent_reference = "page_margin"
    #   ) |>
    #   rtf_source(
    #     "Source",
    #     text_justification = "r", text_indent_reference = "page_margin"
    #   ) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = indented_document("page_margin", "landscape")
    assert_parity(r_snapshot, document, "text_indent_reference_page_margin_landscape")


def test_subline_by_and_page_by(r_snapshot):
    # ```{r, subline_by_and_page_by}
    # library(r2rtf)
    # data.frame(
    #   s = rep(c("S1", "S2"), each = 6),
    #   g = rep(rep(c("G1", "G2", "G3"), each = 2), 2),
    #   id = as.character(1:12)
    # ) |>
    #   rtf_body(subline_by = "s", page_by = "g") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {
                "s": ["S1"] * 6 + ["S2"] * 6,
                "g": ["G1", "G1", "G2", "G2", "G3", "G3"] * 2,
                "id": [str(i) for i in range(1, 13)],
            }
        ),
        rtf_body=rtf.RTFBody(subline_by="s", page_by="g"),
    )
    assert_parity(r_snapshot, document, "subline_by_and_page_by")


def test_subline_by_labels(r_snapshot):
    # ```{r, subline_by_labels}
    # library(r2rtf)
    # data.frame(
    #   g = c("Age >= 65 \\alpha", "Age < 65"),
    #   h = "H \\beta", a = "1", b = "2"
    # ) |>
    #   rtf_page(orientation = "landscape") |>
    #   rtf_title("Title") |>
    #   rtf_subline("Subline") |>
    #   rtf_body(
    #     subline_by = c("g", "h"),
    #     text_format = c("b", "i", "", ""), text_font_size = 10,
    #     text_space_before = 30
    #   ) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {
                "g": ["Age >= 65 \\alpha", "Age < 65"],
                "h": "H \\beta",
                "a": "1",
                "b": "2",
            }
        ),
        rtf_page=rtf.RTFPage(orientation="landscape"),
        rtf_title=rtf.RTFTitle(text="Title"),
        rtf_subline=rtf.RTFSubline(text="Subline"),
        rtf_body=rtf.RTFBody(
            subline_by=["g", "h"],
            text_format=["b", "i", "", ""],
            text_font_size=10,
            text_space_before=30,
        ),
    )
    assert_parity(r_snapshot, document, "subline_by_labels")


def test_border_color_and_width(r_snapshot):
    # ```{r, border_color_and_width}
    # library(r2rtf)
    # data.frame(a = "x", b = "y") |>
    #   rtf_colheader("A | B", border_color_bottom = "blue", border_width = 20) |>
    #   rtf_body(
    #     border_color_left = "red", border_color_top = c("black", "green"),
    #     border_width = 30
    #   ) |>
    #   rtf_footnote("Footnote", border_color_left = "gold", border_width = 10) |>
    #   rtf_source("Source", as_table = TRUE, border_color_bottom = "tan") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    # r2rtf always writes the table with all colors
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["x"], "b": ["y"]}),
        rtf_page=rtf.RTFPage(use_color=True),
        rtf_column_header=rtf.RTFColumnHeader(
            text="A | B", border_color_bottom="blue", border_width=20
        ),
        rtf_body=rtf.RTFBody(
            border_color_left="red",
            border_color_top=["black", "green"],
            border_width=30,
        ),
        rtf_footnote=rtf.RTFFootnote(
            text="Footnote", border_color_left="gold", border_width=10
        ),
        rtf_source=rtf.RTFSource(
            text="Source", as_table=True, border_color_bottom="tan"
        ),
    )
    assert_parity(r_snapshot, document, "border_color_and_width")


def test_border_color_of_first_and_last_row(r_snapshot):
    # ```{r, border_color_of_first_and_last_row}
    # library(r2rtf)
    # data.frame(a = as.character(1:5), b = letters[1:5]) |>
    #   rtf_page(nrow = 3) |>
    #   rtf_body(
    #     as_colheader = FALSE,
    #     border_color_top = "cyan", border_color_bottom = "pink",
    #     border_color_first = c("orange", "red"), border_color_last = "purple"
    #   ) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": [str(i) for i in range(1, 6)], "b": list("abcde")}),
        rtf_page=rtf.RTFPage(nrow=3, use_color=True),
        rtf_body=rtf.RTFBody(
            as_colheader=False,
            border_color_top="cyan",
            border_color_bottom="pink",
            border_color_first=["orange", "red"],
            border_color_last="purple",
        ),
    )
    assert_parity(r_snapshot, document, "border_color_of_first_and_last_row")


def test_border_color_of_page(r_snapshot):
    # ```{r, border_color_of_page}
    # library(r2rtf)
    # data.frame(a = c("1", "2"), b = c("x", "y")) |>
    #   rtf_page(border_color_first = "red", border_color_last = "blue", nrow = 3) |>
    #   rtf_colheader("A | B") |>
    #   rtf_body() |>
    #   rtf_footnote("Footnote") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1", "2"], "b": ["x", "y"]}),
        rtf_page=rtf.RTFPage(
            border_color_first="red", border_color_last="blue", nrow=3, use_color=True
        ),
        rtf_column_header=rtf.RTFColumnHeader(text="A | B"),
        rtf_footnote=rtf.RTFFootnote(text="Footnote"),
    )
    assert_parity(r_snapshot, document, "border_color_of_page")


def test_border_color_of_page_without_header(r_snapshot):
    # ```{r, border_color_of_page_without_header}
    # library(r2rtf)
    # data.frame(a = c("1", "2"), b = c("x", "y")) |>
    #   rtf_page(border_color_first = "red", border_color_last = "blue") |>
    #   rtf_body(as_colheader = FALSE) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1", "2"], "b": ["x", "y"]}),
        rtf_page=rtf.RTFPage(
            border_color_first="red", border_color_last="blue", use_color=True
        ),
        rtf_body=rtf.RTFBody(as_colheader=False),
    )
    assert_parity(r_snapshot, document, "border_color_of_page_without_header")


def test_page_border_above_first_label(r_snapshot):
    """Without a column header, the first row of the table is a label."""
    # ```{r, page_border_above_first_label}
    # library(r2rtf)
    # data.frame(g = "G1", h = rep(c("H1", "H2"), c(2, 6)), a = 1:8) |>
    #   rtf_page(nrow = 8, border_first = "dash", border_color_first = "red") |>
    #   rtf_body(
    #     page_by = c("g", "h"), as_colheader = FALSE,
    #     border_first = "dot", border_color_first = "blue"
    #   ) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {"g": ["G1"] * 8, "h": ["H1"] * 2 + ["H2"] * 6, "a": range(1, 9)}
        ),
        rtf_page=rtf.RTFPage(
            nrow=8, border_first="dash", border_color_first="red", use_color=True
        ),
        rtf_body=rtf.RTFBody(
            page_by=["g", "h"],
            as_colheader=False,
            border_first="dot",
            border_color_first="blue",
        ),
    )
    assert_parity(r_snapshot, document, "page_border_above_first_label")


def test_page_border_above_first_group_without_label(r_snapshot):
    # ```{r, page_border_above_first_group_without_label}
    # library(r2rtf)
    # data.frame(s = rep(c("S1", "S2"), each = 2), g = c("-----", "G1"), a = 1:4) |>
    #   rtf_body(subline_by = "s", page_by = "g", as_colheader = FALSE) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame(
            {
                "s": ["S1", "S1", "S2", "S2"],
                "g": ["-----", "G1"] * 2,
                "a": range(1, 5),
            }
        ),
        rtf_body=rtf.RTFBody(subline_by="s", page_by="g", as_colheader=False),
    )
    assert_parity(r_snapshot, document, "page_border_above_first_group_without_label")


def test_page_by_border_color_and_width(r_snapshot):
    # ```{r, page_by_border_color_and_width}
    # library(r2rtf)
    # data.frame(g = c("G1", "G2"), a = c("1", "2")) |>
    #   rtf_body(page_by = "g", border_color_top = "red", border_width = 25) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"g": ["G1", "G2"], "a": ["1", "2"]}),
        rtf_page=rtf.RTFPage(use_color=True),
        rtf_body=rtf.RTFBody(page_by="g", border_color_top="red", border_width=25),
    )
    assert_parity(r_snapshot, document, "page_by_border_color_and_width")


def test_white_text_on_black(r_snapshot):
    # ```{r, white_text_on_black}
    # library(r2rtf)
    # data.frame(a = "x") |>
    #   rtf_body(text_color = "white", text_background_color = "black") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["x"]}),
        rtf_page=rtf.RTFPage(use_color=True),
        rtf_body=rtf.RTFBody(text_color="white", text_background_color="black"),
    )
    assert_parity(r_snapshot, document, "white_text_on_black")


def test_no_page_borders(r_snapshot):
    # ```{r, no_page_borders}
    # library(r2rtf)
    # data.frame(a = "1", b = "x") |>
    #   rtf_page(border_first = "", border_last = "") |>
    #   rtf_body() |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1"], "b": ["x"]}),
        rtf_page=rtf.RTFPage(border_first="", border_last=""),
    )
    assert_parity(r_snapshot, document, "no_page_borders")


def test_page_setup_of_each_page(r_snapshot):
    # ```{r, page_setup_of_each_page}
    # library(r2rtf)
    # data.frame(a = as.character(1:30)) |>
    #   rtf_page(orientation = "landscape", width = 11.69, height = 8.27) |>
    #   rtf_body() |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": [str(i) for i in range(1, 31)]}),
        rtf_page=rtf.RTFPage(orientation="landscape", width=11.69, height=8.27),
    )
    assert_parity(r_snapshot, document, "page_setup_of_each_page")


def test_cell_positions(r_snapshot):
    """The positions are rounded in the same way for a width with a part of a twip."""
    # ```{r, cell_positions}
    # library(r2rtf)
    # data.frame(a = "1", b = "2", c = "3") |>
    #   rtf_page(orientation = "landscape", width = 11.69, height = 8.27) |>
    #   rtf_body() |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    df = pl.DataFrame({"a": ["1"], "b": ["2"], "c": ["3"]})
    document = rtf.RTFDocument(
        df=df,
        rtf_page=rtf.RTFPage(orientation="landscape", width=11.69, height=8.27),
    )
    assert_parity(r_snapshot, document, "cell_positions")

    # ```{r, cell_positions_and_height}
    # library(r2rtf)
    # data.frame(a = "1", b = "2", c = "3") |>
    #   rtf_page(col_width = 6.26) |>
    #   rtf_colheader("A | B", col_rel_width = c(1, 1)) |>
    #   rtf_colheader("A | B | C", col_rel_width = c(3.1, 1, 1)) |>
    #   rtf_body(col_rel_width = c(3, 1, 1), cell_height = 0.152) |>
    #   rtf_footnote("Footnote") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=df,
        rtf_page=rtf.RTFPage(col_width=6.26),
        rtf_column_header=[
            rtf.RTFColumnHeader(text="A | B", col_rel_width=[1, 1]),
            rtf.RTFColumnHeader(text="A | B | C", col_rel_width=[3.1, 1, 1]),
        ],
        rtf_body=rtf.RTFBody(col_rel_width=[3, 1, 1], cell_height=0.152),
        rtf_footnote=rtf.RTFFootnote(text="Footnote"),
    )
    assert_parity(r_snapshot, document, "cell_positions_and_height")


def test_first_and_last_row_borders(r_snapshot):
    # ```{r, first_and_last_row_borders}
    # library(r2rtf)
    # data.frame(a = c("1", "2"), b = c("x", "y")) |>
    #   rtf_body(
    #     border_top = "dot", border_bottom = "dot",
    #     border_first = c("", "dash"), border_last = c("", "dash")
    #   ) |>
    #   rtf_footnote("Footnote") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1", "2"], "b": ["x", "y"]}),
        rtf_body=rtf.RTFBody(
            border_top="dot",
            border_bottom="dot",
            border_first=["", "dash"],
            border_last=["", "dash"],
        ),
        rtf_footnote=rtf.RTFFootnote(text="Footnote"),
    )
    assert_parity(r_snapshot, document, "first_and_last_row_borders")


def test_component_locations(r_snapshot):
    # ```{r, component_locations}
    # library(r2rtf)
    # data.frame(x = 1:9) |>
    #   rtf_page(nrow = 6) |>
    #   rtf_title("Title") |>
    #   rtf_body() |>
    #   rtf_footnote("Footnote") |>
    #   rtf_source("Source") |>
    #   rtf_encode(
    #     page_title = "first",
    #     page_footnote = "last",
    #     page_source = "all"
    #   ) |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"x": range(1, 10)}),
        rtf_page=rtf.RTFPage(
            nrow=6, page_title="first", page_footnote="last", page_source="all"
        ),
        rtf_title=rtf.RTFTitle(text="Title"),
        rtf_footnote=rtf.RTFFootnote(text="Footnote"),
        rtf_source=rtf.RTFSource(text="Source"),
    )
    assert_parity(r_snapshot, document, "component_locations")


def test_group_by_on_several_pages(r_snapshot):
    # ```{r, group_by_on_several_pages}
    # library(r2rtf)
    # data.frame(g = c("A", "A", "A", "B", "B"), h = c(1, 1, 1, 1, 2), x = 1:5) |>
    #   rtf_page(nrow = 3) |>
    #   rtf_body(group_by = c("g", "h")) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"g": list("AAABB"), "h": [1, 1, 1, 1, 2], "x": range(1, 6)}),
        rtf_page=rtf.RTFPage(nrow=3),
        rtf_body=rtf.RTFBody(group_by=["g", "h"]),
    )
    assert_parity(r_snapshot, document, "group_by_on_several_pages")


def test_colors_and_formats(r_snapshot):
    # ```{r, colors_and_formats}
    # library(r2rtf)
    # data.frame(a = c("1", "2"), b = c("x", "y")) |>
    #   rtf_title("Title", text_color = "red") |>
    #   rtf_colheader("A | B", text_background_color = "gray90", text_format = "i") |>
    #   rtf_body(
    #     text_color = c("blue", "black"),
    #     text_background_color = matrix(c("white", "yellow", "white", "white"), 2),
    #     text_format = c("b", "_^"),
    #     text_font = c(1, 9),
    #     text_justification = c("l", "r")
    #   ) |>
    #   rtf_footnote("Footnote", text_color = "darkgreen", border_color_left = "red") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1", "2"], "b": ["x", "y"]}),
        rtf_page=rtf.RTFPage(use_color=True),
        rtf_title=rtf.RTFTitle(text="Title", text_color="red"),
        rtf_column_header=rtf.RTFColumnHeader(
            text=["A", "B"], text_background_color="gray90", text_format="i"
        ),
        rtf_body=rtf.RTFBody(
            text_color=[["blue", "black"]],
            text_background_color=[["white", "white"], ["yellow", "white"]],
            text_format=[["b", "_^"]],
            text_font=[[1, 9]],
            text_justification=[["l", "r"]],
        ),
        rtf_footnote=rtf.RTFFootnote(
            text="Footnote", text_color="darkgreen", border_color_left="red"
        ),
    )
    assert_parity(r_snapshot, document, "colors_and_formats")


def test_black_text(r_snapshot):
    # ```{r, black_text}
    # library(r2rtf)
    # data.frame(a = c("1", "2"), b = c("x", "y")) |>
    #   rtf_title("Title", text_color = "black") |>
    #   rtf_colheader("A | B", text_background_color = "gray90") |>
    #   rtf_body(
    #     text_color = c("", "black", "red", ""),
    #     text_background_color = matrix(c("black", "navy", "", ""), 2),
    #     border_color_left = "black"
    #   ) |>
    #   rtf_footnote("Footnote", text_color = "white", text_background_color = "red") |>
    #   rtf_source("Source", text_background_color = "yellow") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1", "2"], "b": ["x", "y"]}),
        rtf_title=rtf.RTFTitle(text="Title", text_color="black"),
        rtf_column_header=rtf.RTFColumnHeader(
            text=["A", "B"], text_background_color="gray90"
        ),
        rtf_body=rtf.RTFBody(
            text_color=[["", "black"], ["red", ""]],
            text_background_color=[["black", ""], ["navy", ""]],
            border_color_left="black",
        ),
        rtf_footnote=rtf.RTFFootnote(
            text="Footnote", text_color="white", text_background_color="red"
        ),
        rtf_source=rtf.RTFSource(text="Source", text_background_color="yellow"),
    )
    assert_parity(r_snapshot, document, "black_text", resolve=True)


def test_color_control_words_in_text(r_snapshot):
    # ```{r, color_control_words_in_text}
    # library(r2rtf)
    # data.frame(
    #   a = "{\\cf552 High}", b = "{\\highlight7 Low}", c = "Use \\\\f10 and \\\\cf552"
    # ) |>
    #   rtf_body(text_color = c("blue", "black", "")) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    texts = ["{\\cf552 High}", "{\\highlight7 Low}", "Use \\\\f10 and \\\\cf552"]
    document = rtf.RTFDocument(
        df=pl.DataFrame([texts], schema=["a", "b", "c"], orient="row"),
        rtf_body=rtf.RTFBody(text_color=[["blue", "black", ""]]),
    )
    assert_parity(r_snapshot, document, "color_control_words_in_text")


def test_displayed_control_words(r_snapshot):
    # ```{r, displayed_control_words}
    # library(r2rtf)
    # text <- c("Use \\\\f10 and \\\\cf552", "{\\cf0 a}", "Use \\cf<red> for red")
    # data.frame(a = text) |>
    #   rtf_body() |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    texts = ["Use \\\\f10 and \\\\cf552", "{\\cf0 a}", "Use \\cf<red> for red"]
    document = rtf.RTFDocument(df=pl.DataFrame({"a": texts}))
    assert "colortbl" not in document.rtf_encode()
    assert_parity(r_snapshot, document, "displayed_control_words")


def test_black_background_of_rich_text(r_snapshot):
    # ```{r, black_background_of_rich_text}
    # library(r2rtf)
    # theme <- list(.k = list(color = "white", background_color = "black"))
    # data.frame(a = rtf_rich_text("a {.k b}", theme = theme)) |>
    #   rtf_page(use_color = TRUE) |>
    #   rtf_body() |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    theme = {".k": {"color": "white", "background_color": "black"}}
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": [rtf.rich_text("a {.k b}", theme=theme)]}),
        rtf_page=rtf.RTFPage(use_color=True),
    )
    assert_parity(r_snapshot, document, "black_background_of_rich_text")


def test_footnote_lines_with_braces_and_backslash(r_snapshot):
    # ```{r, footnote_lines_with_braces_and_backslash}
    # library(r2rtf)
    # data.frame(a = "v") |>
    #   rtf_body() |>
    #   rtf_footnote(c(
    #     "Program: C:\\study\\prog\\", "{N} = subjects", "x^2", "a\\_b \\^ c"
    #   )) |>
    #   rtf_source(
    #     c("First line", "{N} = n", "a\\_b \\^ c"),
    #     as_table = TRUE, text_convert = FALSE
    #   ) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["v"]}),
        rtf_footnote=rtf.RTFFootnote(
            text=[
                "Program: C:\\study\\prog\\",
                "{N} = subjects",
                "x^2",
                "a\\_b \\^ c",
            ]
        ),
        rtf_source=rtf.RTFSource(
            text=["First line", "{N} = n", "a\\_b \\^ c"],
            as_table=True,
            text_convert=False,
        ),
    )
    assert_parity(r_snapshot, document, "footnote_lines_with_braces_and_backslash")


def test_footnote_lines_with_formats(r_snapshot):
    # ```{r, footnote_lines_with_formats}
    # library(r2rtf)
    # text <- c(
    #   "BSA (m^2)", "\u2265 {^a} text", "H_0: x", "\\b bold", "\\b a\\b0  b",
    #   "\\fs12 a", "CI: y", "\\i a", "b^2", "c\\i0  d"
    # )
    # data.frame(a = "v") |>
    #   rtf_body() |>
    #   rtf_footnote(text) |>
    #   rtf_source(text, as_table = TRUE, text_format = "bi", text_font = 4) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    text = [
        "BSA (m^2)",
        "\u2265 {^a} text",
        "H_0: x",
        "\\b bold",
        "\\b a\\b0  b",
        "\\fs12 a",
        "CI: y",
        "\\i a",
        "b^2",
        "c\\i0  d",
    ]
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["v"]}),
        rtf_footnote=rtf.RTFFootnote(text=text),
        rtf_source=rtf.RTFSource(
            text=text, as_table=True, text_format="bi", text_font=4
        ),
    )
    assert_parity(r_snapshot, document, "footnote_lines_with_formats")


def test_spaces_of_header_cells(r_snapshot):
    # ```{r, spaces_of_header_cells}
    # library(r2rtf)
    # data.frame(` n ` = "v", b = "x", check.names = FALSE) |>
    #   rtf_colheader("Parameter | \u00a0\u00a0n (%)") |>
    #   rtf_colheader(" A |\tB\u2003") |>
    #   rtf_body() |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({" n ": ["v"], "b": ["x"]}),
        rtf_column_header=[
            rtf.RTFColumnHeader(text="Parameter | \u00a0\u00a0n (%)"),
            rtf.RTFColumnHeader(text=" A |\tB\u2003"),
        ],
    )
    assert_parity(r_snapshot, document, "spaces_of_header_cells")


def test_spaces_of_column_names(r_snapshot):
    # ```{r, spaces_of_column_names}
    # library(r2rtf)
    # setNames(data.frame(a = "v", b = "x"), c("\u00a0n ", " ")) |>
    #   rtf_body() |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(df=pl.DataFrame({"\u00a0n ": ["v"], " ": ["x"]}))
    assert_parity(r_snapshot, document, "spaces_of_column_names")


def test_columns_without_names(r_snapshot):
    # ```{r, columns_without_names}
    # library(r2rtf)
    # setNames(data.frame(g = c("A", "B"), x = c("v", "w")), c("g", "")) |>
    #   rtf_body(page_by = "g") |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"g": ["A", "B"], "": ["v", "w"]}),
        rtf_body=rtf.RTFBody(page_by=["g"]),
    )
    assert_parity(r_snapshot, document, "columns_without_names")


def test_justified_lines(r_snapshot):
    # ```{r, justified_lines}
    # library(r2rtf)
    # data.frame(a = "x") |>
    #   rtf_title(c("Line 1", "Line 2"), text_justification = c("d", "j")) |>
    #   rtf_body() |>
    #   rtf_footnote(c("a", "b"), text_justification = c("j", "d"), as_table = FALSE) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["x"]}),
        rtf_title=rtf.RTFTitle(
            text=["Line 1", "Line 2"], text_justification=["d", "j"]
        ),
        rtf_footnote=rtf.RTFFootnote(
            text=["a", "b"], text_justification=["j", "d"], as_table=False
        ),
    )
    assert_parity(r_snapshot, document, "justified_lines")


def test_simsun(r_snapshot):
    # ```{r, simsun}
    # library(r2rtf)
    # data.frame(x = c("a", "b"), y = 1:2) |>
    #   rtf_title("Title") |>
    #   rtf_body(text_font = c(11, 1)) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"x": ["a", "b"], "y": [1, 2]}),
        rtf_title=rtf.RTFTitle(text="Title"),
        rtf_body=rtf.RTFBody(text_font=[[11, 1]]),
    )
    assert_parity(r_snapshot, document, "simsun")


def test_simsun_in_rich_text():
    text = rtf.rich_text("{.cn a}", theme={".cn": {"font": 11}})
    document = rtf.RTFDocument(df=pl.DataFrame({"x": ["a"]}), rtf_title={"text": text})
    assert "{\\f10\\fnil\\fcharset134\\fprq2 SimSun;}" in document.rtf_encode()


def test_page_header_on_several_pages(r_snapshot):
    # ```{r, page_header_on_several_pages}
    # library(r2rtf)
    # data.frame(a = as.character(1:11)) |>
    #   rtf_page(nrow = 5) |>
    #   rtf_page_header() |>
    #   rtf_page_footer("Footer") |>
    #   rtf_body() |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": [str(number) for number in range(1, 12)]}),
        rtf_page=rtf.RTFPage(nrow=5),
        rtf_page_header=rtf.RTFPageHeader(),
        rtf_page_footer=rtf.RTFPageFooter(text="Footer"),
    )
    assert_parity(r_snapshot, document, "page_header_on_several_pages")


def test_page_numbers_in_page_header(r_snapshot):
    # ```{r, page_numbers_in_page_header}
    # library(r2rtf)
    # data.frame(a = as.character(1:11)) |>
    #   rtf_page(nrow = 5) |>
    #   rtf_page_header("Page \\pagenumber_hardcoding of \\totalpage") |>
    #   rtf_page_footer("Page \\pagenumber_hardcoding") |>
    #   rtf_body() |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": [str(number) for number in range(1, 12)]}),
        rtf_page=rtf.RTFPage(nrow=5),
        rtf_page_header=rtf.RTFPageHeader(
            text="Page \\pagenumber_hardcoding of \\totalpage"
        ),
        rtf_page_footer=rtf.RTFPageFooter(text="Page \\pagenumber_hardcoding"),
    )
    assert_parity(r_snapshot, document, "page_numbers_in_page_header")


def test_text_hyphenation(r_snapshot):
    # ```{r, text_hyphenation}
    # library(r2rtf)
    # data.frame(a = c("1", "2"), b = c("x", "y")) |>
    #   rtf_page_header("Header", text_hyphenation = TRUE) |>
    #   rtf_page_footer("Footer", text_hyphenation = FALSE) |>
    #   rtf_title("Title", text_hyphenation = FALSE) |>
    #   rtf_subline("Subline", text_hyphenation = FALSE) |>
    #   rtf_colheader("A | B", text_hyphenation = FALSE) |>
    #   rtf_body(text_hyphenation = c(TRUE, FALSE)) |>
    #   rtf_footnote(c("Footnote 1", "Footnote 2"), text_hyphenation = TRUE) |>
    #   rtf_source("Source", text_hyphenation = FALSE) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1", "2"], "b": ["x", "y"]}),
        rtf_page_header=rtf.RTFPageHeader(text="Header", text_hyphenation=True),
        rtf_page_footer=rtf.RTFPageFooter(text="Footer", text_hyphenation=False),
        rtf_title=rtf.RTFTitle(text="Title", text_hyphenation=False),
        rtf_subline=rtf.RTFSubline(text="Subline", text_hyphenation=False),
        rtf_column_header=rtf.RTFColumnHeader(text="A | B", text_hyphenation=False),
        rtf_body=rtf.RTFBody(text_hyphenation=[True, False]),
        rtf_footnote=rtf.RTFFootnote(
            text=["Footnote 1", "Footnote 2"], text_hyphenation=True
        ),
        rtf_source=rtf.RTFSource(text="Source", text_hyphenation=False),
    )
    assert_parity(r_snapshot, document, "text_hyphenation")


def test_border_types(r_snapshot):
    # ```{r, border_types}
    # library(r2rtf)
    # types <- c(
    #   "thick", "triple", "wavy", "double-wavy", "striped", "embossed", "engraved",
    #   "frame", "dash", "dot", "dot dash", "dot dot", "small dash", "double", ""
    # )
    # data.frame(a = types, b = "x") |>
    #   rtf_page(border_first = "thick", border_last = "wavy") |>
    #   rtf_body(
    #     border_left = matrix(rep(types, 2), ncol = 2),
    #     border_bottom = matrix(rep(types, 2), ncol = 2),
    #     border_color_bottom = c("", "red")
    #   ) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    types = (
        "thick",
        "triple",
        "wavy",
        "double-wavy",
        "striped",
        "embossed",
        "engraved",
        "frame",
        "dash",
        "dot",
        "dot dash",
        "dot dot",
        "small dash",
        "double",
        "",
    )
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": types, "b": ["x"] * len(types)}),
        rtf_page=rtf.RTFPage(border_first="thick", border_last="wavy"),
        rtf_body=rtf.RTFBody(
            border_left=types,
            border_bottom=types,
            border_color_bottom=["", "red"],
        ),
    )
    assert_parity(r_snapshot, document, "border_types", resolve=True)


def test_empty_colors(r_snapshot):
    # ```{r, empty_colors}
    # library(r2rtf)
    # data.frame(a = c("1", "2"), b = c("x", "y")) |>
    #   rtf_body(
    #     text_color = matrix(c("", "red", "blue", ""), ncol = 2),
    #     text_background_color = c("", "yellow")
    #   ) |>
    #   rtf_encode() |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["1", "2"], "b": ["x", "y"]}),
        rtf_body=rtf.RTFBody(
            text_color=[["", "blue"], ["red", ""]],
            text_background_color=["", "yellow"],
        ),
    )
    assert_parity(r_snapshot, document, "empty_colors", resolve=True)
