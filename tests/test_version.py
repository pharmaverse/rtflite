import importlib.metadata
import re
from pathlib import Path

import rtflite

CHANGELOG = Path(__file__).parents[1] / "CHANGELOG.md"


def test_version_matches_installed_package():
    assert rtflite.__version__ == importlib.metadata.version("rtflite")


def test_version_matches_changelog():
    """The version is a development version until the heading of the release is set."""
    text = CHANGELOG.read_text(encoding="utf-8")
    heading, *released = re.findall(r"^## rtflite (.*)$", text, re.MULTILINE)
    if heading == "(development version)":
        assert re.fullmatch(r"\d+\.\d+\.\d+\.dev0", rtflite.__version__)
        assert rtflite.__version__.removesuffix(".dev0") not in released
    else:
        assert rtflite.__version__ == heading
