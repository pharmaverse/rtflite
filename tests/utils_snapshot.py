"""Comparison of RTF output with the R snapshots."""

from rtflite import RTFDocument

from .known_differences import apply_known_differences


def normalize_whitespace(rtf_text: str) -> str:
    """Remove empty lines, and spaces at the start and end of lines."""
    lines = (line.strip() for line in rtf_text.split("\n"))
    return "\n".join(line for line in lines if line)


def assert_parity(r_snapshot, actual: str | RTFDocument, name: str) -> None:
    """Check that the output of rtflite and r2rtf is the same.

    Only whitespace around lines and the differences in `known_differences.py` are
    ignored.

    Args:
        r_snapshot: Fixture with the output of r2rtf
        actual: Output of rtflite, or a document
        name: Label of the R chunk
    """
    if isinstance(actual, RTFDocument):
        actual = actual.rtf_encode()
    path = r_snapshot.path_for(name, ext=".rtf")

    def normalize(rtf_text: str) -> str:
        return apply_known_differences(
            normalize_whitespace(rtf_text), f"{path.parent.name}/{path.stem}"
        )

    # A known difference is only in the output of r2rtf
    assert normalize(actual) == normalize_whitespace(actual)
    r_snapshot.assert_match_text(actual, name=name, ext=".rtf", normalize=normalize)
