"""Assemble multiple RTF files into a single RTF or DOCX file."""

import os
import re
from collections.abc import Iterable, Iterator, Sequence
from copy import deepcopy
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from .attributes import from_numpy
from .paths import get_output_path

if TYPE_CHECKING:  # pragma: no cover
    from docx.document import Document as DocxDocument
    from docx.section import Section

PathInput = str | os.PathLike[str]

# Page settings of a document, and the same settings of a section
_PAGE_SETTINGS = {
    "paperw": "pgwsxn",
    "paperh": "pghsxn",
    "landscape": "lndscpsxn",
    "margl": "marglsxn",
    "margr": "margrsxn",
    "margt": "margtsxn",
    "margb": "margbsxn",
}
# Groups before the text of a document that are not part of a section
_DOCUMENT_GROUPS = (
    "\\fonttbl",
    "\\colortbl",
    "\\stylesheet",
    "\\info",
    "\\*",
)
# Control words with the number of a color
_COLOR_WORDS = (
    "brdrcf",
    "cb",
    "cbpat",
    "cf",
    "cfpat",
    "chcbpat",
    "chcfpat",
    "clcbpat",
    "clcfpat",
    "highlight",
    "trcbpat",
    "trcfpat",
    "ulc",
)
_CONTROL_WORD = re.compile(r"\\[^a-zA-Z]|\\([a-zA-Z]+)(-?\d+)? ?")
# Escaped characters are matched too, because `\\\\f1` is a backslash and the text "f1"
_CONTROLLED = re.compile(
    r"\\[^a-zA-Z]|\\("
    + "|".join(["f", "sectd", *_COLOR_WORDS, *_PAGE_SETTINGS])
    + r")(-?\d+)?(?![a-zA-Z0-9])( ?)"
)

# The first table row of a section, and what can be before it: escaped characters, and
# page headers and footers, which have their own paragraphs
_TABLE_START = re.compile(
    r"\\[^a-zA-Z]|\{\\(?:header|footer)[lrf]?(?![a-zA-Z])|\\trowd(?![a-zA-Z])"
)


class _Rtf(NamedTuple):
    """The parts of an RTF file."""

    start: str  # Control words at the start of the file
    groups: list[str]  # Style sheet and other groups that are not in the text
    fonts: dict[int, str]
    colors: list[str]
    page_settings: dict[str, str]
    text: str


def assemble_rtf(
    input_files: PathInput | Sequence[PathInput], output_file: PathInput
) -> Path:
    """Combine multiple RTF files into a single RTF file.

    Each file is a section of the output that starts on a new page, with the page
    size, orientation, margins, page header, and page footer of the file. The color
    and font tables of the files are combined. Page number fields count the pages of
    the output.

    The files are expected to be created by rtflite or r2rtf. Styles and lists of
    files from word processors are only used from the first file.

    Args:
        input_files: Path or list of paths of the RTF files to combine.
        output_file: Path of the output file with the extension `.rtf`. Directories
            are created if they do not already exist.

    Returns:
        Path of the output file.

    Raises:
        ValueError: If there are no input files, if a file is not an RTF file, or if
            the output file has another extension.
        FileNotFoundError: If an input file is missing.
        IsADirectoryError: If the output file is an existing directory.
    """
    files = [_read_rtf(path) for path in _check_input_files(input_files)]

    fonts: dict[int, str] = {}
    colors: list[str] = []
    destinations: set[str] = set()
    sections: list[str] = []
    for file in files:
        font_numbers = {
            number: _add_font(fonts, number, font)
            for number, font in file.fonts.items()
        }
        color_numbers = [
            _add_color(colors, number, color)
            for number, color in enumerate(file.colors)
        ]
        text = _update_section(file, font_numbers, color_numbers)
        if sections:
            text = _add_paragraphs_before_table(text)

        # A section without a page header has the header of the section before it. An
        # assembled file has several sections.
        first_section = text[: _find_control_word(text, "sect")]
        missing = {name for name in destinations if f"{{\\{name}" not in first_section}
        empty = "".join(f"{{\\{name}\\pard\\par}}\n" for name in sorted(missing))
        destinations |= {name for name in ("header", "footer") if f"{{\\{name}" in text}
        sections.append(f"\\sectd{_get_section_settings(file)}\n{empty}{text}")

    first = files[0]
    page_settings = "".join(
        f"\\{name}{value}" for name, value in first.page_settings.items()
    )
    output = [first.start.rstrip()]
    if fonts:
        table = "\n".join(f"{{\\f{n}{font}}}" for n, font in sorted(fonts.items()))
        output.append(f"{{\\fonttbl{table}\n}}")
    if colors:
        output.append("{\\colortbl" + "".join(f"{color};\n" for color in colors) + "}")
    output += first.groups
    if page_settings:
        output.append(page_settings)
    # The paragraph with the section break is as small as the one of a page break
    output.append("\n{\\pard\\fs2\\sect}\n".join(sections))

    output_path = get_output_path(output_file, "rtf")
    output_path.write_text("{" + "\n".join(output) + "\n}\n", encoding="utf-8")
    return output_path


def _check_input_files(input_files: PathInput | Sequence[PathInput]) -> list[Path]:
    if isinstance(input_files, (str, os.PathLike)):
        input_files = [input_files]
    paths = [Path(path).expanduser() for path in input_files]
    if not paths:
        raise ValueError("Input files list cannot be empty")

    missing_files = [str(path) for path in paths if not path.exists()]
    if missing_files:
        raise FileNotFoundError(f"Missing files: {', '.join(missing_files)}")
    return paths


def _find_group_end(text: str, start: int) -> int:
    """Find the position after the group that starts with the brace at `start`."""
    depth = 0
    for match in re.compile(r"\\.|[{}]", re.DOTALL).finditer(text, start):
        if match[0] == "{":
            depth += 1
        elif match[0] == "}":
            depth -= 1
            if not depth:
                return match.end()
    raise ValueError("a group has no end")


def _find_control_word(text: str, name: str) -> int:
    """Find a control word, or the end of the text."""
    for match in _CONTROL_WORD.finditer(text):
        if match[1] == name:
            return match.start()
    return len(text)


def _iterate_groups(text: str) -> Iterator[str]:
    """Get the content of each group in a group."""
    position = text.find("{", 1)
    while position >= 0:
        end = _find_group_end(text, position)
        yield text[position + 1 : end - 1]
        position = text.find("{", end)


def _read_rtf(path: Path) -> _Rtf:
    text = path.read_text(encoding="utf-8").strip()
    try:
        if not text.startswith("{\\rtf"):
            raise ValueError("the file does not start with {\\rtf")
        text = text[1 : _find_group_end(text, 0) - 1]
    except ValueError as error:
        raise ValueError(f"'{path}' is not a valid RTF file: {error}") from error

    position = text.find("{") if "{" in text else len(text)
    start, text = text[:position], text[position:]

    groups, fonts, colors = [], {}, []
    while text.startswith(tuple("{" + name for name in _DOCUMENT_GROUPS)):
        end = _find_group_end(text, 0)
        group, text = text[:end], text[end:].lstrip()
        if group.startswith("{\\fonttbl"):
            for font in _iterate_groups(group):
                if match := re.match(r"\\f(\d+)", font):
                    fonts[int(match[1])] = font[match.end() :].rstrip()
        elif group.startswith("{\\colortbl"):
            colors = [
                color.strip()
                for color in group.removeprefix("{\\colortbl")[:-1].split(";")[:-1]
            ]
        else:
            groups.append(group)

    page_settings: dict[str, str] = {}
    for match in _CONTROL_WORD.finditer(start + text):
        if match[1] in _PAGE_SETTINGS:
            page_settings.setdefault(match[1], match[2] or "")
        elif match[1] in ("trowd", "sect", "page"):
            break
    return _Rtf(start, groups, fonts, colors, page_settings, text)


def _add_paragraphs_before_table(section: str) -> str:
    """Add small paragraphs to a section that starts with a table.

    LibreOffice removes an empty paragraph between a section break and a table, and the
    section break with it, but only the first one.
    """
    text = ""
    position = start = 0
    while match := _TABLE_START.search(section, position):
        if match[0] == "\\trowd":
            break
        position = match.end()
        if match[0].startswith("{"):
            text += section[start : match.start()]
            position = start = _find_group_end(section, match.start())
    else:
        return section

    text += section[start : match.start()]
    if re.sub(r"\\[a-zA-Z]+-?\d* ?|[{}\s]", "", text):
        return section
    n_paragraphs = len(re.findall(r"\\par(?![a-zA-Z])", text))
    paragraphs = "{\\pard\\fs2\\par}\n" * (2 - n_paragraphs)
    return section[: match.start()] + paragraphs + section[match.start() :]


def _add_font(fonts: dict[int, str], number: int, font: str) -> int:
    """Add a font to the font table, and get its number."""
    if fonts.setdefault(number, font) == font:
        return number
    for existing_number, existing_font in fonts.items():
        if existing_font == font:
            return existing_number
    number = max(fonts) + 1
    fonts[number] = font
    return number


def _add_color(colors: list[str], number: int, color: str) -> int:
    """Add a color to the color table, and get its number."""
    if number < len(colors) and colors[number] == color:
        return number
    if color not in colors:
        colors.append(color)
    return colors.index(color)


def _get_section_settings(file: _Rtf) -> str:
    return "".join(
        f"\\{_PAGE_SETTINGS[name]}{value}" for name, value in file.page_settings.items()
    )


def _update_section(
    file: _Rtf, font_numbers: dict[int, int], color_numbers: list[int]
) -> str:
    """Use the font and color tables of the output, and settings of a section."""
    section_settings = _get_section_settings(file)

    def replace(match: re.Match) -> str:
        name, value, space = match.groups()
        if name in _PAGE_SETTINGS:
            # The settings are the same for all pages of a section
            return ""
        if name == "sectd":
            # The sections of an assembled file have their own settings
            end = file.text.find("\\sectd", match.end())
            has_settings = file.text.find("\\pgwsxn", match.end(), end) >= 0
            return f"\\sectd{'' if has_settings else section_settings}{space}"
        if name is None or value is None:
            return match[0]
        number = int(value)
        if name == "f":
            number = font_numbers.get(number, number)
        elif 0 <= number < len(color_numbers):
            number = color_numbers[number]
        return f"\\{name}{number}{space}"

    return _CONTROLLED.sub(replace, file.text).strip()


def assemble_docx(
    input_files: PathInput | Sequence[PathInput],
    output_file: PathInput,
    landscape: bool | Sequence[bool] = False,
) -> Path:
    """Combine multiple RTF files into a single DOCX file.

    Args:
        input_files: Path or list of paths to input RTF files.
        output_file: Path of the output file with the extension `.docx`. Directories
            are created if they do not already exist.
        landscape: Whether the output should be landscape. Can be a single bool
            (applies to all) or a list of bools (one per file). Defaults to False.

    Returns:
        Path of the output file.

    Raises:
        ImportError: If `python-docx` is not installed.
        ValueError: If there are no input files, if the output file has another
            extension, or if `landscape` does not have one value for each file.
        TypeError: If a value of `landscape` is not True or False.
        FileNotFoundError: If an input file is missing.
        IsADirectoryError: If the output file is an existing directory.
    """
    try:
        import docx  # type: ignore
        from docx.enum.section import WD_ORIENT  # type: ignore
    except ImportError as e:
        raise ImportError(
            "python-docx is required for assemble_docx. "
            "Install it with: pip install 'rtflite[docx]'"
        ) from e

    paths = _check_input_files(input_files)
    landscape_list = _coerce_landscape_flags(landscape, len(paths))

    # Create new document
    doc = docx.Document()

    for i, (input_file, is_landscape) in enumerate(
        zip(paths, landscape_list, strict=True)
    ):
        # Set orientation for the current section
        section = doc.sections[-1]
        if is_landscape:
            section.orientation = WD_ORIENT.LANDSCAPE
            w, h = section.page_width, section.page_height
            if w is not None and h is not None and w < h:  # If currently portrait
                section.page_width = h
                section.page_height = w
        else:
            section.orientation = WD_ORIENT.PORTRAIT
            w, h = section.page_width, section.page_height
            if w is not None and h is not None and w > h:  # If currently landscape
                section.page_width = h
                section.page_height = w

        # Absolute path needed for fields
        abs_path = os.path.abspath(input_file)

        # Escape backslashes for the field code
        path_str = abs_path.replace("\\", "\\\\")

        # Create INCLUDETEXT field
        field_code = f'INCLUDETEXT "{path_str}"'

        # Add "Table X" caption
        p = doc.add_paragraph()
        p.add_run("Table ")
        _add_field(p, r"SEQ Table \* ARABIC")
        p.add_run("\n")  # Linebreak

        # Add the INCLUDETEXT field
        _add_field(p, field_code)

        # Handle section breaks
        if i < len(paths) - 1:
            doc.add_section()

    output_path = get_output_path(output_file, "docx")
    doc.save(str(output_path))
    return output_path


def _add_field(paragraph, field_code):
    """Add a complex field to a paragraph."""
    # This is low-level XML manipulation for python-docx to add fields
    from docx.oxml.ns import qn  # type: ignore
    from docx.oxml.shared import OxmlElement  # type: ignore

    run = paragraph.add_run()
    r = run._r
    fldChar = OxmlElement("w:fldChar")
    fldChar.set(qn("w:fldCharType"), "begin")
    r.append(fldChar)

    run = paragraph.add_run()
    r = run._r
    instrText = OxmlElement("w:instrText")
    instrText.set(qn("xml:space"), "preserve")
    instrText.text = field_code
    r.append(instrText)

    run = paragraph.add_run()
    r = run._r
    fldChar = OxmlElement("w:fldChar")
    fldChar.set(qn("w:fldCharType"), "separate")
    r.append(fldChar)

    # Add placeholder text so the field is visible/clickable
    if "SEQ" in field_code:
        run = paragraph.add_run("1")
    else:
        run = paragraph.add_run("Error! Reference source not found.")

    run = paragraph.add_run()
    r = run._r
    fldChar = OxmlElement("w:fldChar")
    fldChar.set(qn("w:fldCharType"), "end")
    r.append(fldChar)


def concatenate_docx(
    input_files: PathInput | Sequence[PathInput],
    output_file: PathInput,
    landscape: bool | Sequence[bool] = False,
) -> Path:
    """Concatenate DOCX files without relying on Word field toggles.

    This helper is useful when `RTFDocument.write_docx` already produced DOCX
    files and you need to stitch them together into a single document that can
    be distributed without refreshing fields in Microsoft Word.

    Args:
        input_files: Ordered collection of DOCX file paths to combine. The
            first document becomes the base; subsequent documents are appended
            as new sections.
        output_file: Path of the combined file with the extension `.docx`.
        landscape: Whether each appended section should be landscape. Accepts
            a single boolean applied to every section or a list/tuple matching
            ``input_files``.

    Returns:
        Path of the output file.

    Raises:
        ImportError: If ``python-docx`` is not installed.
        ValueError: If ``input_files`` is empty, if ``output_file`` has another
            extension, or if the ``landscape`` list length does not match
            ``input_files``.
        TypeError: If a value of ``landscape`` is not True or False.
        FileNotFoundError: If any input file is missing.
        IsADirectoryError: If ``output_file`` is an existing directory.
    """
    try:
        from docx import Document  # type: ignore
        from docx.enum.section import WD_SECTION  # type: ignore
    except ImportError as exc:
        raise ImportError(
            "python-docx is required for concatenate_docx. "
            "Install it with: pip install 'rtflite[docx]'"
        ) from exc

    paths = _check_input_files(input_files)
    orientation_flags = _coerce_landscape_flags(landscape, len(paths))

    combined_doc = Document(str(paths[0]))
    _set_section_orientation(combined_doc.sections[0], orientation_flags[0])

    for source_path, is_landscape in zip(paths[1:], orientation_flags[1:], strict=True):
        combined_doc.add_section(WD_SECTION.NEW_PAGE)
        _set_section_orientation(combined_doc.sections[-1], is_landscape)
        _append_document_body(combined_doc, Document(str(source_path)))

    output_path = get_output_path(output_file, "docx")
    combined_doc.save(str(output_path))
    return output_path


def _coerce_landscape_flags(
    landscape: bool | Sequence[bool],
    expected_length: int,
) -> list[bool]:
    """Normalize the ``landscape`` argument to a list and validate its values."""
    if isinstance(landscape, Iterable):
        flags = [from_numpy(flag) for flag in landscape]
    else:
        flags = [from_numpy(landscape)] * expected_length
    if not all(isinstance(flag, bool) for flag in flags):
        raise TypeError(
            "`landscape` must be True or False, or a list with one of them for each "
            f"input file, got {landscape!r}"
        )
    if len(flags) != expected_length:
        raise ValueError("Length of landscape list must match input files")

    return flags


def _set_section_orientation(section: "Section", landscape: bool) -> None:
    """Set section orientation and swap dimensions if needed."""
    from docx.enum.section import WD_ORIENT  # type: ignore

    section.orientation = WD_ORIENT.LANDSCAPE if landscape else WD_ORIENT.PORTRAIT
    width, height = section.page_width, section.page_height
    if width is None or height is None:
        return

    if (landscape and width < height) or (not landscape and width > height):
        section.page_width, section.page_height = height, width


def _append_document_body(target: "DocxDocument", source: "DocxDocument") -> None:
    """Copy body content from ``source`` into ``target`` without section props."""
    for element in list(source.element.body):
        if element.tag.endswith("}sectPr"):
            continue
        target.element.body.append(deepcopy(element))
