"""Arguments of the components: default values, assignments, copies, and wrong types."""

import copy
import pickle
from ast import literal_eval
from pathlib import Path

import numpy as np
import polars as pl
import pydantic
import pytest
from PIL import Image
from pydantic import ConfigDict, ValidationError

import rtflite as rtf

from .conftest import import_module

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


def test_modified_default_values(figure):
    """A default value that is modified, and not assigned, is a value of the user."""
    page = rtf.RTFPage()
    page.margin[0] = 3
    page.nrow = 30
    assert page.margin[0] == 3
    page.orientation = "landscape"
    assert page.margin[0] == 3
    assert page.width == 11

    document = rtf.RTFDocument(df=DATA)
    document.rtf_body.text_font_size[0][0] = 14.0
    assert rtf.RTFBody(**document.rtf_body.model_dump()).text_font_size == [[14]]
    copied = rtf.RTFDocument(**document.model_dump())
    assert copied.rtf_encode() == document.rtf_encode()
    document.rtf_body.text_font_size = None
    assert document.rtf_encode() == rtf.RTFDocument(df=DATA).rtf_encode()

    # Also for attributes with other default values for the labels of groups
    for name, value in (("text_justification", "r"), ("border_top", "double")):
        document = rtf.RTFDocument(df=DATA, rtf_body=rtf.RTFBody(page_by="g"))
        getattr(document.rtf_body, name)[0][0] = value
        body = rtf.RTFBody(page_by="g", **{name: value})
        expected = rtf.RTFDocument(df=DATA, rtf_body=body)
        assert document.rtf_encode() == expected.rtf_encode()

    # Other default values are not values of the user
    components = [component() for component in COMPONENTS]
    for component in (*components, rtf.RTFFigure(figures=figure)):
        assert component.model_dump().keys() == component.model_fields_set


def test_subclass_with_other_arguments():
    class StudyFootnote(rtf.RTFFootnote):
        def __init__(self, study, **data):
            super().__init__(text=f"Study {study}", **data)
            self.text_format = "b"

    footnote = StudyFootnote("001", text_font=4)
    footnote.as_table = False
    footnote.text_font = None
    expected = rtf.RTFFootnote(text="Study 001", text_format="b", as_table=False)
    assert footnote.model_dump() == expected.model_dump()
    assert footnote.border_left == expected.border_left
    assert type(footnote) is StudyFootnote


def test_frozen_subclass():
    class FrozenPage(rtf.RTFPage):
        model_config = ConfigDict(frozen=True)

    page = FrozenPage(nrow=9)
    for name, value in (("nrow", 5), ("nrow", None), ("orientation", "landscape")):
        with pytest.raises(ValidationError, match="Instance is frozen"):
            setattr(page, name, value)
    assert page == FrozenPage(nrow=9)


def test_rejected_assignment_to_a_document():
    """The values that are set by the user are the same as before."""
    tables = {"df": [DATA, DATA], "rtf_body": [rtf.RTFBody(), rtf.RTFBody()]}
    document = rtf.RTFDocument(**tables)
    expected = document.rtf_encode()
    headers = [[rtf.RTFColumnHeader(text="a | b")], None, None]
    for name, value in (("rtf_column_header", headers), ("df", DATA)):
        with pytest.raises(ValueError):
            setattr(document, name, value)
        assert document.model_fields_set == set(tables)
        assert document.rtf_encode() == expected
    with pytest.raises(ValueError, match="rtf_body must be a single RTFBody"):
        document.df = DATA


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


# Pydantic 2.1 cannot create the schema of `rows_per_page`
needs_schema_of_body = pytest.mark.skipif(
    pydantic.VERSION.startswith("2.1."), reason="needs Pydantic 2.2"
)


def get_schema_defaults(schema):
    fields = schema["properties"].items()
    return {name: field["default"] for name, field in fields if "default" in field}


@needs_schema_of_body
@pytest.mark.parametrize("component", COMPONENTS)
def test_defaults_in_the_schema(component):
    """The API reference displays the schema. It had the defaults of the base class."""
    schema = component.model_json_schema()
    assert get_schema_defaults(schema) == dict(component())


def test_defaults_in_the_schema_of_a_figure(figure):
    defaults = get_schema_defaults(rtf.RTFFigure.model_json_schema())
    assert defaults | {"figures": [figure]} == dict(rtf.RTFFigure(figures=figure))


@needs_schema_of_body
def test_defaults_in_the_schema_of_a_document():
    components = rtf.RTFDocument.model_json_schema()["$defs"]
    for component in COMPONENTS:
        schema = components[component.__name__]
        assert get_schema_defaults(schema) == dict(component())


def test_defaults_in_the_schema_of_a_subclass():
    class StudyTitle(rtf.RTFTitle):
        study: str = "001"

        @classmethod
        def _get_defaults(cls, given):
            return super()._get_defaults(given) | {"text_font_size": [8]}

    defaults = get_schema_defaults(StudyTitle.model_json_schema())
    assert defaults == dict(StudyTitle())
    assert defaults["text_font_size"] == [8]
    assert defaults["study"] == "001"


def test_defaults_in_the_api_reference():
    griffe = import_module("griffe")
    import_module("griffe_pydantic")
    root = Path(__file__).parents[1]
    extensions = griffe.load_extensions(
        {"griffe_pydantic": {"schema": True}},
        str(root / "scripts" / "component_defaults.py"),
    )
    package = griffe.load("rtflite", search_paths=[root / "src"], extensions=extensions)
    for component in COMPONENTS:
        members = package["input"][component.__name__].all_members
        for name, value in component():
            assert literal_eval(members[name].value) == value, name
            # Members without a description are not displayed
            assert members[name].docstring, name


def test_modified_schema():
    margin = rtf.RTFPage().margin
    schema = rtf.RTFPage.model_json_schema()
    get_schema_defaults(schema)["margin"][0] = 99
    assert rtf.RTFPage().margin == margin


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
        import_module("pandas").Series(values, index=[5, 7]),
        np.array(values),
        tuple(values),
    ]
    for column in columns:
        assert component(text=column) == expected

    for value in (5, pl.Series([1, 2]), {"a": "b"}, np.array([values])):
        with pytest.raises(ValueError, match=r"\ntext\b"):
            component(text=value)
    if component is not rtf.RTFColumnHeader:
        pandas = import_module("pandas")
        for frame in (pl.DataFrame({"a": values}), pandas.DataFrame({"a": values})):
            with pytest.raises(ValueError, match=r"\ntext\b"):
                component(text=frame)


@pytest.mark.parametrize("name", ["group_by", "page_by", "subline_by"])
def test_column_names_of_a_data_frame(name):
    expected = rtf.RTFBody(**{name: ["g"]})
    columns = import_module("pandas").Index(["g"])
    for value in ("g", ("g",), columns, np.array(["g"])):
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


@pytest.mark.parametrize("value", [pl.Series(["table"]), DATA, np.array(5)])
@pytest.mark.parametrize(
    ("component", "name"),
    [
        (rtf.RTFPage, "orientation"),
        (rtf.RTFTitle, "text_indent_reference"),
        (rtf.RTFFootnote, "text_indent_reference"),
        (rtf.RTFFootnote, "as_table"),
        (rtf.RTFBody, "rows_per_page"),
    ],
)
def test_column_as_a_single_value(component, name, value):
    with pytest.raises(ValueError, match=rf"\n{name}\b"):
        component(**{name: value})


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
    # The default components, and no header, have no effect
    assert rtf.RTFDocument(**dict(document)).rtf_encode() == document.rtf_encode()
    for header in ([], [None]):
        other = rtf.RTFDocument(rtf_figure=rtf_figure, rtf_column_header=header)
        assert other.rtf_encode() == document.rtf_encode()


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
        (lambda: rtf.rtf_read_figure([None]), "file_paths"),
        (lambda: rtf.assemble_rtf(None, tmp_path / "out.rtf"), "input_files"),
        (lambda: rtf.assemble_rtf([None], tmp_path / "out.rtf"), "input_files"),
        (lambda: rtf.get_string_width(None), "text"),
        (lambda: rtf.get_string_width("a", font_size="9"), "font_size"),
        (lambda: rtf.get_string_width("a", font_size=True), "font_size"),
        (
            lambda: rtf.RTFDocument(df=DATA).write_pdf(
                tmp_path / "out.pdf", converter=rtf.LibreOfficeConverter
            ),
            "converter",
        ),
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


def test_paths_and_formats_of_figures(figure, monkeypatch):
    """Like in r2rtf, `~` is the home directory, and the extension is the format."""
    monkeypatch.setenv("HOME", str(figure.parent))
    monkeypatch.setenv("USERPROFILE", str(figure.parent))
    path = f"~/{figure.name}"
    assert rtf.rtf_read_figure(path) == rtf.rtf_read_figure(figure)
    outputs = [
        rtf.RTFDocument(rtf_figure=rtf.RTFFigure(figures=file)).rtf_encode()
        for file in (path, figure)
    ]
    assert outputs[0] == outputs[1]

    for name in ("figure.jpe", "figure.jfif", "figure.png.gz", "figure"):
        other = figure.with_name(name)
        other.write_bytes(figure.read_bytes())
        for function in (rtf.rtf_read_figure, lambda x: rtf.RTFFigure(figures=x)):
            with pytest.raises(ValueError, match="Unsupported image format"):
                function(other)
    for name in ("figure.JPG", "figure.jpeg", "figure.Emf"):
        other = figure.with_name(name)
        other.write_bytes(figure.read_bytes())
        rtf.RTFFigure(figures=other)


def test_names_of_figures(figure, monkeypatch):
    """`~plot.png` is a name, because there is no such user."""
    monkeypatch.chdir(figure.parent)
    figure.rename("~plot.png")
    document = rtf.RTFDocument(rtf_figure=rtf.RTFFigure(figures="~plot.png"))
    assert "\\pngblip" in document.rtf_encode()

    (figure.parent / "directory.png").mkdir()
    with pytest.raises(FileNotFoundError, match="directory.png"):
        rtf.RTFFigure(figures="directory.png")
    with pytest.raises(FileNotFoundError, match="directory.png"):
        rtf.rtf_read_figure("directory.png")


def test_empty_figure(tmp_path):
    path = tmp_path / "empty.png"
    path.touch()
    with pytest.raises(ValueError, match=r"image file is empty: .*empty\.png"):
        rtf.rtf_read_figure(path)
    with pytest.raises(ValueError, match=r"image file is empty: .*empty\.png"):
        rtf.RTFFigure(figures=path)


@pytest.mark.parametrize("df", [pl.DataFrame(), pl.DataFrame({"a": [1]}).drop("a")])
def test_data_frame_without_columns(df):
    with pytest.raises(ValueError, match="df has no columns"):
        rtf.RTFDocument(df=df)
    with pytest.raises(ValueError, match="section 1 has no columns"):
        rtf.RTFDocument(df=[DATA, df], rtf_body=[rtf.RTFBody(), rtf.RTFBody()])
