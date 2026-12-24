"""Checks of the repository itself."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]


def check_ascii(directory: Path) -> subprocess.CompletedProcess[str]:
    command = [sys.executable, str(ROOT / "scripts" / "verify_ascii.py"), "."]
    return subprocess.run(command, cwd=directory, capture_output=True, text=True)


@pytest.mark.parametrize("content", [b"a >= 1", "a \u2265 1".encode(), b"caf\xe9"])
def test_ascii_check(content, tmp_path):
    (tmp_path / "directory").mkdir()
    (tmp_path / "directory" / "file.md").write_bytes(content)
    result = check_ascii(tmp_path)
    assert result.returncode == int(not content.isascii()), result.stdout
    assert ("file.md" in result.stdout) is not content.isascii()


def test_optional_modules_are_not_skipped():
    """`importorskip()` ignores the variable `RTFLITE_REQUIRE_OPTIONAL`."""
    files = {path.name: path.read_text() for path in (ROOT / "tests").glob("*.py")}
    pattern = re.compile(r"pytest\.importorskip\(")
    assert len(files) > 20
    assert [name for name, text in files.items() if pattern.search(text)] == []
