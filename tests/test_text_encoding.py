"""Text values are displayed as they are, except for markup."""

import random
import re

import polars as pl
import pytest

import rtflite as rtf
from rtflite.dictionary.unicode_latex import latex_to_char
from rtflite.text_conversion import TextConverter, encode_text
from rtflite.text_conversion.encoder import (
    _ALLOWED_WORDS,
    _ALLOWED_WORDS_WITH_NUMBER,
    insert_page_numbers,
    join_lines,
)
from rtflite.text_conversion.symbols import LaTeXSymbolMapper


class TestUnicode:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("25\u00b0C", "25\\uc1\\u176*C"),
            ("caf\u00e9", "caf\\uc1\\u233*"),
            ("\u00b1", "\\uc1\\u177*"),
            ("\u2265", "\\uc1\\u8805*"),
            ("\uff1e", "\\uc1\\u-226*"),
            ("\U0001f600", "\\uc1\\u-10179*\\uc1\\u-8704*"),
            ("\U0001d6fc", "\\uc1\\u-10187*\\uc1\\u-8452*"),
        ],
    )
    @pytest.mark.parametrize("convert", [True, False])
    def test_characters(self, text, expected, convert):
        assert encode_text(text, convert) == expected

    def test_every_component(self):
        text = "\u00b5g \u4e2d \U0001f600 }"
        components = {
            f"rtf_{name}": getattr(rtf, component)(text=[text])
            for name, component in {
                "page_header": "RTFPageHeader",
                "page_footer": "RTFPageFooter",
                "title": "RTFTitle",
                "subline": "RTFSubline",
                "column_header": "RTFColumnHeader",
                "footnote": "RTFFootnote",
                "source": "RTFSource",
            }.items()
        }
        df = pl.DataFrame({"a": [f"page_by {text}"] * 2, "b": [text] * 2})
        for body in (
            rtf.RTFBody(page_by="a"),
            rtf.RTFBody(subline_by="a"),
            rtf.RTFBody(page_by="a", new_page=True),
        ):
            output = rtf.RTFDocument(df=df, rtf_body=body, **components).rtf_encode()
            assert output.isascii()
            assert is_balanced(output)
            assert output.count(encode_text(text)) >= len(components) + 3


class TestEscaping:
    @pytest.mark.parametrize("convert", [True, False])
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("BMI }25", "BMI \\}25"),
            ("set {1,2", "set \\{1,2"),
            ("set {1, 2}", "set \\{1, 2\\}"),
            ("path C:\\data\\adam", "path C:\\\\data\\\\adam"),
            ("C:\\inputs\\notes\\number\\", "C:\\\\inputs\\\\notes\\\\number\\\\"),
            ("C:\\users\\file1", "C:\\\\users\\\\file1"),
            ("\\1 \\", "\\\\1 \\\\"),
            ("\\Line \\lines \\fs", "\\\\Line \\\\lines \\\\fs"),
            ("} {", "\\} \\{"),
            ("{a {b}", "\\{a \\{b\\}"),
            ("{\\b a} {b", "{\\b a} \\{b"),
        ],
    )
    def test_text(self, text, expected, convert):
        assert encode_text(text, convert) == expected

    @pytest.mark.parametrize("convert", [True, False])
    @pytest.mark.parametrize(
        "text",
        [
            "a\\line b",
            "Page \\chpgn of {\\field{\\*\\fldinst NUMPAGES }}",
            "\\{1, 2\\} a\\\\b",
            "\\'e9\\~\\u945* \\uc1\\u-226*",
            "{\\b a}{\\fs18\\cf1 b} {a \\b b}",
            "\\b{a}\\b0 b",
            "\\super {2}",
            "\\u945*{2} \\u945?{2} \\u945{2}",
        ],
    )
    def test_rtf_markup(self, text, convert):
        assert encode_text(text, convert) == text

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("x^2", "x\\super 2"),
            ("x{^2}", "x{\\super 2}"),
            ("x_{max}", "x\\sub {max}"),
            ("a\\_b\\^c", "a_b^c"),
            ("{\\_a}", "\\{_a\\}"),
            ("a\nb", "a\\line b"),
            ("{\\alpha}", "{\\uc1\\u945*}"),
            ("{1, \\alpha}", "\\{1, \\uc1\\u945*\\}"),
            ("{>= 5}", "\\{\\uc1\\u8805* 5\\}"),
            ("N>=65", "N\\uc1\\u8805*65"),
            ("p<=0.05", "p\\uc1\\u8804*0.05"),
            ("20.0{<=}23.0 {>=}", "20.0{\\uc1\\u8804*}23.0 {\\uc1\\u8805*}"),
            ("{<=5} {a>=}", "\\{\\uc1\\u8804*5\\} \\{a\\uc1\\u8805*\\}"),
            ("\\{<=\\}", "\\{\\uc1\\u8804*\\}"),
            ("2 \\times 3 \\div 4", "2 \\uc1\\u215* 3 \\uc1\\u247* 4"),
            ("\\pagenumber of \\pagefield", None),
            ("\\\\alpha", "\\\\alpha"),
        ],
    )
    def test_shortcuts(self, text, expected):
        if expected is None:
            expected = "\\chpgn  of {\\field{\\*\\fldinst NUMPAGES }} "
        assert encode_text(text) == expected

    def test_without_conversion(self):
        text = "\\alpha {^a} x_1 >= 2"
        assert encode_text(text, convert=False) == "\\\\alpha \\{^a\\} x_1 >= 2"

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("Placebo\n(N=86)", "Placebo (N=86)"),
            ("a\r\nb\n\nc", "a b c"),
            ("\u00e9\n{\\b b}\nc", "\\uc1\\u233* {\\b b} c"),
            ("C:\\pictures\\\nb", "C:\\\\pictures\\\\ b"),
            # The space ends the control word, like the line end
            ("\\b\na\\b0\nb", "\\b a\\b0 b"),
            ("\\b\n{a}", "\\b \\{a\\}"),
            # There is no word at the start and end of a group
            ("10{\n\\super 9\n}", "10{\n\\super 9\n}"),
            ("{\\b a}\n\\{\nb\n\\}", "{\\b a} \\{ b \\}"),
            # Line ends that do not join two words, and those in the code of a picture
            ("\na \nb\n c\t\nd\n", None),
            ("{\\pict\\pngblip\\picw9 89\n50\r\n4e}", None),
        ],
    )
    def test_line_break_without_conversion(self, text, expected):
        assert encode_text(text, convert=False) == (expected or text)

    @pytest.mark.parametrize(
        "text",
        [
            "Headache\rNausea",
            "a\r\rb",
            "\u00e9\r\u00e9",
            "1\r-1",
            "{1}\r{2}",
            "\\{\ra\r\\}",
            # Commands, paths, page numbers, and characters are text
            "\\alpha\r\\beta",
            "C:\\data\r\\\\line\rb",
            "\\totalpage\r\\pagenumber\rb",
            "\\line10\rmg",
            "\\uc1\\u8805*\r\\uc1\\u8805*",
            "a\r\\bullet b",
            "a\r\\ldblquote b",
            # Groups with a format
            "{^a}\rb\r{_c}",
            rtf.rich_text("{.strong a}\r{.emph b}\rc"),
            rtf.rich_text("a\r{.red b}", theme={".red": {"color": "red"}}),
            "{\\field{\\*\\fldinst PAGE}}\rb",
            "{\\b a }\rb",
            # Formats without a group
            "a\r\\i b\\i0",
            "10\r\\super 9\\nosupersub /L",
            "a\r\\b0\\fs18 b",
            # Braces that are displayed
            "{ a }\rb",
            "a\r{ b }",
            "\\{ a \\}\r\\{ b \\}",
        ],
    )
    def test_carriage_return_between_two_words(self, text):
        """The words would be joined without a line break."""
        # Several carriage returns are one line end, for example "\r\r\n"
        expected = re.sub("\r+", "\n", text)
        for convert, line_break in ((True, "\\line "), (False, " ")):
            encoded = encode_text(text, convert)
            assert encoded == encode_text(expected, convert)
            assert "\r" not in encoded
            assert line_break in encoded

    @pytest.mark.parametrize(
        "text",
        [
            "\r",
            "a\r",
            "\ra",
            "a\r b",
            "a \rb",
            "a\t\r\rb",
            # Directly after a control word, which they end, and before one
            "x\\line\ry",
            "x\r\\line y",
            "\\b\ra",
            "\\fs18\ra\\u945\rb",
            # Before a format without text
            "\\b a\r\\b0",
            "{\\b a\r\\b0}",
            "a\r\\b  b",
            # At the start and end of a group
            "10{\r\\super 9\r}",
            "a\r{\\b  b}",
            # RTF code of paragraphs, fields, and pictures
            "\\pard\\ql\r{\\b a}\\par\r{\\pard\\qc b\\par}\r{\\pard c\r\\par\r}\r",
            "{\\field\r{\\*\\fldinst\r{\\b PAGE\r1}\r}\r{\\fldrslt\r1}\r}\r",
            '{\\field{\\fldinst HYPERLINK\r"a"}\r{\\fldrslt b}}',
            "a\r{\\pict\\pngblip\\picw9\r89\r50}\rb",
            "{\\*\\shppict\r{\\pict\\pngblip 89\r50}}\r",
        ],
    )
    def test_other_carriage_returns(self, text):
        """No word is before or after them, or they end a control word."""
        assert encode_text(text) == text
        assert encode_text(text, convert=False) == text

    @pytest.mark.parametrize("text", ["a\r\nb", "a\r\r\nb", "a\n\rb"])
    def test_carriage_return_next_to_a_line_feed(self, text):
        assert encode_text(text) == text.replace("\n", "\\line ")
        assert encode_text(text, convert=False) == "a b"

    def test_literal_text_in_table(self):
        """The values of issue #231 are displayed in every component."""
        for text in ("BMI }25", "set {1,2", "path C:\\data\\adam"):
            output = rtf.RTFDocument(
                df=pl.DataFrame({"a": [text, "row"]}),
                rtf_title=rtf.RTFTitle(text=text),
                rtf_column_header=rtf.RTFColumnHeader(text=[text]),
                rtf_footnote=rtf.RTFFootnote(text=text),
            ).rtf_encode()
            assert output.count(f"{{\\f0 {encode_text(text)}}}") == 4
            assert is_balanced(output)

    def test_random_text(self):
        """The output is ASCII with balanced braces for every text."""
        parts = [
            *"{}\\^_ a1*\n",
            "\\{",
            "\\}",
            "\\b ",
            "\\alpha",
            "\\u8",
            "{^",
            ">=",
            "\u00e9",
            "\\line",
            "-1",
            "\\bar",
            "{x}",
        ]
        generator = random.Random(1)
        for _ in range(5000):
            text = "".join(generator.choices(parts, k=generator.randint(1, 12)))
            for convert in (True, False):
                output = encode_text(text, convert)
                assert output.isascii()
                assert is_balanced(output), text
                assert encode_text(output, convert=False) == output


class TestControlWords:
    @pytest.mark.parametrize("convert", [True, False])
    @pytest.mark.parametrize(
        "text",
        [
            "{\\lang1033 English} text",
            "\\tqr\\tx9000 Left\\tab Right",
            "\\tqc\\tx4500 \\tab Centre",
            "\\tqdec\\tx3000 \\tab 12.5",
            "\\tx3000 \\tab Left",
            "a\\par\\pard\\intbl\\qr b",
        ],
    )
    def test_language_and_paragraph(self, text, convert):
        assert encode_text(text, convert) == text

    def test_symbol_with_the_name_of_a_control_word(self):
        assert _ALLOWED_WORDS.isdisjoint(name[1:] for name in latex_to_char)
        names = {
            name for name in _ALLOWED_WORDS_WITH_NUMBER if f"\\{name}" in latex_to_char
        }
        assert names == {"lang"}
        assert encode_text("\\lang x") == "\\uc1\\u10218* x"
        assert encode_text("{\\lang}") == "{\\uc1\\u10218*}"
        assert encode_text("\\lang x", convert=False) == "\\\\lang x"

    @pytest.mark.parametrize("convert", [True, False])
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("LS mean\\line-0.53", "LS mean\\line -0.53"),
            ("Drug A\\line10 mg", "Drug A\\line 10 mg"),
            ("18\\endash64 years", "18\\endash 64 years"),
            ("10\\super9/L", "10\\super 9/L"),
            ("a\\sub0.5\\sub05\\super-0", "a\\sub 0.5\\sub 05\\super -0"),
            ("Week\\tab12", "Week\\tab 12"),
            # Programs read a hyphen as the start of a number
            ("LS mean\\line-.53", "LS mean\\line -.53"),
            ("\\tab-NA \\b--1 {\\b-0.5}", "\\tab -NA \\b --1 {\\b -0.5}"),
            # These are not changed
            ("10\\super 9\\super0 .5 H{\\sub0} m\\super 2\\super0. A", None),
            ("\\totalpage- \\u8805-1 \\fs18-1", None),
            ("\\line 10 \\line -1", None),
            ("\\\\line10", None),
            ("\\b1 a\\b0 b\\ul0  c", None),
            ("\\fs18\\u945*\\hyphpar0 a", None),
        ],
    )
    def test_number_of_a_word_without_parameter(self, text, expected, convert):
        assert encode_text(text, convert) == (expected or text)

    def test_number_of_pages_after_a_number(self):
        text = encode_text("\\line1\\totalpage\\line\\totalpage1")
        assert insert_page_numbers(text, 1, 3) == "\\line 13\\line 31"

    def test_words_with_a_number(self):
        """The control words of RTF 1.9.1 with the value 0 for off, `super`, and `sub`.

        Only some programs switch the last two off.
        """
        words = {
            word
            for word in _ALLOWED_WORDS - {"pgnhardcoding", "totalpage"}
            if encode_text(f"\\{word}0") == f"\\{word}0"
        }
        assert " ".join(sorted(words)) == (
            "b caps embo hyphpar i impr outl scaps shad strike striked sub super ul "
            "uld uldash uldashd uldashdd uldb ulth ulw ulwave"
        )

    @pytest.mark.parametrize("convert", [True, False])
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("{\\*\\fldinst PAGE}", "{\\*\\fldinst PAGE}"),
            ("{\\*\\name x}", "\\{\\\\*\\\\name x\\}"),
            ("\\{\\*\\b x", "\\{\\\\*\\b x"),
            ("{\\*\\b x", "\\{\\\\*\\b x"),
        ],
    )
    def test_destination(self, text, expected, convert):
        r"""`\\*` is only markup at the start of a group."""
        assert encode_text(text, convert) == expected

    @pytest.mark.parametrize("convert", [True, False])
    def test_number_has_ascii_digits(self, convert):
        digit = "\u0661"
        assert encode_text(f"\\b{digit}", convert) == "\\b\\uc1\\u1633*"
        assert encode_text(f"\\fs{digit}", convert) == "\\\\fs\\uc1\\u1633*"


class TestSymbols:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("5 \\mug/mL", "5 \u03bcg/mL"),
            ("\\mumol \\muL", "\u03bcmol \u03bcL"),
            ("\\music", "\\music"),
            ("5 \\mu{g}/mL", "5 \u03bc{g}/mL"),
            ("\\sqrt[3]{x} \\sqrt{x} \\sqrt[5]{x}", "\u221b{x} \u221a{x} \u221a[5]{x}"),
            ("\\alpha{\\beta}", "\u03b1{\u03b2}"),
            ("\\mathbb{R}{a}", "\u211d{a}"),
            ("a \\| b", "a \u2016 b"),
            ("\\unknown{\\beta}", "\\unknown{\u03b2}"),
            ("\\\\alpha", "\\\\alpha"),
        ],
    )
    def test_commands(self, text, expected):
        assert TextConverter().convert_latex_to_unicode(text) == expected

    def test_every_command_is_converted(self):
        mapper = LaTeXSymbolMapper()
        for command, character in mapper.latex_to_char.items():
            assert mapper.match_command(command) == (character, len(command))
            assert encode_text(command) == encode_text(character)

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("Mean \\bar{x}", "Mean {x\\uc1\\u772*}"),
            ("\\hat{p}_1", "{p\\uc1\\u770*}\\sub 1"),
            ("\\hat{\\beta}{1}", "{\\uc1\\u946*\\uc1\\u770*}\\{1\\}"),
            ("\\tilde{\u03b2}", "{\\uc1\\u946*\\uc1\\u771*}"),
            ("\\not{=}", "{=\\uc1\\u824*}"),
            ("{^\\bar{x}}", "{\\super {x\\uc1\\u772*}}"),
            # These are not changed
            ("x\\bar y\\bar{}", "x\\uc1\\u772* y\\uc1\\u772*{}"),
            ("\\bar{ab}", "\\uc1\\u772*{ab}"),
            ("\\bar{ }", "\\uc1\\u772*{ }"),
            ("\\bar{^}", "\\uc1\\u772*{\\super }"),
            ("\\bar{\\unknown}", "\\uc1\\u772*{\\\\unknown}"),
            ("\\bar{x", "\\uc1\\u772*\\{x"),
            ("\\mu{g} \\sqrt{x}", "\\uc1\\u956*{g} \\uc1\\u8730*{x}"),
        ],
    )
    def test_accents(self, text, expected):
        """An accent is a combining character, which is after its letter."""
        assert encode_text(text) == expected

    def test_accent_without_conversion(self):
        assert encode_text("\\bar{x}", convert=False) == "\\\\bar\\{x\\}"

    def test_statistics(self):
        statistics = TextConverter().get_conversion_statistics("\\mu{g} \\a{b} \\mug")
        assert statistics["converted_commands"] == ["\\mu", "\\mu"]
        assert statistics["unconverted"] == ["\\a"]


class TestJoinLines:
    @pytest.mark.parametrize("component", ["footnote", "source"])
    def test_format_ends_with_the_line(self, component):
        text = ["BSA (m^2)", "H_0: x", "\\b bold", "\\fs12 a \\ul b", "CI^a"]
        name = f"RTF{component.capitalize()}"
        text_component = getattr(rtf, name)(text=text, as_table=True)
        output = rtf.RTFDocument(
            df=pl.DataFrame({"a": ["x"]}), **{f"rtf_{component}": text_component}
        ).rtf_encode()
        assert (
            "\\fs18{\\f0 BSA (m\\super 2)\\nosupersub\\line H\\sub 0: x\\nosupersub"
            "\\line \\b bold\\b0\\line \\fs12 a \\ul b\\fs18\\ulnone\\line CI\\super a}"
            "\\cell"
        ) in output

    def test_text_without_open_format(self):
        """Text without a format, and formats that end in the line, do not change."""
        lines = [
            "a",
            "\\uc1\\u8805*",
            "{\\super a} \\\\b \\{\\b0 b\\}",
            "\\tab \\chpgn  \\endash a",
            "",
            "\\b a\\b0  b",
            "x\\super 2\\nosupersub  y",
            "\\uld a\\ulnone  b",
            "\\fs12 a\\fs18  b",
            "\\cf2 a\\cf0  b",
            "\\b c",
        ]
        assert join_lines(lines, "\\fs18{\\f0") == "\\line ".join(lines)
        assert join_lines(["\\b a"], "\\fs18{\\f0") == "\\b a"

    @pytest.mark.parametrize(
        ("line", "end"),
        [
            ("\\b a\\b0  b", "\\b"),
            ("\\b0 a\\b  b", ""),
            ("\\sub a", "\\super"),
            ("\\cf2 a\\cf0  b", "\\cf1"),
            ("\\f0 a", "\\f3"),
            ("\\fs12 a\\fs18  b", ""),
            ("\\plain a", "\\fs18\\f3\\b\\super\\cf1"),
        ],
    )
    def test_format_of_the_component(self, line, end):
        start = "\\fs18{\\f3\\b\\super\\cf1"
        assert join_lines([line, "c"], start) == f"{line}{end}\\line c"

    @pytest.mark.parametrize(
        ("lines", "ends"),
        [
            # The format is switched off in a line below
            (["\\i a", "b\\i0  c"], {}),
            (["a\\super 2", "b", "c\\nosupersub  d"], {}),
            (["\\ul a", "b\\ulnone  c"], {}),
            (["\\b a", "b\\plain  c", "d"], {1: "\\fs18\\f0"}),
            (["\\fs12 a", "b", "\\fs18 c"], {}),
            # Other formats of these lines end
            (["\\b a\\super 2", "b\\b0  c", "d"], {0: "\\nosupersub"}),
            (["\\i a", "b\\i0  c\\super 2", "d"], {1: "\\nosupersub"}),
            # It is switched on first, or in a group
            (["a\\super 2", "b\\super 3\\nosupersub ", "c"], {0: "\\nosupersub"}),
            (["\\b a", "{\\b0 b}", "c"], {0: "\\b0"}),
            (["\\b a", "\\i0 b"], {0: "\\b0"}),
            # Not all programs switch it off
            (["a\\super 2\\super0  b", "c"], {0: "\\nosupersub"}),
            (["\\charscalex80 a", "b"], {0: "\\charscalex100"}),
        ],
    )
    def test_format_of_several_lines(self, lines, ends):
        expected = [f"{line}{ends.get(i, '')}" for i, line in enumerate(lines)]
        assert join_lines(lines, "\\fs18{\\f0") == "\\line ".join(expected)

    def test_component_with_the_same_format(self):
        assert join_lines(["\\b0 a", "b\\b c"], "\\b") == "\\b0 a\\line b\\b c"
        assert join_lines(["\\b0 a", "b\\b0 c"], "\\b") == "\\b0 a\\b\\line b\\b0 c"


def test_empty_style_does_not_hide_symbol():
    text = rtf.rich_text("\\mathbb{.plain R} \\beta{.plain 1}", {".plain": {}})
    assert re.sub(r"\\uc1\\u", r"\\u", encode_text(text)) == (
        "\\\\mathbb{\\uc1 R} \\u946*{\\uc1 1}"
    )


def is_balanced(text: str) -> bool:
    depth = 0
    for token in re.findall(r"\\[\\{}]|[{}]", text):
        depth += {"{": 1, "}": -1}.get(token, 0)
        if depth < 0:
            return False
    return depth == 0
