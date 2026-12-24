# Coming from r2rtf

rtflite is a Python port of the R package [r2rtf](https://merck.github.io/r2rtf/). The same table has the same RTF output in both packages, except for the differences on this page. The page describes the development version of r2rtf ([1.3.1.9000](https://github.com/elong0527/r2rtf)).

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
        text_justification=[["l", "c", "c"]],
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

A list with one value for each column is a vector in r2rtf, and a list in a list in rtflite. Column headers have the widths of the table body if they have the same number of columns.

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
| `utf8Tortf()` | Not needed, because all text is converted |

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

`RTFBody(last_row=...)` has no effect in both packages.

## Arguments of rtflite only

| r2rtf function | Argument in rtflite | Description |
|---|---|---|
| `rtf_page()` | `page_title`, `page_footnote`, `page_source` | Arguments of `rtf_encode()` in r2rtf |
| `rtf_page_header()`, `rtf_page_footer()` | `text_hyphenation`, `text_indent_reference` | The same as for `RTFTitle` |
| `rtf_body()`, `rtf_footnote()`, `rtf_source()` | `text_hyphenation` | The same as for `RTFTitle` |
| `rtf_figure()` | `figures` | The files of the figures, which are the first argument of `rtf_figure()` |
| `rtf_figure()` | `fig_align` | Alignment of the figures |
| `write_docx()`, `write_html()`, `write_pdf()` | `converter` | A `LibreOfficeConverter`, for example with the path of LibreOffice |

`concatenate_docx()` also has no function in r2rtf.

## Option values

These values are accepted by one of the packages only:

| Argument | rtflite only | r2rtf only |
|---|---|---|
| `text_justification` | `""`, for no code in the RTF file | - |
| `border_top` and other borders | `"thick"`, `"triple"`, `"wavy"`, `"double-wavy"`, `"striped"`, `"embossed"`, `"engraved"`, `"frame"` | - |
| `cell_justification`, `cell_vertical_justification` | `""`, for no code in the RTF file | - |
| `text_color`, `text_background_color`, `border_color_top`, and other border colors | `""`, for no color | - |
| `text_indent_reference` | `"page"`, the earlier name of the option for the page margin | - |

## Output

These differences are intended:

- **Values that are not text.** Logical values are `True` and `False`, not `TRUE` and `FALSE`. Large numbers are `100000`, not `1e+05`. See [Text formatting](format-text.md#numbers-dates-and-missing-values).
- **Colors.** The color table has only the colors of the document. Use `RTFPage(use_color=True)` for all colors of r2rtf.
- **Page breaks.** Empty lines of titles and footnotes are counted, and a `page_by` group with the label `"-----"` uses no line. `cell_nrow` can be used with `page_by` and `subline_by`, and for column headers, footnotes, and sources. If a document has one page, titles that are only on the first page and footnotes that are only on the last page are both counted. See [Pagination](pagination.md). The measured width of a text can also be slightly different, so a page break can move if a text almost fills a line. r2rtf measures text with font sizes in whole points, for example 8 instead of 7.5, and measures bold and italic text with the bold and italic font.
- **Empty column header.** `RTFColumnHeader(text="")` displays no header. `rtf_colheader("")` displays the names of the columns, and `rtf_body(as_colheader = FALSE)` displays no header.
- **Line spacing.** `text_space` can have a value for each column or line of text. `rtf_body()` and `rtf_colheader()` accept a single value, and the other functions use only the first value, except for `rtf_page_header()` and `rtf_page_footer()`.
- **Closing border.** If `page_footnote="first"` and the footnote is a table, the table still has its closing border on the last page.
- **Several tables.** The titles, sublines, footnotes, and sources are on the pages that `RTFPage` defines. r2rtf displays the title and subline of each table above this table, and only on its pages.
- **Rows as labels.** With `pageby_row="first_row"` and several `page_by` columns, a row that is the label of several groups is displayed once. r2rtf displays it for each column.
- **Assembled files.** Each file keeps its page size, orientation, margins, page header, page footer, and colors. See [Assemble](assemble.md).
- **Errors.** Arguments that do not exist, missing columns, and values that are not valid are errors.

The tests of rtflite compare the output with r2rtf. The file [`known_differences.py`](https://github.com/pharmaverse/rtflite/blob/main/tests/known_differences.py) has the exact differences for these tests.
