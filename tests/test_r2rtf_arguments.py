"""The article for users of r2rtf has all differences in functions and arguments."""

import inspect
import math
import re
from operator import attrgetter
from pathlib import Path

import polars as pl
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


# Values for the arguments of a table with two columns and three rows
VALUES = {
    "text_font": 1,
    "text_format": "b",
    "text_font_size": 9,
    "text_color": "red",
    "text_background_color": "red",
    "text_justification": "l",
    "text_indent_first": 100,
    "text_indent_left": 100,
    "text_indent_right": 100,
    "text_space": 2,
    "text_space_before": 20,
    "text_space_after": 20,
    "text_convert": True,
    "text_hyphenation": True,
    "border_left": "double",
    "border_right": "double",
    "border_top": "double",
    "border_bottom": "double",
    "border_first": "double",
    "border_last": "double",
    "border_color_left": "red",
    "border_color_right": "red",
    "border_color_top": "red",
    "border_color_bottom": "red",
    "border_color_first": "red",
    "border_color_last": "red",
    "border_width": 20,
    "cell_height": 0.2,
    "cell_justification": "l",
    "cell_vertical_justification": "bottom",
    "cell_nrow": 2,
}


def test_forms_of_values(r_snapshot):
    """The section "Values for columns, rows, and cells" has these forms."""
    # ```{r, forms_of_values}
    # library(r2rtf)
    # tbl <- data.frame(a = c("1", "2", "3"), b = "x")
    # arguments <- list(
    #   text_font = 1, text_format = "b", text_font_size = 9, text_color = "red",
    #   text_background_color = "red", text_justification = "l",
    #   text_indent_first = 100, text_indent_left = 100, text_indent_right = 100,
    #   text_space = 2, text_space_before = 20, text_space_after = 20,
    #   text_convert = TRUE, text_hyphenation = TRUE, border_left = "double",
    #   border_right = "double", border_top = "double", border_bottom = "double",
    #   border_first = "double", border_last = "double", border_color_left = "red",
    #   border_color_right = "red", border_color_top = "red",
    #   border_color_bottom = "red", border_color_first = "red",
    #   border_color_last = "red", border_width = 20, cell_height = 0.2,
    #   cell_justification = "l", cell_vertical_justification = "bottom", cell_nrow = 2
    # )
    # is_valid <- function(name, value) {
    #   x <- c(list(tbl), setNames(list(value), name))
    #   !inherits(try(rtf_encode(do.call(rtf_body, x)), silent = TRUE), "try-error")
    # }
    # for (name in names(arguments)) {
    #   x <- arguments[[name]]
    #   forms <- list(
    #     column = rep(x, 2), row = rep(x, 3), cell = matrix(x, nrow = 3, ncol = 2),
    #     by_row = rep(x, 6)
    #   )
    #   valid <- vapply(forms, function(x) is_valid(name, x), logical(1))
    #   stopifnot(is_valid(name, x))
    #   cat(name, ":", paste0(" ", names(forms)[valid]), "\n", sep = "")
    # }
    # ```
    lines = r_snapshot.read_text("forms_of_values", ext=".txt").splitlines()
    r_forms = {name: forms.split() for name, forms in (x.split(":") for x in lines)}
    expected = dict.fromkeys(VALUES, ["column", "cell", "by_row"])
    expected |= dict.fromkeys(["cell_height", "cell_justification"], ["row"])
    expected |= {"cell_nrow": ["row"], "text_space": []}
    assert r_forms == expected

    df = pl.DataFrame({"a": ["1", "2", "3"], "b": ["x", "x", "x"]})

    def is_valid(name, value):
        try:
            rtf.RTFDocument(df=df, rtf_body=rtf.RTFBody(**{name: value})).rtf_encode()
        except ValueError:
            return False
        return True

    forms = {}
    for name, x in VALUES.items():
        assert is_valid(name, x)
        values = {"column": [x] * 2, "row": (x,) * 3, "cell": [[x] * 2] * 3}
        values["by_row"] = [x] * 6
        forms[name] = [form for form, value in values.items() if is_valid(name, value)]
    assert forms == dict.fromkeys(VALUES, ["column", "row", "cell"])

    # All cells of a row have the same height and position
    for name, different in (("cell_height", 0.3), ("cell_justification", "r")):
        assert not is_valid(name, [VALUES[name], different])


def test_limits_of_numbers(r_snapshot):
    # ```{r, limits_of_numbers}
    # library(r2rtf)
    # is_valid <- function(name, value) {
    #   tbl <- data.frame(a = c("1", "2"), b = "x")
    #   output <- try(silent = TRUE, {
    #     if (name == "margin") value <- c(value, rep(1, 5))
    #     argument <- setNames(list(value), name)
    #     if (name %in% names(formals(rtf_page))) {
    #       page <- do.call(rtf_page, c(list(tbl), argument))
    #       rtf_encode(rtf_body(page))
    #     } else {
    #       rtf_encode(do.call(rtf_body, c(list(tbl), argument)))
    #     }
    #   })
    #   !inherits(output, "try-error")
    # }
    # arguments <- c(
    #   "width", "height", "margin", "col_width", "nrow", "border_width", "cell_height",
    #   "cell_nrow", "col_rel_width", "text_font_size", "text_indent_first",
    #   "text_space", "text_space_before"
    # )
    # numbers <- c(-1, 0, 0.5, 1, 1.5, 100, Inf, NaN)
    # for (name in arguments) {
    #   valid <- vapply(numbers, function(x) is_valid(name, x), logical(1))
    #   cat(name, ":", paste0(" ", numbers[valid]), "\n", sep = "")
    # }
    # ```
    lines = r_snapshot.read_text("limits_of_numbers", ext=".txt").splitlines()
    df = pl.DataFrame({"a": ["1", "2"], "b": ["x", "x"]})
    whole_numbers = {"border_width", "text_indent_first", "text_space_before"}
    assert len(lines) == 13
    for name, numbers in (line.split(":") for line in lines):
        valid = []
        for number in (-1, 0, 0.5, 1, 1.5, 100, math.inf, math.nan):
            component, argument = (
                (rtf.RTFPage, "rtf_page")
                if name in rtf.RTFPage.model_fields
                else (rtf.RTFBody, "rtf_body")
            )
            value = [number, 1, 1, 1, 1, 1] if name == "margin" else number
            try:
                kwargs = {argument: component(**{name: value})}
                rtf.RTFDocument(df=df, **kwargs).rtf_encode()
            except ValueError:
                continue
            valid.append(number)
        expected = [float(number) for number in numbers.split()]
        if name in whole_numbers:  # In the list of differences
            expected = [number for number in expected if number.is_integer()]
        assert valid == expected, name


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
