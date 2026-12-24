# Contributing to rtflite

## Developer workflow

### Setup

First off, [install uv](https://docs.astral.sh/uv/getting-started/installation/).
rtflite uses uv to manage the Python package development environment.

If you have trouble installing the exact Python version pinned in the project, run

```bash
uv self update
```

to update your uv installation.

### Branching

Clone the repository (if you have no direct access, replace the address with
your forked repository address):

```bash
git clone https://github.com/pharmaverse/rtflite.git
```

Create a dedicated branch:

```bash
cd rtflite
git checkout -b my-branch
```

### Dependencies

Restore the environment using
[uv sync](https://docs.astral.sh/uv/concepts/projects/sync/).
This will restore the exact versions of Python and dependency packages
under the project's `.venv/` directory:

```bash
uv sync --all-extras
```

### Development

Open the project in VS Code:

```bash
code rtflite
```

Make changes to the codebase.

We use pytest for unit testing. To run tests and get an HTML preview of
code coverage, open the
[VS Code terminal](https://code.visualstudio.com/docs/terminal/basics):

```bash
pytest
pytest tests/specific_test.py
pytest --cov=rtflite --cov-report=html:docs/coverage/
```

!!! tip "Virtual environment activation"
    If your terminal did not activate the virtual environment for some reason
    (with symptoms like not finding pytest commands), activate it manually:

    ```bash
    source .venv/bin/activate
    ```

### Documentation

To preview the Zensical website locally:

```bash
zensical serve
```

To build the Zensical website locally into `site/`, run:

```bash
zensical build --clean
```

rtflite renders vignette-like articles under `docs/articles `using markdown-exec.
This allows Zensical to render Python code chunks and their outputs when building the site.
Check the [markdown-exec documentation](https://pawamoy.github.io/markdown-exec/usage/)
for possible code chunk options.

If you made changes to the `.md` files in the root directory,
make sure to synchronize them to the Zensical website:

```bash
sh docs/scripts/sync.sh
```

### Formatting

Use ruff to sort imports and format Python code:

```bash
ruff check --fix .
ruff format .
```

### Comparison with r2rtf

Some tests compare the output with [r2rtf](https://merck.github.io/r2rtf/). Their
R code is in comments, and the output of r2rtf is in `tests/__r_snapshots__/`.
If you change the R code, record the output again. This needs R with the version of
r2rtf in `tests/__r_snapshots__/manifest.json`, see `tests/r_snapshots.py`:

```bash
python -m tests.r_snapshots
```

`AGENTS.md` describes the structure of the code and the rules for changes.

### Pull request

Add, commit, and push to remote, then send a pull request:

```bash
git add -A
git commit -m "Your commit message"
git push origin my-branch
```

## Maintainer workflow

### Updates

Update local uv version:

```bash
uv self update
```

Update `uv.lock` file regularly:

```bash
uv lock --upgrade
uv sync --all-extras
```

### Python version

Pin a newer Python version in `.python-version` when appropriate:

```bash
uv python pin x.y.z
```

The latest Python release versions are often promptly supported by uv.

### Release

Between releases, the version is the next version with `.dev0`, and the first heading
of `CHANGELOG.md` is "rtflite (development version)". For a release:

1. Set the version in `pyproject.toml`, for example from `2.7.0.dev0` to `2.7.0`, and
   run `uv lock`.
2. Change the first heading of `CHANGELOG.md` to the version, for example
   "rtflite 2.7.0", and run `sh docs/scripts/sync.sh`.
3. Merge these changes, and create a tag for the version, for example `v2.7.0`.
4. Publish on PyPI (maintainer token required):

    ```bash
    uv build
    uv publish
    ```

5. Set the next development version in `pyproject.toml`, run `uv lock`, and add the
   heading "rtflite (development version)" to `CHANGELOG.md`.
