"""`None` means the default value for every field of every component."""

from typing import Any

import polars as pl
import pytest

from rtflite import (
    RTFBody,
    RTFColumnHeader,
    RTFDocument,
    RTFFootnote,
    RTFPage,
    RTFPageFooter,
    RTFPageHeader,
    RTFSource,
    RTFSubline,
    RTFTitle,
)
from rtflite.attributes import RTFComponent

COMPONENTS = (
    RTFPage,
    RTFPageHeader,
    RTFPageFooter,
    RTFSubline,
    RTFTitle,
    RTFColumnHeader,
    RTFBody,
    RTFFootnote,
    RTFSource,
)

# The option of RTFDocument that holds each component
DOCUMENT_OPTIONS = {
    RTFPage: "rtf_page",
    RTFPageHeader: "rtf_page_header",
    RTFPageFooter: "rtf_page_footer",
    RTFSubline: "rtf_subline",
    RTFTitle: "rtf_title",
    RTFColumnHeader: "rtf_column_header",
    RTFBody: "rtf_body",
    RTFFootnote: "rtf_footnote",
    RTFSource: "rtf_source",
}

DF = pl.DataFrame({"a": ["a1", "a2"], "b": ["b1", "b2"]})


def _encode(**options) -> str:
    return RTFDocument(df=DF, **options).rtf_encode()


@pytest.mark.parametrize(
    ("component", "name"),
    [(component, name) for component in COMPONENTS for name in component.model_fields],
)
def test_component_field_none_gives_default(
    component: type[RTFComponent], name: str
) -> None:
    assert component(**{name: None}).model_dump() == component().model_dump()


@pytest.mark.parametrize(
    ("component", "name"),
    [(component, name) for component in COMPONENTS for name in component.model_fields],
)
def test_document_with_none_field_matches_default(
    component: type[RTFComponent], name: str
) -> None:
    option = DOCUMENT_OPTIONS[component]
    with_none = _encode(**{option: component(**{name: None})})
    assert with_none == _encode(**{option: component()})


@pytest.mark.parametrize("option", ["rtf_page", "rtf_column_header", "rtf_body"])
def test_document_component_none_gives_default(option: str) -> None:
    assert _encode(**{option: None}) == _encode()


def test_as_table_none_in_footnote_and_source_gives_default_encoding() -> None:
    none: Any = None
    footnote = _encode(rtf_footnote=RTFFootnote(text="Note", as_table=none))
    assert footnote == _encode(rtf_footnote=RTFFootnote(text="Note"))

    source = _encode(rtf_source=RTFSource(text="Source", as_table=none))
    assert source == _encode(rtf_source=RTFSource(text="Source"))
