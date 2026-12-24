"""Checks of the repository itself."""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]


def check_ascii(directory: Path) -> subprocess.CompletedProcess[str]:
    command = [sys.executable, str(ROOT / "scripts" / "verify_ascii.py"), "."]
    # Windows uses such an encoding for the output
    env = os.environ | {"PYTHONIOENCODING": "cp1252"}
    return subprocess.run(
        command, cwd=directory, capture_output=True, text=True, env=env
    )


@pytest.mark.parametrize("content", [b"a >= 1", "a \u2265 1".encode(), b"caf\xe9"])
def test_ascii_check(content, tmp_path):
    (tmp_path / "directory").mkdir()
    for name in ("directory/1.md", "directory/2.md"):
        (tmp_path / name).write_bytes(content)
    # Files of a virtual environment are not part of the repository
    (tmp_path / "environment").mkdir()
    (tmp_path / "environment" / "pyvenv.cfg").touch()
    (tmp_path / "environment" / "3.md").write_bytes(b"caf\xe9")

    result = check_ascii(tmp_path)
    assert result.stderr == ""
    assert result.returncode == int(not content.isascii()), result.stdout
    found = re.findall(r"^File: .*(\d\.md)$", result.stdout, re.MULTILINE)
    assert sorted(found) == ([] if content.isascii() else ["1.md", "2.md"])


def test_optional_modules_are_not_skipped():
    """`import_module()` skips a test, or uses `RTFLITE_REQUIRE_OPTIONAL`."""
    files = {path.name: path.read_text() for path in (ROOT / "tests").glob("*.py")}
    pattern = re.compile(
        r"pytest\.importorskip\(|^(import|from) (pandas|pyarrow|docx)\b", re.MULTILINE
    )
    assert len(files) > 20
    assert [name for name, text in files.items() if pattern.search(text)] == []
