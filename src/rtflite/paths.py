"""Paths of the files that rtflite reads and writes."""

import os
from collections.abc import Iterable
from pathlib import Path


def expand_user(file: str | os.PathLike[str]) -> Path:
    """Replace `~` or `~user` at the start of a path by the home directory.

    In contrast to `Path.expanduser()`, a name such as `~plot.png` does not change.
    """
    path = Path(file)
    first = path.parts[0] if path.parts else ""
    # On Windows, every name after `~` has a home directory
    if first == "~" or os.path.isdir(os.path.expanduser(first)):
        return Path(os.path.expanduser(path))
    return path


def get_input_paths(files: object, argument: str) -> list[Path]:
    """Get the paths of one or several files, where `~` is the home directory.

    Args:
        files: Path of a file, or a list of paths.
        argument: Name of the argument for the error message.

    Raises:
        TypeError: If it is not a path or a list of paths.
    """
    if isinstance(files, (str, os.PathLike)):
        files = [files]
    paths = []
    for file in files if isinstance(files, Iterable) else [files]:
        if not isinstance(file, (str, os.PathLike)):
            raise TypeError(
                f"`{argument}` must be a path or a list of paths, got "
                f"{type(file).__name__}"
            )
        paths.append(expand_user(file))
    return paths


def get_output_path(file: str | os.PathLike[str], extension: str | None = None) -> Path:
    """Check the path of an output file, and create its directory.

    Args:
        file: Path of the file.
        extension: Extension that the file must have, or None for any extension.

    Returns:
        The path, where `~` is replaced by the home directory.

    Raises:
        IsADirectoryError: If the path is a directory, or has the form of a directory.
        ValueError: If the file has another extension.
    """
    path = expand_user(file)
    # `Path` removes a separator and a dot at the end
    name = os.fspath(file).replace(os.sep, "/").rpartition("/")[2]
    if path.is_dir() or name in ("", ".", ".."):
        raise IsADirectoryError(f"The output file is a directory: '{file}'")
    if extension is not None and path.suffix.lower() != f".{extension}":
        raise ValueError(
            f"`output_file` must have the extension .{extension}, got '{path.name}'"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
