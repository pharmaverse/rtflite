"""Run the code of every documentation article and compare the RTF files it writes.

The expected files in `docs/articles/rtf/` are part of the documentation site. After
an intended change of the output, update them with:

    RTFLITE_UPDATE_DOCS=1 pytest tests/test_docs_examples.py
"""

import difflib
import os
import re
import shutil
from pathlib import Path

import pytest

import rtflite as rtf

from .conftest import require_libreoffice, require_module

ARTICLES = Path(__file__).parents[1] / "docs" / "articles"
UPDATE = os.environ.get("RTFLITE_UPDATE_DOCS") == "1"

_BLOCK = re.compile(
    r'^```python (?P<options>[^\n]*exec="on"[^\n]*)\n(?P<code>.*?)^```$',
    re.MULTILINE | re.DOTALL,
)
_WORKDIR = re.compile(r'workdir="docs/articles/(\w+)/"')
# Image size and data depend on the version of matplotlib
_IMAGE = re.compile(r"\\picw\d+\\pich\d+|[0-9a-f\n]{1000,}")


def executed_articles() -> list[str]:
    """Get the names of all articles with executed code."""
    names = [
        path.name
        for path in sorted(ARTICLES.glob("*.md"))
        if _BLOCK.search(path.read_text(encoding="utf-8"))
    ]
    # This article reads the files of other articles
    return sorted(names, key=lambda name: name == "assemble.md")


def read_rtf(path: Path) -> str:
    return _IMAGE.sub("<image>", path.read_text(encoding="utf-8"))


class NoConversion:
    """Replacement for `LibreOfficeConverter`, whose output is not compared."""

    def convert(self, *args, **kwargs):
        return None


@pytest.mark.parametrize("article", executed_articles())
def test_article_output(article, tmp_path, monkeypatch):
    if article == "example-figure.md":
        require_module("matplotlib")
    if article == "assemble.md":
        # Later steps read the files written by the converter
        require_module("docx")
        require_libreoffice()
    else:
        monkeypatch.setattr(rtf, "LibreOfficeConverter", NoConversion)

    shutil.copytree(ARTICLES / "rtf", tmp_path / "rtf")
    for name in ("images", "pdf"):
        (tmp_path / name).mkdir()
    expected = {path.name: read_rtf(path) for path in (tmp_path / "rtf").glob("*.rtf")}

    namespace: dict = {"__name__": "__main__"}
    for block in _BLOCK.finditer((ARTICLES / article).read_text(encoding="utf-8")):
        workdir = _WORKDIR.search(block["options"])
        monkeypatch.chdir(tmp_path / workdir[1] if workdir else tmp_path)
        exec(compile(block["code"], article, "exec"), namespace)

    changed = [
        path
        for path in sorted((tmp_path / "rtf").glob("*.rtf"))
        if read_rtf(path) != expected.get(path.name)
    ]
    if UPDATE:
        for path in changed:
            shutil.copyfile(path, ARTICLES / "rtf" / path.name)
    elif changed:
        diffs = [
            line[:200]
            for path in changed
            for line in difflib.unified_diff(
                expected.get(path.name, "").splitlines(),
                read_rtf(path).splitlines(),
                f"expected/{path.name}",
                f"actual/{path.name}",
                lineterm="",
                n=0,
            )
        ]
        pytest.fail(
            f"{', '.join(path.name for path in changed)} differ from the files in "
            "docs/articles/rtf/. The docstring of this file explains how to update "
            "them. First differences:\n" + "\n".join(diffs[:40]),
            pytrace=False,
        )
