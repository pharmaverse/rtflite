"""Paths of the files that rtflite reads and writes."""

import os
from collections.abc import Iterable
from pathlib import Path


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
        paths.append(Path(file).expanduser())
    return paths


def get_output_path(file: str | os.PathLike[str], extension: str | None = None) -> Path:
    """Check the path of an output file, and create its directory.

    Args:
        file: Path of the file.
        extension: Extension that the file must have, or None for any extension.

    Returns:
        The path, where `~` is replaced by the home directory.

    Raises:
        IsADirectoryError: If the path is an existing directory.
        ValueError: If the file has another extension.
    """
    path = Path(file).expanduser()
    if path.is_dir():
        raise IsADirectoryError(f"The output file is an existing directory: {path}")
    if extension is not None and path.suffix.lower() != f".{extension}":
        raise ValueError(
            f"`output_file` must have the extension .{extension}, got '{path.name}'"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
