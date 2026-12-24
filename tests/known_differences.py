"""Intended differences between the output of rtflite and r2rtf.

The tests that compare the output with r2rtf fail for all other differences. An entry
that is not needed anymore fails a test too, so remove it.
"""

import re
from fnmatch import fnmatchcase
from typing import NamedTuple


class KnownDifference(NamedTuple):
    """A replacement in the R snapshots."""

    description: str
    snapshots: str  # Pattern for the snapshots with the difference
    r2rtf: str  # Regular expression for the output of r2rtf
    rtflite: str  # Replacement that gives the output of rtflite
    issue: int | None = None


KNOWN_DIFFERENCES = [
    KnownDifference(
        "r2rtf has a typo in the family of the font Cambria",
        snapshots="*/*",
        r2rtf=r"\\ffroman(?=\S* Cambria;)",
        rtflite=r"\\froman",
        issue=279,
    ),
    KnownDifference(
        "The picture of a figure is in the paragraph with its alignment. In r2rtf, it "
        "is before the paragraph, and LibreOffice does not align it",
        snapshots="test_figure_parity/*",
        r2rtf=r"(\{\\pict[^{}]*\})\n\{(\\pard[^{}]*)\\par\}",
        rtflite=r"{\2\1\\par}",
    ),
    KnownDifference(
        "r2rtf repeats the page header and footer on each page",
        snapshots="*/*",
        r2rtf=(
            r"(?<=\\page\{\\pard\\fs2\\par\}\n)"
            r"(\{\\(header|footer)\n(\{.*\n)+\}\n)+"
        ),
        rtflite="",
    ),
    KnownDifference(
        "r2rtf repeats the page setup for each table of a page",
        snapshots="test_pagination_parity/several_tables",
        r2rtf=r"(?<=\\row\\pard\n)\\paperw.*\n\\margl.*\n",
        rtflite="",
    ),
    KnownDifference(
        "r2rtf has no title on the pages after the first page of several tables",
        snapshots="test_pagination_parity/several_tables",
        r2rtf=r"(\\page\{.*\n\\paperw.*\n\\margl.*\n)(?!.*Title)",
        rtflite=(
            r"\1{\\pard\\hyphpar\\sb180\\sa180\\fi0\\li0\\ri0\\qc\\fs24"
            r"{\\f0 Title}\\par}\n"
        ),
    ),
]


def get_known_differences(snapshot: str) -> list[KnownDifference]:
    """Get the differences for a snapshot, for example "test_row/rtf_cell"."""
    return [
        difference
        for difference in KNOWN_DIFFERENCES
        if fnmatchcase(snapshot, difference.snapshots)
    ]


def apply_known_differences(output: str, snapshot: str) -> str:
    """Replace the output of r2rtf by the output that is expected from rtflite."""
    for difference in get_known_differences(snapshot):
        output = re.sub(difference.r2rtf, difference.rtflite, output)
    return output
