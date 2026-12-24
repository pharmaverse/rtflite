"""Tests for RTF figure/image handling functionality.

This module tests the critical figure handling features that were previously untested,
including image encoding, multi-page figures, and error handling.
"""

import re
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import polars as pl
import pytest
from pydantic import ValidationError

from rtflite.figure import rtf_read_figure
from rtflite.input import RTFFigure
from rtflite.services.figure_service import RTFFigureService


class TestRTFFigureService:
    """Test the RTFFigureService class for image encoding."""

    @staticmethod
    def encode(path, n_figures=1, extension="png", **kwargs) -> list[str]:
        paths = [path / f"{i}.{extension}" for i in range(n_figures)]
        for figure in paths:
            figure.write_bytes(b"\x01\xff")
        return RTFFigureService.encode_figures(RTFFigure(figures=paths, **kwargs))

    @pytest.mark.parametrize(
        ("extension", "code"),
        [("png", "pngblip"), ("jpg", "jpegblip"), ("jpeg", "jpegblip")],
    )
    @pytest.mark.parametrize(
        ("alignment", "alignment_code"),
        [("left", "ql"), ("center", "qc"), ("right", "qr")],
    )
    def test_encode_figure(self, extension, code, alignment, alignment_code, tmp_path):
        """The picture is in a paragraph with the alignment."""
        kwargs = {"fig_width": 5, "fig_height": 3.5, "fig_align": alignment}
        assert self.encode(tmp_path, extension=extension, **kwargs) == [
            f"{{\\pard\\hyphpar\\sb180\\sa180\\fi0\\li0\\ri0\\{alignment_code}"
            f"{{\\pict\\{code}\\picwgoal7200\\pichgoal5040 01ff}}\\par}}"
        ]

    @pytest.mark.parametrize(
        "fig_height", [3, [3], (3, 3, 3), np.int64(3), pl.Series([3, 3, 3])]
    )
    def test_one_size_or_a_size_for_each_figure(self, tmp_path, fig_height):
        figures = self.encode(tmp_path, 3, fig_width=[4, 5, 6], fig_height=fig_height)
        sizes = [re.findall(r"goal(\d+)", figure) for figure in figures]
        assert sizes == [["5760", "4320"], ["7200", "4320"], ["8640", "4320"]]

    @pytest.mark.parametrize(
        ("n_figures", "values", "expected"),
        [
            (4, [6, 3], "length 2, expected 1 or 4"),
            (3, [6, 3], "length 2, expected 1 or 3"),
            (2, [6, 3, 2, 1], "length 4, expected 1 or 2"),
            (2, [], "length 0, expected 1 or 2"),
            (1, [6, 3], "length 2, expected 1 \\[type"),
        ],
    )
    @pytest.mark.parametrize("name", ["fig_width", "fig_height"])
    def test_wrong_number_of_sizes(self, tmp_path, name, n_figures, values, expected):
        with pytest.raises(ValidationError, match=f"{name} has {expected}"):
            self.encode(tmp_path, n_figures, **{name: values})


class TestRTFReadFigure:
    """Test the rtf_read_figure function for reading image files."""

    def test_read_single_png_file(self):
        """Test reading a single PNG file."""
        # Create a temporary PNG file
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp.write(b"\x89PNG\r\n\x1a\n")  # PNG header
            tmp_path = tmp.name

        try:
            data_list, formats = rtf_read_figure(tmp_path)

            assert len(data_list) == 1
            assert len(formats) == 1
            assert formats[0] == "png"
            assert b"PNG" in data_list[0]
        finally:
            Path(tmp_path).unlink()

    def test_read_single_jpeg_file(self):
        """Test reading a single JPEG file."""
        # Create a temporary JPEG file
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
            tmp.write(b"\xff\xd8\xff")  # JPEG header
            tmp_path = tmp.name

        try:
            data_list, formats = rtf_read_figure(tmp_path)

            assert len(data_list) == 1
            assert len(formats) == 1
            assert formats[0] == "jpeg"
        finally:
            Path(tmp_path).unlink()

    def test_read_multiple_image_files(self):
        """Test reading multiple image files of different formats."""
        temp_files = []

        try:
            # Create temporary files
            for suffix, header in [(".png", b"\x89PNG"), (".jpg", b"\xff\xd8")]:
                with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                    tmp.write(header)
                    temp_files.append(tmp.name)

            data_list, formats = rtf_read_figure(temp_files)

            assert len(data_list) == 2
            assert len(formats) == 2
            assert formats[0] == "png"
            assert formats[1] == "jpeg"
        finally:
            for tmp_path in temp_files:
                Path(tmp_path).unlink()

    def test_read_nonexistent_file_raises_error(self):
        """Test that reading a non-existent file raises FileNotFoundError."""
        with pytest.raises(FileNotFoundError, match="Image file not found"):
            rtf_read_figure("nonexistent_file.png")

    def test_read_unsupported_format_raises_error(self):
        """Test that unsupported image formats raise ValueError."""
        # Create a temporary file with unsupported extension
        with tempfile.NamedTemporaryFile(suffix=".bmp", delete=False) as tmp:
            tmp.write(b"BM")  # BMP header
            tmp_path = tmp.name

        try:
            with pytest.raises(ValueError, match="Unsupported image format"):
                rtf_read_figure(tmp_path)
        finally:
            Path(tmp_path).unlink()

    def test_path_object_support(self):
        """Test that Path objects are supported as input."""
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp.write(b"\x89PNG\r\n\x1a\n")
            tmp_path = Path(tmp.name)

        try:
            data_list, formats = rtf_read_figure(tmp_path)

            assert len(data_list) == 1
            assert formats[0] == "png"
        finally:
            tmp_path.unlink()

    def test_mixed_path_types(self):
        """Test mixing string and Path objects in file list."""
        temp_files = []

        try:
            # Create files with different path types
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                tmp.write(b"\x89PNG")
                temp_files.append(tmp.name)  # String path

            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
                tmp.write(b"\xff\xd8")
                temp_files.append(Path(tmp.name))  # Path object

            data_list, formats = rtf_read_figure(temp_files)

            assert len(data_list) == 2
            assert len(formats) == 2
            assert formats[0] == "png"
            assert formats[1] == "jpeg"
        finally:
            for tmp_path in temp_files:
                if isinstance(tmp_path, Path):
                    tmp_path.unlink()
                else:
                    Path(tmp_path).unlink()


class TestRTFFigureIntegration:
    """Integration tests for figure handling in complete documents."""

    @patch("builtins.open")
    @patch("pathlib.Path.is_file")
    def test_figure_in_rtf_document(self, mock_exists, mock_open):
        """Test that figures can be integrated into RTF documents."""
        from io import BytesIO

        from rtflite.encode import RTFDocument

        # Mock file operations
        mock_exists.return_value = True
        # Mock the file reading with context manager
        mock_file = BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)
        mock_open.return_value.__enter__ = Mock(return_value=mock_file)
        mock_open.return_value.__exit__ = Mock(return_value=None)

        # Create document with figure only (no df, as they can't be combined)
        rtf_figure = RTFFigure(
            figures=["test_image.png"], fig_width=4.0, fig_height=3.0
        )

        doc = RTFDocument(rtf_figure=rtf_figure)

        # Should not raise an error
        rtf_output = doc.rtf_encode()
        assert isinstance(rtf_output, str)
        assert len(rtf_output) > 0

    @patch("pathlib.Path.is_file")
    def test_figure_error_handling_in_document(self, mock_exists):
        """Test graceful error handling for invalid figure paths."""

        # Mock that file doesn't exist for validation
        mock_exists.return_value = False

        # Should raise error when creating RTFFigure with non-existent file
        with pytest.raises(FileNotFoundError, match="Figure file not found"):
            RTFFigure(figures=["nonexistent_image.png"], fig_width=4.0, fig_height=3.0)
