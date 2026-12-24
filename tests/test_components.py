"""Arguments of the components: default values, assignments, copies, and wrong types."""

import copy
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from PIL import Image

import rtflite as rtf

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
]
DATA = pl.DataFrame({"g": ["A", "A", "B"], "x": ["1", "2", "3"]})


@pytest.fixture
def figure(tmp_path: Path) -> Path:
    path = tmp_path / "figure.png"
    Image.new("RGB", (4, 4), "red").save(path)
    return path


@pytest.mark.parametrize("component", COMPONENTS)
def test_none_is_the_default(component):
    """A function with optional arguments can give them to a component."""
    default = component()
    assert component(**dict.fromkeys(component.model_fields)) == default
    for name in component.model_fields:
        assert component(**{name: None}) == default
        assigned = component()
        setattr(assigned, name, None)
        assert assigned == default
    with pytest.raises(ValueError, match="text_justifcation"):
        component(text_justifcation=None)


def test_none_is_the_default_of_a_figure(figure):
    sizes = dict.fromkeys(("fig_width", "fig_height", "fig_align"))
    assert rtf.RTFFigure(figures=figure, **sizes) == rtf.RTFFigure(figures=figure)


@pytest.mark.parametrize("data", [DATA, [DATA, DATA]])
def test_none_is_the_default_of_a_document(data):
    body = rtf.RTFBody() if isinstance(data, pl.DataFrame) else [rtf.RTFBody()] * 2
    expected = rtf.RTFDocument(df=data, rtf_body=body).rtf_encode()
    names = set(rtf.RTFDocument.model_fields) - {"df", "rtf_body"}
    document = rtf.RTFDocument(df=data, rtf_body=body, **dict.fromkeys(names))
    assert document.rtf_encode() == expected

    page = rtf.RTFPage(orientation="landscape")
    header = rtf.RTFColumnHeader(text="A | B")
    document = rtf.RTFDocument(
        df=data, rtf_body=body, rtf_page=page, rtf_column_header=header
    )
    assert document.rtf_encode() != expected
    document.rtf_page = None
    document.rtf_column_header = None
    assert document.rtf_encode() == expected

    if isinstance(data, pl.DataFrame):
        assert rtf.RTFDocument(df=data, rtf_body=None).rtf_encode() == expected


@pytest.mark.parametrize(
    ("component", "values"),
    [
        (rtf.RTFPage, {"orientation": "landscape"}),
        (rtf.RTFPage, {"width": 11}),
        (rtf.RTFPage, {"nrow": 20, "orientation": "landscape", "margin": [1] * 6}),
        (rtf.RTFPage, {"col_width": 5, "width": 7}),
        (rtf.RTFFootnote, {"text": "Note", "as_table": False}),
        (rtf.RTFSource, {"text": "Source", "as_table": True}),
        (rtf.RTFSource, {"border_left": "double", "as_table": True}),
        (rtf.RTFBody, {"page_by": "g", "new_page": True}),
        (rtf.RTFTitle, {"text": ["a", "b"], "text_format": ["b", "i"]}),
    ],
)
def test_assignment_is_like_the_constructor(component, values):
    expected = component(**values)
    assigned = component()
    for name, value in values.items():
        setattr(assigned, name, value)
    assert assigned == expected

    # Back to the default values
    for name in reversed(values):
        setattr(assigned, name, None)
    assert assigned == component()


def test_assignment_to_a_component_of_a_document():
    document = rtf.RTFDocument(df=DATA)
    document.rtf_page.orientation = "landscape"
    document.rtf_body.page_by = "g"
    document.rtf_title = rtf.RTFTitle(text="Title")
    expected = rtf.RTFDocument(
        df=DATA,
        rtf_page=rtf.RTFPage(orientation="landscape"),
        rtf_body=rtf.RTFBody(page_by="g"),
        rtf_title=rtf.RTFTitle(text="Title"),
    )
    assert document.rtf_encode() == expected.rtf_encode()


@pytest.mark.parametrize(
    "kwargs",
    [
        {"df": DATA},
        {"df": DATA, "rtf_body": rtf.RTFBody(page_by="g")},
        {"df": DATA, "rtf_body": rtf.RTFBody(page_by="g", text_justification="c")},
        {
            "df": DATA,
            "rtf_page": rtf.RTFPage(orientation="landscape", nrow=8),
            "rtf_title": rtf.RTFTitle(text=["a", "b"], text_format=["b", "i"]),
            "rtf_column_header": [
                rtf.RTFColumnHeader(text="Group | Value"),
                rtf.RTFColumnHeader(),
            ],
            "rtf_footnote": rtf.RTFFootnote(text="Note", as_table=False),
            "rtf_source": rtf.RTFSource(text="Source"),
        },
        {"df": [DATA, DATA], "rtf_body": [rtf.RTFBody(), rtf.RTFBody(page_by="g")]},
        {
            "df": [DATA, DATA],
            "rtf_body": [rtf.RTFBody(), rtf.RTFBody()],
            "rtf_column_header": [[rtf.RTFColumnHeader(text="a | b")], None],
        },
        {"rtf_footnote": rtf.RTFFootnote(text="Note")},
    ],
)
def test_copies_of_a_document(kwargs, figure):
    if "df" not in kwargs:
        kwargs = kwargs | {"rtf_figure": rtf.RTFFigure(figures=figure)}
    document = rtf.RTFDocument(**kwargs)
    copies = [
        rtf.RTFDocument(**document.model_dump()),
        rtf.RTFDocument.model_validate(document.model_dump()),
        document.model_copy(deep=True),
        copy.deepcopy(document),
        pickle.loads(pickle.dumps(document)),
    ]
    for other in copies:
        assert other.rtf_encode() == document.rtf_encode()

    # The components of the copy also have the defaults that depend on other values
    copies[0].rtf_page.orientation = "landscape"
    document.rtf_page.orientation = "landscape"
    assert copies[0].rtf_encode() == document.rtf_encode()


def test_dictionary_of_a_component():
    assert rtf.RTFPage().model_dump() == {}
    page = rtf.RTFPage(orientation="landscape", nrow=20)
    assert page.model_dump() == {"orientation": "landscape", "nrow": 20}
    assert rtf.RTFPage.model_validate_json(page.model_dump_json()) == page


@pytest.mark.parametrize(
    "component",
    [
        rtf.RTFPageHeader,
        rtf.RTFPageFooter,
        rtf.RTFTitle,
        rtf.RTFSubline,
        rtf.RTFColumnHeader,
        rtf.RTFFootnote,
        rtf.RTFSource,
    ],
)
def test_column_as_text(component):
    """In r2rtf, a column of a data frame is a text with several lines."""
    values = ["Line 1", "Line 2"]
    expected = component(text=values)
    columns = [
        pl.Series(values),
        pl.Series(values, dtype=pl.Categorical),
        pd.Series(values, index=[5, 7]),
        np.array(values),
        tuple(values),
    ]
    for column in columns:
        assert component(text=column) == expected

    for value in (5, pl.Series([1, 2]), {"a": "b"}, np.array([values])):
        with pytest.raises(ValueError, match=r"\ntext\b"):
            component(text=value)
    if component is not rtf.RTFColumnHeader:
        for frame in (pl.DataFrame({"a": values}), pd.DataFrame({"a": values})):
            with pytest.raises(ValueError, match=r"\ntext\b"):
                component(text=frame)


@pytest.mark.parametrize("name", ["group_by", "page_by", "subline_by"])
def test_column_names_of_a_data_frame(name):
    expected = rtf.RTFBody(**{name: ["g"]})
    for value in ("g", ("g",), DATA.to_pandas().columns[:1], np.array(["g"])):
        assert rtf.RTFBody(**{name: value}) == expected


@pytest.mark.parametrize(
    "component",
    [
        rtf.RTFPageHeader,
        rtf.RTFPageFooter,
        rtf.RTFTitle,
        rtf.RTFSubline,
        rtf.RTFFootnote,
        rtf.RTFSource,
    ],
)
def test_nested_values_for_lines(component):
    """The second value was dropped without an error."""
    with pytest.raises(ValueError, match="text_font\n.*got nested lists"):
        component(text=["A", "B"], text_font=[[[1, 4]]])
    assert component(text=["A", "B"], text_font=[[1, 4]]) == component(
        text=["A", "B"], text_font=[1, 4]
    )


def test_empty_column_widths():
    for kwargs in (
        {"rtf_body": rtf.RTFBody(col_rel_width=[])},
        {"rtf_column_header": rtf.RTFColumnHeader(col_rel_width=[])},
    ):
        with pytest.raises(ValueError, match="col_rel_width has length 0, expected 1"):
            rtf.RTFDocument(df=DATA, **kwargs)


def test_components_of_tables_with_a_figure(figure):
    """r2rtf also has an error for `rtf_body()` of a figure."""
    rtf_figure = rtf.RTFFigure(figures=figure)
    for kwargs in (
        {"rtf_body": rtf.RTFBody(text_format="b")},
        {"rtf_column_header": rtf.RTFColumnHeader(text="Column A")},
    ):
        (name,) = kwargs
        with pytest.raises(ValueError, match=f"`{name}` is for tables"):
            rtf.RTFDocument(rtf_figure=rtf_figure, **kwargs)
        document = rtf.RTFDocument(rtf_figure=rtf_figure, **{name: None})
        assert document == rtf.RTFDocument(rtf_figure=rtf_figure)


def test_columns_assigned_after_construction():
    """The document is checked again when it is encoded."""
    document = rtf.RTFDocument(df=DATA)
    document.rtf_body.page_by = ["g", "x"]
    with pytest.raises(ValueError, match="All columns of df are in `page_by`"):
        document.rtf_encode()
    document.rtf_body.page_by = None
    document.rtf_body.group_by = ["missing"]
    with pytest.raises(ValueError, match="`group_by` column missing not found"):
        document.rtf_encode()


def test_wrong_types_of_functions(tmp_path):
    text = tmp_path / "notes.txt"
    text.write_text("x")
    with pytest.raises(ValueError, match="Unsupported image format: .*notes.txt"):
        rtf.RTFFigure(figures=text)
    for function, name in (
        (lambda: rtf.rtf_read_figure(None), "file_paths"),
        (lambda: rtf.assemble_rtf(None, tmp_path / "out.rtf"), "input_files"),
        (lambda: rtf.get_string_width(None), "text"),
        (
            lambda: rtf.RTFDocument(df=DATA).write_pdf(
                tmp_path / "out.pdf", converter="/usr/bin/soffice"
            ),
            "converter",
        ),
    ):
        with pytest.raises(TypeError, match=f"`{name}` must be"):
            function()
    for font_size in (0, -1, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="`font_size` must be"):
            rtf.get_string_width("a", font_size=font_size)


def test_types_of_arguments(figure: Path) -> None:
    """mypy accepts single values. It checks only functions with annotations."""
    title = rtf.RTFTitle(text="a", text_font=2, text_format="b")
    assert title.text_font == [2]
    for component in (
        rtf.RTFPageHeader(text="a", text_font=2),
        rtf.RTFPageFooter(text="a", text_font=2),
        rtf.RTFSubline(text="a", text_font=2),
        rtf.RTFFootnote(text="a", text_font=2),
        rtf.RTFSource(text="a", text_font=2),
        rtf.RTFColumnHeader(text="a", text_font=2),
        rtf.RTFBody(text_font=2),
        rtf.RTFPage(margin=(1, 1, 1, 1, 1, 1)),
        rtf.RTFFigure(figures=figure, fig_width=2),
    ):
        assert component == type(component)(**component.model_dump())
