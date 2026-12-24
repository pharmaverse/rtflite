"""Return values and output of the functions that write files, and figure documents."""

import os
import re
import shutil
from pathlib import Path

import polars as pl
import pytest
from PIL import Image

import rtflite as rtf


class Converter:
    """Converter that writes the RTF file."""

    def convert(self, input_files, output_dir, format, overwrite):
        extension = format.split(":")[0]
        output = Path(output_dir) / f"{Path(input_files).stem}.{extension}"
        shutil.copy(input_files, output)
        return output


@pytest.fixture
def document() -> rtf.RTFDocument:
    return rtf.RTFDocument(df=pl.DataFrame({"a": ["x"]}))


@pytest.fixture
def figure(tmp_path) -> rtf.RTFFigure:
    path = tmp_path / "figure.png"
    Image.new("RGB", (12, 8), "red").save(path)
    return rtf.RTFFigure(figures=path)


@pytest.mark.parametrize("name", ["rtf", "docx", "html", "pdf"])
@pytest.mark.parametrize("path_type", [str, Path])
def test_write(name, path_type, document, tmp_path, capsys):
    path = tmp_path / "new" / f"table.{name}"
    kwargs = {} if name == "rtf" else {"converter": Converter()}
    result = getattr(document, f"write_{name}")(path_type(path), **kwargs)

    assert result == path
    assert path.read_text(encoding="utf-8") == document.rtf_encode() + "\n"
    assert capsys.readouterr() == ("", "")
    assert list(path.parent.iterdir()) == [path]


@pytest.mark.parametrize("name", ["rtf", "docx", "html", "pdf"])
def test_write_to_directory(name, document, tmp_path):
    path = tmp_path / "reports"
    path.mkdir()
    kwargs = {} if name == "rtf" else {"converter": Converter()}
    with pytest.raises(IsADirectoryError, match="reports"):
        getattr(document, f"write_{name}")(path, **kwargs)
    assert list(path.iterdir()) == []


@pytest.mark.parametrize("name", ["rtf", "docx", "html", "pdf"])
@pytest.mark.parametrize("path", ["", "new/", f"new{os.sep}", "new/.", "new/.."])
def test_write_to_name_of_directory(name, path, document, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    kwargs = {} if name == "rtf" else {"converter": Converter()}
    with pytest.raises(IsADirectoryError, match=re.escape(f"directory: '{path}'")):
        getattr(document, f"write_{name}")(path, **kwargs)
    assert list(tmp_path.iterdir()) == []


def test_write_replaces_file(document, tmp_path):
    path = tmp_path / "table.pdf"
    path.write_text("old")
    document.write_pdf(path, converter=Converter())
    assert path.read_text(encoding="utf-8").startswith("{\\rtf1")


class TestFigureDocument:
    def test_default_footnote_and_source(self, figure):
        footnote = rtf.RTFFootnote(text=["Note 1", "Note 2"], text_justification="r")
        document = rtf.RTFDocument(
            rtf_figure=figure, rtf_footnote=footnote, rtf_source=rtf.RTFSource(text="S")
        )
        output = document.rtf_encode()
        assert "\\trowd" not in output
        assert "\\qr\\fs18{\\f0 Note 1}" in output
        assert "{\\f0 S}" in output

        explicit = rtf.RTFFootnote(
            text=["Note 1", "Note 2"], text_justification="r", as_table=False
        )
        document = rtf.RTFDocument(
            rtf_figure=figure, rtf_footnote=explicit, rtf_source=rtf.RTFSource(text="S")
        )
        assert document.rtf_encode() == output
        # The component is not modified, and can be used below a table
        assert footnote.as_table

    @pytest.mark.parametrize("name", ["RTFFootnote", "RTFSource"])
    def test_table_below_figure(self, name, figure):
        component = getattr(rtf, name)(text="Note", as_table=True)
        with pytest.raises(ValueError, match=f"{name} cannot have as_table=True"):
            rtf.RTFDocument(
                rtf_figure=figure, **{name.replace("RTF", "rtf_").lower(): component}
            )

    def test_table_and_figure(self, figure):
        with pytest.raises(ValueError, match="Cannot use both"):
            rtf.RTFDocument(df=pl.DataFrame({"a": ["x"]}), rtf_figure=figure)

    def test_read_figure(self, figure):
        data, formats = rtf.rtf_read_figure(figure.figures)
        assert data[0].startswith(b"\x89PNG")
        assert formats == ["png"]
