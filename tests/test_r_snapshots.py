"""Checks of the R snapshots and the known differences to r2rtf."""

import json
import re

import pytest

from .known_differences import KNOWN_DIFFERENCES, get_known_differences
from .r_snapshots import MANIFEST, TESTS, find_snapshots, get_hash, get_r_code
from .utils_snapshot import normalize_whitespace

RECORD = "Record the snapshots with `python -m tests.r_snapshots`"


def test_snapshots_have_the_output_of_the_r_code():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    code = {name: get_hash(code) for name, code in get_r_code().items()}
    assert code == manifest["r_code"], RECORD
    assert code.keys() == find_snapshots().keys(), RECORD


def test_snapshots_are_used():
    for name in get_r_code():
        test, label = name.split("/")
        source = (TESTS / f"{test}.py").read_text(encoding="utf-8")
        assert f'"{label}"' in source, f"No test uses the snapshot {name}"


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
