import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import sleep
from zipfile import ZipFile

import polars as pl
import pytest

from rtflite import RTFDocument
from rtflite.convert import LibreOfficeConverter


@pytest.fixture
def sample_rtf(tmp_path) -> Path:
    """Create a simple RTF file for testing."""
    rtf_content = r"""{\rtf1\ansi
{\fonttbl\f0\fswiss Helvetica;}
\f0\pard
This is a test RTF document.\par
}"""
    rtf_file = tmp_path / "test.rtf"
    rtf_file.write_text(rtf_content)
    return rtf_file


@pytest.fixture
def multiple_rtf_files(tmp_path) -> list[Path]:
    """Create multiple RTF files for testing."""
    files = []
    for i in range(3):
        rtf_content = (
            r"""{\rtf1\ansi
{\fonttbl\f0\fswiss Helvetica;}
\f0\pard
This is test RTF document """
            + f"{i + 1}"
            + r".\par}"
        )
        rtf_file = tmp_path / f"test{i + 1}.rtf"
        rtf_file.write_text(rtf_content)
        files.append(rtf_file)
    return files


@pytest.fixture
def output_dir(tmp_path) -> Path:
    """Create output directory for converted files."""
    out_dir = tmp_path / "output"
    out_dir.mkdir()
    return out_dir


pytestmark = pytest.mark.requires("libreoffice")


class TestLibreOfficeConverter:
    def test_init_default(self):
        """Test converter initialization with default executable path."""
        converter = LibreOfficeConverter()
        assert converter.executable_path is not None
        assert os.path.isfile(converter.executable_path)

    def test_init_custom_valid_path(self, tmp_path):
        """Test converter initialization with invalid executable path."""
        with pytest.raises(FileNotFoundError):
            LibreOfficeConverter(executable_path=str(tmp_path / "nonexistent"))

    def test_convert_to_pdf(self, sample_rtf, output_dir):
        """Test converting RTF to PDF."""
        converter = LibreOfficeConverter()
        output_file = converter.convert(
            input_files=sample_rtf, output_dir=output_dir, format="pdf"
        )
        assert output_file.exists()
        assert output_file.suffix == ".pdf"

    def test_convert_multiple_to_pdf(self, multiple_rtf_files, output_dir):
        """Test converting multiple RTF files to PDF."""
        converter = LibreOfficeConverter()
        output_files = converter.convert(
            input_files=multiple_rtf_files, output_dir=output_dir, format="pdf"
        )
        assert isinstance(output_files, list)
        assert len(output_files) == len(multiple_rtf_files)
        for output_file in output_files:
            assert output_file.exists()
            assert output_file.suffix == ".pdf"

    def test_convert_to_docx(self, sample_rtf, output_dir):
        """Test converting RTF to DOCX."""
        converter = LibreOfficeConverter()
        output_file = converter.convert(
            input_files=sample_rtf, output_dir=output_dir, format="docx"
        )
        assert output_file.exists()
        assert output_file.suffix == ".docx"

    def test_convert_multiple_to_docx(self, multiple_rtf_files, output_dir):
        """Test converting multiple RTF files to DOCX."""
        converter = LibreOfficeConverter()
        output_files = converter.convert(
            input_files=multiple_rtf_files, output_dir=output_dir, format="docx"
        )
        assert isinstance(output_files, list)
        assert len(output_files) == len(multiple_rtf_files)
        for output_file in output_files:
            assert output_file.exists()
            assert output_file.suffix == ".docx"

    def test_convert_to_html(self, sample_rtf, output_dir):
        """Test converting RTF to HTML."""
        converter = LibreOfficeConverter()
        output_file = converter.convert(
            input_files=sample_rtf, output_dir=output_dir, format="html"
        )
        assert output_file.exists()
        assert output_file.suffix == ".html"

    def test_convert_multiple_to_html(self, multiple_rtf_files, output_dir):
        """Test converting multiple RTF files to HTML."""
        converter = LibreOfficeConverter()
        output_files = converter.convert(
            input_files=multiple_rtf_files, output_dir=output_dir, format="html"
        )
        assert isinstance(output_files, list)
        assert len(output_files) == len(multiple_rtf_files)
        for output_file in output_files:
            assert output_file.exists()
            assert output_file.suffix == ".html"

    def test_convert_nonexistent_input(self, output_dir):
        """Test conversion with nonexistent input file."""
        converter = LibreOfficeConverter()
        with pytest.raises(FileNotFoundError):
            converter.convert(input_files="nonexistent.rtf", output_dir=output_dir)

    def test_convert_overwrite(self, sample_rtf, output_dir):
        """Test overwrite behavior when converting files."""
        converter = LibreOfficeConverter()

        # First conversion
        output_file = converter.convert(
            input_files=sample_rtf, output_dir=output_dir, format="pdf"
        )
        assert output_file.exists()

        # Second conversion without overwrite should fail
        with pytest.raises(FileExistsError):
            converter.convert(
                input_files=sample_rtf,
                output_dir=output_dir,
                format="pdf",
                overwrite=False,
            )

        # Second conversion with overwrite should succeed
        output_file = converter.convert(
            input_files=sample_rtf, output_dir=output_dir, format="pdf", overwrite=True
        )
        assert output_file.exists()

    def test_convert_multiple_overwrite(self, multiple_rtf_files, output_dir):
        """Test overwrite behavior when converting multiple files."""
        converter = LibreOfficeConverter()

        # First conversion
        output_files = converter.convert(
            input_files=multiple_rtf_files, output_dir=output_dir, format="pdf"
        )
        for output_file in output_files:
            assert output_file.exists()

        # Second conversion without overwrite should fail
        with pytest.raises(FileExistsError):
            converter.convert(
                input_files=multiple_rtf_files,
                output_dir=output_dir,
                format="pdf",
                overwrite=False,
            )

        # Second conversion with overwrite should succeed
        output_files = converter.convert(
            input_files=multiple_rtf_files,
            output_dir=output_dir,
            format="pdf",
            overwrite=True,
        )
        for output_file in output_files:
            assert output_file.exists()

    def test_convert_creates_output_dir(self, sample_rtf, tmp_path):
        """Test that conversion creates output directory if it doesn't exist."""
        output_dir = tmp_path / "nonexistent"
        converter = LibreOfficeConverter()

        assert not output_dir.exists()
        output_file = converter.convert(input_files=sample_rtf, output_dir=output_dir)
        assert output_dir.exists()
        assert output_file.exists()

    @pytest.mark.parametrize(
        "output_format",
        [
            "pdf:writer_pdf_Export",
            'pdf:writer_pdf_Export:{"PageRange":{"type":"string","value":"1"}}',
            "docx:Office Open XML Text",
            "doc",
            "odt",
            "txt",
            "txt:Text (encoded):UTF8",
        ],
    )
    def test_export_filters_and_formats(self, sample_rtf, output_dir, output_format):
        converter = LibreOfficeConverter()
        output = converter.convert(sample_rtf, output_dir, format=output_format)
        extension = output_format.split(":", 1)[0]
        assert output == output_dir / f"test.{extension}"
        content = output.read_bytes()
        if extension == "pdf":
            assert content.startswith(b"%PDF-")
        elif extension == "doc":
            assert content.startswith(bytes.fromhex("D0CF11E0A1B11AE1"))
        elif extension in {"docx", "odt"}:
            with ZipFile(output) as archive:
                xml_file = "word/document.xml" if extension == "docx" else "content.xml"
                assert b"This is a test RTF document." in archive.read(xml_file)
        else:
            assert "This is a test RTF document." in content.decode("utf-8-sig")

    def test_concurrent_conversions(self, multiple_rtf_files, output_dir):
        converter = LibreOfficeConverter()
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(converter.convert, path, output_dir)
                for path in multiple_rtf_files[:2]
            ]
            outputs = [future.result() for future in futures]
        assert len(set(outputs)) == 2
        for output in outputs:
            assert output.read_bytes().startswith(b"%PDF-")

    def test_invalid_filter_preserves_existing_output(self, sample_rtf, output_dir):
        converter = LibreOfficeConverter()
        output = output_dir / "test.pdf"
        output.write_bytes(b"existing output")
        with pytest.raises(RuntimeError):
            converter.convert(
                sample_rtf, output_dir, format="pdf:NoSuchFilter", overwrite=True
            )
        assert output.read_bytes() == b"existing output"

    def test_timeout_removes_temporary_files(self, tmp_path, monkeypatch):
        monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
        monkeypatch.setenv("TMPDIR", str(tmp_path))
        converter = LibreOfficeConverter()
        converter.timeout = 1
        df = pl.DataFrame({f"c{i}": ["value"] * 4000 for i in range(8)})
        with pytest.raises(RuntimeError, match="conversion timed out after 1 seconds"):
            RTFDocument(df=df).write_pdf(tmp_path / "output.pdf", converter=converter)
        # The conversion would write files again if it was not stopped
        sleep(1)
        assert list(tmp_path.iterdir()) == []
