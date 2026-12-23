"""Invalid arguments are errors that name the argument."""

import re

import polars as pl
import pytest
from pydantic import ValidationError

import rtflite as rtf
from rtflite.core.constants import RTFConstants

COMPONENTS = [
    rtf.RTFPage,
    rtf.RTFPageHeader,
    rtf.RTFPageFooter,
    rtf.RTFTitle,
    rtf.RTFSubline,
    rtf.RTFColumnHeader,
    rtf.RTFBody,
    rtf.RTFFootnote,
    rtf.RTFSource,
    rtf.TableAttributes,
]


@pytest.fixture
def df():
    return pl.DataFrame({"a": ["1", "2"], "b": ["x", "y"], "c": ["p", "q"]})


@pytest.fixture
def figure(tmp_path):
    path = tmp_path / "figure.png"
    path.write_bytes(b"")
    return path


def body_cells(df, pattern, **kwargs):
    """Get what a pattern matches in each cell of the table body."""
    document = rtf.RTFDocument(
        df=df, rtf_body=rtf.RTFBody(as_colheader=False, **kwargs)
    )
    matches = re.findall(pattern, document.rtf_encode())
    return [matches[i : i + df.width] for i in range(0, len(matches), df.width)]


@pytest.mark.parametrize("component", COMPONENTS)
class TestUnknownArguments:
    def test_argument(self, component):
        with pytest.raises(ValidationError, match="text_justifcation"):
            component(text_justifcation="l")

    def test_assignment(self, component):
        instance = component()
        with pytest.raises(ValidationError, match="text_justifcation"):
            instance.text_justifcation = "l"


def test_unknown_argument_of_document(df):
    with pytest.raises(ValidationError, match="rtf_titel"):
        rtf.RTFDocument(df=df, rtf_titel=rtf.RTFTitle(text="Title"))


def test_unknown_argument_of_figure(figure):
    with pytest.raises(ValidationError, match="width"):
        rtf.RTFFigure(figures=figure, width=5)


INVALID_VALUES = [
    (rtf.RTFPage, "orientation", "sideways"),
    (rtf.RTFPage, "width", 0),
    (rtf.RTFPage, "width", "wide"),
    (rtf.RTFPage, "height", -1),
    (rtf.RTFPage, "nrow", 0),
    (rtf.RTFPage, "col_width", 0),
    (rtf.RTFPage, "margin", [-1] * 6),
    (rtf.RTFPage, "margin", [1] * 5),
    (rtf.RTFPage, "border_first", "invalid"),
    (rtf.RTFPage, "border_last", "invalid"),
    (rtf.RTFPage, "page_title", "none"),
    (rtf.RTFPage, "page_footnote", "none"),
    (rtf.RTFPage, "page_source", "none"),
    (rtf.RTFTitle, "text", 1),
    (rtf.RTFTitle, "text_indent_reference", "margin"),
    (rtf.RTFTitle, "text_font", 11),
    (rtf.RTFTitle, "text_font_size", 0),
    (rtf.RTFTitle, "text_format", ["b", "x"]),
    (rtf.RTFTitle, "text_color", "redd"),
    (rtf.RTFTitle, "text_background_color", "redd"),
    (rtf.RTFTitle, "text_justification", "left"),
    (rtf.RTFTitle, "text_space", 0),
    (rtf.RTFTitle, "text_justification", [["l", "c"], ["r", "c"]]),
    (rtf.RTFFootnote, "text_justification", [["l", "c"], ["r", "c"]]),
    (rtf.RTFFootnote, "as_table", 1),
    (rtf.RTFBody, "border_left", "invalid"),
    (rtf.RTFBody, "border_color_left", "redd"),
    (rtf.RTFBody, "border_width", 0),
    (rtf.RTFBody, "cell_height", -1),
    (rtf.RTFBody, "cell_nrow", 0),
    (rtf.RTFBody, "cell_justification", "j"),
    (rtf.RTFBody, "cell_vertical_justification", "left"),
    (rtf.RTFBody, "col_rel_width", [1, -1]),
    (rtf.RTFBody, "col_rel_width", [1, float("nan")]),
    (rtf.RTFBody, "pageby_row", "row"),
    (rtf.RTFBody, "text_justification", [["l", "c", "r"], ["r"]]),
    (rtf.RTFBody, "text_justification", {"a": "l"}),
    (rtf.RTFColumnHeader, "border_top", "invalid"),
]


@pytest.mark.parametrize(("component", "name", "value"), INVALID_VALUES)
class TestInvalidValues:
    def test_argument(self, component, name, value):
        with pytest.raises(ValidationError, match=rf"\n{name}\b"):
            component(**{name: value})

    def test_assignment(self, component, name, value):
        instance = component()
        previous = instance.model_copy()
        with pytest.raises(ValidationError, match=rf"\n{name}\b"):
            setattr(instance, name, value)
        assert instance == previous


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("fig_width", 0),
        ("fig_height", [5, -1]),
        ("fig_align", "top"),
        ("fig_pos", "below"),
        ("figures", None),
        ("figures", []),
    ],
)
def test_invalid_figure(figure, name, value):
    with pytest.raises(ValidationError, match=rf"\n{name}\b"):
        rtf.RTFFigure(**{"figures": figure, name: value})


def test_message_has_allowed_values():
    with pytest.raises(ValidationError, match="'gray'.*Must be one of: 'single', "):
        rtf.RTFBody(border_left="gray")


def test_invalid_assignment_to_document(df):
    document = rtf.RTFDocument(df=df)
    for name, value in [
        ("df", None),
        ("df", [df, df]),
        ("rtf_body", rtf.RTFBody(page_by="z")),
        ("rtf_body", rtf.RTFBody(col_rel_width=[1, 2])),
    ]:
        with pytest.raises(ValidationError):
            setattr(document, name, value)
    assert document.df is df
    assert document.rtf_encode() == rtf.RTFDocument(df=df).rtf_encode()


class TestShape:
    """A value for each cell, column, row, or line of text."""

    JUSTIFICATION = r"\\q([lcrj])\\fs18"

    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("l", ["lll", "lll"]),
            (["l", "c", "r"], ["lcr", "lcr"]),
            (("l", "r"), ["lll", "rrr"]),
            ([["l"], ["r"]], ["lll", "rrr"]),
            ([["l", "c", "r"], ["r", "c", "l"]], ["lcr", "rcl"]),
            ([("l", "c", "r"), ("r", "c", "l")], ["lcr", "rcl"]),
            (pl.DataFrame({"a": ["l", "r"], "b": "c", "c": "c"}), ["lcc", "rcc"]),
        ],
    )
    def test_body(self, df, value, expected):
        cells = body_cells(df, self.JUSTIFICATION, text_justification=value)
        assert ["".join(row) for row in cells] == expected

    @pytest.mark.parametrize(
        ("value", "message"),
        [
            (["l", "r"], "has length 2, expected 1 or 3"),
            (["l", "c", "r"] * 2, "has length 6, expected 1 or 3"),
            (("l", "c", "r"), "has 3 rows, expected 1 or 2"),
            ([["l", "r"], ["l", "r"]], "has length 2, expected 1 or 3"),
        ],
    )
    def test_wrong_length_for_body(self, df, value, message):
        body = rtf.RTFBody(text_justification=value)
        with pytest.raises(
            ValidationError, match=f"rtf_body.text_justification {message}"
        ):
            rtf.RTFDocument(df=df, rtf_body=body)

        with pytest.raises(
            ValidationError, match=rf"rtf_body\[1\].text_justification {message}"
        ):
            rtf.RTFDocument(df=[df, df], rtf_body=[rtf.RTFBody(), body])

    def test_wrong_length_after_construction(self, df):
        """Components can be changed after they were added to a document."""
        document = rtf.RTFDocument(df=df)
        document.rtf_body.text_justification = ["l", "r"]
        with pytest.raises(ValueError, match="rtf_body.text_justification has"):
            document.rtf_encode()

    def test_empty_data(self, df):
        document = rtf.RTFDocument(
            df=df.clear(), rtf_body=rtf.RTFBody(text_format=(), text_color="red")
        )
        assert "{\\f0 a}\\cell" in document.rtf_encode()

    def test_rows_on_several_pages(self):
        """The values of a row stay with the row if it is not on the first page."""
        formats = ["b", "", "i", "", "u", "s"]
        df = pl.DataFrame({"a": [f"r{i}" for i in range(6)], "b": ["x"] * 6})
        for rtf_page, page_by in [
            (rtf.RTFPage(nrow=3), None),
            (rtf.RTFPage(), "b"),
            (rtf.RTFPage(nrow=4), "b"),
        ]:
            output = rtf.RTFDocument(
                df=df,
                rtf_page=rtf_page,
                rtf_body=rtf.RTFBody(text_format=tuple(formats), page_by=page_by),
            ).rtf_encode()
            assert re.findall(r"\{\\f0(\S*) r\d\}", output) == [
                RTFConstants.FORMAT_CODES[value] for value in formats
            ]

    @pytest.mark.parametrize("value", [["l", "r"], ["l", "c", "r"]])
    def test_removed_columns(self, df, value):
        """Values can be for the columns of the data or of the table."""
        output = rtf.RTFDocument(
            df=df,
            rtf_column_header=rtf.RTFColumnHeader(text_justification=value),
            rtf_body=rtf.RTFBody(subline_by="b", text_justification=value),
        ).rtf_encode()
        assert re.findall(r"\\q(.)\\fs18\{\\f0 [^}]*\}\\cell", output) == ["l", "r"] * 4

    @pytest.mark.parametrize("convert", [list, tuple])
    @pytest.mark.parametrize(
        "component", [rtf.RTFTitle, rtf.RTFSubline, rtf.RTFFootnote, rtf.RTFSource]
    )
    def test_lines_of_text(self, df, component, convert):
        def encode(text, justification):
            name = component.__name__.removeprefix("RTF").lower()
            argument = component(text=text, text_justification=convert(justification))
            return rtf.RTFDocument(df=df, **{f"rtf_{name}": argument}).rtf_encode()

        output = encode(["T1", "T2"], ["l", "r"])
        lines = re.findall(r"\\q(.)\\fs\d+\{\\f0 (T.)\}(?:\\par|\\cell)", output)
        assert lines == [("l", "T1"), ("r", "T2")]

        with pytest.raises(
            ValidationError, match="text_justification has length 2, expected 1 or 3"
        ):
            encode(["T1", "T2", "T3"], ["l", "r"])

    def test_header(self, df):
        def encode(value):
            header = rtf.RTFColumnHeader(text="A | B", text_justification=value)
            output = rtf.RTFDocument(df=df, rtf_column_header=header).rtf_encode()
            return re.findall(r"\\q(.)\\fs18\{\\f0 [AB]\}", output)

        assert encode(["l", "r"]) == encode(("l", "r")) == ["l", "r"]
        for value in (["l", "c", "r"], [["l"], ["r"]]):
            with pytest.raises(
                ValidationError, match=r"rtf_column_header\[0\].text_justification has"
            ):
                encode(value)


class TestVocabulary:
    @pytest.mark.parametrize(
        ("style", "code"),
        [
            ("dot", r"\brdrdot"),
            ("dash", r"\brdrdash"),
            ("small dash", r"\brdrdashsm"),
            ("dot dash", r"\brdrdashd"),
            ("dot dot", r"\brdrdashdd"),
            ("striped", r"\brdrdashdotstr"),
            ("engraved", r"\brdrengrave"),
        ],
    )
    def test_border_style(self, df, style, code):
        cells = body_cells(df, r"\\clbrdrl(\\brdr[a-z]+)\\brdrw", border_left=style)
        assert cells == [[code] * 3] * 2
        assert rtf.RTFPage(border_first=style).border_first == (
            RTFConstants.BORDER_STYLE_ALIASES.get(style, style)
        )

    def test_vertical_justification(self, df):
        pattern = r"\\clvertal([tcb])\\cellx"
        assert body_cells(df, pattern, cell_vertical_justification="middle") == (
            body_cells(df, pattern, cell_vertical_justification="center")
        )

    @pytest.mark.parametrize(
        ("value", "code"), [("l", "l"), ("c", "c"), ("r", "r"), ("d", "j"), ("j", "j")]
    )
    def test_text_justification(self, df, value, code):
        cells = body_cells(df, r"\\q([a-z])\\fs18\{", text_justification=value)
        assert cells == [[code] * 3] * 2

    def test_font_table(self, df):
        assert r"\ffroman" not in rtf.RTFDocument(df=df).rtf_encode()


@pytest.mark.parametrize(("size", "code"), [(9, 18), (9.5, 19), (10.25, 20)])
def test_font_size(df, size, code):
    cells = body_cells(df, r"\\fs(\d+)\{", text_font_size=size)
    assert cells == [[str(code)] * 3] * 2


def test_reusing_lists_does_not_share_state():
    borders = ["single", "", "double"]
    body = rtf.RTFBody(border_top=borders)
    borders[0] = "invalid"
    assert body.border_top == [["single", "", "double"]]
