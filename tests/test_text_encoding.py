"""Text values are displayed as they are, except for markup."""

import random
import re

import polars as pl
import pytest

import rtflite as rtf
from rtflite.text_conversion import TextConverter, encode_text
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
        ]
        generator = random.Random(1)
        for _ in range(5000):
            text = "".join(generator.choices(parts, k=generator.randint(1, 12)))
            for convert in (True, False):
                output = encode_text(text, convert)
                assert output.isascii()
                assert is_balanced(output), text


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

    def test_statistics(self):
        statistics = TextConverter().get_conversion_statistics("\\mu{g} \\a{b} \\mug")
        assert statistics["converted_commands"] == ["\\mu", "\\mu"]
        assert statistics["unconverted"] == ["\\a"]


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
