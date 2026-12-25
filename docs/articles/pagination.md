# Pagination

rtflite divides long tables into pages. Each page has its own title, column header, and borders, so a page looks the same in all word processors. The page breaks are the same as in r2rtf.

## How pages are filled

`RTFPage(nrow=...)` is the number of lines on a page. The default is 40 lines for portrait and 24 lines for landscape pages. A row that does not fit in the lines that are left is on the next page. These lines are counted:

- The title, subline, footnote, and source, on the pages where they are displayed.
- The column headers.
- The labels of `subline_by` groups. All pages have the same space for them, which is the space for the longest labels.
- The labels of `page_by` groups. On each page, one line for each `page_by` column is reserved for labels that are repeated at the top of the page. A label is always on the page of the row below it.
- The rows of the table.

If the last page has no space for the footnote or source, up to three rows are moved to a new page. An `nrow` without space for one row is an error.

All text can have several lines, because it has line breaks or because it is long. rtflite estimates the number of lines from the width of the text with the font, font size, format, and indentation, also of parts formatted with `rich_text()`, and from the width of the cell without `cell_height`, the space between the text of neighboring cells. A line ends at a space, and a word that is wider than its cell, such as an identifier, is divided. Use `cell_nrow` of `RTFBody`, `RTFColumnHeader`, `RTFFootnote`, or `RTFSource` to define the number of lines if the estimate is wrong. A line with `text_space=2` counts as two lines. The space of `text_space_before` and `text_space_after` is not counted, so also use `cell_nrow` if it is much larger than the default.

The width is measured with fonts that are included in rtflite and have the same metrics as the fonts of the document. Bold and italic text in Calibri, Georgia, and Cambria is measured like regular text. The fonts do not have all characters. Wide characters, such as Chinese, Japanese, and Korean ones, full-width forms, and emoji, are as wide as the font size, and half-width forms have half of this width. Other characters that the font does not have, such as some mathematical symbols, have the width of the letter n. A line of text can break before and after East Asian characters. The real width depends on the font that a program uses for these characters.

```python
import polars as pl

import rtflite as rtf

df = pl.DataFrame({"col1": range(100), "col2": range(100, 200)})

doc = rtf.RTFDocument(
    df=df,
    rtf_column_header=rtf.RTFColumnHeader(text=["Column 1", "Column 2"]),
)

doc.write_rtf("table.rtf")  # 3 pages: 39 rows, 39 rows, and 22 rows
```

!!! note

    The number of lines is an estimate, because word processors have their own rules for line breaks. Use a smaller `nrow` if a word processor starts a new page before the end of a page.

## Define the rows of each page

Use `rows_per_page` if the page breaks should not depend on the number of lines. The last value is used for all other pages:

```python
doc = rtf.RTFDocument(
    df=df,
    rtf_body=rtf.RTFBody(rows_per_page=[30, 35]),
)

doc.write_rtf("rows-per-page.rtf")  # 3 pages: 30 rows, 35 rows, and 35 rows
```

Labels of groups are not counted. A page also ends at the end of a `subline_by` group, and of a `page_by` group with `new_page=True`. There is a warning if a page has more lines than `nrow`. In a list of data frames, the argument can only be used if one table is displayed. Tables without rows and column header are not displayed.

## Groups

| Argument of `RTFBody` | Effect |
|---|---|
| `page_by` | Columns with the labels of groups. The labels are rows above each group, and the columns are not displayed in the table. A value of `"-----"` is a group without a label. |
| `new_page=True` | Each `page_by` group starts on a new page. |
| `pageby_header=False` | The labels are not repeated if a group continues on the next page. |
| `pageby_row="first_row"` | The first row of each group is its label. The values of the `page_by` columns are not displayed. |
| `subline_by` | Columns with labels that are displayed as text above the table. Each group starts on a new page. |
| `group_by` | Columns with values that are displayed only in the first row of each group and of each page. |

The columns are a hierarchy in the order `subline_by`, `page_by`, and `group_by`. For example, a value of a `group_by` column is displayed again if a new `page_by` group starts. The rows of each group must be together in the data, so sort the data by these columns first.

## Several tables

The tables of a document with a list of data frames are below each other. A table starts on the page where the table before it ends, unless it has `subline_by` or `new_page=True`. If a table continues on the next page, its column header is repeated. The title, subline, footnote, and source belong to the document, so a page has each of them at most once. By default, the column header of each table has the names of its columns. Use `rtf_column_header=[[header1], [header2]]` for other headers, and `[[header], [None]]` for a second table without a column header. A header that is not in a nested list belongs to the first table, and the others have none.

## Borders

The borders at the start and end of a table have three levels:

| Argument | Position | Default |
|---|---|---|
| `RTFPage(border_first=..., border_last=...)` | The first and last row of the document | `"double"` |
| `RTFBody(border_first=..., border_last=...)` | The first and last row of each page | `"single"` |
| `RTFBody(border_top=..., border_bottom=..., border_left=..., border_right=...)` | Each cell | `border_left` and `border_right` are `"single"` |

## Titles, footnotes, and sources

`page_title`, `page_footnote`, and `page_source` of `RTFPage` can be `"all"`, `"first"`, or `"last"`. By default, the title is on all pages, and the footnote and source are on the last page.

```python
doc = rtf.RTFDocument(
    df=df,
    rtf_page=rtf.RTFPage(orientation="landscape", nrow=20, page_footnote="all"),
    rtf_title=rtf.RTFTitle(text="Title on all pages"),
    rtf_footnote=rtf.RTFFootnote(text="Footnote on all pages"),
    rtf_source=rtf.RTFSource(text="Source on the last page"),
)
```
