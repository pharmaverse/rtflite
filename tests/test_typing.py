# mypy: check-untyped-defs, disallow-untyped-calls, disallow-untyped-defs
"""Programs of users that type checkers must accept.

`mypy .` checks this file like a program of a user, and pytest runs it.
"""

from pathlib import Path

import polars as pl
import pytest

import rtflite as rtf


def test_marker_for_type_checkers() -> None:
    """Type checkers ignore the annotations of a package without this file."""
    assert (Path(rtf.__file__).parent / "py.typed").is_file()


def test_components_accept_all_forms_of_values() -> None:
    df = pl.DataFrame({"a": ["x", "y"], "b": [1, 2]})
    header = rtf.RTFColumnHeader(text="A | B", text_format="b", cell_height=0.2)
    body = rtf.RTFBody(
        col_rel_width=(1, 2),
        text_font_size=9,
        text_format=["b", ""],
        text_color=("red", "blue"),
        text_justification=[["l", "c"], ["l", "r"]],
        text_background_color=pl.DataFrame({"a": ["red"], "b": ["blue"]}),
        border_top="single",
        page_by=None,
        rows_per_page=2,
    )
    document = rtf.RTFDocument(
        df=df,
        rtf_page=rtf.RTFPage(orientation="landscape", margin=(1, 1, 1, 1, 1, 1)),
        rtf_page_header=rtf.RTFPageHeader(text=pl.Series(["Header"])),
        rtf_page_footer=rtf.RTFPageFooter(text="Footer"),
        rtf_title=rtf.RTFTitle(text=["Title", ""], text_font_size=[12, 9.5]),
        rtf_subline=rtf.RTFSubline(text="Subline", text_convert=False),
        rtf_column_header=header,
        rtf_body=body,
        rtf_footnote=rtf.RTFFootnote(text="Footnote", border_left="single"),
        rtf_source=rtf.RTFSource(text=("Source",), text_justification="l"),
    )
    output: str = rtf.RTFEncodingEngine().encode_document(document)
    assert output == document.rtf_encode()

    sections = rtf.RTFDocument(
        df=(df, df.lazy()),
        rtf_column_header=[[header], [None]],
        rtf_body=[rtf.RTFBody(), rtf.RTFBody()],
    )
    assert sections.rtf_encode()


def test_base_classes_accept_all_forms_of_values() -> None:
    assert rtf.TableAttributes(border_first="single").border_first == [["single"]]
    assert rtf.attributes.CellAttributes(border_left="").border_left == [[""]]
    assert rtf.attributes.TextAttributes(text_font=1).text_font == [1]


def test_assignment_of_the_type_of_an_attribute() -> None:
    """Type checkers only accept other forms, such as "b", in the constructor."""
    body, page = rtf.RTFBody(), rtf.RTFPage()
    body.text_format = ["b", "i"]
    body.border_left = [["single"]]
    body.group_by = "a"
    page.orientation = "landscape"
    page.nrow = page.nrow + 1
    assert body.text_format == [["b", "i"]]
    assert page.nrow == 25


def test_type_of_converted_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def convert_file(
        self: rtf.LibreOfficeConverter, file: Path, output_dir: Path, *args: object
    ) -> Path:
        return output_dir / file.name

    monkeypatch.setattr(rtf.LibreOfficeConverter, "__init__", lambda self: None)
    monkeypatch.setattr(rtf.LibreOfficeConverter, "_convert_single_file", convert_file)
    file = tmp_path / "a.rtf"
    file.touch()

    converter = rtf.LibreOfficeConverter()
    assert converter.convert(file, tmp_path).name == "a.rtf"
    assert [path.name for path in converter.convert([file], tmp_path)] == ["a.rtf"]


def test_names_and_themes_of_the_documentation() -> None:
    assert "single" in rtf.attributes.BORDER_CODES
    # The values of the styles have different types
    theme = {".alert": {"color": "red", "font_size": 9}, ".key": {"format": "b"}}
    text: str = rtf.rich_text("{.key a}", theme)
    texts: list[str | None] = rtf.rich_text(["{.key a}", None], theme=theme)
    assert texts == [text, None]
