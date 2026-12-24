"""Checks of the R snapshots and the known differences to r2rtf."""

import json
import re

import pytest

from .known_differences import KNOWN_DIFFERENCES, get_known_differences
from .r_snapshots import (
    MANIFEST,
    TESTS,
    find_snapshots,
    get_hash,
    get_manifest,
    get_r_code,
)
from .test_r2rtf_arguments import FUNCTIONS
from .utils_snapshot import normalize_whitespace

RECORD = "Record the snapshots with `python -m tests.r_snapshots`"

# Functions that both packages have, but without a shared case
WITHOUT_SNAPSHOT = {
    "rtf_read_png": "The cases have rtf_read_figure()",
    "write_docx": "The file is written by LibreOffice",
    "write_html": "The file is written by LibreOffice",
    "write_pdf": "The file is written by LibreOffice",
    "assemble_docx": "The file is written by officer or python-docx",
}


def test_snapshots_have_the_output_of_the_r_code():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    code = {name: get_hash(code) for name, code in get_r_code().items()}
    assert code == manifest["r_code"], RECORD
    assert code.keys() == find_snapshots().keys(), RECORD


def test_manifest_has_the_source_of_r2rtf():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert manifest["r2rtf_repository"]
    if manifest["r2rtf_repository"] != "CRAN":
        assert re.fullmatch("[0-9a-f]{40}", manifest["r2rtf_commit"])


def test_commit_of_development_version_is_needed(monkeypatch):
    monkeypatch.delenv("R2RTF_REPOSITORY", raising=False)
    monkeypatch.delenv("R2RTF_COMMIT", raising=False)
    released = get_manifest("1.3.1\nCRAN\n\n4.5.3\n", {})
    assert released["r2rtf_repository"] == "CRAN"
    assert released["r2rtf_commit"] is None

    with pytest.raises(ValueError, match="commit of r2rtf 1.3.1.9000 is not known"):
        get_manifest("1.3.1.9000\n\n\n4.5.3\n", {})

    monkeypatch.setenv("R2RTF_REPOSITORY", "elong0527/r2rtf")
    monkeypatch.setenv("R2RTF_COMMIT", "abc")
    local = get_manifest("1.3.1.9000\n\n\n4.5.3\n", {})
    assert (local["r2rtf_repository"], local["r2rtf_commit"]) == (
        "elong0527/r2rtf",
        "abc",
    )


def test_snapshots_are_used():
    for name in get_r_code():
        test, label = name.split("/")
        source = (TESTS / f"{test}.py").read_text(encoding="utf-8")
        assert f'"{label}"' in source, f"No test uses the snapshot {name}"


def test_all_functions_have_a_snapshot():
    """A change of a function in r2rtf changes a snapshot."""
    code = "\n".join(
        code
        for name, code in get_r_code().items()
        if not name.startswith("test_r2rtf_arguments/")  # Not the output
    )
    called = set(re.findall(r"\b(\w+)\(", code))
    shared = {name for name, name_in_rtflite in FUNCTIONS.items() if name_in_rtflite}
    assert len(shared) > 15
    assert shared - called == WITHOUT_SNAPSHOT.keys()


@pytest.mark.parametrize("difference", KNOWN_DIFFERENCES, ids=lambda x: x.description)
def test_known_differences_are_needed(difference):
    outputs = [
        normalize_whitespace(path.read_text(encoding="utf-8"))
        for name, path in find_snapshots().items()
        if difference in get_known_differences(name)
    ]
    assert any(re.search(difference.r2rtf, output) for output in outputs), (
        "r2rtf has the output of rtflite, so remove the difference"
    )
