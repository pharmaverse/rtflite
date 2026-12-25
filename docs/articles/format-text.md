# Text format

```python exec="on" session="default"
from rtflite import LibreOfficeConverter

converter = LibreOfficeConverter()
```

This article demonstrates advanced text formatting capabilities in rtflite:
fonts, colors, alignment, indentation, special characters, and
common patterns for clinical documentation.

## Overview

Advanced text formatting is essential for creating production-ready
clinical documents that meet regulatory standards.

Key formatting features include:

- Text format styles (bold, italic, underline, superscript, subscript)
- Font sizes and alignment options (left, center, right, justified)
- Text colors and background colors
- Indentation and spacing control
- Special symbols and mathematical notation
- Inline formatting combinations

## Imports

```python exec="on" source="above" session="default"
import polars as pl

import rtflite as rtf
```

## Text style

Demonstrate core text formatting options:

```python exec="on" source="above" session="default" result="text"
# Create formatting demonstration data
format_demo = [
    ["Normal", "", "Regular text", "Default body text"],
    ["Bold", "b", "Bold text", "Emphasis and headers"],
    ["Italic", "i", "Italic text", "Special terms, notes"],
    ["Bold Italic", "bi", "Bold italic text", "Maximum emphasis"],
    ["Underline", "u", "Underlined text", "Highlight important items"],
    ["Strikethrough", "s", "Crossed out", "Deprecated content"],
]

df_formats = pl.DataFrame(
    format_demo, schema=["format_type", "code", "example", "usage"], orient="row"
)
print(df_formats)
```

Every formatting argument of `RTFBody` accepts:

| Value | Example | Applies to |
|---|---|---|
| A single value | `"b"` | All cells |
| A list | `["b", "", "i"]` | One value for each column |
| A tuple | `("b", "", "i")` | One value for each row |
| A nested list or a data frame | `[["b", ""], ["", "i"]]` | One value for each cell |

Titles, sublines, footnotes, and sources accept a single value, or a list with
one value for each line of text. Column headers accept a single value, or a list
with one value for each header cell. If the number of values does not match,
`RTFDocument` raises an error with the name of the argument.

For example, use a tuple to format each row:

```python exec="on" source="above" session="default" workdir="docs/articles/rtf/"
# Apply text formatting by row
doc_formats = rtf.RTFDocument(
    df=df_formats,
    rtf_body=rtf.RTFBody(
        text_format=("", "b", "i", "bi", "u", "s"),
    ),
)

doc_formats.write_rtf("text-format-styles.rtf")
```

```python exec="on" session="default" workdir="docs/articles/rtf/"
converter.convert(
    "text-format-styles.rtf", output_dir="../pdf/", format="pdf", overwrite=True
)
```

<embed src="pdf/text-format-styles.pdf" style="width:100%; height:400px" type="application/pdf">

## Font size and alignment

Demonstrate font size variations and text alignment:

```python exec="on" source="above" session="default" result="text"
# Create font size and alignment data
font_align_demo = [
    ["Left", "12pt", "l"],
    ["Center", "14pt", "c"],
    ["Right", "10pt", "r"],
    ["Justified", "11pt", "j"],
]

df_font_align = pl.DataFrame(
    font_align_demo, schema=["alignment", "size", "text_justification"], orient="row"
)
print(df_font_align)
```

```python exec="on" source="above" session="default" workdir="docs/articles/rtf/"
# Apply font sizes and alignment
doc_font_align = rtf.RTFDocument(
    df=df_font_align,
    rtf_body=rtf.RTFBody(
        text_justification=("l", "c", "r", "j"),
        text_font_size=(12, 14, 10, 11),
    ),
)

doc_font_align.write_rtf("text-font-size-alignment.rtf")
```

```python exec="on" session="default" workdir="docs/articles/rtf/"
converter.convert(
    "text-font-size-alignment.rtf", output_dir="../pdf/", format="pdf", overwrite=True
)
```

<embed src="pdf/text-font-size-alignment.pdf" style="width:100%; height:400px" type="application/pdf">

## Text color

Demonstrate text and background color applications:

```python exec="on" source="above" session="default" result="text"
# Create color demonstration data
color_demo = [
    ["Normal", "Black text on white"],
    ["Warning", "Orange text for caution"],
    ["Error", "Red text for alerts"],
    ["Info", "Blue text for information"],
]

df_colors = pl.DataFrame(color_demo, schema=["status", "description"], orient="row")
print(df_colors)
```

```python exec="on" source="above" session="default" workdir="docs/articles/rtf/"
# Apply text colors
doc_colors = rtf.RTFDocument(
    df=df_colors,
    rtf_body=rtf.RTFBody(
        text_color=("black", "orange", "red", "blue"),
    ),
)

doc_colors.write_rtf("text-color.rtf")
```

```python exec="on" session="default" workdir="docs/articles/rtf/"
converter.convert("text-color.rtf", output_dir="../pdf/", format="pdf", overwrite=True)
```

<embed src="pdf/text-color.pdf" style="width:100%; height:400px" type="application/pdf">

## Rich text

The attributes above format a whole cell. To format part of a text value, use
`rich_text()` and wrap that part in `{.tag text}`. Two tags are available by
default: `.strong` (bold) and `.emph` (italic).

Use the `theme` argument to define tags with any combination of `font`,
`font_size`, `format`, `color`, and `background_color`. Properties a tag does not
set are inherited from the cell. Tags can be nested. If the text is a list or a
column of a data frame, the result is a list.

```python exec="on" source="above" session="default" workdir="docs/articles/rtf/"
theme = {
    ".alert": {"color": "red", "format": "b"},
    ".highlight": {"background_color": "yellow"},
}

df_rich = pl.DataFrame(
    {
        "treatment": ["Placebo", "Drug A", "Drug B"],
        "response": [
            rtf.rich_text("n=50 {.strong (75%)}"),
            rtf.rich_text("n=48 {.alert (92%)}{^a}", theme=theme),
            rtf.rich_text("n=49 {.highlight (80%, {.emph interim})}", theme=theme),
        ],
    }
)

doc_rich = rtf.RTFDocument(
    df=df_rich,
    rtf_footnote=rtf.RTFFootnote(
        text=rtf.rich_text("{^a} {.strong Note:} p-value {.emph <0.05}.")
    ),
)

doc_rich.write_rtf("text-rich-text.rtf")
```

```python exec="on" session="default" workdir="docs/articles/rtf/"
converter.convert(
    "text-rich-text.rtf", output_dir="../pdf/", format="pdf", overwrite=True
)
```

<embed src="pdf/text-rich-text.pdf" style="width:100%; height:400px" type="application/pdf">

!!! note
    Braces without a tag, such as `{^a}` or `\mathbb{R}`, are left unchanged.
    A tag that is not defined or has no text, and a single brace in a text with
    a tag, raise a `ValueError`. Write single braces as `\{` and `\}`. Do the same
    for braces directly after a tag, as in `{.emph \{1, 2\}}`. Without the
    backslashes, they are a part of the format, and are not displayed.

## Indentation

Show indentation options for hierarchical content (values are in twips):

```python exec="on" source="above" session="default" result="text"
# Create indentation demonstration data
indent_demo = [
    ["Main section", "No indent"],
    ["First level subsection", "300 twips indent"],
    ["Second level detail", "600 twips indent"],
    ["Third level item", "900 twips indent"],
]

df_indent = pl.DataFrame(indent_demo, schema=["level", "description"], orient="row")
print(df_indent)
```

```python exec="on" source="above" session="default" workdir="docs/articles/rtf/"
# Apply indentation levels
doc_indent = rtf.RTFDocument(
    df=df_indent,
    rtf_body=rtf.RTFBody(
        text_justification="l",
        text_indent_first=(0, 300, 600, 900),
    ),
)

doc_indent.write_rtf("text-indentation.rtf")
```

```python exec="on" session="default" workdir="docs/articles/rtf/"
converter.convert(
    "text-indentation.rtf", output_dir="../pdf/", format="pdf", overwrite=True
)
```

<embed src="pdf/text-indentation.pdf" style="width:100%; height:400px" type="application/pdf">

## Numbers, dates, and missing values

Values that are not text are converted with these rules:

| Value | Text in the table |
|---|---|
| Floating-point number | Up to 15 significant digits without zeros at the end, for example `3` for `3.0`, and `0.3` for `0.1 + 0.2`. Whole numbers with up to 18 digits have all digits, for example `100000`. Floating-point numbers with 32 bits have 7 significant digits, or up to 9 for whole numbers |
| Decimal number, such as `pl.Decimal` | All digits of the column, for example `0.00000000` |
| Date with a time | `2024-01-15 09:30:00`, or `2024-01-15` if the time is midnight. Parts of a second have no zeros at the end, for example `09:30:15.5`. The time is the one of the time zone of the column, without its name |
| Duration | The result of `str()`, for example `1 day, 2:00:00` |
| Missing value or NaN | An empty cell |
| Other values | The result of `str()`, for example `True` or `2024-01-15` |

Columns with other types are an error, because their values have no clear text. Examples are lists, structs, and binary data, periods and intervals of pandas, and columns of pandas that have both text and numbers. Convert them to text before you create the document, for example with `astype(str)` in pandas.

The numbers of a column can have different numbers of digits. Convert them to text before you create the document if they need the same number of digits:

```python
import polars as pl

df = pl.DataFrame({"mean": [3.0, 2.25, None]})
df = df.with_columns(
    pl.col("mean").map_elements("{:.2f}".format, return_dtype=pl.String)
)
# 3.00, 2.25, and an empty cell
```
