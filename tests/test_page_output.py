"""Page numbers, alignment with the table, borders, colors, and page setup."""

import re
from typing import Any

import polars as pl
import pytest

import rtflite as rtf
from rtflite.services.color_service import color_service
from rtflite.text_conversion import insert_page_numbers


def encode(df=None, **kwargs) -> str:
    df = pl.DataFrame({"a": ["1"], "b": ["x"]}) if df is None else df
    return rtf.RTFDocument(df=df, **kwargs).rtf_encode()


def split_pages(output: str) -> list[str]:
    return re.split(r"\\page(?![a-z])", output)


def border_styles(output: str, side: str) -> list[str]:
    """Styles of the borders on one side of each cell, or "" without a border."""
    return re.findall(rf"\\clbrdr{side}(?:\\(brdr(?!w)[a-z]+))?\\brdrw", output)


def paragraph(output: str, text: str) -> str:
    (line,) = {line for line in output.split("\n") if text in line}
    return line


def numbers(n: int) -> pl.DataFrame:
    return pl.DataFrame({"a": [str(i) for i in range(1, n + 1)]})


class TestPageNumbers:
    def test_default_header_has_space_after_page_number(self):
        output = encode(rtf_page_header=rtf.RTFPageHeader())
        assert "Page \\chpgn  of {\\field{\\*\\fldinst NUMPAGES }}" in output

    def test_numbers_of_each_page(self):
        output = encode(
            numbers(60),
            rtf_page=rtf.RTFPage(page_footnote="all"),
            rtf_page_header=rtf.RTFPageHeader(text="\\pagenumber of \\totalpage"),
            rtf_title=rtf.RTFTitle(text="\\pagenumber_hardcoding of \\totalpage"),
            rtf_footnote=rtf.RTFFootnote(text="note \\pagenumber_hardcoding"),
        )
        assert "\\qr\\fs24{\\f0 \\chpgn  of 2}" in output
        pages = split_pages(output)
        assert len(pages) == 2
        for i, page in enumerate(pages, start=1):
            assert f"{{\\f0 {i} of 2}}" in page
            assert f"{{\\f0 note {i}}}" in page
        assert "totalpage" not in output
        assert "hardcoding" not in output

    def test_hardcoded_number_in_header_is_a_field(self):
        # There is one header for all pages
        text = "\\pagenumber_hardcoding of \\totalpage"
        restart = re.compile(r"\\margl.*\n\\pgnrestart\\pgnstarts1\n")
        for name, component in (
            ("rtf_page_header", rtf.RTFPageHeader),
            ("rtf_page_footer", rtf.RTFPageFooter),
        ):
            output = encode(numbers(60), **{name: component(text=text)})
            assert "{\\f0 \\chpgn  of 2}" in output
            # The number starts again in each file of `assemble_rtf()`
            assert len(restart.findall(output)) == 1

        for text in ("\\pagenumber", "\\\\pgnhardcoding"):
            header = rtf.RTFPageHeader(text=text)
            title = rtf.RTFTitle(text="\\pagenumber_hardcoding")
            output = encode(rtf_page_header=header, rtf_title=title)
            assert "pgnrestart" not in output

    def test_numbers_without_conversion(self):
        title = rtf.RTFTitle(text="\\pgnhardcoding of \\totalpage", text_convert=False)
        assert "{\\f0 1 of 1}" in encode(rtf_title=title)

    def test_numbers_of_figures(self, tmp_path):
        from PIL import Image

        figures = [tmp_path / f"{i}.png" for i in range(2)]
        for path in figures:
            Image.new("RGB", (1, 1)).save(path)
        output = rtf.RTFDocument(
            rtf_figure=rtf.RTFFigure(figures=figures),
            rtf_page_footer=rtf.RTFPageFooter(text="of \\totalpage"),
            rtf_title=rtf.RTFTitle(text="Figure \\pagenumber_hardcoding"),
        ).rtf_encode()
        assert "{\\f0 of 2}" in output
        assert re.findall(r"Figure \d", output) == ["Figure 1", "Figure 2"]

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("\\totalpage", "9"),
            ("\\pgnhardcoding/\\totalpage.", "3/9."),
            ("\\totalpage \\b x", "9 \\b x"),
            ("\\\\totalpage", "\\\\totalpage"),
            ("\\\\\\totalpage", "\\\\9"),
            ("\\totalpages", "\\totalpages"),
            # The number is not a part of the control word before it
            ("\\tab\\totalpage", "\\tab 9"),
            ("\\tab-\\totalpage", "\\tab -9"),
            ("\\fs18-\\totalpage", "\\fs18 -9"),
            ("a-\\totalpage", "a-9"),
            ("{\\b\\fs18\\pgnhardcoding}", "{\\b\\fs18 3}"),
            ("\\tab \\pgnhardcoding", "\\tab 3"),
            ("\\pgnhardcoding\\totalpage", "39"),
            ("\\\\tab\\totalpage", "\\\\tab9"),
        ],
    )
    def test_insert_page_numbers(self, text, expected):
        assert insert_page_numbers(text, 3, 9) == expected

    def test_escaped_token_is_displayed(self):
        title = rtf.RTFTitle(text="\\\\totalpage")
        assert "{\\f0 \\\\totalpage}" in encode(rtf_title=title)


class TestTextIndentReference:
    @pytest.mark.parametrize("value", ["page", "page_margin"])
    def test_names_of_page_margin(self, value):
        for component in (rtf.RTFTitle, rtf.RTFFootnote, rtf.RTFSource):
            result = component(text="x", text_indent_reference=value)
            assert result.text_indent_reference == "page_margin"

    @pytest.mark.parametrize(
        ("col_width", "indent"), [(8.5, 360), (4, 3600), (9, 0), (10, -720)]
    )
    def test_edge_of_table(self, col_width, indent):
        page = rtf.RTFPage(orientation="landscape", col_width=col_width)
        output = encode(rtf_page=page, rtf_subline=rtf.RTFSubline(text="Subline"))
        assert f"\\li{indent}\\ri0\\ql" in paragraph(output, "Subline")

    def test_components_do_not_depend_on_each_other(self):
        # The same component is used in documents with different pages
        title = rtf.RTFTitle(text="Title", text_justification="l")
        for orientation, indent in (("landscape", 360), ("portrait", 0)):
            page = rtf.RTFPage(orientation=orientation)
            output = encode(rtf_page=page, rtf_title=title)
            assert f"\\li{indent}\\ri0" in paragraph(output, "Title")
        assert title.text_indent_left == [0]

    def test_page_header_starts_at_margin(self):
        page = rtf.RTFPage(orientation="landscape")
        output = encode(rtf_page=page, rtf_page_header=rtf.RTFPageHeader(text="Header"))
        assert "\\li0\\ri0\\qr" in paragraph(output, "Header")

    def test_table_cells_are_not_indented(self):
        page = rtf.RTFPage(orientation="landscape")
        output = encode(rtf_page=page, rtf_footnote=rtf.RTFFootnote(text="Footnote"))
        assert "\\li0\\ri0" in paragraph(output, "Footnote")

    def test_figure(self, tmp_path):
        from PIL import Image

        Image.new("RGB", (1, 1)).save(tmp_path / "figure.png")
        output = rtf.RTFDocument(
            rtf_page=rtf.RTFPage(orientation="landscape"),
            rtf_figure=rtf.RTFFigure(figures=tmp_path / "figure.png"),
            rtf_title=rtf.RTFTitle(text="Title", text_justification="l"),
            rtf_source=rtf.RTFSource(text="Source", text_justification="r"),
        ).rtf_encode()
        assert "\\li360\\ri0\\ql\\fs24{\\f0 Title" in output
        assert "\\li0\\ri360\\qr\\fs18{\\f0 Source" in output


class TestSublineBy:
    DF = pl.DataFrame(
        {
            "s": ["S1"] * 6 + ["S2"] * 6,
            "g": ["G1", "G1", "G2", "G2", "G3", "G3"] * 2,
            "id": range(1, 13),
        }
    )

    @pytest.mark.parametrize(("new_page", "rows"), [(False, [10] * 2), (True, [4] * 6)])
    def test_pages(self, new_page, rows):
        body = rtf.RTFBody(subline_by="s", page_by="g", new_page=new_page)
        pages = split_pages(encode(self.DF, rtf_body=body))
        assert [page.count("\\intbl\\row") for page in pages] == rows

    def test_label_is_encoded(self):
        df = pl.DataFrame({"g": ["Age >= 65 \u2265 \\alpha"], "v": ["a"]})
        output = encode(df, rtf_body=rtf.RTFBody(subline_by="g"))
        assert output.isascii()
        assert paragraph(output, "Age") == (
            "{\\pard\\hyphpar\\sb15\\sa15\\fi0\\li0\\ri0\\ql\\fs18"
            "{\\f0 Age \\uc1\\u8805* 65 \\uc1\\u8805* \\uc1\\u945*}\\par}"
        )

    def test_label_has_attributes_of_its_group(self):
        df = pl.DataFrame({"g": ["G1", "G1", "G2"], "v": ["a", "b", "c"]})
        body = rtf.RTFBody(subline_by="g", text_format=("b", "i", "u"))
        output = encode(df, rtf_body=body)
        assert "{\\f0\\b G1}" in output
        assert "{\\f0\\ul G2}" in output

    @pytest.mark.parametrize(("justification", "code"), [(None, "ql"), ("r", "qr")])
    def test_justification_of_labels(self, justification, code):
        body = rtf.RTFBody(
            subline_by="s", page_by="g", text_justification=justification
        )
        output = encode(self.DF, rtf_body=body)
        for label in ("S1", "G1"):
            assert f"\\{code}\\" in paragraph(output, f"{label}}}")
        assert body.text_justification == [[justification or "c"]]


@pytest.mark.parametrize("text", ["", [""], []])
@pytest.mark.parametrize(
    "name", ["title", "subline", "page_header", "page_footer", "footnote", "source"]
)
def test_attributes_of_an_empty_text(name, text):
    """A program can have a list of formats for lines that do not exist."""
    components = {
        "title": rtf.RTFTitle,
        "subline": rtf.RTFSubline,
        "page_header": rtf.RTFPageHeader,
        "page_footer": rtf.RTFPageFooter,
        "footnote": rtf.RTFFootnote,
        "source": rtf.RTFSource,
    }
    outputs = [
        encode(**{f"rtf_{name}": components[name](text=text, text_format=value)})
        for value in (["b", "i"], "b")
    ]
    assert outputs[0] == outputs[1]
    with pytest.raises(ValueError, match="text_format has length 3, expected 1 or 2"):
        component = components[name](text=["", ""], text_format=["b", "i", "u"])
        encode(**{f"rtf_{name}": component})


class TestColors:
    def test_borders_use_document_colors(self):
        body = rtf.RTFBody(
            as_colheader=False, border_color_left="red", border_color_top="blue"
        )
        output = encode(pl.DataFrame({"a": ["x"]}), rtf_body=body)
        assert "{\\colortbl;\n\\red0\\green0\\blue255;\n\\red255\\green0" in output
        assert "\\clbrdrl\\brdrs\\brdrw15\\brdrcf2\\clbrdrt" in output
        assert "\\clbrdrt\\brdrdb\\brdrw15\\brdrcf1\\clbrdrr" in output

    @pytest.mark.parametrize(
        ("name", "component", "text"),
        [
            ("rtf_column_header", rtf.RTFColumnHeader, "A | B"),
            ("rtf_footnote", rtf.RTFFootnote, "x"),
            ("rtf_source", rtf.RTFSource, "x"),
        ],
    )
    def test_borders_of_components(self, name, component, text):
        kwargs = {} if name == "rtf_column_header" else {"as_table": True}
        config = component(text=text, border_color_left="red", **kwargs)
        output = encode(**{name: config})
        assert "\\red255\\green0\\blue0;" in output
        assert "\\clbrdrl\\brdrs\\brdrw15\\brdrcf1" in output

    @pytest.mark.parametrize(
        ("body", "expected"),
        [
            ({"text_background_color": "black"}, ["\\chcbpat1\\cb1", "\\clcbpat1"]),
            ({"border_color_left": "black"}, ["\\clbrdrl\\brdrs\\brdrw15\\brdrcf1"]),
        ],
    )
    def test_black_is_in_the_table(self, body, expected):
        output = encode(rtf_body=rtf.RTFBody(**body))
        assert "{\\colortbl;\n\\red0\\green0\\blue0;\n}" in output
        for code in expected:
            assert code in output

    @pytest.mark.parametrize("use_color", [False, True])
    def test_black_is_in_the_color_table(self, use_color):
        """The default color can be white on a dark background."""

        def get_colors(word: str, **kwargs) -> list[str]:
            output = encode(
                rtf_page=rtf.RTFPage(use_color=use_color),
                rtf_body=rtf.RTFBody(as_colheader=False, **kwargs),
            )
            table = output.split("{\\colortbl")[1].split("}")[0]
            colors = table.replace("\n", "").split(";")
            return [colors[int(x)] for x in re.findall(rf"\\{word}(\d+)", output)]

        black, red = "\\red0\\green0\\blue0", "\\red255\\green0\\blue0"
        navy = "\\red0\\green0\\blue128"
        assert get_colors("cf", text_color="black") == [black, black]
        assert get_colors("cf", text_color=["black", "red"]) == [black, red]
        assert get_colors("brdrcf", border_color_left="black") == [black, black]
        for name, color in (("black", black), ("navy", navy)):
            assert get_colors("cf", text_background_color=name) == [black, black]
            assert get_colors("chcbpat", text_background_color=name) == [color, color]
        colors = {"text_color": "red", "text_background_color": ["", "navy"]}
        assert get_colors("cf", **colors) == [red, red]
        colors = {"text_color": ["red", ""], "text_background_color": "navy"}
        assert get_colors("cf", **colors) == [red, black]

    def test_use_color_writes_all_colors(self):
        page = rtf.RTFPage(use_color=True)
        for body in (rtf.RTFBody(), rtf.RTFBody(text_color=["red", "black"])):
            output = encode(rtf_page=page, rtf_body=body)
            assert output.count("\\red") == color_service.get_color_count()
        assert "{\\f0\\cf552 1}" in output
        assert "{\\f0\\cf24 x}" in output

    @pytest.mark.parametrize("word", ["cf", "cb", "chcbpat", "chcfpat", "highlight"])
    def test_color_by_number_in_text(self, word):
        """A number is the position in the table with all colors."""
        for text, has_table in (
            (f"{{\\{word}552 a}}", True),
            (f"a {{\\b\\{word}07 b}}", True),
            (f"{{\\{word}0 a}}", False),
            (f"\\\\{word}552 a", False),
            (f"\\\\\\{word}552 a", True),
        ):
            for kwargs in (
                {"df": pl.DataFrame({"x": [text]})},
                {"df": pl.DataFrame({text: ["a"]})},
                {"rtf_title": rtf.RTFTitle(text=text)},
                {"rtf_footnote": rtf.RTFFootnote(text=["a", text])},
            ):
                output = encode(**kwargs)
                assert text in output
                n_colors = color_service.get_color_count() if has_table else 0
                assert output.count("\\red") == n_colors

    def test_colors_of_first_and_last_row(self):
        # Rows without a color for the first or last row keep their color
        body = rtf.RTFBody(
            as_colheader=False,
            border_color_top="blue",
            border_color_first=["red", ""],
            border_color_bottom="blue",
        )
        df = pl.DataFrame({"a": ["1", "2"], "b": ["x", "y"]})
        output = encode(df, rtf_body=body)
        assert re.findall(r"clbrdrt\S*?brdrcf(\d)", output) == ["2", "1", "1", "1"]
        assert re.findall(r"clbrdrb\S*?brdrcf(\d)", output) == ["1"] * 4


class TestBorders:
    @pytest.mark.parametrize("header", [True, False])
    def test_no_border_around_table(self, header):
        output = encode(
            rtf_page=rtf.RTFPage(border_first="", border_last=""),
            rtf_body=rtf.RTFBody(as_colheader=header),
        )
        assert border_styles(output, "t")[:2] == ["", ""]
        assert border_styles(output, "b")[-2:] == ["", ""]

    @pytest.mark.parametrize("border", ["double", "single", ""])
    def test_table_without_rows(self, border):
        styles = {"double": "brdrdb", "single": "brdrs", "": ""}
        output = encode(
            pl.DataFrame({"a": [], "b": []}),
            rtf_page=rtf.RTFPage(border_last=border),
            rtf_column_header=[
                rtf.RTFColumnHeader(text="Header"),
                rtf.RTFColumnHeader(text="A | B"),
            ],
        )
        assert border_styles(output, "t") == ["brdrdb", "brdrs", "brdrs"]
        assert border_styles(output, "b") == ["", styles[border], styles[border]]

    def test_header_with_other_columns_of_table_without_rows(self):
        """The header has the border of the first column, and keeps its color."""
        output = encode(
            pl.DataFrame({"a": [], "b": []}),
            rtf_column_header=rtf.RTFColumnHeader(text="H", border_color_bottom="red"),
            rtf_body=rtf.RTFBody(border_last=["dash", "dot"]),
            rtf_footnote=rtf.RTFFootnote(text="Footnote"),
        )
        assert border_styles(output, "b") == ["brdrdash", "brdrdb"]
        assert "\\clbrdrb\\brdrdash\\brdrw15\\brdrcf" in output

    @pytest.mark.parametrize(
        "text, body, expected",
        [
            ("A | B", {"border_last": ["dash", "dot"]}, ["red", "blue"]),
            ("A | B | C", {"border_last": ["dash", "dot"]}, ["red", "blue", "gold"]),
            ("A | B", {"border_color_last": ["", "green"]}, ["red", "green"]),
            ("A | B | C", {"border_color_last": ["green", ""]}, ["green"] * 3),
        ],
    )
    def test_header_colors_of_table_without_rows(self, text, body, expected):
        """The header keeps its colors where the body has no color."""
        colors = ["red", "blue", "gold"][: len(text.split("|"))]
        output = encode(
            pl.DataFrame({"a": [], "b": []}),
            rtf_page=rtf.RTFPage(use_color=True),
            rtf_column_header=rtf.RTFColumnHeader(
                text=text, border_color_bottom=colors
            ),
            rtf_body=rtf.RTFBody(**body),
            rtf_footnote=rtf.RTFFootnote(text="Footnote"),
        )
        header = output[: output.index("Footnote")]
        index = re.findall(r"\\clbrdrb\\brdr\w+\\brdrw15\\brdrcf(\d+)", header)
        assert index == [str(color_service.get_color_index(c)) for c in expected]

    @pytest.mark.parametrize("border_last", ["double", "dash", ""])
    @pytest.mark.parametrize("page_color", [None, "", "gold"])
    @pytest.mark.parametrize(
        "body_color",
        [{}, {"border_color_last": "red"}, {"border_color_last": ["", "blue"]}],
    )
    @pytest.mark.parametrize("footnote", [None, rtf.RTFFootnote(text="Footnote")])
    def test_last_border_without_rows(
        self, border_last, page_color, body_color, footnote
    ):
        """The last border is the same as in a table with one row."""
        borders: dict[str, Any] = {
            "border_bottom": "dot",
            "border_color_bottom": ["green", ""],
        }
        body = rtf.RTFBody(**borders, **body_color)

        def get_last_border(n_rows):
            output = encode(
                pl.DataFrame({"a": ["1"] * n_rows, "b": ["x"] * n_rows}),
                rtf_page=rtf.RTFPage(
                    use_color=True,
                    border_last=border_last,
                    border_color_last=page_color,
                ),
                rtf_column_header=rtf.RTFColumnHeader(text=["A", "B"], **borders),
                rtf_body=body,
                rtf_footnote=footnote,
            )
            rows = output.split("\\trowd")
            last_row = rows[-1 if footnote is None else -2]
            return re.findall(r"\\clbrdrb.*?(?=\\clvertal)", last_row)

        assert len(get_last_border(0)) == 2
        assert get_last_border(0) == get_last_border(1)

    def test_column_headers_and_none(self):
        """The headers of several tables are lists."""
        header = rtf.RTFColumnHeader(text=["A", "B"])
        tables = [pl.DataFrame({"a": ["1"], "b": ["x"]})] * 2
        bodies = [rtf.RTFBody()] * 2
        output = encode(tables, rtf_body=bodies, rtf_column_header=[[header], None])
        assert output.count("\\trowd") == 3
        with pytest.raises(ValueError, match=r"for example `\[\[header\], None\]`"):
            encode(tables, rtf_body=bodies, rtf_column_header=[header, None])

    def test_no_column_header(self):
        """`None` is no header, also without a list for each table."""
        for header in ([None], [[None]], []):
            output = encode(rtf_column_header=header)
            assert output.count("\\trowd") == 1

    @pytest.mark.parametrize("n_rows", [0, 1])
    def test_empty_page_color_keeps_color_of_row(self, n_rows):
        """An empty color of the page does not remove the color of the row."""
        document = rtf.RTFDocument(
            df=pl.DataFrame({"a": ["x"] * n_rows}, schema={"a": pl.String}),
            rtf_page=rtf.RTFPage(border_color_first="", border_color_last=""),
            rtf_column_header=rtf.RTFColumnHeader(
                text="A", border_color_top="red", border_color_bottom="blue"
            ),
            rtf_body=rtf.RTFBody(border_color_bottom="blue"),
        )
        rows = re.findall(r"\\clbrdr.*cellx", document.rtf_encode())
        assert re.search(r"\\clbrdrt\\brdrdb\\brdrw15\\brdrcf\d", rows[0])
        assert re.search(r"\\clbrdrb\\brdrdb\\brdrw15\\brdrcf\d", rows[-1])

    def test_footnote_of_table_without_rows(self):
        output = encode(
            pl.DataFrame({"a": [], "b": []}),
            rtf_footnote=rtf.RTFFootnote(text="Footnote"),
        )
        assert border_styles(output, "b") == ["brdrs", "brdrs", "brdrdb"]

    @pytest.mark.parametrize("component", ["footnote", "source"])
    @pytest.mark.parametrize(
        "attributes",
        [
            {"border_bottom": "single", "border_color_bottom": "red"},
            {"border_bottom": ["single"] * 2, "border_color_bottom": ["red"] * 2},
            {"border_bottom": ["single", ""], "border_color_bottom": ["red", "green"]},
        ],
    )
    def test_closing_border_of_footnote_and_source(self, component, attributes):
        cls = {"footnote": rtf.RTFFootnote, "source": rtf.RTFSource}[component]
        text = cls(text=["1", "2"], as_table=True, **attributes)
        output = encode(
            rtf_page=rtf.RTFPage(border_last="double", border_color_last="blue"),
            **{f"rtf_{component}": text},
        )
        *_, last = re.findall(r"clbrdrb\\(brdr\w+?)\\brdrw15\\brdrcf(\d+)", output)
        colors = re.findall(r"\\red(\d+)\\green(\d+)\\blue(\d+);", output)
        assert last[0] == "brdrdb"
        assert colors[int(last[1]) - 1] == ("0", "0", "255")


class TestPageSetup:
    @pytest.mark.parametrize("orientation", ["portrait", "landscape"])
    def test_same_on_each_page(self, orientation):
        size = {"width": 8.27, "height": 11.69}
        if orientation == "landscape":
            size = {"width": 11.69, "height": 8.27}
        page = rtf.RTFPage(orientation=orientation, **size)
        lines = encode(numbers(90), rtf_page=page).split("\n")

        for control, landscape in (("paperw", True), ("margl", False)):
            setup = [line for line in lines if f"\\{control}" in line]
            assert len(setup) > 2
            assert len(set(setup)) == 1
            assert ("\\landscape" in setup[0]) == (
                landscape and orientation == "landscape"
            )

    def test_figure_size_is_rounded(self, tmp_path):
        from PIL import Image

        Image.new("RGB", (1, 1)).save(tmp_path / "figure.png")
        figure = rtf.RTFFigure(
            figures=tmp_path / "figure.png", fig_width=8.27, fig_height=1.1
        )
        output = rtf.RTFDocument(rtf_figure=figure).rtf_encode()
        assert "\\picwgoal11909\\pichgoal1584" in output
