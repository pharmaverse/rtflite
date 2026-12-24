"""Paths of the files that rtflite writes."""

import os
from pathlib import Path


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
