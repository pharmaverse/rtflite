import re
import struct
from base64 import b64decode
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path

import polars as pl
import pytest
from PIL import Image

from rtflite.encode import RTFDocument
from rtflite.input import (
    RTFBody,
    RTFColumnHeader,
    RTFFigure,
    RTFPage,
    RTFPageFooter,
    RTFPageHeader,
    RTFTitle,
)
from rtflite.text_conversion import replace_page_fields


def _normalize_extracted_text(text: str) -> str:
    return " ".join(text.split())


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._chunks: list[str] = []
        self._ignored_tags: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del attrs
        if tag in {"script", "style"}:
            self._ignored_tags.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if self._ignored_tags and self._ignored_tags[-1] == tag:
            self._ignored_tags.pop()

    def handle_data(self, data: str) -> None:
        if self._ignored_tags:
            return
        self._chunks.append(data)

    def text(self) -> str:
        return " ".join(self._chunks)


def _html_to_text(html: str) -> str:
    parser = _HTMLTextExtractor()
    parser.feed(html)
    parser.close()
    return parser.text()


@pytest.fixture
def sample_document() -> RTFDocument:
    """Create a small RTFDocument for export integration tests."""
    df = pl.DataFrame({"A": ["alpha"], "B": ["beta"]})
    return RTFDocument(
        df=df,
        rtf_title=RTFTitle(text="Sample Title"),
        rtf_column_header=RTFColumnHeader(text=["A", "B"]),
        rtf_body=RTFBody(col_rel_width=[1, 1]),
    )


@pytest.mark.parametrize(
    ("method_name", "suffix"),
    [
        pytest.param(
            "write_docx",
            "docx",
            marks=pytest.mark.requires("libreoffice", "docx"),
            id="docx",
        ),
        pytest.param(
            "write_html",
            "html",
            marks=pytest.mark.requires("libreoffice"),
            id="html",
        ),
        pytest.param(
            "write_pdf",
            "pdf",
            marks=pytest.mark.requires("libreoffice", "pypdf"),
            id="pdf",
        ),
    ],
)
def test_write_export_creates_output_with_expected_content(
    sample_document: RTFDocument,
    tmp_path: Path,
    method_name: str,
    suffix: str,
):
    """Export writes file and preserves basic table content."""
    output_path = tmp_path / "reports" / f"table.{suffix}"
    getattr(sample_document, method_name)(output_path)

    assert output_path.exists()

    extracted_text: str
    if suffix == "docx":
        import docx

        document = docx.Document(str(output_path))
        extracted_text = _normalize_extracted_text(
            " ".join(
                [p.text for p in document.paragraphs]
                + [
                    cell.text
                    for table in document.tables
                    for row in table.rows
                    for cell in row.cells
                ]
            )
        )
    elif suffix == "html":
        html = output_path.read_text(encoding="utf-8", errors="ignore")
        extracted_text = _normalize_extracted_text(_html_to_text(html))
    else:
        from pypdf import PdfReader

        reader = PdfReader(str(output_path))
        extracted_text = _normalize_extracted_text(
            " ".join((page.extract_text() or "") for page in reader.pages)
        )

    assert "Sample Title" in extracted_text
    assert "alpha" in extracted_text
    assert "beta" in extracted_text


def write_emf(path: Path) -> None:
    """Write an EMF file with a rectangle."""
    rectangle = struct.pack("<2I4i", 43, 24, 10, 10, 500, 300)
    end = struct.pack("<5I", 14, 20, 0, 16, 20)
    header = struct.pack("<2I8i", 1, 88, 0, 0, 600, 400, 0, 0, 2000, 1500)
    header += b" EMF" + struct.pack("<3I2H", 0x10000, 88 + 24 + 20, 3, 1, 0)
    header += struct.pack("<3I4i", 0, 0, 0, 1000, 800, 300, 240)
    path.write_bytes(header + rectangle + end)


@pytest.mark.requires("libreoffice")
def test_write_html_contains_figures(tmp_path: Path):
    """The HTML file needs no other files, for each supported type of figure."""
    figures = [tmp_path / name for name in ("1.png", "2.jpg", "3.emf")]
    Image.new("RGB", (20, 20), "red").save(figures[0])
    Image.new("RGB", (30, 20), "red").save(figures[1])
    write_emf(figures[2])
    document = RTFDocument(rtf_figure=RTFFigure(figures=figures))
    output_path = tmp_path / "reports" / "figure report.html"
    document.write_html(output_path)
    assert list(output_path.parent.iterdir()) == [output_path]

    html = output_path.read_text(encoding="utf-8")
    assert len(re.findall("<img ", html)) == 3
    images = re.findall(r'<img src="data:image/(\w+);base64,([^"]+)"', html)
    assert [name for name, _ in images] == ["png", "jpeg", "png"]
    sizes = [Image.open(BytesIO(b64decode(data))).size for _, data in images]
    assert sizes[:2] == [(20, 20), (30, 20)]


@pytest.mark.requires("libreoffice")
def test_page_numbers_in_html(tmp_path: Path):
    """An HTML file has no pages, so the numbers are not fields (#414)."""
    text = "Page \\pagenumber of \\pagefield"
    document = RTFDocument(
        df=pl.DataFrame({"a": ["x"] * 30}),
        rtf_page=RTFPage(nrow=20),
        rtf_page_header=RTFPageHeader(text=f"Header {text}"),
        rtf_page_footer=RTFPageFooter(
            text="Footer Page \\pagenumber_hardcoding of \\totalpage"
        ),
        rtf_title=RTFTitle(text=f"Title {text}"),
    )
    rtf = document.rtf_encode()
    html = document.write_html(tmp_path / "output.html").read_text(encoding="utf-8")
    html = _normalize_extracted_text(_html_to_text(html.partition("<body")[2]))
    assert re.findall(r"(\w+) Page (\d+ of \d+)", html) == [
        ("Header", "1 of 2"),
        ("Title", "1 of 2"),
        ("Title", "2 of 2"),
        ("Footer", "1 of 2"),
    ]
    # The RTF file has fields
    assert rtf.count("Page \\chpgn ") == 4
    assert document.rtf_encode() == rtf


@pytest.mark.parametrize(
    ("rtf", "expected"),
    [
        ("\\chpgn  of {\\field{\\*\\fldinst NUMPAGES }} ", "{1} of {3} "),
        ("\\tab\\chpgn\\b x", "\\tab{1}\\b x"),
        # Displayed text, and other names
        ("\\\\chpgn \\\\page", "\\\\chpgn \\\\page"),
        ("\\\\\\chpgn \\{\\field", "\\\\{1}\\{\\field"),
        ("\\pagebb\\chpgnx \\*", "\\pagebb\\chpgnx \\*"),
    ],
)
def test_replace_page_fields(rtf, expected):
    actual = replace_page_fields(f"{rtf}\\page{{\\chpgn }}\\page {rtf}")
    last = expected.replace("{1}", "{3}")
    assert actual == f"{expected}\\page{{{{2}}}}\\page {last}"
