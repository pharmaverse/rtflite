"""Tests for the comparison of RTF output with r2rtf snapshots."""

import pytest

from .utils_snapshot import normalize_rtf_semantic

ROW = "\\trowd\\trgaph108\\trleft0\\trqc\n"


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (r"\clbrdrb\brdrw15\cellx4500", r"\clbrdrb\brdrs\brdrw15\cellx4500"),
        (r"\clbrdrb\brdrs\brdrw15\cellx4500", r"\clbrdrb\brdrdb\brdrw15\cellx4500"),
        (r"\pard\hyphpar0\sb15", r"\pard\hyphpar\sb15"),
        (r"\cellx4496", r"\cellx4504"),
        (r"\cellx4504", r"\cellx4506"),
    ],
    ids=["no border", "border style", "hyphenation", "cell width", "small width"],
)
def test_differences_are_not_ignored(first, second):
    assert normalize_rtf_semantic(ROW + first) != normalize_rtf_semantic(ROW + second)


def test_whitespace_and_font_table_are_ignored():
    fonts = "{\\fonttbl{\\f0\\froman\\fcharset1\\fprq2 Times New Roman;}\n}\n"
    assert normalize_rtf_semantic(fonts + ROW + "\n\n\\cellx1") == (
        normalize_rtf_semantic(ROW + "  \\cellx1  ")
    )
