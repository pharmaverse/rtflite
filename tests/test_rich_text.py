"""Tests for inline rich text formatting."""

import re

import polars as pl
import pytest
from PIL import Image

import rtflite as rtf
from rtflite.pagination import PageBreakCalculator, RTFPagination
from rtflite.row import TextContent
from rtflite.services.color_service import color_service
from rtflite.strwidth import measure_lines
from rtflite.text_conversion import encode_text

from .conftest import import_module

RED = "\\red255\\green0\\blue0;"
BLUE = "\\red0\\green0\\blue255;"
ALERT = {".alert": {"color": "red"}}


def color_table(rtf_text: str) -> list[str]:
    """Get color table entries, where position matches the RTF color index."""
    match = re.search(r"\{\\colortbl;\n(.*?)\n\}", rtf_text, re.DOTALL)
    return ["", *match.group(1).split("\n")] if match else [""]


def color_of(rtf_text: str, text: str, control: str = "cf") -> str:
    """Get the color table entry applied to a rich text group."""
    match = re.search(
        rf"\\{control}(\d+)(?:\\[a-z]+\d*)* {re.escape(text)}\}}", rtf_text
    )
    assert match, f"No colored group found for {text!r}"
    return color_table(rtf_text)[int(match.group(1))]


class TestMarkup:
    def test_default_theme(self):
        assert (
            rtf.rich_text("Normal {.strong bold} and {.emph italic}")
            == "Normal {\\b bold} and {\\i italic}"
        )

    def test_text_without_markup_is_unchanged(self):
        text = "3.5{^\\dagger} \\mathbb{R} \\{literal\\} {.5 mg}"
        assert rtf.rich_text(text) == text

    def test_nested_tags(self):
        assert (
            rtf.rich_text("{.strong bold {.emph both}} plain")
            == "{\\b bold {\\i both}} plain"
        )

    def test_repeated_tags(self):
        assert rtf.rich_text("{.emph a} {.emph a}") == "{\\i a} {\\i a}"

    def test_braces_and_newlines_inside_tag(self):
        assert rtf.rich_text("{.strong x{^a}\n\\} y}") == "{\\b x{^a}\n\\} y}"

    def test_escaped_backslash_before_tag(self):
        assert rtf.rich_text("\\\\{.strong x}") == "\\\\{\\b x}"

    @pytest.mark.parametrize(
        ("text", "message"),
        [
            ("{.strong x", "'.strong' has no closing brace"),
            ("x} {.strong x}", "Unmatched '}'"),
            ("{.strong a {.emph b}}}", "Unmatched '}'"),
            ("}{.strong x", "Unmatched '}'"),
            ("{x {.strong a}", "A '{' has no closing brace"),
            ("{.strong x {a", "A '{' has no closing brace"),
            ("{.strong x {a}", "'.strong' has no closing brace"),
            ("{.strong x {.emph a}", "'.strong' has no closing brace"),
            ("{.unknown x}", "'.unknown' is not defined .* .emph, .strong"),
            ("{.unknown}", "'.unknown' is not defined"),
            ("{.strong}", "must be followed by a space"),
            ("{.strong, x}", "must be followed by a space"),
            ("{.strong\u00a0x}", "must be followed by a space"),
        ],
    )
    def test_invalid_markup(self, text, message):
        for value in (text, ["x", text]):
            with pytest.raises(ValueError, match=message):
                rtf.rich_text(value)

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("BMI }25", "BMI \\}25"),
            ("set {1,2", "set \\{1,2"),
            ("} {", "\\} \\{"),
            ("{.strong a} b\\}", "{\\b a} b\\}"),
            ("{.strong a {1, 2} b}", "{\\b a \\{1, 2\\} b}"),
            ("{.strong a \\{ b}", "{\\b a \\{ b}"),
        ],
    )
    def test_braces_without_tag_are_text(self, text, expected):
        result = rtf.rich_text(text)
        assert result == text.replace("{.strong", "{\\b")
        assert encode_text(result) == expected

    def test_tag_without_characters(self):
        assert rtf.rich_text("{.strong }") == "{\\b }"

    def test_missing_value(self):
        assert rtf.rich_text(None) is None

    @pytest.mark.parametrize("sequence", [list, tuple])
    def test_sequence(self, sequence):
        values = sequence(["a {.alert b}", None, "c"])
        assert rtf.rich_text(values, ALERT) == ["a {\\cf<red> b}", None, "c"]
        assert rtf.rich_text(sequence()) == []

    @pytest.mark.parametrize("values", [["{.emph a}", None], ["{.emph a}", "b"], []])
    @pytest.mark.parametrize(
        "column",
        [
            lambda values: pl.Series(values, dtype=pl.String),
            lambda values: import_module("pandas").Series(values, dtype=object),
            lambda values: import_module("pandas").Series(values, dtype="string"),
        ],
    )
    def test_column(self, column, values):
        result = rtf.rich_text(column(values))
        assert result == rtf.rich_text(values)

    @pytest.mark.parametrize("value", [1, float("nan"), True, {"a": "b"}, b"a"])
    def test_other_types(self, value):
        message = "text must be a string, a list or column of strings, or None, not"
        for text in (value, ["a", value]):
            with pytest.raises(TypeError, match=message):
                rtf.rich_text(text)


class TestTheme:
    def test_all_style_properties(self):
        theme = {
            ".all": {
                "font": 4,
                "font_size": 10.5,
                "format": "_^suibb",
                "color": "red",
                "background_color": "yellow",
            }
        }
        assert rtf.rich_text("{.all x}", theme) == (
            "{\\f3\\fs21\\b\\i\\ul\\strike\\super\\sub"
            "\\cf<red>\\chshdng0\\chcbpat<yellow>\\cb<yellow> x}"
        )

    def test_theme_extends_default_theme(self):
        assert (
            rtf.rich_text("{.strong a} {.under b}", {".under": {"format": "u"}})
            == "{\\b a} {\\ul b}"
        )

    def test_theme_overrides_default_style(self):
        assert rtf.rich_text("{.emph a}", {".emph": {"format": "u"}}) == "{\\ul a}"

    def test_empty_style(self):
        assert rtf.rich_text("{.plain a}", {".plain": {}}) == "{\\uc1 a}"

    @pytest.mark.parametrize(
        ("theme", "message"),
        [
            ({"alert": {"color": "red"}}, "must start with a dot"),
            ({".\u00e9": {"color": "red"}}, "must start with a dot"),
            ({".alert": {"color": "redd"}}, "Invalid color name 'redd'"),
            ({".alert": {"background_color": "redd"}}, "Invalid color name 'redd'"),
            ({".alert": {"format": "bx"}}, "Invalid text format: x"),
            ({".alert": {"font": 12}}, "font"),
            ({".alert": {"font": True}}, "not a boolean"),
            ({".alert": {"font_size": 0}}, "font_size"),
            ({".alert": {"font_size": "9"}}, "Expected a number, got '9'"),
            ({".alert": {"font_size": True}}, "Expected a number, got True"),
            ({".alert": {"font_size": 0.2}}, "font_size"),
            ({".alert": {"font_size": float("inf")}}, "font_size"),
            ({".alert": {"font_size": float("nan")}}, "font_size"),
            ({".alert": {"bold": True}}, "bold"),
        ],
    )
    def test_invalid_theme(self, theme, message):
        with pytest.raises(ValueError, match=message):
            rtf.rich_text("text", theme)


class TestDocument:
    def test_issue_example(self):
        df = pl.DataFrame(
            {
                "Treatment": ["Placebo", "Drug A"],
                "Response": [
                    rtf.rich_text("n=50 {.strong (75%)}"),
                    rtf.rich_text("n=48 {.strong (92%)}"),
                ],
            }
        )
        output = rtf.RTFDocument(df=df).rtf_encode()

        assert "\\fs18{\\f0 n=50 {\\b (75%)}}\\cell" in output
        assert "\\fs18{\\f0 n=48 {\\b (92%)}}\\cell" in output
        assert "\\colortbl" not in output

    def test_text_conversion_applies_inside_tags(self):
        content = TextContent(text=rtf.rich_text("{.strong \\alpha{^a}} >= 1"))
        assert content._as_rtf("plain") == (
            "\\fs18{\\f0 {\\b \\uc1\\u945*{\\super a}} \\uc1\\u8805* 1}"
        )

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("\\chi{^2}", "\\uc1\\u967*{\\super 2}"),
            (rtf.rich_text("\\beta{.strong 1}"), "\\uc1\\u946*{\\b 1}"),
            (rtf.rich_text("\\beta{.alert 1}", ALERT), "\\uc1\\u946*{\\cf552 1}"),
            ("\\mathbb{R}", "\\uc1\\u8477*"),
        ],
    )
    def test_symbol_before_formatted_group(self, text, expected):
        assert TextContent(text=text)._convert_special_chars() == expected

    def test_colors_match_document_color_table(self):
        theme = {**ALERT, ".info": {"color": "blue"}}
        df = pl.DataFrame({"a": [rtf.rich_text("{.alert hot} {.info cold}", theme)]})
        output = rtf.RTFDocument(
            df=df, rtf_body=rtf.RTFBody(text_color="orange")
        ).rtf_encode()

        assert len(color_table(output)) == 4
        assert color_of(output, "hot") == RED
        assert color_of(output, "cold") == BLUE

    @pytest.mark.parametrize(
        "style",
        [
            {"format": "b"},
            {"font_size": 12},
            {"color": "red"},
            {"background_color": "yellow"},
            {"color": "red", "background_color": "yellow", "format": "b"},
        ],
    )
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("{.x {1, 2}}", " {1, 2}}}\\cell"),
            ("{.x \\{1, 2\\}}", " \\{1, 2\\}}}\\cell"),
            ("{.x a {1, 2}}", " a \\{1, 2\\}}}\\cell"),
        ],
    )
    def test_braces_after_a_tag(self, style, text, expected):
        """Braces directly after a tag are RTF code with every style."""
        df = pl.DataFrame({"a": [rtf.rich_text(text, {".x": style})]})
        assert expected in rtf.RTFDocument(df=df).rtf_encode()

    def test_black_background_is_visible(self):
        theme = {".zebra": {"color": "white", "background_color": "black"}}
        df = pl.DataFrame({"a": [rtf.rich_text("{.zebra ZEBRA}", theme)]})
        output = rtf.RTFDocument(df=df).rtf_encode()

        for control in ("cb", "chcbpat"):
            assert color_of(output, "ZEBRA", control) == "\\red0\\green0\\blue0;"
        assert color_of(output, "ZEBRA") == "\\red255\\green255\\blue255;"

    @pytest.mark.parametrize("as_table", [True, False])
    def test_colors_in_every_component(self, as_table):
        def alert(text):
            return rtf.rich_text(f"{{.alert {text}}}", ALERT)

        output = rtf.RTFDocument(
            df=pl.DataFrame({"a": ["x"]}),
            rtf_page_header=rtf.RTFPageHeader(text=alert("page header")),
            rtf_page_footer=rtf.RTFPageFooter(text=alert("page footer")),
            rtf_title=rtf.RTFTitle(text=["Title", alert("title")]),
            rtf_subline=rtf.RTFSubline(text=alert("subline")),
            rtf_column_header=rtf.RTFColumnHeader(text=[alert("column header")]),
            rtf_footnote=rtf.RTFFootnote(
                text=["Note", alert("footnote")], as_table=as_table
            ),
            rtf_source=rtf.RTFSource(text=alert("source"), as_table=as_table),
        ).rtf_encode()

        for text in (
            "page header",
            "page footer",
            "title",
            "subline",
            "column header",
            "footnote",
            "source",
        ):
            assert color_of(output, text) == RED
        assert "<red>" not in output

    @pytest.mark.parametrize("component", ["title", "column header"])
    def test_color_used_by_one_component_only(self, component):
        text = rtf.rich_text("{.alert only}", ALERT)
        kwargs = (
            {"rtf_title": rtf.RTFTitle(text=text)}
            if component == "title"
            else {"rtf_column_header": [rtf.RTFColumnHeader(text=[text])]}
        )
        output = rtf.RTFDocument(df=pl.DataFrame({"a": ["x"]}), **kwargs).rtf_encode()
        assert color_of(output, "only") == RED

    @pytest.mark.parametrize(
        "text",
        ["Use \\cf<red> for red", "\\cb<blue> x", "\\cf<nocolor> x", "\\{\\cf<red> x"],
    )
    def test_displayed_text_is_no_reference(self, text):
        output = rtf.RTFDocument(df=pl.DataFrame({"a": [text]})).rtf_encode()
        assert text.replace("\\c", "\\\\c") in output
        assert "\\colortbl" not in output

    def test_group_with_unknown_color_name_is_displayed(self):
        text = "{\\cf<nocolor> x}"
        output = rtf.RTFDocument(df=pl.DataFrame({"a": [text]})).rtf_encode()
        assert "\\{\\\\cf<nocolor> x\\}" in output

    @pytest.mark.parametrize("edit", [(" ", ""), ("High", "7"), ("{\\", "{\\b\\")])
    def test_edited_result_has_colors(self, edit):
        """The space after a control word is not needed after the name of a color."""
        text = rtf.rich_text("{.alert High}", ALERT).replace(*edit)
        output = rtf.RTFDocument(df=pl.DataFrame({"a": [text]})).rtf_encode()
        expected = re.sub(r"<[a-z]+>", "1", text)
        assert f"{{\\f0 {expected}}}\\cell" in output

    def test_colors_are_collected_once(self, monkeypatch):
        calls = []
        collect = color_service.collect_document_colors
        monkeypatch.setattr(
            color_service,
            "collect_document_colors",
            lambda document: calls.append(document) or collect(document),
        )
        text = rtf.rich_text("{.alert x}", ALERT)
        rtf.RTFDocument(df=pl.DataFrame({"a": [text]})).rtf_encode()
        assert len(calls) == 1

    def test_colors_in_column_names(self):
        df = pl.DataFrame({rtf.rich_text("{.alert name}", ALERT): ["x"]})
        assert color_of(rtf.RTFDocument(df=df).rtf_encode(), "name") == RED

    @pytest.mark.parametrize("dtype", [pl.String, pl.Categorical])
    def test_colors_in_column_types(self, dtype):
        values = [rtf.rich_text("{.alert x}", ALERT), None]
        df = pl.DataFrame({"a": values}).cast(dtype)
        assert color_of(rtf.RTFDocument(df=df).rtf_encode(), "x") == RED

    @pytest.mark.parametrize("by", ["page_by", "subline_by"])
    def test_colors_in_group_headers(self, by):
        group = rtf.rich_text("{.alert group}", ALERT)
        df = pl.DataFrame({"g": [group, group], "a": ["x", "y"]})
        body = rtf.RTFBody(**{by: ["g"]})
        output = rtf.RTFDocument(df=df, rtf_body=body).rtf_encode()

        assert color_of(output, "group") == RED
        assert "<red>" not in output

    def test_colors_in_multi_section_document(self):
        texts = [
            rtf.rich_text("{.alert first}", ALERT),
            rtf.rich_text("{.info second}", {".info": {"color": "blue"}}),
        ]
        output = rtf.RTFDocument(
            df=[pl.DataFrame({"a": [text]}) for text in texts],
            rtf_body=[rtf.RTFBody(text_color="orange"), rtf.RTFBody()],
            rtf_column_header=[[rtf.RTFColumnHeader(text=[t])] for t in ("A", "B")],
        ).rtf_encode()

        assert color_of(output, "first") == RED
        assert color_of(output, "second") == BLUE
        # Colors set by attributes use the same table
        orange = color_table(output).index("\\red255\\green165\\blue0;")
        assert f"{{\\f0\\cf{orange} {{" in output

    def test_colors_in_figure_only_document(self, tmp_path):
        figure = tmp_path / "figure.png"
        Image.new("RGB", (1, 1)).save(figure)
        output = rtf.RTFDocument(
            rtf_figure=rtf.RTFFigure(figures=str(figure)),
            rtf_title=rtf.RTFTitle(text=rtf.rich_text("{.alert title}", ALERT)),
        ).rtf_encode()
        assert color_of(output, "title") == RED

    def test_color_context_is_cleared_after_error(self):
        document = rtf.RTFDocument(
            df=pl.DataFrame({"a": [rtf.rich_text("{.alert x}", ALERT)]})
        )
        document.rtf_body.text_format = "b"
        document.rtf_body.text_format[0][0] = "invalid"
        with pytest.raises(ValueError):
            document.rtf_encode()
        assert color_service.document_colors is None


def get_visible_text(text: str) -> str:
    return "\n".join(line for line, _ in measure_lines(text))


class TestWidth:
    def test_formatting_is_not_visible(self):
        theme = {
            ".all": {
                "font": 4,
                "font_size": 12,
                "format": "biu^",
                "color": "red",
                "background_color": "black",
            }
        }
        text = rtf.rich_text("a {.all b {.strong c}} \\{d\\}", theme)
        assert get_visible_text(text) == "a b c \\{d\\}"

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("{.strong a} {b}", "a {b}"),
            ("{b {.strong a}}", "{b a}"),
            ("{.strong {b} a}", "{b} a"),
            ("{.strong \\{a\\}}", "\\{a\\}"),
            ("{.strong a\\\\}", "a\\\\"),
        ],
    )
    def test_only_braces_of_tags_are_removed(self, text, expected):
        assert get_visible_text(rtf.rich_text(text)) == expected

    def test_other_text_is_visible(self):
        text = "3.5{^\\dagger} \\mathbb{R}"
        assert get_visible_text(text) == text

    @pytest.mark.parametrize("style", [{"color": "red"}, {"format": "u"}, {}])
    def test_formatting_without_effect(self, style):
        text = rtf.rich_text("n=50 {.a (75%)}", {".a": style})
        width = rtf.get_string_width("n=50 (75%)")
        assert rtf.get_string_width(text) == pytest.approx(width)

    def test_formatting_changes_the_width(self):
        def get_width(text, theme=None):
            return rtf.get_string_width(rtf.rich_text(text, theme), font_size=9)

        width = rtf.get_string_width
        n = width("n ", font_size=9)
        for tag, text_format in [(".strong", "b"), (".emph", "i")]:
            assert get_width(f"n {{{tag} a}}") == pytest.approx(
                n + width("a", 1, 9, text_format=text_format)
            )
        # A group has the style of the group around it
        theme = {".a": {"font": 9, "font_size": 18}, ".b": {"font_size": 9.5}}
        assert get_width("n {.a A{.b B}{b}C}", theme) == pytest.approx(
            n + width("A{b}C", 9, 18) + width("B", 9, 9.5)
        )
        for text in ("n {.strong {.emph k}}", "n {.emph {.strong k}}"):
            assert get_width(text) == pytest.approx(
                n + width("k", 1, 9, text_format="bi")
            )

    def test_font_that_does_not_exist(self):
        """RTF code can have the number of a font that is not in the font table."""
        assert rtf.get_string_width(r"{\f40 a}", 4) == rtf.get_string_width("a", 4)

    def test_line_breaks_in_a_group(self):
        lines = measure_lines(rtf.rich_text("a{.strong b\nc}d"))
        bold = [rtf.get_string_width(text, text_format="b") for text in "bc"]
        assert lines == [
            ("ab", rtf.get_string_width("a") + bold[0]),
            ("cd", bold[1] + rtf.get_string_width("d")),
        ]

    def test_large_text_in_a_group_needs_more_lines(self):
        text = rtf.rich_text("{.big large text}", {".big": {"font_size": 24}})
        document = rtf.RTFDocument(
            df=pl.DataFrame({"a": [text] * 6, "b": ["x"] * 6}),
            rtf_page=rtf.RTFPage(nrow=6),
            rtf_column_header=[],
            rtf_body=rtf.RTFBody(col_rel_width=[1, 5]),
        )
        assert document.rtf_encode().count("\\page{") == 1

    def test_pagination_matches_plain_text(self):
        calculator = PageBreakCalculator(
            pagination=RTFPagination(
                page_width=8.5,
                page_height=11,
                margin=[1, 1, 1, 1, 1, 1],
                nrow=10,
                orientation="portrait",
            )
        )
        rich = rtf.rich_text(
            "{.x 75%}",
            {".x": {"color": "red", "background_color": "yellow", "format": "u"}},
        )
        pages = [
            calculator.calculate_row_metadata(
                pl.DataFrame({"a": [value] * 20}), col_widths=[0.5]
            )["page"].to_list()
            for value in (rich, "75%")
        ]
        assert pages[0] == pages[1]
