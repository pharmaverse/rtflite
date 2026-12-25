import re
import shutil
import zipfile
from io import BytesIO
from pathlib import Path

import numpy as np
import polars as pl
import pytest
from PIL import Image

import rtflite as rtf
from rtflite import assemble_docx, assemble_rtf, concatenate_docx
from rtflite.services.color_service import color_service


@pytest.fixture
def sample_rtf_files(tmp_path):
    """Create sample RTF files for testing."""
    file1 = tmp_path / "test1.rtf"
    file2 = tmp_path / "test2.rtf"

    content1 = r"""{\rtf1\ansi\deff0
{\fonttbl{\f0 Arial;}}
{\colortbl;\red0\green0\blue0;}
\pard\plain\f0\fs24
Content of file 1
\par
}"""

    content2 = r"""{\rtf1\ansi\deff0
{\fonttbl{\f0 Arial;}}
{\colortbl;\red0\green0\blue0;}
\pard\plain\f0\fs24
Content of file 2
\par
}"""

    file1.write_text(content1, encoding="utf-8")
    file2.write_text(content2, encoding="utf-8")

    return [str(file1), str(file2)]


@pytest.fixture
def complex_rtf_files(tmp_path):
    """Create RTF files with complex headers."""
    file1 = tmp_path / "complex1.rtf"
    file2 = tmp_path / "complex2.rtf"

    header = r"""{\rtf1\ansi\deff0
{\fonttbl{\f0\froman\fcharset1\fprq2 Times New Roman;}
{\f1\froman\fcharset161\fprq2 Times New Roman Greek;}
}
"""
    content1 = header + r"\pard Content 1\par}"
    content2 = header + r"\pard Content 2\par}"

    file1.write_text(content1, encoding="utf-8")
    file2.write_text(content2, encoding="utf-8")

    return [str(file1), str(file2)]


@pytest.fixture
def sample_docx_files(tmp_path):
    """Create DOCX files for testing DOCX concatenation."""
    import docx
    from docx.enum.section import WD_ORIENT

    portrait_path = tmp_path / "portrait.docx"
    landscape_path = tmp_path / "landscape.docx"

    portrait_doc = docx.Document()
    portrait_doc.add_paragraph("Portrait content")
    portrait_doc.save(portrait_path)

    landscape_doc = docx.Document()
    landscape_doc.add_paragraph("Landscape content")
    section = landscape_doc.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    width, height = section.page_width, section.page_height
    if width is not None and height is not None and width < height:
        section.page_width, section.page_height = height, width
    landscape_doc.save(landscape_path)

    return [portrait_path, landscape_path]


def test_assemble_rtf_complex(complex_rtf_files, tmp_path):
    output_file = tmp_path / "combined_complex.rtf"
    assemble_rtf(complex_rtf_files, str(output_file))

    assert output_file.exists()
    content = output_file.read_text(encoding="utf-8")

    assert "Content 1" in content
    assert "Content 2" in content
    # Ensure header from second file is stripped (no double fonttbl)
    # We expect only one fonttbl block
    assert content.count(r"{\fonttbl") == 1


def test_assemble_rtf(sample_rtf_files, tmp_path):
    output_file = tmp_path / "combined.rtf"
    assemble_rtf(sample_rtf_files, str(output_file))

    assert output_file.exists()
    content = output_file.read_text(encoding="utf-8")

    # Check if content from both files is present
    assert "Content of file 1" in content
    assert "Content of file 2" in content

    # Each file is a section
    assert content.count(r"\sectd") == 2
    assert content.count(r"\sect}") == 1


def test_assemble_rtf_missing_file():
    with pytest.raises(FileNotFoundError):
        assemble_rtf(["non_existent.rtf"], "output.rtf")


def test_assemble_rtf_empty_list(tmp_path):
    output_file = tmp_path / "output.rtf"
    with pytest.raises(ValueError, match="cannot be empty"):
        assemble_rtf([], str(output_file))
    assert not output_file.exists()


def write_table(path, title, color=None, orientation="portrait", header=None, **kwargs):
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": ["x"]}),
        rtf_page=rtf.RTFPage(orientation=orientation),
        rtf_page_header=None if header is None else rtf.RTFPageHeader(text=header),
        rtf_title=rtf.RTFTitle(text=title, text_color=color),
        **kwargs,
    )
    path.write_text(document.rtf_encode(), encoding="utf-8")
    return path


def write_document(
    path, n_rows=1, orientation="portrait", title=None, header=None, **kwargs
):
    """Write a table that has no title by default."""
    document = rtf.RTFDocument(
        df=pl.DataFrame({"a": [f"Row {i}" for i in range(n_rows)]}),
        rtf_page=rtf.RTFPage(orientation=orientation),
        rtf_page_header=None if header is None else rtf.RTFPageHeader(text=header),
        rtf_title=None if title is None else rtf.RTFTitle(text=title),
        **kwargs,
    )
    path.write_text(document.rtf_encode(), encoding="utf-8")
    return path


def get_sections(path) -> list[str]:
    return re.split(r"\\sectd", path.read_text(encoding="utf-8"))[1:]


def get_page_sizes(path) -> list[tuple[int, int]]:
    """Get the width and height of each page in LibreOffice."""
    rtf.LibreOfficeConverter().convert(path, path.parent, overwrite=True)
    pdf = path.with_suffix(".pdf").read_bytes()
    boxes = re.findall(rb"/MediaBox\s*\[\s*0 0 (\d+)[.\d]* (\d+)", pdf)
    return [(int(width), int(height)) for width, height in boxes]


class TestAssembleRtf:
    def test_colors(self, tmp_path):
        files = [
            write_table(tmp_path / "1.rtf", "Title 1", "red"),
            write_table(tmp_path / "2.rtf", "Title 2", "blue"),
            write_table(tmp_path / "3.rtf", "Title 3"),
            write_table(tmp_path / "4.rtf", "Title 4", "red"),
        ]
        output = assemble_rtf(files, tmp_path / "output.rtf").read_text()
        (table,) = re.findall(r"\{\\colortbl(.*?)\}", output, re.DOTALL)
        assert [color.strip() for color in table.split(";")] == [
            "",
            "\\red255\\green0\\blue0",
            "\\red0\\green0\\blue255",
            "",
        ]
        assert re.findall(r"\{\\f0(\S*) Title (\d)\}", output) == [
            ("\\cf1", "1"),
            ("\\cf2", "2"),
            ("", "3"),
            ("\\cf1", "4"),
        ]

    def test_colors_of_files_without_a_color_table(self, tmp_path):
        """A file of r2rtf with only black text has the number 24, but no table."""
        black, red = tmp_path / "black.rtf", tmp_path / "red.rtf"
        black.write_text("{\\rtf1{\\cf24 black}\\cf0 a \\\\cf24 b\\par}")
        write_table(red, "Title", "red")
        text = write_table(tmp_path / "all.rtf", "Title", "red").read_text()
        all_colors = color_service.generate_rtf_color_table()
        text = re.sub(
            r"\{\\colortbl.*?\}\n", lambda _: all_colors, text, flags=re.DOTALL
        )
        (tmp_path / "all.rtf").write_text(text.replace("\\cf1 ", "\\cf552 "))

        output = tmp_path / "output.rtf"
        for files, number in (
            (["black"], 0),
            (["black", "red"], 0),
            (["red", "black"], 0),
            (["black", "all"], 24),
            (["all", "red", "black"], 24),
            (["red", "all", "black"], 0),
        ):
            assemble_rtf([tmp_path / f"{name}.rtf" for name in files], output)
            text = output.read_text()
            assert f"{{\\cf{number} black}}\\cf0 a \\\\cf24 b" in text
            numbers = set(re.findall(r"\\cf(\d+) Title", text))
            table = text.partition("{\\colortbl")[2].partition("}")[0].split(";")
            assert {table[int(x)].strip() for x in numbers} == (
                {"\\red255\\green0\\blue0"} if len(files) > 1 else set()
            )

    def test_colors_of_cells(self, tmp_path):
        body = rtf.RTFBody(border_color_left="blue", text_background_color="green")
        files = [
            write_table(tmp_path / "1.rtf", "Title 1", "red"),
            write_table(tmp_path / "2.rtf", "Title 2", rtf_body=body),
        ]
        output = assemble_rtf(files, tmp_path / "output.rtf").read_text()
        (table,) = re.findall(r"\{\\colortbl(.*?)\}", output, re.DOTALL)
        colors = [color.strip() for color in table.split(";")]
        for word, color in (
            ("brdrcf", "\\red0\\green0\\blue255"),
            ("clcbpat", "\\red0\\green255\\blue0"),
        ):
            (number,) = set(re.findall(rf"\\{word}(\d+)", output))
            assert colors[int(number)] == color

    def test_fonts(self, tmp_path):
        paths = [tmp_path / "1.rtf", tmp_path / "2.rtf"]
        paths[0].write_text(
            r"{\rtf1{\fonttbl{\f0 Arial;}{\f1 Times;}}\f1 One \\f1\par}"
        )
        paths[1].write_text(
            r"{\rtf1{\fonttbl{\f0 Times;}{\f1 Courier;}}\f0 A \f1 B\par}"
        )
        output = assemble_rtf(paths, tmp_path / "output.rtf").read_text()
        assert re.findall(r"\{\\f(\d) (\w+);\}", output) == [
            ("0", "Arial"),
            ("1", "Times"),
            ("2", "Courier"),
        ]
        assert r"\f1 One \\f1\par" in output
        assert r"\f1 A \f2 B\par" in output

    def test_page_setup_of_each_section(self, tmp_path):
        files = [
            write_table(tmp_path / "1.rtf", "Title 1", header="Header 1"),
            write_table(
                tmp_path / "2.rtf",
                "Title 2",
                orientation="landscape",
                header="Header 2",
            ),
            write_table(tmp_path / "3.rtf", "Title 3"),
        ]
        output = assemble_rtf(files, tmp_path / "output.rtf")
        sections = get_sections(output)
        sizes = [
            re.match(r"\\pgwsxn(\d+)\\pghsxn(\d+)(\\lndscpsxn)?", section).groups()
            for section in sections
        ]
        assert sizes == [
            ("12240", "15840", None),
            ("15840", "12240", "\\lndscpsxn"),
            ("12240", "15840", None),
        ]
        assert not any("\\paperw" in section for section in sections)
        # The third file has no header, and must not repeat the one of the second file
        assert ["Header 1" in section for section in sections] == [True, False, False]
        assert ["Header 2" in section for section in sections] == [False, True, False]
        assert "{\\header\\pard\\fs2\\par}" in sections[2]

    def test_assembled_file_as_input(self, tmp_path):
        files = [
            write_table(tmp_path / "1.rtf", "Title 1", "red"),
            write_table(tmp_path / "2.rtf", "Title 2", "blue", "landscape"),
        ]
        output = assemble_rtf(files, tmp_path / "output.rtf")
        again = assemble_rtf([files[1], output], tmp_path / "again.rtf")
        content = again.read_text()
        assert content.count("{\\fonttbl") == content.count("{\\colortbl") == 1
        assert re.findall(r"Title \d", content) == ["Title 2", "Title 1", "Title 2"]
        assert [
            "\\lndscpsxn" in section
            for section in get_sections(again)
            if "Title" in section
        ] == [True, False, True]

    @pytest.mark.parametrize("header", [None, "Header"])
    @pytest.mark.parametrize(
        "title, n_paragraphs",
        [
            (None, 2),
            ("", 1),
            (["", ""], 1),
            (["", "Title"], 0),
            (" \\\\trowd", 0),
            ("\\pagefield", 0),
        ],
    )
    def test_paragraphs_before_table(self, tmp_path, header, title, n_paragraphs):
        """Two paragraphs, or a text, are between a section break and a table."""
        paragraph = "{\\pard\\fs2\\par}\n"
        path = write_document(tmp_path / "1.rtf", title=title, header=header)
        output = assemble_rtf([path] * 3, tmp_path / "output.rtf")
        first, *sections = get_sections(output)
        assert paragraph not in first
        assert len(sections) == 2
        for section in sections:
            assert section.count(paragraph) == n_paragraphs
            assert paragraph * n_paragraphs + "\\trowd" in section

        output = assemble_rtf(path, tmp_path / "output.rtf")
        assert paragraph not in output.read_text()

    def test_section_type_of_saved_files(self, tmp_path):
        """Each file starts on a new page, also if a word processor saved it (#412)."""
        paths = []
        for name in ("none", "col", "even", "odd", "page"):
            paths.append(tmp_path / f"{name}.rtf")
            paths[-1].write_text(
                f"{{\\rtf1{{\\fonttbl{{\\f0 Arial;}}}}\\sectd\\sbk{name}\\pgndec "
                f"\\\\sbknone\\par\\sect\\sectd\\sbk{name} B\\par}}"
            )
        output = assemble_rtf([paths[0], *paths], tmp_path / "output.rtf")
        text = output.read_text()
        assert text.count("\\pgndec \\\\sbknone\\par\\sect\\sectd\\sbk") == 6
        # Sections in a file keep their type, and the first file does not change
        assert re.findall(r"(?<!\\)\\sbk([a-z]+)", text) == [
            *("none", "none", "page", "none"),
            *("page", "col", "page", "even", "page", "odd", "page", "page"),
        ]

    def test_text_after_section_type(self, tmp_path):
        """The space after the control word is not text."""
        path = tmp_path / "a.rtf"
        path.write_text(
            "{\\rtf1{\\fonttbl{\\f0 Arial;}}\\sectd\\cols1\\sbknone 5 subjects\\par}"
        )
        text = assemble_rtf([path, path], tmp_path / "output.rtf").read_text()
        assert "\\cols1\\sbkpage 5 subjects\\par" in text

    @pytest.mark.parametrize(
        ("content", "n_paragraphs"),
        [
            ("{\\*\\ftnsep\\chftnsep}", 2),
            ("{\\*\\ftnsep\\pard\\chftnsep\\par}{\\*\\pnseclvl1{\\pntxta .}}", 2),
            ("{\\*\\bkmkstart a}{\\*\\bkmkend a}\\pard\\par ", 1),
            ("{\\*\\ftnsep\\chftnsep}{\\pard Text\\par}", 0),
            ("{\\pard{\\field{\\*\\fldinst PAGE}}\\par}", 0),
            ("{\\pard{\\*\\shppict{\\pict\\pngblip 00}}\\par}", 0),
        ],
    )
    def test_groups_before_table_of_saved_files(self, tmp_path, content, n_paragraphs):
        """A group such as the footnote separator of LibreOffice is not displayed."""
        path = tmp_path / "1.rtf"
        row = "\\trowd\\cellx100 a\\cell\\row"
        fonts = "{\\fonttbl{\\f0 Arial;}}"
        path.write_text(f"{{\\rtf1{fonts}\\sectd\\sbknone{content}{row}}}")
        output = assemble_rtf([path] * 2, tmp_path / "output.rtf").read_text()
        paragraphs = "{\\pard\\fs2\\par}\n" * n_paragraphs
        first, second = output.split("\\sect}")
        assert f"\\sectd\\sbknone{content}{row}" in first
        assert f"\\sectd\\sbkpage{content}{paragraphs}{row}" in second

    @pytest.mark.requires("libreoffice")
    def test_saved_files_in_libreoffice(self, tmp_path):
        """Files that LibreOffice saved as RTF start on a new page (#412)."""
        portrait, landscape = (612, 792), (792, 612)
        write_document(tmp_path / "table.rtf")
        write_document(tmp_path / "title.rtf", title="Title", header="Header")
        write_document(tmp_path / "wide.rtf", n_rows=30, orientation="landscape")
        paths = [tmp_path / f"{name}.rtf" for name in ("table", "title", "wide")]
        rtf.LibreOfficeConverter().convert(paths, tmp_path / "saved", format="rtf")
        table, title, wide = [tmp_path / "saved" / path.name for path in paths]

        output = tmp_path / "output.rtf"
        assemble_rtf([title, table, title, wide, paths[1], table, table], output)
        sizes = [portrait] * 3 + [landscape] * 2 + [portrait] * 3
        assert get_page_sizes(output) == sizes

    def test_control_words_as_text(self, tmp_path):
        """Text that is displayed does not change the page setup."""
        header = "\\\\page \\\\sect \\\\trowd"
        path = write_document(
            tmp_path / "1.rtf", header=header, orientation="landscape"
        )
        output = assemble_rtf([path] * 2, tmp_path / "output.rtf")
        for section in get_sections(output):
            assert section.startswith("\\pgwsxn15840\\pghsxn12240\\lndscpsxn")

    def test_table_row_in_page_header(self, tmp_path):
        """A table row or page break in the page header is not the start of the body."""
        row = "\\trowd\\cellx9000\\pard\\intbl Protocol\\cell\\row"
        for i, text in enumerate([row, "Page \\page 1"]):
            document = rtf.RTFDocument(
                df=pl.DataFrame({"a": ["1"]}),
                rtf_page=rtf.RTFPage(orientation="landscape"),
                rtf_page_header=rtf.RTFPageHeader(text=text, text_convert=False),
                rtf_page_footer=rtf.RTFPageFooter(text=text, text_convert=False),
            )
            path = tmp_path / f"{i}.rtf"
            document.write_rtf(path)
            output = assemble_rtf([path] * 2, tmp_path / "output.rtf")
            for section in get_sections(output):
                assert section.startswith("\\pgwsxn15840\\pghsxn12240\\lndscpsxn")

    def test_orientation_of_assembled_files(self, tmp_path):
        """The sections of an assembled file keep their orientation."""
        files = [
            write_document(tmp_path / "1.rtf", orientation="landscape"),
            write_document(tmp_path / "2.rtf"),
        ]
        output = assemble_rtf(files, tmp_path / "output.rtf")
        again = assemble_rtf([output, *files], tmp_path / "again.rtf")
        sections = get_sections(again)
        # An assembled file is a section too
        assert [
            "\\lndscpsxn" in section for section in sections if "Row" in section
        ] == [
            True,
            False,
            True,
            False,
        ]

    def test_page_header_of_assembled_files(self, tmp_path):
        """The first section of an assembled file does not get another page header."""
        files = [
            write_document(tmp_path / "1.rtf"),
            write_document(tmp_path / "2.rtf", header="Header 2"),
        ]
        output = assemble_rtf(files, tmp_path / "output.rtf")
        again = assemble_rtf([files[1], output], tmp_path / "again.rtf")
        sections = [text for text in get_sections(again) if "Row" in text]
        assert ["Header 2" in text for text in sections] == [True, False, True]
        text = again.read_text().split("\\sect}")[1]
        assert "{\\header\\pard\\fs2\\par}" in text

    def test_files_of_r2rtf(self, tmp_path):
        snapshots = Path(__file__).parent / "__r_snapshots__" / "test_r2rtf_parity"
        files = sorted(snapshots.glob("*.rtf"))
        content = assemble_rtf(files, tmp_path / "output.rtf").read_text("utf-8")
        assert content.count("\\sect}") == len(files) - 1
        assert content.count("{") == content.count("}")
        texts = [path.read_text("utf-8") for path in files]
        n_rows = sum(text.count("\\intbl\\row") for text in texts)
        assert content.count("\\intbl\\row") == n_rows

    def test_single_path_and_new_directory(self, tmp_path):
        file = write_table(tmp_path / "1.rtf", "Title 1")
        output = tmp_path / "new" / "output.rtf"
        assert assemble_rtf(str(file), str(output)) == output
        assert "Title 1" in output.read_text()

    @pytest.mark.parametrize(
        "content",
        [
            "",
            "text",
            "{\\rtf1 text",
            "{\\rtf1 a\\}",
            "{\\rtf1 {a}",
            "{\\rtf1 a}}",
            "{\\rtf1 a}{b}",
            "{\\rtf1 a} \\}",
            "{\\rtf1 a} \\{",
        ],
    )
    def test_file_without_rtf(self, content, tmp_path):
        path = tmp_path / "1.rtf"
        path.write_text(content)
        with pytest.raises(ValueError, match=r"1\.rtf' is not a valid RTF file"):
            assemble_rtf(path, tmp_path / "output.rtf")

    @pytest.mark.parametrize(
        "text",
        ["a", "a\\\\", "\\{a", "a\\} b", "{" * 30 + "a" + "}" * 30, "{a} \\{{b}"],
    )
    def test_end_of_document(self, text, tmp_path):
        path = tmp_path / "1.rtf"
        path.write_text(
            "{\\rtf1{\\fonttbl{\\f0 Arial;}}\n\\pard " + text + "}\nother text"
        )
        output = assemble_rtf(path, tmp_path / "output.rtf").read_text()
        assert output.endswith(f"\n\\pard {text}\n}}\n")

    def assemble_text(self, content: bytes, tmp_path: Path) -> str:
        """Get the output for a file with one cell, which has some RTF code."""
        document = rtf.RTFDocument(df=pl.DataFrame({"a": ["TEXT"]}))
        path = document.write_rtf(tmp_path / "input.rtf")
        path.write_bytes(path.read_bytes().replace(b"TEXT", content))
        output = assemble_rtf(path, tmp_path / "output.rtf").read_bytes()
        return re.findall(r"{\\f0 (.*)}\\cell", output.decode("ascii"))[-1]

    @pytest.mark.parametrize(
        ("content", "expected"),
        [
            ("Caf\u00e9 \u20ac5".encode(), "Caf\\uc1\\u233* \\uc1\\u8364*5"),
            # The font and the settings of the document have the encoding of the bytes
            (b"Caf\xe9 \x80\x81", "Caf\\'e9 \\'80\\'81"),
            # r2rtf 1.3.1 writes one backslash
            ("C:\\\u00dcbung".encode(), "C:\\\\\\uc1\\u220*bung"),
            ("C:\\\\\u00dcbung".encode(), "C:\\\\\\uc1\\u220*bung"),
            # The number of characters after a control word does not change
            ("\\uc0 \u00e9 \\u233 F".encode(), "\\uc0 {\\uc1\\u233*} \\u233 F"),
        ],
    )
    def test_characters_without_rtf_code(self, content, expected, tmp_path):
        """r2rtf 1.3.1 writes some characters in the encoding of the computer."""
        assert self.assemble_text(content, tmp_path) == expected

    def test_encoding_and_line_breaks_of_files(self, tmp_path):
        path = rtf.RTFDocument(df=pl.DataFrame({"a": ["x"]})).write_rtf(
            tmp_path / "1.rtf"
        )
        content = path.read_text()
        path.write_bytes(content.encode())
        expected = assemble_rtf([path, path], tmp_path / "expected.rtf").read_bytes()
        for data in (
            content.encode("utf-8-sig"),
            content.replace("\n", "\r\n").encode(),
            content.replace("\n", "\r").encode(),
        ):
            path.write_bytes(data)
            output = assemble_rtf([path, path], tmp_path / "output.rtf")
            assert output.read_bytes() == expected

        path.write_bytes(content.encode("utf-16"))
        with pytest.raises(ValueError, match=r"1\.rtf' .* does not start with"):
            assemble_rtf(path, tmp_path / "output.rtf")

    def test_binary_data(self, tmp_path):
        path = tmp_path / "1.rtf"
        path.write_bytes(b"{\\rtf1 {\\pict\\wmetafile8\\bin3 \x01}\xff}}")
        with pytest.raises(ValueError, match=r"1\.rtf' .* binary data"):
            assemble_rtf(path, tmp_path / "output.rtf")

    @pytest.mark.requires("libreoffice")
    def test_pages_in_libreoffice(self, tmp_path):
        """Each file starts on a new page with its orientation, and adds no page."""
        portrait, landscape = (612, 792), (792, 612)
        figure = tmp_path / "figure.png"
        Image.new("RGB", (6, 4), "red").save(figure)
        rtf.RTFDocument(
            rtf_figure=rtf.RTFFigure(figures=figure),
            rtf_page=rtf.RTFPage(orientation="landscape"),
        ).write_rtf(tmp_path / "figure.rtf")
        write_document(tmp_path / "short.rtf")
        write_document(tmp_path / "long.rtf", n_rows=30)
        write_document(tmp_path / "wide.rtf", n_rows=20, orientation="landscape")
        write_document(tmp_path / "title.rtf", title="Title", header="Header")
        write_document(tmp_path / "empty.rtf", title="", orientation="landscape")

        outputs = {
            ("short", "short"): [portrait, portrait],
            ("wide", "long", "short"): [landscape, portrait, portrait],
            ("long", "wide", "title"): [portrait, landscape, portrait],
            ("title", "empty", "short"): [portrait, landscape, portrait],
            ("figure", "short", "figure"): [landscape, portrait, landscape],
        }
        for names, sizes in outputs.items():
            path = tmp_path / f"{'-'.join(names)}.rtf"
            assemble_rtf([tmp_path / f"{name}.rtf" for name in names], path)
            assert get_page_sizes(path) == sizes, names

    @pytest.mark.requires("libreoffice")
    def test_page_header_of_other_files_needs_no_space(self, tmp_path):
        """A figure that fits below its title is not on the next page (#411)."""
        write_document(tmp_path / "none.rtf")
        write_document(
            tmp_path / "text.rtf",
            header="Header",
            rtf_page_footer=rtf.RTFPageFooter(text="Footer"),
        )
        picture = tmp_path / "figure.png"
        Image.new("RGB", (6, 4), "red").save(picture)
        # The height is between the largest one alone, and the one below or above an
        # empty line of 12 points
        for orientation, width, height, size in (
            ("landscape", 8, 4.56, (792, 612)),
            ("portrait", 6, 7.31, (612, 792)),
        ):
            figure = tmp_path / f"{orientation}.rtf"
            rtf.RTFDocument(
                rtf_page=rtf.RTFPage(orientation=orientation),
                rtf_title=rtf.RTFTitle(text="Figure"),
                rtf_figure=rtf.RTFFigure(
                    figures=picture, fig_width=width, fig_height=height
                ),
            ).write_rtf(figure)
            assert get_page_sizes(figure) == [size]
            for name in ("none", "text"):
                output = tmp_path / f"{name}-{orientation}.rtf"
                assemble_rtf([tmp_path / f"{name}.rtf", figure, figure], output)
                assert get_page_sizes(output) == [(612, 792), size, size]

    @pytest.mark.requires("libreoffice", "pypdf")
    def test_page_numbers_of_each_file(self, tmp_path):
        from pypdf import PdfReader

        table = "\\pagenumber_hardcoding of \\totalpage"
        for name, text, n_rows in (
            ("table", table, 50),
            ("short", table, 5),
            ("all", "\\pagenumber", 50),
        ):
            rtf.RTFDocument(
                df=pl.DataFrame({"a": ["x"] * n_rows}),
                rtf_page_header=rtf.RTFPageHeader(text=f"Header {text}."),
                rtf_title=rtf.RTFTitle(text=f"Title {table}."),
            ).write_rtf(tmp_path / f"{name}.rtf")

        def get_numbers(*names: str) -> list[list[str]]:
            files = [tmp_path / f"{name}.rtf" for name in names]
            path = assemble_rtf(files, tmp_path / "output.rtf")
            pdf = rtf.LibreOfficeConverter().convert(path, tmp_path, overwrite=True)
            pages = PdfReader(str(pdf)).pages
            return [
                re.findall(r"(?:Header|Title) ([^.]*)\.", page.extract_text())
                for page in pages
            ]

        numbers = ["1 of 2", "2 of 2"]
        assert get_numbers("table", "table") == [[x, x] for x in numbers * 2]
        # The numbers of all pages continue after a file that starts again
        assert get_numbers("all", "table", "all") == [
            [*x] for x in zip(["1", "2", *numbers, "3", "4"], numbers * 3, strict=True)
        ]
        # Also after a file with one page
        assert get_numbers("short", "short", "table") == [
            [x, x] for x in ["1 of 1", "1 of 1", *numbers]
        ]

    @pytest.mark.requires("libreoffice")
    def test_pages_in_word_processor(self, tmp_path):
        converter = rtf.LibreOfficeConverter()
        files = [
            write_table(tmp_path / "1.rtf", "Title 1"),
            write_table(tmp_path / "2.rtf", "Title 2", orientation="landscape"),
        ]
        output = assemble_rtf(files, tmp_path / "output.rtf")
        pdf = converter.convert(output, tmp_path, "pdf").read_bytes()
        sizes = re.findall(rb"/MediaBox\s*\[\s*0 0 (\d+)[.\d]* (\d+)", pdf)
        assert sizes[:2] == [(b"612", b"792"), (b"792", b"612")]


@pytest.mark.requires("docx")
def test_assemble_docx(sample_rtf_files, tmp_path):
    import docx

    output_file = tmp_path / "combined.docx"
    assemble_docx(sample_rtf_files, str(output_file))

    assert output_file.exists()

    doc = docx.Document(str(output_file))
    assert len(doc.paragraphs) > 0
    assert any("Table " in p.text for p in doc.paragraphs)


@pytest.mark.requires("docx")
def test_assemble_docx_landscape(sample_rtf_files, tmp_path):
    import docx
    from docx.enum.section import WD_ORIENT

    output_file = tmp_path / "combined_landscape.docx"
    assemble_docx(sample_rtf_files, str(output_file), landscape=[False, True])

    assert output_file.exists()

    doc = docx.Document(str(output_file))
    assert len(doc.sections) == 2
    assert doc.sections[0].orientation == WD_ORIENT.PORTRAIT
    assert doc.sections[1].orientation == WD_ORIENT.LANDSCAPE


@pytest.mark.requires("docx")
def test_assemble_docx_missing_file():
    with pytest.raises(FileNotFoundError):
        assemble_docx(["non_existent.rtf"], "output.docx")


@pytest.mark.requires("docx")
def test_concatenate_docx(sample_docx_files, tmp_path):
    import docx
    from docx.enum.section import WD_ORIENT

    output_file = tmp_path / "combined-docx.docx"
    concatenate_docx(
        [str(path) for path in sample_docx_files],
        output_file,
        landscape=[False, True],
    )

    assert output_file.exists()

    doc = docx.Document(str(output_file))
    assert len(doc.sections) == 2
    assert doc.sections[0].orientation == WD_ORIENT.PORTRAIT
    assert doc.sections[1].orientation == WD_ORIENT.LANDSCAPE

    combined_text = " ".join(paragraph.text for paragraph in doc.paragraphs)
    assert "Portrait content" in combined_text
    assert "Landscape content" in combined_text


@pytest.mark.requires("docx")
def test_assemble_docx_page_size(tmp_path):
    """Each file has its page size, and only the last section has no break."""
    import docx

    for name, width, height in [("a4", 8.27, 11.69), ("wide", 11, 8.5)]:
        rtf.RTFDocument(
            df=pl.DataFrame({"x": ["1"]}),
            rtf_page=rtf.RTFPage(width=width, height=height),
        ).write_rtf(tmp_path / f"{name}.rtf")
    (tmp_path / "none.rtf").write_text(r"{\rtf1 \\paperw1 \paperw0\paperh0 x\par}")
    # A file of `assemble_rtf()` of r2rtf has the page size of its sections
    sizes_of_sections = r"\pgwsxn12240\pghsxn20160 x\sect\pgwsxn1\pghsxn1 y"
    (tmp_path / "sections.rtf").write_text(rf"{{\rtf1 {sizes_of_sections}\par}}")

    names = ["a4", "wide", "none", "sections", "a4"]
    output = assemble_docx(
        [tmp_path / f"{name}.rtf" for name in names],
        tmp_path / "all.docx",
        landscape=[False, True, False, False, True],
    )
    document = docx.Document(str(output))
    sizes = [
        (round(section.page_width.inches, 2), round(section.page_height.inches, 2))
        for section in document.sections
    ]
    assert sizes == [(8.27, 11.69), (11, 8.5), (8.5, 11), (8.5, 14), (11.69, 8.27)]
    assert not document.paragraphs[-1]._p.xpath("w:pPr/w:sectPr")


class TestConcatenateDocxContent:
    """The content of each file is in its own section."""

    @staticmethod
    def write(path, *, color=None, header=None, link=None, table=False, margin=1.0):
        import docx
        from docx.opc.constants import RELATIONSHIP_TYPE
        from docx.oxml.ns import qn
        from docx.oxml.shared import OxmlElement
        from docx.shared import Inches

        document = docx.Document()
        document.add_paragraph(f"Title {path.stem}")
        section = document.sections[0]
        section.left_margin = Inches(margin)
        if color:
            figure = path.with_suffix(".png")
            Image.new("RGB", (6, 4), color).save(figure)
            document.add_paragraph().add_run().add_picture(str(figure))
            if header:
                section.header.paragraphs[0].add_run().add_picture(str(figure))
        if header:
            section.header.paragraphs[0].add_run(header)
            section.footer.paragraphs[0].add_run(f"Footer of {header}")
        if link:
            paragraph = document.add_paragraph()
            hyperlink = OxmlElement("w:hyperlink")
            number = document.part.relate_to(link, RELATIONSHIP_TYPE.HYPERLINK, True)
            hyperlink.set(qn("r:id"), number)
            hyperlink.append(paragraph.add_run("link")._r)
            paragraph._p.append(hyperlink)
        if table:
            document.add_table(1, 1).cell(0, 0).text = "cell"
        document.save(str(path))
        return path

    @staticmethod
    def get_colors(element, part):
        """Get the colors of all pictures in an element."""
        colors = []
        for number in element.xpath(".//a:blip/@r:embed"):
            with Image.open(BytesIO(part.related_parts[number].blob)) as image:
                colors.append(image.convert("RGB").getpixel((0, 0)))
        return colors

    @staticmethod
    def get_sections(path):
        """Get the content of each section."""
        import docx

        with zipfile.ZipFile(path) as file:
            assert len(set(file.namelist())) == len(file.namelist())

        document = docx.Document(str(path))
        body = document.element.body
        assert len(body.xpath("w:sectPr")) == 1
        assert body[-1] is body.xpath("w:sectPr")[0]
        numbers = body.xpath("//wp:docPr/@id")
        assert len(set(numbers)) == len(numbers)
        return document, document.sections

    @pytest.mark.requires("docx")
    def test_text(self, tmp_path):
        files = [
            self.write(tmp_path / f"{i}.docx", table=i % 2 == 0, margin=i)
            for i in range(1, 5)
        ]
        output = concatenate_docx(
            files, tmp_path / "all.docx", landscape=[False, True, False, True]
        )
        _, sections = self.get_sections(output)
        titles = [
            [x.text for x in section.iter_inner_content() if getattr(x, "text", "")]
            for section in sections
        ]
        assert titles == [[f"Title {i}"] for i in range(1, 5)]
        assert [section.left_margin.inches for section in sections] == [1, 2, 3, 4]
        widths = [section.page_width.inches for section in sections]
        assert widths == [8.5, 11, 8.5, 11]

    @pytest.mark.requires("docx")
    def test_pictures_and_links(self, tmp_path):
        files = [
            self.write(tmp_path / "1.docx", color="red"),
            self.write(tmp_path / "2.docx"),
            self.write(tmp_path / "3.docx", color="blue", link="https://b.example"),
            self.write(tmp_path / "4.docx", color="lime", link="https://c.example"),
        ]
        output = concatenate_docx(files, tmp_path / "all.docx")
        document, _ = self.get_sections(output)
        colors = self.get_colors(document.element.body, document.part)
        assert colors == [(255, 0, 0), (0, 0, 255), (0, 255, 0)]
        numbers = document.element.body.xpath("//w:hyperlink/@r:id")
        links = [document.part.rels[number].target_ref for number in numbers]
        assert links == ["https://b.example", "https://c.example"]

    @pytest.mark.requires("docx")
    @pytest.mark.parametrize(
        "headers",
        [["A", "B"], ["", "B", ""], ["A", "", "C"], ["A", "", ""], ["", "", "C", "D"]],
    )
    def test_page_headers(self, tmp_path, headers):
        """A file without a page header does not have the one of the file before."""
        colors = ["red", "blue", "lime", "black"]
        files = [
            self.write(tmp_path / f"{i}.docx", header=header, color=color)
            for i, (header, color) in enumerate(zip(headers, colors, strict=False))
        ]
        output = concatenate_docx(files, tmp_path / "all.docx")
        _, sections = self.get_sections(output)
        rgb = [(255, 0, 0), (0, 0, 255), (0, 255, 0), (0, 0, 0)]
        for section, header, color in zip(sections, headers, rgb, strict=False):
            assert section.header.paragraphs[0].text == header
            footer = f"Footer of {header}" if header else ""
            assert section.footer.paragraphs[0].text == footer
            pictures = self.get_colors(section.header._element, section.header.part)
            assert pictures == ([color] if header else [])

    @pytest.mark.requires("docx")
    def test_file_with_several_sections(self, tmp_path):
        """A file keeps its sections, but starts on a new page."""
        import docx
        from docx.enum.section import WD_SECTION
        from docx.shared import Inches

        document = docx.Document()
        first = document.sections[0]
        first.start_type = WD_SECTION.CONTINUOUS
        first.different_first_page_header_footer = True
        first.first_page_header.paragraphs[0].text = "First page"
        first.header.paragraphs[0].text = "Header"
        document.add_paragraph("Portrait")
        document.add_section()
        document.add_paragraph("Landscape")
        second = document.sections[1]
        second.page_width, second.page_height = Inches(11), Inches(8.5)
        second.header.is_linked_to_previous = False
        document.save(str(tmp_path / "mixed.docx"))

        # The body can end with the properties of a section in a paragraph
        document.add_section()
        body = document.element.body
        body.remove(body[-1])
        document.save(str(tmp_path / "end.docx"))

        names = ["mixed", "one", "end", "one", "mixed"]
        self.write(tmp_path / "one.docx")
        files = [tmp_path / f"{name}.docx" for name in names]
        for landscape in (False, [False, True, True, True, False]):
            output = concatenate_docx(files, tmp_path / "all.docx", landscape=landscape)
            _, sections = self.get_sections(output)
            starts = [0, 2, 3, 6, 7]
            assert len(sections) == 9
            for start in starts[1:]:
                assert sections[start].start_type == WD_SECTION.NEW_PAGE
            for start in (0, 3, 7):
                portrait, landscape_section = list(sections)[start : start + 2]
                assert portrait.page_width.inches == 8.5
                assert portrait.different_first_page_header_footer
                (header,) = portrait.header.paragraphs
                assert header.text == "Header"
                assert header.paragraph_format.line_spacing is None
                assert portrait.first_page_header.paragraphs[0].text == "First page"
                assert landscape_section.page_width.inches == 11
                assert landscape_section.header.paragraphs[0].text == ""
            for start in (2, 6):
                section = sections[start]
                assert section.page_width.inches == (11 if landscape else 8.5)
                for header in (
                    section.header,
                    section.first_page_header,
                    section.even_page_header,
                ):
                    (paragraph,) = header.paragraphs
                    assert paragraph.text == ""
                    assert paragraph.paragraph_format.line_spacing.pt == 1

        # The first file has no properties of the last section
        files = [tmp_path / "end.docx", tmp_path / "mixed.docx"]
        output = concatenate_docx(files, tmp_path / "all.docx")
        _, sections = self.get_sections(output)
        assert len(sections) == 5
        assert sections[3].start_type == WD_SECTION.NEW_PAGE

        # A file without a page size
        document = docx.Document()
        document.element.body.remove(document.element.body[-1])
        document.save(str(tmp_path / "none.docx"))
        output = concatenate_docx(
            [tmp_path / "one.docx", tmp_path / "none.docx"],
            tmp_path / "all.docx",
            landscape=[False, True],
        )
        _, sections = self.get_sections(output)
        assert sections[1].page_width.inches == 11
        assert sections[1].page_height.inches == 8.5

    @pytest.mark.requires("docx")
    def test_empty_paragraph_between_sections(self, tmp_path):
        """A paragraph is only added below a table, as small as possible."""
        table = self.write(tmp_path / "table.docx", table=True)
        text = self.write(tmp_path / "text.docx")
        output = concatenate_docx([text, table, text], tmp_path / "all.docx")
        document, _ = self.get_sections(output)
        paragraphs = document.paragraphs
        assert [x.text for x in paragraphs] == [
            "Title text",
            "Title table",
            "",
            "Title text",
        ]
        settings = paragraphs[2].paragraph_format
        assert settings.line_spacing.pt == 1
        assert settings.space_before.pt == settings.space_after.pt == 0

    @pytest.mark.requires("docx")
    def test_content_that_cannot_be_copied(self, tmp_path):
        import docx
        from docx.oxml.shared import OxmlElement

        first = self.write(tmp_path / "1.docx")
        output = tmp_path / "all.docx"

        def check(document, message):
            path = tmp_path / "2.docx"
            document.save(str(path))
            assert concatenate_docx(path, output) == output
            output.unlink()
            with pytest.raises(ValueError, match=rf"Cannot add '.*2\.docx', {message}"):
                concatenate_docx([first, path], output)
            assert not output.exists()

        for name in ("footnote", "endnote", "comment"):
            document = docx.Document()
            run = document.add_paragraph().add_run()
            run._r.append(OxmlElement(f"w:{name}Reference"))
            check(document, f"because it has {name}s")

        document = docx.Document()
        paragraph = document.add_paragraph()._p.get_or_add_pPr()
        paragraph.get_or_add_numPr().get_or_add_numId().val = 1
        check(document, "because it has lists")

        document = docx.Document()
        document.settings.odd_and_even_pages_header_footer = True
        check(document, "because only some of the files have different page headers")

        document = docx.Document(str(self.write(tmp_path / "3.docx", color="red")))
        for blip in document.element.xpath("//a:blip"):
            blip.set(next(name for name in blip.attrib if "embed" in name), "rId99")
        check(document, "because the file refers to the missing part 'rId99'")

    @pytest.mark.requires("docx", "libreoffice")
    def test_files_of_write_docx(self, tmp_path):
        """Files keep their pages, pictures, and page headers."""

        def write(name, orientation="portrait", header=None, color=None, **page):
            content = {"df": pl.DataFrame({"x": [f"Cell {name}"]})}
            if color:
                path = tmp_path / f"{name}.png"
                Image.new("RGB", (6, 4), color).save(path)
                figure = rtf.RTFFigure(figures=path, fig_width=3, fig_height=2)
                content = {"rtf_figure": figure}
            document = rtf.RTFDocument(
                **content,
                rtf_page=rtf.RTFPage(orientation=orientation, **page),
                rtf_page_header=header and rtf.RTFPageHeader(text=header),
                rtf_title=rtf.RTFTitle(text=f"Title {name}"),
            )
            document.write_docx(tmp_path / f"{name}.docx")
            return tmp_path / f"{name}.docx"

        files = [
            write("table", header="Header"),
            write("red", "landscape", color="red"),
            write("blue", color="blue", header="Other header"),
            write("a4", width=8.27, height=11.69),
        ]
        output = concatenate_docx(
            files, tmp_path / "all.docx", landscape=[False, True, False, False]
        )
        document, sections = self.get_sections(output)
        titles = [next(iter(section.iter_inner_content())).text for section in sections]
        assert titles == ["Title table", "Title red", "Title blue", "Title a4"]
        headers = [section.header.paragraphs[0].text for section in sections]
        assert headers == ["Header", "", "Other header", ""]
        colors = self.get_colors(document.element.body, document.part)
        assert colors == [(255, 0, 0), (0, 0, 255)]

        pdf = rtf.LibreOfficeConverter().convert(output, tmp_path, "pdf").read_bytes()
        sizes = re.findall(rb"/MediaBox\s*\[\s*0 0 (\d+)[.\d]* (\d+)", pdf)
        pages = [(int(width), int(height)) for width, height in sizes]
        assert pages == [(612, 792), (792, 612), (612, 792), (595, 841)]


OUTPUT_FUNCTIONS = [
    pytest.param(assemble_rtf, ".rtf", ".txt"),
    pytest.param(assemble_docx, ".docx", ".doc", marks=pytest.mark.requires("docx")),
    pytest.param(concatenate_docx, ".docx", ".doc", marks=pytest.mark.requires("docx")),
]


@pytest.mark.parametrize(("function", "extension", "wrong"), OUTPUT_FUNCTIONS)
class TestOutputFile:
    @pytest.fixture
    def files(self, function, sample_rtf_files, request):
        if function is concatenate_docx:
            return request.getfixturevalue("sample_docx_files")
        return sample_rtf_files

    def test_extension(self, function, extension, wrong, files, tmp_path):
        output = tmp_path / f"all{extension.upper()}"
        assert function(files, output) == output

        for name in (f"all{wrong}", "all"):
            path = tmp_path / "new" / name
            with pytest.raises(ValueError, match=rf"`output_file` .* {extension}, got"):
                function(files, path)
            assert not path.parent.exists()

    def test_directory(self, function, extension, wrong, files, tmp_path):
        path = tmp_path / f"all{extension}"
        path.mkdir()
        with pytest.raises(IsADirectoryError, match="output file"):
            function(files, path)
        with pytest.raises(IsADirectoryError, match=rf"input files .*all{extension}'"):
            function([*files, path], tmp_path / f"new{extension}")


@pytest.mark.requires("docx")
@pytest.mark.parametrize("function", [assemble_docx, concatenate_docx])
@pytest.mark.parametrize("landscape", ["yes", 1, None, [True, "no"], [0, 1], "ab"])
def test_landscape_is_boolean(function, landscape, sample_docx_files, tmp_path):
    output = tmp_path / "output.docx"
    with pytest.raises(TypeError, match="`landscape` must be True or False"):
        function(sample_docx_files, output, landscape=landscape)
    assert not output.exists()


@pytest.mark.requires("docx")
@pytest.mark.parametrize(
    "landscape", [True, np.True_, (True, True), np.array([True, True])]
)
def test_landscape_of_all_files(landscape, sample_docx_files, tmp_path):
    output = concatenate_docx(
        sample_docx_files, tmp_path / "output.docx", landscape=landscape
    )
    import docx

    sections = docx.Document(str(output)).sections
    assert [section.page_width > section.page_height for section in sections] == [
        True,
        True,
    ]


@pytest.mark.requires("docx")
def test_concatenate_docx_validates_landscape_length(sample_docx_files, tmp_path):
    output_file = tmp_path / "should-not-exist.docx"
    with pytest.raises(ValueError):
        concatenate_docx(
            [str(path) for path in sample_docx_files],
            output_file,
            landscape=[True],
        )


@pytest.mark.requires("docx")
def test_concatenate_docx_single_path(sample_docx_files, tmp_path):
    output = tmp_path / "output.docx"
    assert concatenate_docx(str(sample_docx_files[0]), output) == output
    assert output.exists()


def test_concatenate_docx_empty_list(tmp_path):
    with pytest.raises(ValueError, match="Input files list cannot be empty"):
        concatenate_docx([], tmp_path / "out.docx")


@pytest.mark.requires("docx")
def test_concatenate_docx_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        concatenate_docx([tmp_path / "missing.docx"], tmp_path / "out.docx")


def _replace_in_zip(path: Path, name: str, old: bytes, new: bytes) -> None:
    """Change a file of a DOCX file."""
    with zipfile.ZipFile(path) as file:
        content = {info: file.read(info) for info in file.namelist()}
    assert old in content[name]
    content[name] = content[name].replace(old, new)
    with zipfile.ZipFile(path, "w") as file:
        for info, data in content.items():
            file.writestr(info, data)


@pytest.mark.requires("docx")
@pytest.mark.parametrize("position", [0, 1])
@pytest.mark.parametrize(
    ("kind", "reason"),
    [
        ("rtf", "Package not found"),
        ("zip", "Content_Types"),
        ("docm", "macroEnabled"),
        ("xml", "tag mismatch"),
        ("body", "no body"),
        ("crc", "Bad CRC-32"),
    ],
)
def test_concatenate_docx_other_files(
    position, kind, reason, sample_docx_files, tmp_path
):
    path = tmp_path / "other.docx"
    shutil.copy(sample_docx_files[0], path)
    if kind == "rtf":
        path.write_text("{\\rtf1 text}")
    elif kind == "zip":
        with zipfile.ZipFile(path, "w") as file:
            file.writestr("name", "text")
    elif kind == "docm":
        _replace_in_zip(
            path,
            "[Content_Types].xml",
            b"application/vnd.openxmlformats-officedocument.wordprocessingml."
            b"document.main+xml",
            b"application/vnd.ms-word.document.macroEnabled.main+xml",
        )
    elif kind == "xml":
        _replace_in_zip(path, "word/document.xml", b"</w:body>", b"")
    elif kind == "body":
        _replace_in_zip(path, "word/document.xml", b"w:body>", b"w:other>")
    else:
        _replace_in_zip(path, "word/document.xml", b"</w:body>", b"</w:body>")
        data = path.read_bytes()
        path.write_bytes(data.replace(b"</w:body>", b"</w:bodY>"))
    files = [*sample_docx_files]
    files.insert(position, path)
    with pytest.raises(ValueError, match=rf"other\.docx' cannot be read .*{reason}"):
        concatenate_docx(files, tmp_path / "out.docx")
