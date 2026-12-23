"""Tests for decomposed helper methods in input validation classes."""

import pytest

from rtflite.input import (
    DefaultsFactory,
    RTFBody,
    RTFColumnHeader,
    RTFPage,
)


class TestDefaultsFactory:
    """Test the DefaultsFactory class."""

    def test_get_text_defaults(self):
        """Test text defaults generation."""
        defaults = DefaultsFactory.get_text_defaults()

        assert "text_font" in defaults
        assert "text_font_size" in defaults
        assert "text_hyphenation" in defaults
        assert defaults["text_font"] == [1]
        assert defaults["text_font_size"] == [9]
        assert defaults["text_hyphenation"] == [True]

    def test_get_table_defaults(self):
        """Test table defaults generation."""
        defaults = DefaultsFactory.get_table_defaults()

        assert "col_rel_width" in defaults
        assert "border_width" in defaults
        assert "cell_height" in defaults
        assert defaults["col_rel_width"] == [1.0]
        assert defaults["border_width"] == [[15]]
        assert defaults["cell_height"] == [[0.15]]

    def test_get_border_defaults_as_table_true(self):
        """Test border defaults when as_table=True."""
        defaults = DefaultsFactory.get_border_defaults(as_table=True)

        assert defaults["border_left"] == [["single"]]
        assert defaults["border_right"] == [["single"]]
        assert defaults["border_top"] == [[""]]
        assert defaults["border_bottom"] == [["single"]]
        assert defaults["text_hyphenation"] == [[False]]

    def test_get_border_defaults_as_table_false(self):
        """Test border defaults when as_table=False."""
        defaults = DefaultsFactory.get_border_defaults(as_table=False)

        assert defaults["border_left"] == [[""]]
        assert defaults["border_right"] == [[""]]
        assert defaults["border_top"] == [[""]]
        assert defaults["border_bottom"] == [[""]]


class TestRTFPageDefaults:
    """Test defaults that depend on the orientation and width of the page."""

    def test_portrait_defaults(self):
        page = RTFPage(orientation="portrait")

        assert page.width == 8.5
        assert page.height == 11
        assert page.margin == [1.25, 1, 1.75, 1.25, 1.75, 1.00625]
        assert page.col_width == 6.25  # width - 2.25
        assert page.nrow == 40

    def test_landscape_defaults(self):
        page = RTFPage(orientation="landscape", nrow=None)

        assert page.width == 11
        assert page.height == 8.5
        assert page.margin == [1.0, 1.0, 2, 1.25, 1.25, 1.25]
        assert page.col_width == 8.5  # width - 2.5
        assert page.nrow == 24

    def test_table_width_depends_on_page_width(self):
        assert RTFPage(width=10).col_width == 7.75
        assert RTFPage(width=10, col_width=5).col_width == 5


class TestRTFColumnHeaderHelpers:
    """Test RTFColumnHeader decomposed methods."""

    def test_get_column_header_defaults(self):
        """Test column header defaults generation."""
        column_header = RTFColumnHeader()
        defaults = column_header._get_column_header_defaults()

        assert "border_left" in defaults
        assert "cell_vertical_justification" in defaults
        assert "text_convert" in defaults
        assert defaults["border_left"] == ["single"]
        assert defaults["cell_vertical_justification"] == ["bottom"]
        assert defaults["text_convert"] == [True]


class TestRTFBodyDefaults:
    """Test defaults and consistency checks of RTFBody."""

    def test_none_gives_default(self):
        body = RTFBody(text_font=None, border_left=None, text_justification=None)

        assert body.text_font == [[1]]
        assert body.border_top == [[""]]
        assert body.border_left == [["single"]]
        assert body.text_justification == [["c"]]

    def test_page_by_and_new_page(self):
        body = RTFBody(page_by="column", new_page=True)
        assert body.page_by == ["column"]

        message = "`new_page` must be `False` if `page_by` is not specified"
        with pytest.raises(ValueError, match=message):
            RTFBody(new_page=True)

        # An assignment that is not valid does not change the body
        with pytest.raises(ValueError, match=message):
            body.page_by = None
        assert body.page_by == ["column"]
