"""Shared optional dependency checks for pytest.

Tests that need an optional dependency are skipped when it is missing. With the
environment variable `RTFLITE_REQUIRE_OPTIONAL=1`, which is set by one CI job, a
missing dependency is an error instead, so that no test is skipped unnoticed.
"""

import importlib
import os
import tempfile
from functools import cache
from pathlib import Path
from typing import Any, NoReturn

import pytest

from rtflite.convert import LibreOfficeConverter
from rtflite.dictionary.libreoffice import MIN_VERSION

REQUIRE_OPTIONAL = os.environ.get("RTFLITE_REQUIRE_OPTIONAL") == "1"
LIBREOFFICE_REASON = (
    f"LibreOffice (>= {MIN_VERSION}) not found on system or cannot convert files"
)


@cache
def has_libreoffice() -> bool:
    """Return True when LibreOffice is available and can convert documents."""
    try:
        converter = LibreOfficeConverter()
    except (FileNotFoundError, ValueError, RuntimeError):
        return False

    # LibreOffice can report a valid version while still failing in headless
    # conversion mode (for example due to sandboxing).
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            rtf_path = tmp_path / "rtflite_smoke.rtf"
            rtf_path.write_text(
                r"{\rtf1\ansi\deff0\fs24 rtflite}",
                encoding="utf-8",
            )
            converter.convert(
                input_files=rtf_path,
                output_dir=tmp_path,
                format="pdf",
                overwrite=True,
            )
    except Exception:
        return False
    return True


def missing_dependency(reason: str) -> NoReturn:
    """Skip the current test, or fail it if optional dependencies are required."""
    if REQUIRE_OPTIONAL:
        pytest.fail(f"RTFLITE_REQUIRE_OPTIONAL is set: {reason}", pytrace=False)
    pytest.skip(reason)


def require_module(name: str) -> None:
    """Skip or fail the current test if a module is not installed."""
    import_module(name)


def import_module(name: str) -> Any:
    """Import a module, or skip or fail the current test if it is not installed."""
    try:
        return importlib.import_module(name)
    except ImportError as error:
        missing_dependency(f"{name} is not installed ({error})")


def require_libreoffice() -> None:
    """Skip or fail the current test if LibreOffice cannot convert files."""
    if not has_libreoffice():
        missing_dependency(LIBREOFFICE_REASON)


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "requires(*names): modules, or 'libreoffice', that the test depends on",
    )


def pytest_runtest_setup(item):
    for marker in item.iter_markers("requires"):
        for name in marker.args:
            if name == "libreoffice":
                require_libreoffice()
            else:
                require_module(name)
