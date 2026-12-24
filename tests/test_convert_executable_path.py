from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from rtflite.convert import LibreOfficeConverter
from rtflite.dictionary.libreoffice import DEFAULT_PATHS


def test_init_accepts_executable_path_as_path(tmp_path, monkeypatch):
    dummy_executable = tmp_path / "soffice"
    dummy_executable.write_text("")

    monkeypatch.setattr(LibreOfficeConverter, "_verify_version", lambda self: None)
    converter = LibreOfficeConverter(executable_path=dummy_executable)

    assert converter.executable_path == dummy_executable


def test_init_resolves_executable_name_via_which(tmp_path, monkeypatch):
    dummy_executable = tmp_path / "soffice"
    dummy_executable.write_text("")

    monkeypatch.setattr(LibreOfficeConverter, "_verify_version", lambda self: None)
    with patch("rtflite.convert.shutil.which", return_value=str(dummy_executable)):
        converter = LibreOfficeConverter(executable_path="soffice")

    assert converter.executable_path == dummy_executable


def test_init_raises_for_missing_explicit_path(tmp_path, monkeypatch):
    monkeypatch.setattr(LibreOfficeConverter, "_verify_version", lambda self: None)
    with pytest.raises(FileNotFoundError):
        LibreOfficeConverter(executable_path=tmp_path / "missing")


def test_init_raises_for_missing_command(monkeypatch):
    monkeypatch.setattr(LibreOfficeConverter, "_verify_version", lambda self: None)
    with (
        patch("rtflite.convert.shutil.which", return_value=None),
        pytest.raises(FileNotFoundError),
    ):
        LibreOfficeConverter(executable_path="soffice")


@pytest.mark.parametrize("path_input", ["./soffice", Path("soffice")])
def test_relative_executable_is_resolved(tmp_path, monkeypatch, path_input):
    dummy_executable = tmp_path / "soffice"
    dummy_executable.touch()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(LibreOfficeConverter, "_verify_version", lambda self: None)
    converter = LibreOfficeConverter(executable_path=path_input)
    assert converter.executable_path == dummy_executable


def test_windows_prefers_console_launcher(tmp_path, monkeypatch):
    dummy_executable = tmp_path / "soffice.com"
    dummy_executable.touch()
    monkeypatch.setattr(LibreOfficeConverter, "_verify_version", lambda self: None)
    with (
        patch("rtflite.convert.platform.system", return_value="Windows"),
        patch(
            "rtflite.convert.shutil.which", return_value=str(dummy_executable)
        ) as which,
    ):
        converter = LibreOfficeConverter()
    which.assert_called_once_with("soffice.com")
    assert converter.executable_path == dummy_executable


@pytest.mark.skipif(sys.platform == "win32", reason="Names of Linux and macOS")
def test_search_order(tmp_path, monkeypatch):
    """Commands without a version, the latest version, and the default paths."""
    default = tmp_path / "default"
    directories = [tmp_path / "bin1", tmp_path / "missing", tmp_path / "bin2"]
    monkeypatch.setattr(LibreOfficeConverter, "_verify_version", lambda self: None)
    monkeypatch.setattr("rtflite.convert.DEFAULT_PATHS", {"Linux": [str(default)]})
    monkeypatch.setattr("rtflite.convert.platform.system", lambda: "Linux")
    # Directories that cannot be read, here a file, are ignored
    monkeypatch.setenv("PATH", ":".join(["", *map(str, [default, *directories])]))

    def add(path: Path, mode: int = 0o755) -> Path:
        path.parent.mkdir(exist_ok=True)
        path.touch()
        path.chmod(mode)
        return path

    with pytest.raises(FileNotFoundError, match="Can't find LibreOffice"):
        LibreOfficeConverter()

    add(directories[0] / "libreoffice99.9", mode=0o644)  # Not a program
    add(directories[0] / "libreoffice24.8.txt")
    paths = [
        add(default),
        add(directories[0] / "libreoffice7.6"),
        add(directories[2] / "libreoffice24.2"),
        add(directories[0] / "libreoffice24.10"),
        add(directories[2] / "libreoffice"),
        add(directories[2] / "soffice"),
    ]
    for path in reversed(paths):
        assert LibreOfficeConverter().executable_path == path
        path.unlink()


def test_default_paths_are_not_temporary():
    """All users can write programs to a temporary directory."""
    for path in DEFAULT_PATHS["Linux"] + DEFAULT_PATHS["Darwin"]:
        for directory in ("/tmp", "/var/tmp", tempfile.gettempdir()):
            assert not path.startswith(directory)
