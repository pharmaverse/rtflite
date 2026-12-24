"""The article for users of r2rtf has all differences in functions and arguments."""

import inspect
import re
from operator import attrgetter
from pathlib import Path

import pytest
from pytest_r_snapshot.chunks import parse_r_chunks

import rtflite as rtf
from rtflite.row import Utils

from .utils_snapshot import assert_parity

ONLY_HERE = "Arguments of rtflite only"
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


def test_all_names_of_rtflite_are_documented():
    text = ARTICLE.read_text(encoding="utf-8")
    section = text.split("\n## Functions\n")[1].split("\n## ")[0]
    documented = {name.split(".")[0] for name in get_code(section)}
    only_r = FUNCTIONS.keys() - set(rtf.__all__)
    assert documented - only_r == set(rtf.__all__)


@pytest.mark.parametrize("function", [name for name in FUNCTIONS if FUNCTIONS[name]])
def test_different_arguments_are_documented(function, r_arguments):
    rows = [row for row in read_table("Arguments") if function in get_code(row[0])]
    documented = [argument for row in rows for argument in get_code(row[1])]
    # The data frame is an argument of the document
    different = set(r_arguments[function]) - {"tbl"} - get_names(function)
    assert sorted(documented) == sorted(different)

    for row in rows:
        new_names = get_code(row[2])
        # The arguments are those of the function, or of the components in the same row
        valid = get_names(function) | set(rtf.__all__)
        for name in set(new_names) & set(rtf.__all__):
            valid |= set(getattr(getattr(rtf, name), "model_fields", {}))
        assert set(new_names) <= valid

    # The other direction
    renamed = {name for row in rows for name in get_code(row[2])}
    rows = [row for row in read_table(ONLY_HERE) if function in get_code(row[0])]
    documented = [argument for row in rows for argument in get_code(row[1])]
    different = get_names(function) - {"self"} - set(r_arguments[function]) - renamed
    assert sorted(documented) == sorted(different)


def test_different_option_values_are_documented(r_snapshot):
    # ```{r, options}
    # library(r2rtf)
    # options <- list(
    #   text_font = r2rtf:::font_type()$type,
    #   text_format = r2rtf:::font_format()$type,
    #   text_justification = r2rtf:::justification()$type,
    #   border_top = c(r2rtf:::border_type()$name, names(r2rtf:::border_alias())),
    #   cell_vertical_justification = c(
    #     r2rtf:::vertical_justification()$type, names(r2rtf:::vertical_alias())
    #   )
    # )
    # accepted <- function(name, values, fun = rtf_body, ...) {
    #   is_error <- function(value) {
    #     arguments <- c(list(data.frame(x = 1), ...), setNames(list(value), name))
    #     inherits(try(do.call(fun, arguments), silent = TRUE), "try-error")
    #   }
    #   ifelse(values == "", "empty", values)[!vapply(values, is_error, logical(1))]
    # }
    # options$text_indent_reference <- accepted(
    #   "text_indent_reference", c("", "table", "page_margin", "page"),
    #   rtf_title, "Title"
    # )
    # options$cell_justification <- accepted(
    #   "cell_justification", c("", "l", "c", "r", "d", "j")
    # )
    # for (name in c("text_color", "text_background_color", "border_color_top")) {
    #   options[[name]] <- accepted(name, c("", "black"))
    # }
    # for (name in names(options)) {
    #   cat(name, ": ", paste(options[[name]], collapse = "|"), "\n", sep = "")
    # }
    # ```
    lines = r_snapshot.read_text("options", ext=".txt").splitlines()
    r_values = {
        name: {"" if value == "empty" else value for value in values.split("|")}
        for name, values in (x.split(": ") for x in lines)
    }

    def accepted(name, values, cls=rtf.RTFBody, **kwargs):
        def is_valid(value):
            try:
                cls(**kwargs, **{name: value})
            except ValueError:
                return False
            return True

        return {value for value in values if is_valid(value)}

    values = {
        "text_font": {str(number) for number in Utils._font_type()["type"]},
        "text_format": {*rtf.RTFConstants.FORMAT_CODES},
        "text_justification": {*rtf.RTFConstants.TEXT_JUSTIFICATION_CODES},
        "border_top": {
            *rtf.RTFConstants.BORDER_CODES,
            *rtf.RTFConstants.BORDER_STYLE_ALIASES,
        },
        "cell_vertical_justification": {
            *rtf.RTFConstants.VERTICAL_ALIGNMENT_CODES,
            *rtf.RTFConstants.VERTICAL_ALIGNMENT_ALIASES,
        },
        "text_indent_reference": accepted(
            "text_indent_reference",
            ["", "table", "page_margin", "page"],
            rtf.RTFTitle,
            text="Title",
        ),
        "cell_justification": accepted(
            "cell_justification", ["", "l", "c", "r", "d", "j"]
        ),
    }
    for name in ("text_color", "text_background_color", "border_color_top"):
        values[name] = accepted(name, ["", "black"])
    assert values.keys() == r_values.keys()

    documented = {name: ([], []) for name in values}
    for row in read_table("Option values"):
        for name in set(get_code(row[0])) & values.keys():
            documented[name] = tuple(
                [value.strip('"') for value in re.findall("`(.*?)`", cell)]
                for cell in row[1:3]
            )
    for name in values:
        only_here, only_r = documented[name]
        assert sorted(only_here) == sorted(values[name] - r_values[name]), name
        assert sorted(only_r) == sorted(r_values[name] - values[name]), name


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
