"""The article for users of r2rtf has all differences in functions and arguments."""

import inspect
import re
from operator import attrgetter
from pathlib import Path

import pytest
from pytest_r_snapshot.chunks import parse_r_chunks

import rtflite as rtf

from .utils_snapshot import assert_parity

ARTICLE = Path(__file__).parents[1] / "docs" / "articles" / "r2rtf.md"


def read_table(heading: str) -> list[list[str]]:
    """Read the rows of the table below a heading of the article."""
    text = ARTICLE.read_text(encoding="utf-8").split(f"\n## {heading}\n")[1]
    rows = re.findall(r"^\| (`.*) \|$", text.split("\n## ")[0], re.MULTILINE)
    return [row.split(" | ") for row in rows]


def get_code(text: str) -> list[str]:
    return re.findall(r"`(\w[\w.]*)(?:\(\))?`", text)


FUNCTIONS = {
    function: next(iter(get_code(name)), "")
    for row, name in read_table("Functions")
    for function in get_code(row)
}


@pytest.fixture
def r_arguments(r_snapshot) -> dict[str, list[str]]:
    # ```{r, arguments}
    # library(r2rtf)
    # for (name in sort(getNamespaceExports("r2rtf"), method = "radix")) {
    #   arguments <- names(formals(getExportedValue("r2rtf", name)))
    #   cat(name, ": ", paste(arguments, collapse = " "), "\n", sep = "")
    # }
    # ```
    lines = r_snapshot.read_text("arguments", ext=".txt").splitlines()
    return {
        name: arguments.split() for name, arguments in (x.split(": ") for x in lines)
    }


def get_names(function: str) -> set[str]:
    """Get the arguments in rtflite for a function of r2rtf."""
    target = attrgetter(FUNCTIONS[function])(rtf)
    if hasattr(target, "model_fields"):
        return set(target.model_fields)
    return set(inspect.signature(target).parameters)


def test_all_functions_are_documented(r_arguments):
    assert FUNCTIONS.keys() == r_arguments.keys()


@pytest.mark.parametrize("function", [name for name in FUNCTIONS if FUNCTIONS[name]])
def test_different_arguments_are_documented(function, r_arguments):
    rows = [row for row in read_table("Arguments") if function in get_code(row[0])]
    documented = [argument for row in rows for argument in get_code(row[1])]
    # The data frame is an argument of the document
    different = set(r_arguments[function]) - {"tbl"} - get_names(function)
    assert sorted(documented) == sorted(different)

    new_names = {name for row in rows for name in get_code(row[2])}
    assert new_names <= get_names(function) | set(rtf.__all__)


def test_example(r_snapshot, tmp_path, monkeypatch):
    # ```{r, example}
    # library(r2rtf)
    #
    # data.frame(arm = c("Placebo", "Drug"), n = c(86, 84), pct = c(1.2, 3.6)) |>
    #   rtf_title("Title", "Subtitle") |>
    #   rtf_colheader("Arm | n | (%)", col_rel_width = c(2, 1, 1)) |>
    #   rtf_body(
    #     col_rel_width = c(2, 1, 1),
    #     text_justification = c("l", "c", "c")
    #   ) |>
    #   rtf_footnote("Footnote") |>
    #   rtf_encode() |>
    #   write_rtf(stdout())
    # ```
    text = ARTICLE.read_text(encoding="utf-8")
    r_code = "\n".join(re.findall(r"^```r\n(.*?)^```", text, re.DOTALL | re.MULTILINE))
    chunk = parse_r_chunks(Path(__file__))["example"].code
    assert r_code.replace('"table.rtf"', "stdout()").split() == chunk.split()

    (code,) = re.findall(r"^```python\n(.*?)^```", text, re.DOTALL | re.MULTILINE)
    monkeypatch.chdir(tmp_path)
    exec(code, {})
    assert_parity(r_snapshot, Path("table.rtf").read_text(), "example")
