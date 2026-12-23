"""Tests for the script that generates the table of LaTeX symbols."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from rtflite.dictionary import unicode_latex

SCRIPT = Path(__file__).parents[1] / "scripts" / "update_unicode_latex.py"


@pytest.fixture(scope="module")
def script():
    spec = importlib.util.spec_from_file_location("update_unicode_latex", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def source(tmp_path):
    """The committed table in the format of `unimathsymbols.txt`."""
    lines = [
        "# no.^char^LaTeX^unicode-math^class^category^requirements^comments",
        "00021^!^!^\\mathexclam^N^mathpunct^^EXCLAMATION MARK",
        "000D7^x^\\times^\\times^B^mathbin^^MULTIPLICATION SIGN",
        "1D400^A^\\mathbf{A}^\\mbfA^A^mathalpha^^MATHEMATICAL BOLD CAPITAL A",
    ]
    for code, command, number in unicode_latex.unicode_latex:
        lines.append(f"{code}^{chr(number)}^{command}^^^^^")
    path = tmp_path / "unimathsymbols.txt"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def test_script_reproduces_the_module(script, source, tmp_path):
    output = tmp_path / "unicode_latex.py"
    n_symbols = script.update_unicode_latex(source, output)

    assert n_symbols == len(unicode_latex.unicode_latex) == 682
    committed = Path(unicode_latex.__file__).read_text(encoding="utf-8")
    assert output.read_text(encoding="utf-8") == committed
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "unicode_latex.py",
        "unimathsymbols.txt",
    ]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda text: "<html><body>Profile</body></html>", "Found 0 symbols"),
        (lambda text: text[: len(text) // 2], "expected at least 600"),
        (lambda text: text.replace("\\alpha^", "\\alfa^"), r"\\alpha is missing"),
    ],
)
def test_other_data_does_not_replace_the_module(
    script, source, tmp_path, change, message
):
    source.write_text(change(source.read_text(encoding="utf-8")), encoding="utf-8")
    output = tmp_path / "unicode_latex.py"
    output.write_text("unchanged")

    with pytest.raises(ValueError, match=message):
        script.update_unicode_latex(source, output)
    assert output.read_text() == "unchanged"


def test_exit_status(tmp_path):
    before = Path(unicode_latex.__file__).read_bytes()
    result = subprocess.run(
        [sys.executable, SCRIPT, tmp_path / "missing.txt"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "The table was not updated" in result.stderr
    assert Path(unicode_latex.__file__).read_bytes() == before
