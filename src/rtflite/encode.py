"""RTF Document class - main entry point for RTF generation.

This module provides the RTFDocument class with a clean, service-oriented architecture.
All complex logic has been delegated to specialized services and strategies.
"""

import shutil
import tempfile
from pathlib import Path
from typing import Any

import polars as pl
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    ValidationInfo,
    field_validator,
    model_serializer,
    model_validator,
)

from .attributes import keep_values_after_error
from .convert import LibreOfficeConverter
from .dataframe import to_polars
from .input import (
    RTFBody,
    RTFColumnHeader,
    RTFFigure,
    RTFFootnote,
    RTFPage,
    RTFPageFooter,
    RTFPageHeader,
    RTFSource,
    RTFSubline,
    RTFTitle,
)
from .paths import get_output_path
from .resolve import find_displayed_tables, resolve_document
from .text_conversion import replace_page_fields

# Components that every document has, so that None is the default component
_REQUIRED_COMPONENTS = ("rtf_page", "rtf_column_header", "rtf_body")


class RTFDocument(BaseModel):
    """Main class for creating RTF documents with tables, text, and figures.

    RTFDocument is the central class for generating Rich Text Format (RTF) files
    containing formatted tables, titles, footnotes, and other document elements.
    It provides a comprehensive API for creating professional documents commonly
    used in clinical trials, scientific research, and data reporting.

    Examples:
        Simple table with title:
        ```python
        import rtflite as rtf
        import polars as pl

        df = pl.DataFrame({
            "Subject": ["001", "002", "003"],
            "Age": [45, 52, 38],
            "Treatment": ["Drug A", "Drug B", "Placebo"]
        })

        doc = rtf.RTFDocument(
            df=df,
            rtf_title=rtf.RTFTitle(text="Patient Demographics"),
            rtf_body=rtf.RTFBody(col_rel_width=[2, 1, 2])
        )
        doc.write_rtf("demographics.rtf")
        ```

        Multi-page document with headers and footers:
        ```python
        doc = rtf.RTFDocument(
            df=large_df,
            rtf_page=rtf.RTFPage(nrow=40, orientation="landscape"),
            rtf_page_header=rtf.RTFPageHeader(),  # Default page numbering
            rtf_page_footer=rtf.RTFPageFooter(text="Confidential"),
            rtf_title=rtf.RTFTitle(text="Clinical Study Results"),
            rtf_column_header=rtf.RTFColumnHeader(
                text=["Subject ID", "Visit", "Result", "Units"]
            ),
            rtf_body=rtf.RTFBody(
                col_rel_width=[2, 1, 1, 1],
                text_justification=[["l", "c", "r", "c"]]
            ),
            rtf_footnote=rtf.RTFFootnote(
                text="Results are mean +/- SD"
            )
        )
        doc.write_rtf("results.rtf")
        ```

        Document with grouped data and sublines:
        ```python
        doc = rtf.RTFDocument(
            df=grouped_df,
            rtf_body=rtf.RTFBody(
                group_by=["SITE", "TREATMENT"],  # Suppress duplicate values
                subline_by=["STUDY_PHASE"],      # Create section headers
                col_rel_width=[2, 2, 1, 1]
            )
        )
        ```

    Attributes:
        df: Data to display in the table. Can be a single DataFrame or list of
            DataFrames for multi-section documents. Accepts polars and pandas
            DataFrames, pyarrow Tables, and other data frames supported by
            narwhals. They are converted to polars internally: lazy frames are
            collected and a pandas index is dropped.

        rtf_page: Page configuration including size, orientation, margins, and
            pagination settings.

        rtf_page_header: Optional header appearing at the top of every page.

        rtf_page_footer: Optional footer appearing at the bottom of every page.

        rtf_title: Document title(s) displayed at the top.

        rtf_column_header: Column headers for the table. Can be a single header
            or list of headers for multi-row headers. By default, each table has the
            names of its columns.

        rtf_body: Table body configuration including column widths, formatting,
            borders, and special features like group_by and subline_by.

        rtf_footnote: Optional footnote text displayed after the table.

        rtf_source: Optional source citation displayed at the very bottom.

        rtf_figure: Optional figure/image to embed in the document.

    Methods:
        rtf_encode(): Generate the complete RTF document as a string.
        write_rtf(file_path): Write the RTF document to a file.
    """

    model_config = ConfigDict(
        arbitrary_types_allowed=True, extra="forbid", validate_assignment=True
    )

    # Core data
    df: pl.DataFrame | list[pl.DataFrame] | None = Field(
        default=None,
        description=(
            "The DataFrame(s) containing the data for the RTF document. "
            "Accepts single DataFrame or list of DataFrames for "
            "multi-section documents. Accepts polars and pandas DataFrames, "
            "pyarrow Tables, and other data frames supported by narwhals, "
            "internally converted to polars. Optional when using figure-only "
            "documents."
        ),
    )

    # Document structure
    rtf_page: RTFPage = Field(
        default_factory=lambda: RTFPage(),
        description="Page settings including size, orientation and margins",
    )
    rtf_page_header: RTFPageHeader | None = Field(
        default=None, description="Text to appear in the header of each page"
    )
    rtf_title: RTFTitle | None = Field(
        default_factory=lambda: RTFTitle(),
        description="Title section settings including text and formatting",
    )
    rtf_subline: RTFSubline | None = Field(
        default=None, description="Subject line text to appear below the title"
    )
    rtf_column_header: (
        list[RTFColumnHeader] | list[list[RTFColumnHeader | None] | None]
    ) = Field(
        default_factory=lambda: [RTFColumnHeader()],
        description=(
            "Column header settings. For multi-section documents, use nested "
            "list format: [[header1], [header2], [None]] where None means no "
            "header for that section."
        ),
    )
    rtf_body: RTFBody | list[RTFBody] = Field(
        default_factory=lambda: RTFBody(),
        description=(
            "Table body section settings including column widths and "
            "formatting. For multi-section documents, provide a list of "
            "RTFBody objects."
        ),
    )
    rtf_footnote: RTFFootnote | None = Field(
        default=None, description="Footnote text to appear at bottom of document"
    )
    rtf_source: RTFSource | None = Field(
        default=None, description="Data source citation text"
    )
    rtf_page_footer: RTFPageFooter | None = Field(
        default=None, description="Text to appear in the footer of each page"
    )
    rtf_figure: RTFFigure | None = Field(
        default=None, description="Figure/image content to embed in the document"
    )

    @field_validator("df", mode="before")
    @classmethod
    def convert_data_frame(cls, v):
        """Convert data frames to polars for internal processing."""
        if v is None:
            return v
        if not isinstance(v, (list, tuple)):
            return to_polars(v)
        if not v:
            raise ValueError("The list of data frames is empty")

        converted = []
        for i, df in enumerate(v):
            try:
                converted.append(to_polars(df))
            except ValueError as e:
                raise ValueError(f"Invalid `df` at index {i}: {e}") from e
        return converted

    @field_validator("rtf_column_header", mode="before")
    @classmethod
    def convert_column_header_to_list(cls, v):
        """Convert a single header and sequences of headers to lists."""
        if isinstance(v, RTFColumnHeader):
            return [v]
        if isinstance(v, (list, tuple)):
            if None in v and any(isinstance(item, RTFColumnHeader) for item in v):
                raise ValueError(
                    "A list with a header for each table must contain lists or None, "
                    "for example `[[header], None]`"
                )
            return [list(item) if isinstance(item, tuple) else item for item in v]
        return v

    @field_validator("rtf_body")
    @classmethod
    def unwrap_single_body(cls, v, info: ValidationInfo):
        """Convert a list with the body of a single data frame."""
        if isinstance(info.data.get("df"), pl.DataFrame) and isinstance(v, list):
            if len(v) != 1:
                raise ValueError(
                    "When df is a single DataFrame, rtf_body must be a single RTFBody"
                )
            return v[0]
        return v

    @model_validator(mode="after")
    def validate_components(self):
        """Report arguments that do not match the data."""
        resolve_document(self)
        return self

    def _check_components(self) -> None:
        """Check the data, the columns in arguments, and the number of sections."""
        # Validate df and rtf_figure usage
        if self.df is None and self.rtf_figure is None:
            raise ValueError("Either 'df' or 'rtf_figure' must be provided")

        if self.df is not None and self.rtf_figure is not None:
            raise ValueError(
                "Cannot use both 'df' and 'rtf_figure' together. Use either "
                "tables or figures in a single document."
            )

        if self.df is None:
            for name in ("rtf_column_header", "rtf_body"):
                if getattr(self, name) not in ([], [None], self._get_default(name)):
                    raise ValueError(
                        f"`{name}` is for tables, and cannot be used with `rtf_figure`"
                    )
            return

        # Multi-section validation
        if isinstance(self.df, list):
            # Validate rtf_body is also a list with matching length
            if not isinstance(self.rtf_body, list):
                raise ValueError("When df is a list, rtf_body must also be a list")
            if len(self.df) != len(self.rtf_body):
                raise ValueError(
                    "df list length "
                    f"({len(self.df)}) must match rtf_body list length "
                    f"({len(self.rtf_body)})"
                )

            # Validate rtf_column_header if it's nested list format
            if any(
                isinstance(headers, list) for headers in self.rtf_column_header
            ) and len(self.rtf_column_header) != len(self.df):
                raise ValueError(
                    "rtf_column_header nested list length "
                    f"({len(self.rtf_column_header)}) must match df list "
                    f"length ({len(self.df)})"
                )

            displayed = find_displayed_tables(self)
            if len(displayed) > 1 and any(
                self.rtf_body[i].rows_per_page for i in displayed
            ):
                raise ValueError(
                    "`rows_per_page` of RTFBody is not supported in a list with more "
                    "than one table that is displayed"
                )

            # Per-section column validation
            for i, (section_df, section_body) in enumerate(
                zip(self.df, self.rtf_body, strict=True)
            ):
                self._validate_section_columns(section_df, section_body, i)
        else:
            if isinstance(self.rtf_body, list):
                raise ValueError(
                    "When df is a single DataFrame, rtf_body must be a single RTFBody"
                )
            self._validate_section_columns(self.df, self.rtf_body, 0)

    def _validate_section_columns(self, df, body, section_index):
        """Validate column references for a single section."""
        columns = df.columns
        section_label = f"section {section_index}" if section_index > 0 else "df"
        if not columns:
            raise ValueError(f"{section_label} has no columns")

        if body.group_by is not None:
            for column in body.group_by:
                if column not in columns:
                    raise ValueError(
                        f"`group_by` column {column} not found in {section_label}"
                    )

        if body.page_by is not None:
            for column in body.page_by:
                if column not in columns:
                    raise ValueError(
                        f"`page_by` column {column} not found in {section_label}"
                    )

        if body.subline_by is not None:
            for column in body.subline_by:
                if column not in columns:
                    raise ValueError(
                        f"`subline_by` column {column} not found in {section_label}"
                    )

        by = {*(body.page_by or ()), *(body.subline_by or ())}
        if by and by.issuperset(columns):
            raise ValueError(
                f"All columns of {section_label} are in `page_by` or `subline_by`. At "
                "least one other column is required"
            )

    def __init__(self, **data: Any) -> None:
        for name in _REQUIRED_COMPONENTS:
            if data.get(name, ...) is None:
                del data[name]
        super().__init__(**data)

    def __setattr__(self, name: str, value: Any) -> None:
        is_default = value is None and name in _REQUIRED_COMPONENTS
        if is_default:
            value = self._get_default(name)
        with keep_values_after_error(self):
            super().__setattr__(name, value)
        if is_default:
            self.model_fields_set.discard(name)

    def _get_default(self, name: str) -> Any:
        return type(self).model_fields[name].get_default(call_default_factory=True)

    @model_serializer(mode="wrap")
    def _serialize(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        """Get values that create the same document."""
        values = handler(self)
        for name in ("rtf_column_header", "rtf_body"):
            if name not in self.model_fields_set and name in values:
                if self.df is None:
                    del values[name]
                elif isinstance(self.df, list) and name == "rtf_column_header":
                    # Each table has the names of its columns
                    values[name] = [values[name]] * len(self.df)
        return values

    def rtf_encode(self) -> str:
        """Generate the complete RTF document as a string.

        This method processes all document components and generates the final
        RTF code including headers, formatting, tables, and all other elements.
        The resulting string can be written to a file or processed further.

        Returns:
            str: Complete RTF document string ready to be saved as an .rtf file.

        Examples:
            ```python
            doc = RTFDocument(df=data, rtf_title=RTFTitle(text="Report"))
            rtf_string = doc.rtf_encode()
            # Can write manually or process further
            with open("output.rtf", "w") as f:
                f.write(rtf_string)
            ```
        """
        from .encoding import RTFEncodingEngine

        engine = RTFEncodingEngine()
        return engine.encode_document(self)

    def write_rtf(self, file_path: str | Path) -> Path:
        """Write the RTF document to a file.

        Generates the complete RTF document and writes it to the specified file path.
        The file is written in UTF-8 encoding.

        Args:
            file_path: Path where the RTF file should be saved.
                Accepts string or Path input. Can be absolute or relative.
                Directories are created if they do not already exist.

        Returns:
            Path of the RTF file.

        Raises:
            IsADirectoryError: If the path is a directory.

        Examples:
            ```python
            doc = RTFDocument(df=data, rtf_title=RTFTitle(text="Report"))
            doc.write_rtf("output/report.rtf")
            ```
        """
        target_path = get_output_path(file_path)
        target_path.write_text(self.rtf_encode() + "\n", encoding="utf-8")
        return target_path

    def write_docx(
        self,
        file_path: str | Path,
        *,
        converter: LibreOfficeConverter | None = None,
    ) -> Path:
        """Write the document as a DOCX file.

        Writes the document to a temporary RTF file first, and then converts
        it to DOCX with LibreOffice. Temporary directories are used for
        all intermediate files to avoid placing artifacts alongside the
        requested output path.

        Args:
            file_path: Destination path for the DOCX file.
                Accepts string or Path input. Can be absolute or relative.
                Directories are created if they do not already exist.
            converter: Optional LibreOffice converter instance.
                Pass a configured instance (for example with a custom
                `executable_path`) to control how LibreOffice is invoked and to
                avoid re-initializing and re-verifying the executable path across
                multiple conversions. Note that each call to ``convert()`` still
                starts a new LibreOffice process in headless mode; the process is
                not kept alive between conversions.

        Returns:
            Path of the DOCX file.

        Raises:
            IsADirectoryError: If the path is a directory.

        Examples:
            ```python
            doc = RTFDocument(df=data, rtf_title=RTFTitle(text="Report"))
            doc.write_docx("output/report.docx")
            ```

            Custom LibreOffice executable:
            ```python
            converter = LibreOfficeConverter(executable_path="/custom/path/to/soffice")
            doc.write_docx("output/report.docx", converter=converter)
            ```
        """
        return self._write_converted(file_path, "docx", converter)

    def write_html(
        self,
        file_path: str | Path,
        *,
        converter: LibreOfficeConverter | None = None,
    ) -> Path:
        """Write the document as an HTML file with the figures inside.

        Writes the document to a temporary RTF file first, and then converts
        it to HTML with LibreOffice. Temporary directories are used for
        all intermediate files to avoid placing artifacts alongside the
        requested output path.

        The page numbers are those of the page breaks in the RTF code, so a page that is
        too long for the paper is one page. The page header and page footer are
        displayed once, with the number of the first page.

        Args:
            file_path: Destination path for the HTML file.
                Accepts string or Path input. Can be absolute or relative.
                Directories are created if they do not already exist.
            converter: Optional LibreOffice converter instance.
                Pass a configured instance (for example with a custom
                `executable_path`) to control how LibreOffice is invoked and to
                avoid re-initializing and re-verifying the executable path across
                multiple conversions. Note that each call to ``convert()`` still
                starts a new LibreOffice process in headless mode; the process is
                not kept alive between conversions.

        Returns:
            Path of the HTML file.

        Raises:
            IsADirectoryError: If the path is a directory.

        Examples:
            ```python
            doc = RTFDocument(df=data, rtf_title=RTFTitle(text="Report"))
            doc.write_html("output/report.html")
            ```
        """
        return self._write_converted(file_path, "html:HTML:EmbedImages", converter)

    def write_pdf(
        self,
        file_path: str | Path,
        *,
        converter: LibreOfficeConverter | None = None,
    ) -> Path:
        """Write the document as a PDF file.

        Writes the document to a temporary RTF file first, and then converts
        it to PDF with LibreOffice. Temporary directories are used for
        all intermediate files to avoid placing artifacts alongside the
        requested output path.

        Args:
            file_path: Destination path for the PDF file.
                Accepts string or Path input. Can be absolute or relative.
                Directories are created if they do not already exist.
            converter: Optional LibreOffice converter instance.
                Pass a configured instance (for example with a custom
                `executable_path`) to control how LibreOffice is invoked and to
                avoid re-initializing and re-verifying the executable path across
                multiple conversions. Note that each call to ``convert()`` still
                starts a new LibreOffice process in headless mode; the process is
                not kept alive between conversions.

        Returns:
            Path of the PDF file.

        Raises:
            IsADirectoryError: If the path is a directory.

        Examples:
            ```python
            doc = RTFDocument(df=data, rtf_title=RTFTitle(text="Report"))
            doc.write_pdf("output/report.pdf")
            ```
        """
        return self._write_converted(file_path, "pdf", converter)

    def _write_converted(
        self,
        file_path: str | Path,
        format: str,
        converter: LibreOfficeConverter | None,
    ) -> Path:
        """Convert the document with LibreOffice."""
        target_path = get_output_path(file_path)
        if converter is None:
            converter = LibreOfficeConverter()
        elif isinstance(converter, type) or not hasattr(converter, "convert"):
            path = repr(str(converter)) if isinstance(converter, (str, Path)) else ""
            raise TypeError(
                "`converter` must be a LibreOfficeConverter, for example "
                f"`LibreOfficeConverter({path})`, got {type(converter).__name__}"
            )

        with (
            tempfile.TemporaryDirectory() as rtf_dir,
            tempfile.TemporaryDirectory() as output_dir,
        ):
            rtf_path = self.write_rtf(Path(rtf_dir) / f"{target_path.stem}.rtf")
            if format.startswith("html"):
                # LibreOffice has no pages in an HTML file, and displays wrong numbers
                text = replace_page_fields(rtf_path.read_text(encoding="utf-8"))
                rtf_path.write_text(text, encoding="utf-8")
            converted = converter.convert(
                input_files=rtf_path,
                output_dir=Path(output_dir),
                format=format,
                overwrite=True,
            )
            if not isinstance(converted, Path):
                raise TypeError(
                    "LibreOffice conversion returned an unexpected output for a "
                    "single input file; expected `Path`, got object of type "
                    f"{type(converted)!r} with value {converted!r}."
                )
            shutil.move(str(converted), target_path)
        return target_path
