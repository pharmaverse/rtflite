"""RTF Figure handling utilities.

This module provides functions for reading and processing images
for embedding in RTF documents.
"""

from collections.abc import Sequence
from pathlib import Path

from .paths import get_input_paths


def rtf_read_figure(
    file_paths: str | Path | Sequence[str | Path],
) -> tuple[Sequence[bytes], Sequence[str]]:
    """Read image files and return their binary data with format information.

    This function reads image files from disk and prepares them for embedding
    in RTF documents. It supports PNG, JPEG, and EMF formats.

    Args:
        file_paths: Single file path or list of file paths to image files

    Returns:
        Tuple of (figure_data, figure_formats) where:
            - figure_data: List of image binary data as bytes
            - figure_formats: List of format strings ('png', 'jpeg', 'emf')

    Raises:
        FileNotFoundError: If any image file cannot be found
        ValueError: If image format is not supported, or a file is empty
    """
    figure_data = []
    figure_formats = []

    for path in get_input_paths(file_paths, "file_paths"):
        # Check if file exists
        if not path.is_file():
            raise FileNotFoundError(f"Image file not found: {path}")

        # Determine format and read data
        img_format = get_image_format(path)
        data = _read_image_data(path)

        figure_data.append(data)
        figure_formats.append(img_format)

    return figure_data, figure_formats


def get_image_format(path: Path) -> str:
    """Determine image format from the file extension, like r2rtf."""
    extension = path.suffix.lower()
    format_map = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".emf": "emf"}

    if extension in format_map:
        return format_map[extension]

    raise ValueError(
        f"Unsupported image format: {path}. Supported formats: PNG, JPEG, EMF"
    )


def _read_image_data(path: Path) -> bytes:
    """Read binary data from image file."""
    with open(path, "rb") as f:
        data = f.read()
    if not data:
        raise ValueError(f"The image file is empty: {path}")
    return data
