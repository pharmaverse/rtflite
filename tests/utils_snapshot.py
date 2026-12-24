"""Comparison of RTF output with the R snapshots."""

import re

from rtflite import RTFDocument

from .known_differences import apply_known_differences


def normalize_whitespace(rtf_text: str) -> str:
    """Remove empty lines, and spaces at the start and end of lines."""
    lines = (line.strip() for line in rtf_text.split("\n"))
    return "\n".join(line for line in lines if line)


def resolve_colors(rtf_text: str) -> str:
    """Replace the numbers of colors by their RGB values, and remove the color table."""
    table = re.search(r"\{\\colortbl\n?;(.*?)\}\n?", rtf_text, re.DOTALL)
    assert table, "The document has no color table"
    colors = ["default", *table[1].replace("\n", "").split(";")]
    return re.sub(
        r"\\(cf|cb|chcbpat|chcfpat|clcbpat|highlight|brdrcf)(\d+)",
        lambda match: f"\\{match[1]}<{colors[int(match[2])]}>",
        rtf_text.replace(table[0], ""),
    )


def assert_parity(
    r_snapshot, actual: str | RTFDocument, name: str, resolve: bool = False
) -> None:
    """Check that the output of rtflite and r2rtf is the same.

    Only whitespace around lines and the differences in `known_differences.py` are
    ignored.

    Args:
        r_snapshot: Fixture with the output of r2rtf
        actual: Output of rtflite, or a document
        name: Label of the R chunk
        resolve: Compare the RGB values of colors, for documents with a color table
            that does not have all colors
    """
    if isinstance(actual, RTFDocument):
        actual = actual.rtf_encode()
    path = r_snapshot.path_for(name, ext=".rtf")

    def normalize(rtf_text: str) -> str:
        if resolve:
            rtf_text = resolve_colors(rtf_text)
        return apply_known_differences(
            normalize_whitespace(rtf_text), f"{path.parent.name}/{path.stem}"
        )

    # A known difference is only in the output of r2rtf
    expected = resolve_colors(actual) if resolve else actual
    assert normalize(actual) == normalize_whitespace(expected)
    r_snapshot.assert_match_text(actual, name=name, ext=".rtf", normalize=normalize)
