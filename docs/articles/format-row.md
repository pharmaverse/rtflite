# Row format

```python exec="on" session="default"
from rtflite import LibreOfficeConverter

converter = LibreOfficeConverter()
```

This article demonstrates row-level formatting in rtflite: borders,
cell alignment, column widths, and text formatting to create professional tables.

## Overview

Row-level formatting provides granular control over table appearance:

- Border styles (single, double, thick)
- Column width control with relative sizing

## Imports

```python exec="on" source="above" session="default"
import polars as pl

import rtflite as rtf
```

## Border styles

!!! warning "PDF conversion limitation"
    LibreOffice 24.2 does not display the border styles `"thick"`, `"triple"`,
    `"wavy"`, `"double-wavy"`, `"striped"`, and `"frame"`, so they are missing in
    converted PDF files. Review the `.rtf` file in the program that your readers use.

Demonstrate different border types:

```python exec="on" source="above" session="default" workdir="docs/articles/rtf/"
# Create border demonstration data from BORDER_CODES
border_data = [
    [border_type, f"Example of {border_type or 'no'} border"]
    for border_type in rtf.attributes.BORDER_CODES.keys()
]

df_borders = pl.DataFrame(
    border_data, schema=["border_type", "description"], orient="row"
)

# Apply different border styles to each row
doc_borders = rtf.RTFDocument(
    df=df_borders,
    rtf_body=rtf.RTFBody(
        border_bottom=tuple(rtf.attributes.BORDER_CODES.keys()),
    ),
)

doc_borders.write_rtf("row-border-styles.rtf")
```

```python exec="on" session="default" workdir="docs/articles/rtf/"
converter.convert(
    "row-border-styles.rtf", output_dir="../pdf/", format="pdf", overwrite=True
)
```

<embed src="pdf/row-border-styles.pdf" style="width:100%; height:400px" type="application/pdf">

The border names of r2rtf are accepted too: `"dot"`, `"dash"`, `"small dash"`,
`"dot dash"`, and `"dot dot"` are the same as `"dotted"`, `"dashed"`,
`"small-dash"`, `"dash-dotted"`, and `"dash-dot-dotted"`. Similarly,
`cell_vertical_justification="middle"` is the same as `"center"`.

## Column widths

Control relative column widths using `col_rel_width`:

```python exec="on" source="above" session="default" workdir="docs/articles/rtf/"
# Create width demonstration data
width_demo = [
    ["Narrow", "Standard Width", "Wide Column"],
    ["1.0", "2.0", "3.0"],
    ["Small", "Medium text content", "Much wider column for longer text"],
]

df_widths = pl.DataFrame(
    width_demo, schema=["narrow", "standard", "wide"], orient="row"
)

# Apply different column width ratios
doc_widths = rtf.RTFDocument(
    df=df_widths,
    rtf_body=rtf.RTFBody(
        col_rel_width=[1.0, 2.0, 3.0],  # Relative width ratios
    ),
)

doc_widths.write_rtf("row-column-widths.rtf")
```

```python exec="on" session="default" workdir="docs/articles/rtf/"
converter.convert(
    "row-column-widths.rtf", output_dir="../pdf/", format="pdf", overwrite=True
)
```

<embed src="pdf/row-column-widths.pdf" style="width:100%; height:400px" type="application/pdf">
