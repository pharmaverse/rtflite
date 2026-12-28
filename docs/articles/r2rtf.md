# Coming from r2rtf

rtflite is a Python port of the R package [r2rtf](https://merck.github.io/r2rtf/). The same table has the same RTF output in both packages, except for the differences on this page. The page describes the development version of r2rtf in [elong0527/r2rtf](https://github.com/elong0527/r2rtf). Released versions of r2rtf have more differences.

In r2rtf, functions add attributes to a data frame. In rtflite, a document has a component for each of these functions:

```python
import polars as pl
import rtflite as rtf

document = rtf.RTFDocument(
    df=pl.DataFrame({"arm": ["Placebo", "Drug"], "n": [86, 84], "pct": [1.2, 3.6]}),
    rtf_title=rtf.RTFTitle(text=["Title", "Subtitle"]),
    rtf_column_header=rtf.RTFColumnHeader(text=["Arm", "n", "(%)"]),
    rtf_body=rtf.RTFBody(
        col_rel_width=[2, 1, 1],
        text_justification=["l", "c", "c"],
    ),
    rtf_footnote=rtf.RTFFootnote(text="Footnote"),
)
document.write_rtf("table.rtf")
```

This is the same table in r2rtf:

```r
library(r2rtf)

data.frame(arm = c("Placebo", "Drug"), n = c(86, 84), pct = c(1.2, 3.6)) |>
  rtf_title("Title", "Subtitle") |>
  rtf_colheader("Arm | n | (%)", col_rel_width = c(2, 1, 1)) |>
  rtf_body(
    col_rel_width = c(2, 1, 1),
    text_justification = c("l", "c", "c")
  ) |>
  rtf_footnote("Footnote") |>
  rtf_encode() |>
  write_rtf("table.rtf")
```

A vector with one value for each column is a list in rtflite. See [Values for columns, rows, and cells](#values-for-columns-rows-and-cells) for the other forms. Column headers have the widths of the table body if they have the same number of columns.

## Functions

| r2rtf | rtflite |
|---|---|
| `rtf_page()` | `RTFPage` |
| `rtf_page_header()` | `RTFPageHeader` |
| `rtf_page_footer()` | `RTFPageFooter` |
| `rtf_title()` | `RTFTitle` |
| `rtf_subline()` | `RTFSubline` |
| `rtf_colheader()` | `RTFColumnHeader` |
| `rtf_body()` | `RTFBody` |
| `rtf_footnote()` | `RTFFootnote` |
| `rtf_source()` | `RTFSource` |
| `rtf_figure()` | `RTFFigure` |
| `rtf_read_figure()` | `rtf_read_figure` |
| `rtf_read_png()` | `rtf_read_figure` |
| `rtf_rich_text()` | `rich_text` |
| `rtf_encode()` | `RTFDocument.rtf_encode` |
| `write_rtf()` | `RTFDocument.write_rtf` |
| `write_docx()` | `RTFDocument.write_docx` |
| `write_html()` | `RTFDocument.write_html` |
| `write_pdf()` | `RTFDocument.write_pdf` |
| `assemble_rtf()` | `assemble_rtf` |
| `assemble_docx()` | `assemble_docx` |
| `utf8_to_rtf()`, `utf8Tortf()` | Not needed, because all text is converted |

These functions and classes of rtflite have no function in r2rtf: `concatenate_docx`, `LibreOfficeConverter`, `get_string_width`, `PageBreakCalculator`, `RTFPagination`, `RTFEncodingEngine`, `TableAttributes`, and `RTFConstants`.

## Arguments

Arguments have the same name in both packages, except for:

| r2rtf function | Argument | rtflite |
|---|---|---|
| `rtf_page()` | `use_i18n` | Not needed, because the font table has SimSun (`text_font=11`) if the document uses it |
| `rtf_title()` | `title`, `subtitle` | `text`, a list with a value for each line |
| `rtf_colheader()` | `colheader` | `text`, a list with a value for each column |
| `rtf_footnote()` | `footnote` | `text` |
| `rtf_source()` | `source` | `text` |
| `rtf_figure()` | `fig_format` | Not needed, because the format depends on the name of the file |
| `rtf_read_figure()` | `file` | `file_paths` |
| `rtf_read_png()` | `file` | `file_paths` |
| `rtf_encode()` | `page_title`, `page_footnote`, `page_source` | Arguments of `RTFPage` |
| `rtf_encode()` | `doc_type`, `verbose` | Not needed |
| `write_rtf()` | `rtf`, `file` | `file_path` |
| `write_docx()` | `rtf`, `file` | `file_path` |
| `write_html()` | `rtf`, `file` | `file_path` |
| `write_pdf()` | `rtf`, `file` | `file_path` |
| `assemble_rtf()` | `input`, `output` | `input_files`, `output_file` |
| `assemble_rtf()` | `landscape` | Not needed, because each file keeps its orientation |
| `assemble_docx()` | `input`, `output` | `input_files`, `output_file` |

`last_row` of `RTFBody` and `rtf_body()` has no effect. r2rtf also has a warning if it is set.

## Arguments of rtflite only

| r2rtf function | Argument in rtflite | Description |
|---|---|---|
| `rtf_page()` | `page_title`, `page_footnote`, `page_source` | Arguments of `rtf_encode()` in r2rtf |
| `rtf_figure()` | `figures` | The paths of the figures. The first argument of `rtf_figure()` is the result of `rtf_read_figure()` |
| `write_docx()`, `write_html()`, `write_pdf()` | `converter` | A `LibreOfficeConverter` with the path of LibreOffice, which is `options(r2rtf.libreoffice = "/path/to/soffice")` in r2rtf, and with a time limit |

## Option values

These values are accepted by one of the packages only:

| Argument | rtflite only | r2rtf only |
|---|---|---|
| `text_justification` | `""`, for no code in the RTF file | - |
| `cell_justification`, `cell_vertical_justification` | `""`, for no code in the RTF file | - |
| `text_indent_reference` | `"page"`, the earlier name of the option for the page margin | - |

Numbers have the same meaning, with these differences:

- **Whole numbers.** Spaces, indentations, `border_width`, and `nrow` are whole numbers. r2rtf accepts other numbers, and rtflite has an error.
- **Values for each column.** With `page_by` or `subline_by`, a list can have a value for each column of the data, or for each column that is displayed. In `rtf_body()`, only `col_rel_width` can have a value for each displayed column, and a column header with text has one value for each of its cells.
- **Values that are not set.** `None` is the default value of every argument. In r2rtf, `NULL` is an error for some arguments, such as `as_table`, and the first and last row of the table keep their own border if `border_first` and `border_last` of `rtf_page()` are `NULL`. For some arguments, such as the justification of a title or the type of a border, `NULL` removes the RTF code: `rtf_title("Title", text_justification = NULL)` is left-aligned, and `RTFTitle(text="Title", text_justification=None)` is centered. Use `""` for no border in both packages.
- **Arguments without a value.** `RTFPageFooter()` and `RTFSubline()` display nothing. The argument `text` of `rtf_page_footer()` and `rtf_subline()` has no default value.
- **Text below figures.** `as_table=True` is an error for the footnote and source of a figure. In r2rtf, it has no effect for the footnote, and the source is a row of a table.

## Values for columns, rows, and cells

A value for the whole table is the same in both packages. Other values have these forms, here for a table with two columns and two rows:

| Values | r2rtf | rtflite |
|---|---|---|
| One for each column | A vector: `c("b", "i")` | A list: `["b", "i"]` |
| One for each row | - | A tuple: `("b", "i")` |
| One for each cell | A matrix, or a vector with the values row by row: `c("b", "i", "", "b")` | A list with a list for each row: `[["b", "i"], ["", "b"]]` |

Some arguments have other forms:

- **`cell_height`, `cell_justification`.** All cells of a row have the same value. Values for each row are a vector in r2rtf, and a tuple in rtflite. A list for each row is also possible in rtflite, if its values are the same.
- **`cell_nrow`.** Values for each row of the table body are a vector in r2rtf, and a tuple in rtflite. In rtflite, a cell can have its own value, and the row has the largest value of its cells. The lines of a footnote or source can also have their own values.
- **`text_space`.** `rtf_body()` and `rtf_colheader()` accept a single value. rtflite accepts all forms of the table.

## Output

These differences are intended:

- **Values that are not text.** Logical values are `True` and `False`, not `TRUE` and `FALSE`. Numbers such as `100000` and `0.0001` are not `1e+05` and `1e-04`, and floating-point numbers with more than 18 digits always have an exponent. NaN is an empty cell, and infinite numbers are `inf`, not `NaN` and `Inf`. A duration is `1 day, 2:00:00`, not a number without its unit. See [Text formatting](format-text.md#numbers-dates-and-missing-values).
- **Colors.** The color table has only the colors of the document. Black is one of them, and r2rtf writes no color table if a document has only black. The table has all colors of r2rtf with `RTFPage(use_color=True)`, or if a text has the number of a color, such as `{\cf552 High}`.
- **Page breaks.** A page break can be at another row if a text almost fills its lines, because the measured width of some characters is different. rtflite measures characters such as typographic quotes, bullets, mathematical symbols, and Greek letters with the font, and r2rtf uses the width of the letter n. r2rtf also measures Calibri with the width of Times New Roman, and Georgia and Cambria with the width of Arial. See [Pagination](pagination.md).
- **Empty column header.** `RTFColumnHeader(text="")` and `RTFColumnHeader(text=[])` display no header. `rtf_colheader("")` and `rtf_colheader(character(0))` display the names of the columns, and `rtf_body(as_colheader = FALSE)` displays no header. `RTFColumnHeader()` without `text` displays the names of the columns also if there are other headers. `rtf_colheader()` without text has no effect then.
- **Several tables.** A document has one title, subline, footnote, and source for all of its tables, and `RTFPage` defines the pages that display them. In r2rtf, each table can have a title and subline, and only `page_title = "all"`, `page_footnote = "last"`, and `page_source = "last"` are supported. r2rtf writes the page settings for each table of a page, and rtflite once for each page. The pages are the same.
- **Assembled files.** `assemble_rtf()` writes the page settings once for each file. r2rtf writes them for each page. The pages are the same. The page margins of a file from `assemble_docx()` are 1 inch, and 1.25 inches on the left and right. They are 2.5 cm in r2rtf. The Word fields of this file have the path `/a/b.rtf`, which is `\\a\\b.rtf` in r2rtf.
- **Output files.** `write_rtf()` needs the path of a file. In r2rtf, it can also be a connection, or `""` for the console.
- **HTML files.** `write_html()` only replaces the fields for page numbers before the conversion, like r2rtf. r2rtf also moves titles, footnotes, and page headers into the table, and removes the height of lines.
- **Conversion with LibreOffice.** A conversion stops after 120 seconds. Use `LibreOfficeConverter(timeout=None)` for no limit, as in r2rtf. If a computer has several versions, rtflite uses `soffice` or `libreoffice` before names with a version such as `libreoffice24.8`, and r2rtf after them. rtflite also checks the version of LibreOffice if you give its path.
- **Content of figures.** `RTFFigure` needs the paths of the files, and `rtf_figure()` the content of the files, which is the result of `rtf_read_figure()`.
- **Names of columns.** A data frame with two columns of the same name is an error, but r2rtf displays it. Use different names, and `RTFColumnHeader` for the displayed names.
- **Errors.** Arguments that do not exist, missing columns, and values that are not valid are errors. A document without a data frame or figure is an error too, and `rtf_encode(NULL)` writes an empty document with a warning.

The tests of rtflite compare the output with r2rtf. The file [`known_differences.py`](https://github.com/pharmaverse/rtflite/blob/main/tests/known_differences.py) has the exact differences for these tests.
