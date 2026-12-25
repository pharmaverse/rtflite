"""Assemble multiple RTF files into a single RTF or DOCX file."""

import os
import re
import zipfile
import zlib
from collections.abc import Callable, Iterable, Iterator, Sequence
from itertools import count
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple

from .attributes import from_numpy
from .paths import get_input_paths, get_output_path
from .rtf.syntax import has_control_word
from .services.color_service import color_service
from .text_conversion import encode_characters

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
# All characters of a file without the braces
_NO_BRACES = bytes(set(range(256)) - set(b"{}"))

# The type of a section that does not start on the next page. Escaped characters are
# matched too, and are not replaced
_SECTION_TYPE = re.compile(r"\\[^a-zA-Z]|\\sbk(?:none|col|even|odd)(?![a-zA-Z])")

# The first table row of a section, and what can be before it: escaped characters, page
# headers and footers, which have their own paragraphs, and groups that are not
# displayed. The groups with `\*` of fields and pictures are a part of displayed text
_TABLE_START = re.compile(
    r"\\[^a-zA-Z]|\{\\(?:header|footer)[lrf]?(?![a-zA-Z])"
    r"|\{\\\*\\(?!fldinst|shppict)|\\trowd(?![a-zA-Z])"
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
    the output. They start again with a file that has `\\pagenumber_hardcoding` in its
    page header or footer.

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
        IsADirectoryError: If an input file or the output file is a directory.
    """
    files = [_read_rtf(path) for path in _check_input_files(input_files)]

    fonts: dict[int, str] = {}
    colors: list[str] = []
    numbers = [
        (
            {
                number: _add_font(fonts, number, font)
                for number, font in file.fonts.items()
            },
            [
                _add_color(colors, number, color)
                for number, color in enumerate(file.colors)
            ],
        )
        for file in files
    ]
    # A file of r2rtf with only black text has the number of black in the table of all
    # colors, but no color table
    all_colors = _split_colors(color_service.generate_rtf_color_table())
    has_all_colors = colors[: len(all_colors)] == all_colors

    destinations: list[str] = []
    sections: list[str] = []
    for file, (font_numbers, color_numbers) in zip(files, numbers, strict=True):
        text = _update_section(file, font_numbers, color_numbers, has_all_colors)
        # An assembled file has several sections. The other ones keep their type
        end = _find_control_word(text, "sect")
        first_section, other_sections = text[:end], text[end:]
        if sections:
            # A word processor can write a type for the start of a file
            if "\\sbk" in first_section:
                first_section = _SECTION_TYPE.sub(
                    lambda match: "\\sbkpage" if match[0][1:4] == "sbk" else match[0],
                    first_section,
                )
            first_section = _add_paragraphs_before_table(first_section)

        # A section without a page header has the header of the section before it. The
        # empty one is as small as the paragraph with the section break, because a page
        # can be full.
        empty = "".join(
            f"{{\\{name}\\pard\\fs2\\par}}\n"
            for name in destinations
            if f"{{\\{name}" not in first_section
        )
        destinations = [
            name
            for name in ("header", "footer")
            if name in destinations or f"{{\\{name}" in text
        ]
        settings = _get_section_settings(file)
        sections.append(f"\\sectd{settings}\n{empty}{first_section}{other_sections}")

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
    paths = get_input_paths(input_files, "input_files")
    if not paths:
        raise ValueError("Input files list cannot be empty")

    missing_files = [str(path) for path in paths if not path.exists()]
    if missing_files:
        raise FileNotFoundError(f"Missing files: {', '.join(missing_files)}")
    directories = [f"'{path}'" for path in paths if path.is_dir()]
    if directories:
        raise IsADirectoryError(
            f"The input files have directories: {', '.join(directories)}"
        )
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


def _find_document_end(text: str) -> int:
    """Find the position after the group of a document, which has no braces after it."""
    # Compare all braces at once, which is much faster for a long file than a loop
    end = text.rfind("}") + 1
    if text[end - 2] != "\\" and "{" not in text[end:] and _is_group(text):
        return end

    end = _find_group_end(text, 0)
    if re.search("[{}]", text[end:]):
        raise ValueError("there is a brace after the end of the document")
    return end


def _is_group(text: str) -> bool:
    """Check if the first and the last brace of RTF code are a pair.

    The result is also `False` for code with more than 20 levels of groups.
    """
    # Escaped braces are text. The backslashes are first, because `\\\\{` is a displayed
    # backslash and the start of a group
    for character in ("\\\\", "\\{", "\\}"):
        text = text.replace(character, "")
    braces = text.encode().translate(None, _NO_BRACES)
    inner = braces[1:-1]
    for _ in range(20):
        inner = inner.replace(b"{}", b"")
    return not inner and braces[:1] + braces[-1:] == b"{}"


def _find_control_word(text: str, name: str) -> int:
    """Find a control word, or the end of the text."""
    # Most files do not have the word, and this is much faster than the pattern
    if f"\\{name}" in text:
        for match in re.finditer(rf"\\[^a-zA-Z]|\\{name}(?![a-zA-Z])", text):
            if match[0] == f"\\{name}":
                return match.start()
    return len(text)


def _iterate_groups(text: str) -> Iterator[str]:
    """Get the content of each group in a group."""
    position = text.find("{", 1)
    while position >= 0:
        end = _find_group_end(text, position)
        yield text[position + 1 : end - 1]
        position = text.find("{", end)


def _split_colors(table: str) -> list[str]:
    """Get the colors of a color table."""
    colors = table.strip().removeprefix("{\\colortbl").removesuffix("}")
    return [color.strip() for color in colors.split(";")[:-1]]


def _encode_bytes(text: str) -> str:
    """Encode characters that are single bytes as RTF code such as `\\'e9`."""
    return "".join(f"\\'{ord(character):02x}" for character in text)


def _read_text(path: Path) -> str:
    """Read RTF code, where characters that are not ASCII are replaced by RTF code.

    r2rtf 1.3.1 and other programs write such characters. A byte order mark, which an
    editor can add, is removed.
    """
    data = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    encode: Callable[[str], str] = encode_characters
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # The character of a byte depends on the settings of the document and the font
        text = data.decode("latin-1")
        encode = _encode_bytes
    if text.isascii():
        return text

    # A backslash before such a character is not a control word
    text = re.sub(r"\\\\|\\(?=[^\x00-\x7F])", r"\\\\", text)
    # The code changes the setting `\uc`, which has another value in few files
    template = "{%s}" if has_control_word(text, r"uc(?!1(?!\d))\d") else "%s"
    return re.sub(r"[^\x00-\x7F]+", lambda match: template % encode(match[0]), text)


def _read_rtf(path: Path) -> _Rtf:
    text = _read_text(path).strip()
    try:
        if not text.startswith("{\\rtf"):
            raise ValueError("the file does not start with {\\rtf")
        if "\\bin" in text and has_control_word(text, r"bin\d"):
            raise ValueError("binary data (\\bin) is not supported")
        text = text[1 : _find_document_end(text) - 1]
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
            colors = _split_colors(group)
        else:
            groups.append(group)

    page_settings: dict[str, str] = {}
    code = start + text
    position = 0
    for match in _CONTROL_WORD.finditer(code):
        if match.start() < position:
            continue
        if re.fullmatch("(?:header|footer)[lrf]?", match[1] or ""):
            # A page header can have table rows and page breaks
            position = _find_group_end(code, code.rindex("{", 0, match.start()))
        elif match[1] in _PAGE_SETTINGS:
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
    # The table of the first file with colors does not change
    if number == len(colors):
        colors.append(color)
        return number
    if color not in colors:
        colors.append(color)
    return colors.index(color)


def _get_section_settings(file: _Rtf) -> str:
    return "".join(
        f"\\{_PAGE_SETTINGS[name]}{value}" for name, value in file.page_settings.items()
    )


def _update_section(
    file: _Rtf,
    font_numbers: dict[int, int],
    color_numbers: list[int],
    has_all_colors: bool,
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
        elif not has_all_colors:
            number = 0  # The default color, and not a color of another file
        return f"\\{name}{number}{space}"

    # Most files of a study have the same fonts, and each cell has the number of a font
    words = ["sectd", *_COLOR_WORDS, *_PAGE_SETTINGS]
    if any(number != new_number for number, new_number in font_numbers.items()):
        words.append("f")
    # Escaped characters are matched too, because `\\\\cf1` is a backslash and "cf1"
    pattern = rf"\\[^a-zA-Z]|\\({'|'.join(words)})(-?\d+)?(?![a-zA-Z0-9])( ?)"
    return re.sub(pattern, replace, file.text).strip()


def assemble_docx(
    input_files: PathInput | Sequence[PathInput],
    output_file: PathInput,
    landscape: bool | Sequence[bool] = False,
) -> Path:
    """Combine multiple RTF files into a single DOCX file.

    Each file starts on a new page, with the page size of the file.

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
        IsADirectoryError: If an input file or the output file is a directory.
    """
    try:
        import docx  # type: ignore
        from docx.shared import Twips  # type: ignore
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
        section = doc.sections[-1]
        width, height = _get_page_size(input_file)
        section.page_width, section.page_height = Twips(width), Twips(height)
        _set_section_orientation(section, is_landscape)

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


def _get_page_size(path: Path) -> tuple[int, int]:
    """Get the width and height of the pages of an RTF file in twips."""
    text = path.read_text(encoding="utf-8", errors="replace")
    # The size of the document or of its first section. Letter is the default.
    sizes = re.findall(r"(?<!\\)\\(?:paper|pg)([wh])(?:sxn)?([1-9]\d*)", text)
    size = {"w": 12240, "h": 15840} | {name: int(x) for name, x in reversed(sizes)}
    return size["w"], size["h"]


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
    be distributed without refreshing fields in Microsoft Word. Each file starts on a
    new page, and keeps its pictures, page headers, page footers, page size, and
    margins. Styles are the ones of the first file. Page numbers start again with a
    file that has `\\pagenumber_hardcoding` in its page header or footer.

    Args:
        input_files: Ordered collection of DOCX file paths to combine. The
            first document becomes the base; subsequent documents are appended
            as new sections.
        output_file: Path of the combined file with the extension `.docx`.
        landscape: Whether each appended section should be landscape. Accepts
            a single boolean applied to every section or a list/tuple matching
            ``input_files``. Defaults to False, also for files with landscape pages.
            It is not used for a file that has portrait and landscape pages.

    Returns:
        Path of the output file.

    Raises:
        ImportError: If ``python-docx`` is not installed.
        ValueError: If ``input_files`` is empty, if ``output_file`` has another
            extension, if the ``landscape`` list length does not match
            ``input_files``, if a file cannot be read as a DOCX file, or if a file
            has content that cannot be copied, such as footnotes of Word.
        TypeError: If a value of ``landscape`` is not True or False.
        FileNotFoundError: If any input file is missing.
        IsADirectoryError: If an input file or ``output_file`` is a directory.
    """
    try:
        from docx import Document  # type: ignore
        from docx.opc.exceptions import PackageNotFoundError  # type: ignore
    except ImportError as exc:
        raise ImportError(
            "python-docx is required for concatenate_docx. "
            "Install it with: pip install 'rtflite[docx]'"
        ) from exc

    def read(path: Path) -> "DocxDocument":
        # python-docx has the same error for a file without read permission as for a
        # file with another format
        with open(path, "rb"):
            pass
        try:
            document = Document(str(path))
            if document.element.body is None:
                raise ValueError("the document has no body")
        except (
            PackageNotFoundError,
            KeyError,
            ValueError,
            RuntimeError,  # Encrypted ZIP file
            SyntaxError,  # XML that is not valid
            zipfile.BadZipFile,
            zlib.error,
        ) as error:
            raise ValueError(
                f"'{path}' cannot be read as a DOCX file: {error}"
            ) from error
        return document

    paths = _check_input_files(input_files)
    orientation_flags = _coerce_landscape_flags(landscape, len(paths))

    combined_doc = read(paths[0])
    for i, (path, is_landscape) in enumerate(
        zip(paths, orientation_flags, strict=True)
    ):
        document = combined_doc if i == 0 else read(path)
        document.element.body.get_or_add_sectPr()
        # A file with pages in both directions keeps them
        directions = {
            (section.page_width or 0) > (section.page_height or 0)
            for section in document.sections
        }
        if len(directions) == 1:
            for section in document.sections:
                _set_section_orientation(section, is_landscape)
        if i > 0:
            _append_document(combined_doc, document, path)

    # The numbers of the pictures must be unique
    for number, properties in enumerate(combined_doc.element.xpath("//wp:docPr")):
        properties.set("id", str(number + 1))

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
    from docx.shared import Twips  # type: ignore

    section.orientation = WD_ORIENT.LANDSCAPE if landscape else WD_ORIENT.PORTRAIT
    # The default page size is Letter, as in `RTFPage`
    width = section.page_width or Twips(12240)
    height = section.page_height or Twips(15840)
    if (landscape and width < height) or (not landscape and width > height):
        section.page_width, section.page_height = height, width


# Content with its own part of the file, which is not copied
_NOT_COPIED = {
    "footnotes": "//w:footnoteReference",
    "endnotes": "//w:endnoteReference",
    "comments": "//w:commentReference",
    "lists": "//w:numPr/w:numId[@w:val != '0']",
}
# Namespace of attributes that refer to other parts
_REFERENCE = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


class _PartCopies:
    """Copies of the parts of a DOCX file in another file, such as pictures."""

    def __init__(self, package: Any) -> None:
        self.package = package
        self.names = {str(part.partname).lower() for part in package.iter_parts()}
        self.copies: dict[Any, Any] = {}

    def copy_references(self, element: Any, source: Any, target: Any) -> None:
        """Copy the parts that an element refers to, and change its references.

        Raises:
            ValueError: If the element refers to a part that does not exist.
        """
        for node in element.iter():
            for name, number in list(node.attrib.items()):
                if not name.startswith(_REFERENCE) or not number:
                    continue
                if number not in source.rels:
                    raise ValueError(f"the file refers to the missing part {number!r}")
                relationship = source.rels[number]
                node.set(
                    name,
                    target.relate_to(
                        self._get_target(relationship),
                        relationship.reltype,
                        relationship.is_external,
                    ),
                )

    def _get_target(self, relationship: Any) -> Any:
        """Get the copy of a part, or an external address."""
        if relationship.is_external:
            return relationship.target_ref

        from docx.opc.packuri import PackURI  # type: ignore
        from docx.opc.part import PartFactory  # type: ignore

        part = relationship.target_part
        if part not in self.copies:
            stem, extension = os.path.splitext(str(part.partname))
            stem = stem.rstrip("0123456789")
            name = next(
                name
                for number in count(1)
                if (name := f"{stem}{number}{extension}").lower() not in self.names
            )
            self.names.add(name.lower())
            copy: Any = PartFactory(
                PackURI(name),
                part.content_type,
                relationship.reltype,
                part.blob,
                self.package,
            )
            self.copies[part] = copy
            # For example, a picture in a page header
            for child in part.rels.values():
                copy.load_rel(
                    child.reltype,
                    self._get_target(child),
                    child.rId,
                    child.is_external,
                )
        return self.copies[part]


def _append_document(
    target: "DocxDocument", source: "DocxDocument", path: Path
) -> None:
    """Add a document as new sections with their own content and page setup."""
    from docx.enum.section import WD_SECTION  # type: ignore

    if found := [name for name, x in _NOT_COPIED.items() if source.element.xpath(x)]:
        raise ValueError(
            f"Cannot add '{path}', because it has {' and '.join(found)}, which are not "
            "supported by `concatenate_docx()`"
        )
    if (
        source.settings.odd_and_even_pages_header_footer
        != target.settings.odd_and_even_pages_header_footer
    ):
        raise ValueError(
            f"Cannot add '{path}', because only some of the files have different page "
            "headers and footers on odd and even pages"
        )

    n_sections = len(target.sections)
    body = target.element.body
    _end_last_section(body)
    parts = _PartCopies(target.part.package)
    for element in list(source.element.body):
        try:
            parts.copy_references(element, source.part, target.part)
        except ValueError as e:
            raise ValueError(f"Cannot add '{path}', because {e}") from e
        body.append(element)

    # A section without a page header has the header of the section before it
    before = target.sections[:n_sections]
    section = target.sections[n_sections]
    section.start_type = WD_SECTION.NEW_PAGE
    for kind in ("header", "footer"):
        names = [f"{page}{kind}" for page in ("", "first_page_", "even_page_")]
        if all(
            getattr(x, name).is_linked_to_previous for x in before for name in names
        ):
            continue
        for name in names:
            header = getattr(section, name)
            if header.is_linked_to_previous:
                header.is_linked_to_previous = False
                _set_minimum_height(header.paragraphs[0]._p)


def _end_last_section(body: Any) -> None:
    """Move the properties of the last section from the body to its last paragraph."""
    from docx.oxml.ns import qn  # type: ignore

    properties = body.get_or_add_sectPr()
    body.remove(properties)
    has_paragraph = len(body) and body[-1].tag == qn("w:p")
    if has_paragraph and not body[-1].xpath("./w:pPr/w:sectPr"):
        paragraph = body[-1]
    else:
        paragraph = body.add_p()
        _set_minimum_height(paragraph)
    paragraph.set_sectPr(properties)


def _set_minimum_height(paragraph: Any) -> None:
    """Set the height of an empty paragraph to 1 point, because a page can be full."""
    from docx.oxml.ns import qn  # type: ignore

    spacing = paragraph.get_or_add_pPr().get_or_add_spacing()
    for name, value in (
        ("before", "0"),
        ("after", "0"),
        ("line", "20"),
        ("lineRule", "exact"),
    ):
        spacing.set(qn(f"w:{name}"), value)
