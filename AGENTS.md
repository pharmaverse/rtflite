# Agent instructions for rtflite

rtflite is a Python port of the R package r2rtf. It writes tables and figures for clinical trial reports as RTF files. The development version of r2rtf in [elong0527/r2rtf](https://github.com/elong0527/r2rtf) is the reference for the behavior: the same input must give the same output, unless the difference is intended and documented.

## Setup

- `uv sync --all-extras` creates the environment.
- LibreOffice is needed for conversions, for example to PDF. Tests that need it are skipped without it.
- R with r2rtf is only needed to record new R snapshots. `tests/r_snapshots.py` describes how to install the version of r2rtf in the manifest.

## Commands

CI runs these commands:

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy .
uv run vulture
uv run python scripts/verify_ascii.py
```

Use `uv run ruff check --fix .` and `uv run ruff format .` to sort imports and format code.

## Repository map

- `src/rtflite/input.py`: Pydantic models for the components of a document, such as `RTFPage` and `RTFBody`. The base classes are in `src/rtflite/attributes.py`.
- `src/rtflite/encode.py`: `RTFDocument` with the functions that write files.
- `src/rtflite/resolve.py`: Checks the arguments with the data, and expands them to one value for each row and column.
- `src/rtflite/encoding/`: Writes a document. `unified_encoder.py` does these steps: resolve the document, assign the rows to pages, set the borders of each page, and render the pages with `renderer.py`.
- `src/rtflite/pagination/`: Number of lines of each row, and page breaks.
- `src/rtflite/services/`: RTF code of the components, groups, colors, and figures.
- `src/rtflite/row.py`: RTF code of texts, cells, and rows.
- `src/rtflite/text_conversion/` and `src/rtflite/rich_text.py`: Escaping, LaTeX symbols, and inline markup.
- `src/rtflite/assemble.py` and `src/rtflite/convert.py`: Combine files, and convert them with LibreOffice.
- `src/rtflite/dictionary/unicode_latex.py`: The table of LaTeX commands. Edit it by hand, and make the same change in r2rtf, where a script generates the table. The docstring of the file has its name.
- `tests/`: Tests, with the R snapshots in `tests/__r_snapshots__/`.
- `docs/`: Documentation website. The code of the articles in `docs/articles/` is run by `tests/test_docs_examples.py`.

## Parity with r2rtf

- A parity test has R code in a comment that starts with ` ```{r, label} `. `assert_parity()` in `tests/utils_snapshot.py` compares the output of rtflite with the output of the R code. See `tests/test_r2rtf_parity.py` for examples.
- The snapshots are generated. Do not edit them. After a change of R code, run `uv run python -m tests.r_snapshots`, which records all snapshots, and the version, repository, and commit of r2rtf in `tests/__r_snapshots__/manifest.json`. All snapshots are from one commit of r2rtf.
- Add a parity test for each change of the output that r2rtf supports too.
- If the output must be different from r2rtf, add the difference to `tests/known_differences.py`, and to `docs/articles/r2rtf.md` if users can notice it.
- New arguments have the name of the r2rtf argument. `tests/test_r2rtf_arguments.py` checks that all differences are in `docs/articles/r2rtf.md`.
- Every week, a workflow records the snapshots again. It fails if the output of the commit in the manifest or of the latest commit is different. The differences to the released version are in the summary of the workflow.
- If one package changes its output or arguments, make the same change in the other package, or list the difference in both.

## Rules

- Do not commit, push, or open pull requests unless you are asked to.
- Do not skip or weaken a test to make it pass.
- Invalid input is an error with the name of the argument. Do not ignore it, and do not print messages. Use `warnings.warn()` if the user must know something.
- `RTFDocument` does not change its components or the data frame.
- Source files have only ASCII characters. `scripts/verify_ascii.py` checks it.
- Public functions and classes are in `__all__` of `src/rtflite/__init__.py`, and have a page in `docs/reference/`.
- `README.md`, `CHANGELOG.md`, and `CONTRIBUTING.md` are copied to `docs/`. Run `sh docs/scripts/sync.sh` after you change them.
- Run `uv lock` after you change dependencies in `pyproject.toml`.

## Before you finish

1. All commands above pass.
2. There are tests for the change. For bugs, they fail without the fix.
3. If the RTF output of the articles changes, update it with `RTFLITE_UPDATE_DOCS=1 uv run pytest tests/test_docs_examples.py`, and check each difference.
4. `CHANGELOG.md` describes changes that users can notice.

## Release

The version in `pyproject.toml` is a development version, for example `2.7.0.dev0`, until the release. `CONTRIBUTING.md` has the steps of a release. Do not publish, and do not create a tag, unless you are asked to.
