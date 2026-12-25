"""RTF encoding service that handles document component encoding."""

from collections.abc import Mapping, Sequence
from typing import Any

import polars as pl

from ..attributes import CellAttributes, lookup_value
from ..core.constants import RTFConstants
from ..input import RTFBody, RTFColumnHeader, RTFFootnote, RTFPage, RTFSource
from ..resolve import select_columns
from ..row import Border, Cell, Row, TextContent, Utils
from ..text_conversion.encoder import join_lines


class RTFEncodingService:
    """Service class that handles RTF component encoding operations.

    This class extracts encoding logic from RTFDocument to improve separation
    of concerns and enable better testing and maintainability.
    """

    def __init__(self) -> None:
        from ..rtf import RTFSyntaxGenerator

        self.syntax = RTFSyntaxGenerator()

    def encode_spanning_row(
        self,
        text: str,
        page_width: float,
        rtf_body_attrs=None,
        col_idx: int = 0,
        row_idx: int = 0,
        borders: Mapping[str, str] | None = None,
    ) -> Sequence[str]:
        """Generate a spanning table row (single cell spanning full width).

        This is used for page_by group headers that span across all columns.
        Works for both single-page and paginated documents.

        Args:
            text: Text to display in the spanning row
            page_width: Total page width in inches
            rtf_body_attrs: RTFBody attributes for styling (optional)
            col_idx: Column index to inherit attributes from (default: 0)
            row_idx: Row index to inherit attributes from (default: 0)
            borders: Border attributes of the page, instead of those of the body

        Returns:
            List of RTF strings for the spanning row
        """

        def get_attr(attr_name, default_val):
            if borders and attr_name in borders:
                return borders[attr_name]
            if rtf_body_attrs is None:
                return default_val
            val = getattr(rtf_body_attrs, attr_name, None)
            if val is None:
                return default_val
            return lookup_value(val, row_idx, col_idx)

        # Extract attributes using the helper
        font = get_attr("text_font", 0)
        size = get_attr("text_font_size", 18)
        text_format = get_attr("text_format", "")
        color = get_attr("text_color", "")
        bg_color = get_attr("text_background_color", "")
        justification = get_attr("text_justification", "c")

        indent_first = get_attr("text_indent_first", 0)
        indent_left = get_attr("text_indent_left", 0)
        indent_right = get_attr("text_indent_right", 0)
        space = get_attr("text_space", 1)
        space_before = get_attr("text_space_before", 15)
        space_after = get_attr("text_space_after", 15)
        convert = get_attr("text_convert", False)
        hyphenation = get_attr("text_hyphenation", True)

        border_width = get_attr("border_width", RTFConstants.DEFAULT_BORDER_WIDTH)

        def get_border(side: str) -> Border:
            return Border(
                style=get_attr(f"border_{side}", "single"),
                width=border_width,
                color=get_attr(f"border_color_{side}", None) or None,
            )

        v_just = get_attr("cell_vertical_justification", "bottom")
        cell_just = get_attr("cell_justification", "c")
        cell_height = get_attr("cell_height", 0.15)

        # Create spanning cell
        cell = Cell(
            text=TextContent(
                text=text,
                font=font,
                size=size,
                format=text_format,
                color=color,
                background_color=bg_color,
                justification=justification,
                indent_first=indent_first,
                indent_left=indent_left,
                indent_right=indent_right,
                space=space,
                space_before=space_before,
                space_after=space_after,
                convert=convert,
                hyphenation=hyphenation,
            ),
            width=page_width,
            border_left=get_border("left"),
            border_right=get_border("right"),
            border_top=get_border("top"),
            border_bottom=get_border("bottom"),
            vertical_justification=v_just,
        )

        # Create row with single spanning cell
        row = Row(row_cells=[cell], justification=cell_just, height=cell_height)

        return row._as_rtf()

    def encode_document_start(self) -> str:
        """Encode RTF document start."""
        return "{\\rtf1\\ansi\n\\deff0\\deflang1033"

    def encode_font_table(self, content: str = "") -> str:
        """Encode RTF font table for the content of a document."""
        return self.syntax.generate_font_table(content)

    def encode_color_table(
        self, document=None, used_colors: Sequence[str] | None = None
    ) -> str:
        """Encode RTF color table with comprehensive 657-color support.

        Args:
            document: RTF document to analyze for color usage (preferred)
            used_colors: Color names used in the document. If None and a
                document is provided, the colors of the document being encoded
                are used, or auto-detected when no document is being encoded.

        Returns:
            RTF color table string (empty if the document has no colors)
        """
        if document is not None and used_colors is None:
            from ..services.color_service import color_service

            used_colors = color_service.document_colors
            if used_colors is None:
                used_colors = color_service.collect_document_colors(document)

        return self.syntax.generate_color_table(used_colors)

    def encode_page_settings(self, page_config) -> str:
        """Encode RTF page settings.

        Args:
            page_config: RTFPage configuration object

        Returns:
            RTF page settings string
        """
        return self.syntax.generate_page_settings(
            page_config.width,
            page_config.height,
            page_config.margin,
            page_config.orientation,
        )

    def encode_page_header(self, header_config, page_config=None) -> str:
        """Encode page header component.

        Args:
            header_config: RTFPageHeader configuration
            page_config: RTFPage configuration for the indentation

        Returns:
            RTF header string
        """
        return self._encode_page_area("header", header_config, page_config)

    def encode_page_footer(self, footer_config, page_config=None) -> str:
        """Encode page footer component.

        Args:
            footer_config: RTFPageFooter configuration
            page_config: RTFPage configuration for the indentation

        Returns:
            RTF footer string
        """
        return self._encode_page_area("footer", footer_config, page_config)

    def _encode_page_area(self, name: str, config, page_config) -> str:
        """Encode a page header or footer with one paragraph for each line."""
        if config is None or not config.text:
            return ""

        paragraphs = config._encode_text(
            text=config.text,
            method="paragraph",
            indent=self._get_table_indent(config, page_config),
        )
        return "\n".join([f"{{\\{name}", *paragraphs, "}"])

    def encode_title(self, title_config, method: str = "line", page_config=None) -> str:
        """Encode title component.

        Args:
            title_config: RTFTitle configuration
            method: Encoding method
            page_config: RTFPage configuration for the indentation

        Returns:
            RTF title string
        """
        if not title_config or not title_config.text:
            return ""

        return title_config._encode_text(
            text=title_config.text,
            method=method,
            indent=self._get_table_indent(title_config, page_config),
        )

    def encode_subline(
        self, subline_config, method: str = "line", page_config=None
    ) -> str:
        """Encode subline component.

        Args:
            subline_config: RTFSubline configuration
            method: Encoding method
            page_config: RTFPage configuration for the indentation

        Returns:
            RTF subline string
        """
        return self.encode_title(subline_config, method, page_config)

    @staticmethod
    def _get_table_indent(config, page_config) -> int:
        """Get the distance in twips from the page margin to the edge of the table.

        It is zero if the indentation of the text is relative to the page margin.
        """
        if page_config is None or config.text_indent_reference != "table":
            return 0

        left, right = (Utils._inch_to_twip(margin) for margin in page_config.margin[:2])
        space = (
            Utils._inch_to_twip(page_config.width)
            - left
            - right
            - Utils._inch_to_twip(page_config.col_width)
        )
        return round(space / 2)

    def encode_footnote(
        self,
        footnote_config: RTFFootnote | None,
        page_number: int | None = None,
        page_col_width: float | None = None,
        borders: Mapping[str, str] | None = None,
        page_config: RTFPage | None = None,
    ) -> Sequence[str]:
        """Encode footnote component with advanced formatting.

        Args:
            footnote_config: RTFFootnote configuration
            page_number: Page number for footnote
            page_col_width: Page column width for calculations
            borders: Border attributes of the page for the last line
            page_config: RTFPage configuration for the indentation

        Returns:
            List of RTF footnote strings
        """
        return self._encode_table_text(
            footnote_config, page_col_width, borders, page_config
        )

    def encode_source(
        self,
        source_config: RTFSource | None,
        page_number: int | None = None,
        page_col_width: float | None = None,
        borders: Mapping[str, str] | None = None,
        page_config: RTFPage | None = None,
    ) -> Sequence[str]:
        """Encode source component with advanced formatting.

        Args:
            source_config: RTFSource configuration
            page_number: Page number for source
            page_col_width: Page column width for calculations
            borders: Border attributes of the page for the last line
            page_config: RTFPage configuration for the indentation

        Returns:
            List of RTF source strings
        """
        return self._encode_table_text(
            source_config, page_col_width, borders, page_config
        )

    def _encode_table_text(
        self,
        config: RTFFootnote | RTFSource | None,
        page_col_width: float | None,
        borders: Mapping[str, str] | None,
        page_config: RTFPage | None,
    ) -> list[str]:
        """Encode a footnote or source as a paragraph or as rows of the table."""
        if config is None or not config.text:
            return []

        if not config.as_table:
            text = config._encode_text(
                config.text,
                method="line",
                indent=self._get_table_indent(config, page_config),
            )
            return [text] if isinstance(text, str) else text

        if page_col_width is None:
            raise ValueError("`page_col_width` is required to encode a table")

        # Each line is encoded on its own, because the start and end of a line can be
        # displayed characters, such as a backslash, that have a meaning in RTF code
        contents = [config._text_content(line, i) for i, line in enumerate(config.text)]
        lines = [content._convert_special_chars() for content in contents]
        update = {
            "border_bottom": config.border_bottom,
            "border_color_bottom": config.border_color_bottom,
        }
        if not self._has_separate_lines(config):
            # All lines have the same attributes
            lines = [join_lines(lines, contents[0]._get_text_formatting())]
            update = {name: rows[:1] for name, rows in update.items()}
        if len(update["border_bottom"]) == 1:
            # The border is below the last line
            update["border_bottom"] = [[""]] * (len(lines) - 1) + update[
                "border_bottom"
            ]
        for name, value in (borders or {}).items():
            rows = update[name]
            rows = rows * len(lines) if len(rows) == 1 else rows
            update[name] = [*rows[:-1], [value]]
        config = config.model_copy(update=update)
        return config._encode(
            pl.DataFrame({"text": lines}), [page_col_width], is_rtf=True
        )

    @staticmethod
    def _has_separate_lines(config: CellAttributes) -> bool:
        """Check if lines of text need their own table row.

        The lines of a table cell share the formatting of a paragraph and, like in
        r2rtf, its indentation applies to the first line only.
        """
        for name in type(config).model_fields:
            value = getattr(config, name)
            if name == "text" or not isinstance(value, list):
                continue
            if any(item != value[0] for item in value):
                return True
            if name.startswith("text_indent_") and value[0] != [0]:
                return True
        return False

    def prepare_dataframe_for_body_encoding(
        self, df: pl.DataFrame, rtf_attrs: RTFBody
    ) -> tuple[pl.DataFrame, pl.DataFrame, RTFBody]:
        """Remove the columns that are not displayed in the table.

        Args:
            df: Input DataFrame
            rtf_attrs: RTFBody attributes

        Returns:
            The displayed data, the original data, and the attributes of the
            displayed columns
        """
        displayed = rtf_attrs._displayed_columns(df.columns)
        if len(displayed) == df.width:
            return df, df, rtf_attrs

        columns = [df.columns.index(column) for column in displayed]
        return (
            df.select(displayed),
            df,
            select_columns(rtf_attrs, columns, df.width),
        )

    def encode_column_header(
        self, df: Any, rtf_attrs: RTFColumnHeader | None, page_col_width: float
    ) -> Sequence[str]:
        """Encode column header component with column width support.

        Args:
            df: Text of the header cells, as a list or a DataFrame with one row
            rtf_attrs: RTFColumnHeader attributes
            page_col_width: Page column width for calculations

        Returns:
            List of RTF header strings, empty if there is no header text
        """
        if rtf_attrs is None:
            return []

        text = rtf_attrs.text if df is None else df
        if isinstance(text, pl.DataFrame):
            text = list(text.row(0))
        if not text:
            return []

        widths = rtf_attrs.col_rel_width or [1.0]
        if len(widths) == 1:
            widths = widths * len(text)
        schema = [f"col_{i + 1}" for i in range(len(text))]
        return rtf_attrs._encode(
            pl.DataFrame([text], schema=schema, orient="row"),
            Utils._cell_positions(widths, page_col_width),
        )

    def encode_page_break(self, page_config) -> str:
        """Generate proper RTF page break sequence matching r2rtf format.

        Args:
            page_config: RTFPage configuration

        Returns:
            RTF page break string
        """
        page_settings = self.encode_page_settings(page_config)
        return f"{{\\pard\\fs2\\par}}\\page{{\\pard\\fs2\\par}}\n{page_settings}\n"
