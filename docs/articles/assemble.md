# Assemble

```python exec="on" session="default"
from rtflite import LibreOfficeConverter

converter = LibreOfficeConverter()
```

This article demonstrates how to assemble multiple RTF files into a single RTF or DOCX file using rtflite.

## Prerequisites

To enable DOCX support, install rtflite with the `docx` extra:

```bash
pip install rtflite[docx]
```

## Define input files

```python exec="on" source="above" session="default"
from pathlib import Path
from rtflite import assemble_docx, assemble_rtf, concatenate_docx
```

```python exec="on" source="above" session="default" workdir="docs/articles/rtf/"
input_files = [
    "example-ae-summary.rtf",
    "example-efficacy.rtf",
]
```

## Assemble into RTF

Each file is a section of the output that starts on a new page. It keeps its page size, orientation, margins, page header, page footer, and colors.

The fields `\pagenumber` and `\pagefield` are the page and the number of pages of the combined file, and `\pagenumber_hardcoding` and `\totalpage` are the page and the number of pages of the table.

!!! note

    Use only one of these two kinds in the page headers and footers of the files that you combine. If a page header or footer has `\pagenumber_hardcoding`, the page numbers start again with this file, and `\pagenumber` of the next file continues from there. LibreOffice also adds one to `\pagefield` for each file that starts again after an odd page number.

```python exec="on" source="above" session="default" workdir="docs/articles/rtf/"
assemble_rtf(input_files, "combined-rtf.rtf")
```

```python exec="on" session="default" workdir="docs/articles/rtf/"
converter.convert(
    "combined-rtf.rtf", output_dir="../pdf/", format="pdf", overwrite=True
)
```

<embed src="pdf/combined-rtf.pdf" style="width:100%; height:400px" type="application/pdf">

## Assemble into DOCX with toggle fields

```python exec="on" source="above" session="default" workdir="docs/articles/rtf/"
assemble_docx(input_files, "combined-docx.docx")
```

Open `combined-docx.docx` in Word and refresh fields to resolve the
`INCLUDETEXT` placeholders. Without opening in Word, the placeholders
appear as `Error! Reference source not found.`
because `python-docx` does not evaluate those fields.

!!! note
    The `assemble_docx` workflow intentionally mirrors how medical writers
    paste hyperlinks into CSR sections. After the link is in place,
    toggling fields or running **Update Field** in Word reconnects the
    assembled file to the original TLFs without additional copy-paste work.
    This hybrid approach, which relies on Word's field codes, is documented
    in the [r4csr book](https://r4csr.org/tlf-assemble.html).

Another example to assemble into DOCX with mixed orientation pages (portrait, landscape):

```python exec="on" source="above" session="default" workdir="docs/articles/rtf/"
assemble_docx(input_files, "combined-mixed.docx", landscape=[False, True])
```

Open `combined-mixed.docx` in Word and update fields to pull in the portrait
and landscape tables. Until the fields are refreshed, you will see the same
`Error! Reference source not found.` placeholders.

## Assemble into DOCX without toggle fields

`RTFDocument.write_docx` (added in rtflite 2.2.0) creates DOCX files for
individual rtflite tables directly.
Use `concatenate_docx` (added in rtflite 2.3.0, powered by `python-docx`)
to concatenate the DOCX outputs when you need final files without manual
field refreshes, similar to `assemble_rtf`.

Generate example DOCX tables:

```python exec="on" source="above" session="default"
from importlib.resources import files

import polars as pl
import rtflite as rtf

ae_path = files("rtflite.data").joinpath("adae.parquet")
ae = pl.read_parquet(ae_path)
ae_summary = (
    ae.group_by(["TRTA", "AEDECOD"])
    .agg(pl.len().alias("n"))
    .pivot(values="n", index="AEDECOD", on="TRTA")
    .fill_null(0)
    .sort("AEDECOD")
)
```

```python exec="on" source="above" session="default" workdir="docs/articles/rtf/"
# Two portrait tables
portrait_doc1 = rtf.RTFDocument(
    df=ae_summary.head(12),
    rtf_title=rtf.RTFTitle(text="Adverse Events (Portrait)"),
    rtf_column_header=rtf.RTFColumnHeader(
        text=[
            "Adverse Events",
            "Placebo (N=86)",
            "Xanomeline High Dose (N=84)",
            "Xanomeline Low Dose (N=84)",
        ],
    ),
    rtf_body=rtf.RTFBody(col_rel_width=[4, 2, 2, 2]),
)
portrait_doc1.write_docx("portrait-ae-1.docx")

portrait_doc2 = rtf.RTFDocument(
    df=ae_summary.slice(12, 12),
    rtf_title=rtf.RTFTitle(text="Adverse Events (Portrait, Part 2)"),
    rtf_column_header=rtf.RTFColumnHeader(
        text=[
            "Adverse Events",
            "Placebo (N=86)",
            "Xanomeline High Dose (N=84)",
            "Xanomeline Low Dose (N=84)",
        ],
    ),
    rtf_body=rtf.RTFBody(col_rel_width=[4, 2, 2, 2]),
)
portrait_doc2.write_docx("portrait-ae-2.docx")

# One landscape table
landscape_doc = rtf.RTFDocument(
    df=ae_summary.head(20),
    rtf_page=rtf.RTFPage(
        orientation="landscape",
        nrow=10,
        border_first="dashed",
        border_last="dashed",
    ),
    rtf_title=rtf.RTFTitle(text="Adverse Events Summary - Landscape Layout"),
    rtf_column_header=rtf.RTFColumnHeader(
        text=[
            "Adverse Events",
            "Placebo (N=86)",
            "Xanomeline High Dose (N=84)",
            "Xanomeline Low Dose (N=84)",
        ],
    ),
    rtf_body=rtf.RTFBody(col_rel_width=[4, 2, 2, 2]),
)
landscape_doc.write_docx("landscape-ae.docx")
```

### Concatenate two portrait DOCX files

Use `concatenate_docx` to start from the first DOCX (avoids a blank leading
page) and add a new section per file so each starts on its own page.
Each file keeps its text, pictures, page header, page footer, page size, and
margins. The page direction is the one of the argument `landscape`, unless a
file has portrait and landscape pages. Page numbers continue from the file before.

The function is for files of `write_docx`. Files of other programs can have other
content:

- Styles are the ones of the first file. Text with a style that the first file does
  not have is displayed without it, for example a list without its bullets.
- Footnotes, endnotes, comments, and lists without a list style are an error if they
  are in the text of the second or a later file.

```python exec="on" source="above" session="default" workdir="docs/articles/rtf/"
portrait_files = [
    "portrait-ae-1.docx",
    "portrait-ae-2.docx",
]

concatenate_docx(
    portrait_files,
    "combined-python-docx.docx",
)
```

```python exec="on" session="default" workdir="docs/articles/rtf/"
converter.convert(
    "combined-python-docx.docx", output_dir="../pdf/", format="pdf", overwrite=True
)
```

<embed src="pdf/combined-python-docx.pdf" style="width:100%; height:400px" type="application/pdf">

### Concatenate portrait + landscape DOCX files

```python exec="on" source="above" session="default" workdir="docs/articles/rtf/"
files_with_orientation = [
    ("portrait-ae-1.docx", False),
    ("landscape-ae.docx", True),
]

concatenate_docx(
    [path for path, _ in files_with_orientation],
    "combined-python-docx-mixed.docx",
    landscape=[is_landscape for _, is_landscape in files_with_orientation],
)
```

```python exec="on" session="default" workdir="docs/articles/rtf/"
converter.convert(
    "combined-python-docx-mixed.docx",
    output_dir="../pdf/",
    format="pdf",
    overwrite=True,
)
```

<embed src="pdf/combined-python-docx-mixed.pdf" style="width:100%; height:400px" type="application/pdf">
