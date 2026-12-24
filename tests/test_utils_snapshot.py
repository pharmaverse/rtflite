"""Tests for the comparison of RTF output with R snapshots."""

import re

import pytest

from . import known_differences
from .known_differences import KnownDifference, apply_known_differences
from .utils_snapshot import assert_parity

SNAPSHOT = r"""{\fonttbl{\f7\ffroman\fcharset1\fprq2 Cambria;}

}
\trowd\trgaph108\trleft0\trqc
\clbrdrb\brdrs\brdrw15\cellx4500
\pard\hyphpar0\sb15 \cell
"""


DIFFERENCES = [
    KnownDifference("Font", "*/*", r2rtf=r"\\ffroman", rtflite=r"\\froman"),
    KnownDifference(
        "Picture",
        "test_figure_parity/*",
        r2rtf=r"(\{\\pict[^{}]*\})\n\{(\\pard[^{}]*)\\par\}",
        rtflite=r"{\2\1\\par}",
    ),
]


@pytest.fixture(autouse=True)
def differences(monkeypatch):
    monkeypatch.setattr(known_differences, "KNOWN_DIFFERENCES", DIFFERENCES)


@pytest.fixture
def snapshot(r_snapshot, monkeypatch):
    monkeypatch.setattr(r_snapshot, "read_text", lambda *args, **kwargs: SNAPSHOT)
    return r_snapshot


def test_equal_output(snapshot):
    output = SNAPSHOT.replace("ffroman", "froman")
    assert_parity(snapshot, output, "name")
    assert_parity(snapshot, output.replace("\n\n", "\n  \n\n"), "name")


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (r"\brdrs", ""),
        (r"\brdrs", r"\brdrdb"),
        (r"\hyphpar0", r"\hyphpar"),
        ("4500", "4501"),
        ("Cambria", "Calibri"),
        ("\\cell\n", ""),
        ("\\cellx4500\n", "\\cellx4500 \n"),
        ("\n\\clbrdrb", "\n \\clbrdrb"),
    ],
)
def test_differences_are_not_ignored(snapshot, old, new):
    output = SNAPSHOT.replace("ffroman", "froman").replace(old, new)
    with pytest.raises(AssertionError, match="R snapshot mismatch"):
        assert_parity(snapshot, output, "name")


def test_known_difference_in_output_of_rtflite(snapshot):
    with pytest.raises(AssertionError):
        assert_parity(snapshot, SNAPSHOT, "name")


def test_known_differences_of_other_snapshots_are_not_used():
    output = "{\\pict 00}\n{\\pard\\qc\\par}"
    assert apply_known_differences(output, "test_row/rtf_row") == output
    changed = apply_known_differences(output, "test_figure_parity/figures")
    assert re.sub(r"\s", "", changed) == r"{\pard\qc{\pict00}\par}"
