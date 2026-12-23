"""RTF encoding service that handles document component encoding."""

from collections.abc import Sequence
from typing import Any

import polars as pl

from ..attributes import TableAttributes, lookup_value
from ..input import RTFBody, RTFColumnHeader, RTFFootnote, RTFSource
from ..resolve import select_columns
from ..row import Border, Cell, Row, TextContent, Utils


class RTFEncodingService:
    """Service class that handles RTF component encoding operations.

    This class extracts encoding logic from RTFDocument to improve separation
    of concerns and enable better testing and maintainability.
    """

    def __init__(self):
        from ..rtf import RTFSyntaxGenerator

        self.syntax = RTFSyntaxGenerator()

    def encode_spanning_row(
        self,
        text: str,
        page_width: float,
        rtf_body_attrs=None,
        col_idx: int = 0,
    ) -> Sequence[str]:
        """Generate a spanning table row (single cell spanning full width).

        This is used for page_by group headers that span across all columns.
        Works for both single-page and paginated documents.

        Args:
            text: Text to display in the spanning row
            page_width: Total page width in inches
            rtf_body_attrs: RTFBody attributes for styling (optional)
            col_idx: Column index to inherit attributes from (default: 0)

        Returns:
            List of RTF strings for the spanning row
        """

        def get_attr(attr_name, default_val):
            if rtf_body_attrs is None:
                return default_val
            val = getattr(rtf_body_attrs, attr_name, None)
            if val is None:
                return default_val
            # We use row 0 as the reference for column-based attributes
            return lookup_value(val, 0, col_idx)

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

        border_left = get_attr("border_left", "single")
        border_right = get_attr("border_right", "single")
        border_top = get_attr("border_top", "single")
        border_bottom = get_attr("border_bottom", "single")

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
            border_left=Border(style=border_left),
            border_right=Border(style=border_right),
            border_top=Border(style=border_top),
            border_bottom=Border(style=border_bottom),
            vertical_justification=v_just,
        )

        # Create row with single spanning cell
        row = Row(row_cells=[cell], justification=cell_just, height=cell_height)

        return row._as_rtf()

    def encode_document_start(self) -> str:
        """Encode RTF document start."""
        return "{\\rtf1\\ansi\n\\deff0\\deflang1033"

    def encode_font_table(self) -> str:
        """Encode RTF font table."""
        return self.syntax.generate_font_table()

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
            RTF color table string (empty if no colors beyond black/"" are used)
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

    def encode_page_header(self, header_config, method: str = "line") -> str:
        """Encode page header component.

        Args:
            header_config: RTFPageHeader configuration
            method: Encoding method

        Returns:
            RTF header string
        """
        if header_config is None or not header_config.text:
            return ""

        # Use the existing text encoding method
        result = header_config._encode_text(text=header_config.text, method=method)

        return f"{{\\header{result}}}"

    def encode_page_footer(self, footer_config, method: str = "line") -> str:
        """Encode page footer component.

        Args:
            footer_config: RTFPageFooter configuration
            method: Encoding method

        Returns:
            RTF footer string
        """
        if footer_config is None or not footer_config.text:
            return ""

        # Use the existing text encoding method
        result = footer_config._encode_text(text=footer_config.text, method=method)
        return f"{{\\footer{result}}}"

    def encode_title(self, title_config, method: str = "line") -> str:
        """Encode title component.

        Args:
            title_config: RTFTitle configuration
            method: Encoding method

        Returns:
            RTF title string
        """
        if not title_config or not title_config.text:
            return ""

        # Use the existing text encoding method
        return title_config._encode_text(text=title_config.text, method=method)

    def encode_subline(self, subline_config, method: str = "line") -> str:
        """Encode subline component.

        Args:
            subline_config: RTFSubline configuration
            method: Encoding method

        Returns:
            RTF subline string
        """
        if subline_config is None or not subline_config.text:
            return ""

        # Use the existing text encoding method
        return subline_config._encode_text(text=subline_config.text, method=method)

    def encode_footnote(
        self,
        footnote_config: RTFFootnote | None,
        page_number: int | None = None,
        page_col_width: float | None = None,
        border_style: str | None = None,
    ) -> Sequence[str]:
        """Encode footnote component with advanced formatting.

        Args:
            footnote_config: RTFFootnote configuration
            page_number: Page number for footnote
            page_col_width: Page column width for calculations
            border_style: Optional border style to override defaults

        Returns:
            List of RTF footnote strings
        """
        return self._encode_table_text(footnote_config, page_col_width, border_style)

    def encode_source(
        self,
        source_config: RTFSource | None,
        page_number: int | None = None,
        page_col_width: float | None = None,
        border_style: str | None = None,
    ) -> Sequence[str]:
        """Encode source component with advanced formatting.

        Args:
            source_config: RTFSource configuration
            page_number: Page number for source
            page_col_width: Page column width for calculations
            border_style: Optional border style to override defaults

        Returns:
            List of RTF source strings
        """
        return self._encode_table_text(source_config, page_col_width, border_style)

    def _encode_table_text(
        self,
        config: RTFFootnote | RTFSource | None,
        page_col_width: float | None,
        border_style: str | None,
    ) -> list[str]:
        """Encode a footnote or source as a paragraph or as rows of the table."""
        if config is None or not config.text:
            return []

        if not config.as_table:
            text = config._encode_text(config.text, method="line")
            return [text] if isinstance(text, str) else text

        if page_col_width is None:
            raise ValueError("`page_col_width` is required to encode a table")

        border_bottom = config.border_bottom
        if border_style is not None:
            border_bottom = [[border_style]]
        lines = config.text
        if self._has_separate_lines(config):
            if len(border_bottom) == 1:
                # The border is below the last line
                border_bottom = [[""]] * (len(lines) - 1) + border_bottom
        else:
            lines = ["\\line ".join(lines)]
        config = config.model_copy(update={"border_bottom": border_bottom})
        return config._encode(pl.DataFrame({"text": lines}), [page_col_width])

    @staticmethod
    def _has_separate_lines(config: TableAttributes) -> bool:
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
            Utils._col_widths(widths, page_col_width),
        )

    def encode_page_break(self, page_config, page_margin_encode_func) -> str:
        """Generate proper RTF page break sequence matching r2rtf format.

        Args:
            page_config: RTFPage configuration
            page_margin_encode_func: Function to encode page margins

        Returns:
            RTF page break string
        """
        from ..core import RTFConstants

        page_setup = (
            f"\\paperw{int(page_config.width * RTFConstants.TWIPS_PER_INCH)}"
            f"\\paperh{int(page_config.height * RTFConstants.TWIPS_PER_INCH)}\n\n"
            f"{page_margin_encode_func()}\n"
        )

        return f"{{\\pard\\fs2\\par}}\\page{{\\pard\\fs2\\par}}\n{page_setup}"

    def encode_page_margin(self, page_config) -> str:
        """Define RTF margin settings.

        Args:
            page_config: RTFPage configuration with margin settings

        Returns:
            RTF margin settings string
        """
        margin_codes = [
            "\\margl",
            "\\margr",
            "\\margt",
            "\\margb",
            "\\headery",
            "\\footery",
        ]
        margins = [Utils._inch_to_twip(m) for m in page_config.margin]
        margin = "".join(
            f"{code}{margin}"
            for code, margin in zip(margin_codes, margins, strict=True)
        )
        return margin + "\n"
