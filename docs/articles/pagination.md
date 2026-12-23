# Pagination

rtflite divides long tables into pages. Each page has its own title, column header, and borders, so a page looks the same in all word processors. The page breaks are the same as in r2rtf.

## How pages are filled

`RTFPage(nrow=...)` is the number of lines on a page. The default is 40 lines for portrait and 24 lines for landscape pages. These lines are counted:

- The title and subline.
- The column headers.
- The labels of `page_by` groups, including labels that are repeated at the top of a page. Each label is one line.
- The rows of the table.
- The footnote and source. They are counted on each page with `page_footnote="all"` or `page_source="all"`. Otherwise, rows are moved from the last page to a new page if there is not enough space below the table.

A row with long text has several lines. rtflite estimates the number of lines from the width of the text with the font, font size, and indentation of each cell. `RTFBody(cell_nrow=...)` sets the minimum number of lines of the rows.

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

    The number of lines is an estimate, because word processors have their own rules for line breaks. A page with rows that have several lines can have a few more lines than `nrow`. Use a smaller `nrow` if a word processor starts a new page before the end of a page.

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

The tables of a document with a list of data frames are below each other. A table starts on the page where the table before it ends, unless it has `subline_by` or `new_page=True`. If a table continues on the next page, its column header is repeated. Use `rtf_column_header=[[header], [None]]` for a second table without a column header.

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
