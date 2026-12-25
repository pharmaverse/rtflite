"""Page breaks, labels, and headers of documents with one or several tables."""

import re
import warnings
from random import Random
from typing import Annotated, Any

import polars as pl
import pytest
from pydantic import AfterValidator, TypeAdapter

import rtflite as rtf
from rtflite.pagination.core import (
    PageBreakCalculator,
    RTFPagination,
    count_header_lines,
    count_text_lines,
)
from rtflite.strwidth import get_string_width

HEADER = rtf.RTFColumnHeader(text=["ID", "X"])


def numbers(n: int, first: int = 1) -> pl.DataFrame:
    ids = range(first, first + n)
    return pl.DataFrame({"id": ids, "x": [f"row{i:03d}" for i in ids]})


def get_rows(document: rtf.RTFDocument) -> list[list[list[str]]]:
    """Text of the cells of each table row on each page."""
    return [
        [
            re.findall(r"\{\\f0 ([^}]*)\}\\cell", row)
            for row in page.split("\\trowd")[1:]
        ]
        for page in re.split(r"\\page(?![a-z])", document.rtf_encode())
    ]


def get_labels(document: rtf.RTFDocument) -> list[list[str]]:
    """Text of the first cell of each table row on each page."""
    return [[row[0] for row in page] for page in get_rows(document)]


def count_rows(**kwargs) -> list[int]:
    output = rtf.RTFDocument(**kwargs).rtf_encode()
    return [page.count("\\intbl\\row") for page in re.split(r"\\page(?![a-z])", output)]


def count_lines(document: rtf.RTFDocument) -> list[int]:
    """Lines of each page, for text that does not fill the width of a cell."""
    lines = []
    for page in re.split(r"\\page(?![a-z])", document.rtf_encode()):
        rows = [
            1 + max(cell.count("\\line") for cell in row.split("\\cell"))
            for row in re.findall(r"\\trowd.*?\\intbl\\row", page, re.DOTALL)
        ]
        texts = re.findall(r"\{\\pard\\hyphpar.*?\\par\}", page, re.DOTALL)
        lines.append(sum(rows) + sum(1 + text.count("\\line") for text in texts))
    return lines


class TestRowsPerPage:
    """The numbers of rows are the numbers of r2rtf 1.3.1.9000."""

    @pytest.mark.parametrize(
        ("n", "kwargs", "expected"),
        [
            (77, {"rtf_footnote": rtf.RTFFootnote(text="Footnote")}, [40, 40]),
            (100, {"rtf_title": rtf.RTFTitle(text=["1", "2", "3"])}, [37, 37, 29]),
            (100, {"rtf_column_header": [rtf.RTFColumnHeader()]}, [40, 40, 23]),
            (
                100,
                {
                    "rtf_page": rtf.RTFPage(page_footnote="all", page_source="all"),
                    "rtf_footnote": rtf.RTFFootnote(text=["1", "2", "3"]),
                    "rtf_source": rtf.RTFSource(text="Source"),
                },
                [37, 37, 32],
            ),
        ],
    )
    def test_components(self, n, kwargs, expected):
        kwargs = {"rtf_column_header": [HEADER], **kwargs}
        assert count_rows(df=numbers(n), **kwargs) == expected

    @pytest.mark.parametrize(
        ("page_by", "expected"), [("g", [39, 40, 18]), (["g", "h"], [38, 40, 27])]
    )
    def test_labels(self, page_by, expected):
        df = numbers(90).with_columns(
            g=pl.Series([f"G{i // 45}" for i in range(90)]),
            h=pl.Series([f"H{i % 45 // 15}" for i in range(90)]),
        )
        if page_by == "g":
            df = df.drop("h")
        rows = count_rows(
            df=df, rtf_column_header=[HEADER], rtf_body=rtf.RTFBody(page_by=page_by)
        )
        assert rows == expected

    @pytest.mark.parametrize(
        ("kwargs", "expected"),
        [
            ({}, [40, 22]),
            ({"text_font_size": 14}, [20, 20, 20, 4]),
            ({"text_font": 9}, [20, 20, 20, 4]),
            ({"cell_nrow": 4}, [10, 10, 10, 10, 10, 10, 7]),
            ({"cell_nrow": 1}, [40, 22]),
        ],
    )
    def test_wrapped_text(self, kwargs, expected):
        df = pl.DataFrame({"x": ["Upper respiratory tract infection " * 3] * 60})
        body = rtf.RTFBody(text_justification="l", **kwargs)
        assert count_rows(df=df, rtf_body=body) == expected

    def test_line_breaks_are_counted(self):
        df = pl.DataFrame({"x": ["1\n2\n3"] * 26})
        assert count_rows(df=df) == [14, 14]

    @pytest.mark.parametrize("convert", [True, False])
    def test_carriage_returns_are_line_breaks(self, convert):
        def encode(line_end: str) -> str:
            text = f"first{line_end}second"
            attributes: dict[str, Any] = {"text": text, "text_convert": convert}
            return rtf.RTFDocument(
                df=pl.DataFrame({"g": text, "s": text, "a": [text] * 40}),
                rtf_page=rtf.RTFPage(nrow=24, page_footnote="all", page_source="all"),
                rtf_page_header=rtf.RTFPageHeader(**attributes),
                rtf_page_footer=rtf.RTFPageFooter(**attributes),
                rtf_title=rtf.RTFTitle(**attributes),
                rtf_subline=rtf.RTFSubline(**attributes),
                rtf_column_header=rtf.RTFColumnHeader(**attributes),
                rtf_body=rtf.RTFBody(page_by="g", subline_by="s", text_convert=convert),
                rtf_footnote=rtf.RTFFootnote(**attributes),
                rtf_source=rtf.RTFSource(**attributes),
            ).rtf_encode()

        output = encode("\r")
        assert "\r" not in output
        assert output == encode("\n")
        n_pages = 1 + len(re.findall(r"\\page(?![a-z])", output))
        assert n_pages == (9 if convert else 3)

    def test_cell_nrow_replaces_the_estimate(self):
        df = pl.DataFrame({"x": ["1\n2\n3"] * 26})
        assert count_rows(df=df, rtf_body=rtf.RTFBody(cell_nrow=1)) == [27]

    @pytest.mark.parametrize("component", ["footnote", "source"])
    @pytest.mark.parametrize("as_table", [True, False])
    def test_cell_nrow_of_footnote_and_source(self, component, as_table):
        cls = {"footnote": rtf.RTFFootnote, "source": rtf.RTFSource}[component]
        kwargs = {
            "df": pl.DataFrame({"x": range(16)}),
            "rtf_column_header": [],
            "rtf_page": rtf.RTFPage(nrow=10, **{f"page_{component}": "all"}),
        }

        def count(**attributes) -> list[int]:
            text = cls(text=["1", "2"], as_table=as_table, **attributes)
            document = rtf.RTFDocument(**{f"rtf_{component}": text}, **kwargs)
            return [
                sum(cell.isdigit() for (cell, *_) in page if "line" not in cell)
                for page in get_rows(document)
            ]

        assert count() == [8, 8]
        assert count(cell_nrow=5) == [5, 5, 5, 1]
        assert count(cell_nrow=1) == [9, 7]

    @pytest.mark.parametrize(
        ("attributes", "expected"),
        [({}, [8, 8]), ({"cell_nrow": 5}, [5, 5, 5, 1]), ({"cell_nrow": 1}, [9, 7])],
    )
    def test_cell_nrow_of_column_header(self, attributes, expected):
        header = rtf.RTFColumnHeader(text="Two\nlines", **attributes)
        rows = count_rows(
            df=pl.DataFrame({"x": range(16)}),
            rtf_column_header=header,
            rtf_page=rtf.RTFPage(nrow=10),
        )
        # The header is a row on each page
        assert [n - 1 for n in rows] == expected

    @pytest.mark.parametrize(
        ("cell_height", "expected"),
        [
            (0.05, [1] * 6),
            # Values up to the default of 0.15 have the same number of lines
            ((0.05, 0.15, 0.2, 0.3, 0.35, 0.8), [1, 1, 1, 1, 2, 3]),
            (0.35, [2] * 6),
            # A cell not wider than cell_height has the lines of the default value
            ((1.3, 1.35, 1.4, 1.5, 5, 0.15), [12, 12, 1, 1, 1, 1]),
        ],
    )
    def test_cell_height_is_space_without_text(self, cell_height, expected):
        """In 9 point Courier New, the text has 1.05 inches. The cell has 1.4 inches."""
        df = pl.DataFrame({"x": ["aaaa bbbb cccc"] * 6})
        body = rtf.RTFBody(text_font=9, cell_height=cell_height)
        lines = PageBreakCalculator(
            pagination=RTFPagination(
                page_width=8.5, page_height=11, margin=[1] * 6, nrow=40, orientation=""
            )
        ).calculate_content_rows(df, [1.4], body)
        assert lines == expected

    @pytest.mark.parametrize(("cell_height", "lines"), [(0.15, 1), (0.35, 2)])
    def test_cell_height_of_components(self, cell_height, lines):
        text = "aaaa bbbb cccc"
        attributes: dict[str, Any] = {"text_font": 9, "cell_height": cell_height}
        header = rtf.RTFColumnHeader(text=[text], **attributes)
        assert count_header_lines(header, 1.4) == lines
        for component in (rtf.RTFFootnote, rtf.RTFSource):
            in_table = component(text=text, as_table=True, **attributes)
            assert count_text_lines(in_table, 1.4) == lines
            in_table = component(
                text=[text] * 2, as_table=True, text_font=9, cell_height=[0.15, 0.35]
            )
            assert count_text_lines(in_table, 1.4) == 3
            paragraph = component(text=text, as_table=False, **attributes)
            assert count_text_lines(paragraph, 1.4) == 1

    def test_cell_nrow_is_not_used_for_labels(self):
        document = rtf.RTFDocument(
            df=numbers(12).with_columns(g=pl.Series(["A"] * 6 + ["B"] * 6)),
            rtf_page=rtf.RTFPage(nrow=12),
            rtf_column_header=[HEADER],
            rtf_body=rtf.RTFBody(page_by="g", cell_nrow=(1,) * 6 + (4,) * 6),
        )
        # A page has space for the header, a label, and two rows of group B
        assert [len(page) for page in get_rows(document)] == [8, 4, 4, 4]

    @pytest.mark.parametrize(
        ("attributes", "expected"),
        [
            ({}, [8, 8]),
            ({"text_justification": "r"}, [8, 8]),
            ({"text_justification": "c"}, [9, 7]),
            ({"text_indent_reference": "page_margin"}, [9, 7]),
        ],
    )
    def test_footnote_starts_at_the_side_of_the_table(self, attributes, expected):
        # The text is 8.6 inches wide. The page has 8.8 inches, or 8.55 inches without
        # the space beside the table, which is 0.25 inches
        text = "word " * 29 + "word"
        footnote = rtf.RTFFootnote(text=text, as_table=False, **attributes)
        assert 8.55 < get_string_width(text, font_size=9) < 8.8
        assert (
            count_rows(
                df=pl.DataFrame({"x": range(16)}),
                rtf_column_header=[],
                rtf_page=rtf.RTFPage(
                    orientation="landscape", nrow=10, page_footnote="all"
                ),
                rtf_footnote=footnote,
            )
            == expected
        )

    def test_row_does_not_fit_on_the_page(self):
        df = numbers(20).with_columns(
            x=pl.when(pl.col("id") == 5).then(pl.lit("\n".join("12345"))).otherwise("x")
        )
        document = rtf.RTFDocument(
            df=df, rtf_page=rtf.RTFPage(nrow=8), rtf_column_header=[HEADER]
        )
        assert [page[1:] for page in get_labels(document)] == [
            ["1", "2", "3", "4"],
            ["5", "6", "7"],
            [str(i) for i in range(8, 15)],
            [str(i) for i in range(15, 21)],
        ]

    def test_row_is_higher_than_a_page(self):
        df = pl.DataFrame({"id": [1, 2, 3], "x": ["a", "\n".join("12345678"), "b"]})
        document = rtf.RTFDocument(
            df=df, rtf_page=rtf.RTFPage(nrow=5), rtf_column_header=[HEADER]
        )
        assert get_labels(document) == [["ID", "1"], ["ID", "2"], ["ID", "3"]]

    def test_components_on_the_first_page(self):
        page = rtf.RTFPage(
            nrow=8, page_title="first", page_footnote="first", page_source="first"
        )
        document = rtf.RTFDocument(
            df=numbers(12),
            rtf_page=page,
            rtf_title=rtf.RTFTitle(text=["1", "2"]),
            rtf_column_header=[HEADER],
            rtf_footnote=rtf.RTFFootnote(text="Footnote"),
            rtf_source=rtf.RTFSource(text="Source"),
        )
        assert count_lines(document) == [8, 8, 3]

    def test_all_components_are_on_one_page(self):
        def get_document(nrow: int, n: int = 3) -> rtf.RTFDocument:
            return rtf.RTFDocument(
                df=numbers(n),
                rtf_page=rtf.RTFPage(nrow=nrow, page_title="first"),
                rtf_title=rtf.RTFTitle(text=["1", "2", "3"]),
                rtf_column_header=[HEADER],
                rtf_footnote=rtf.RTFFootnote(text=["1", "2"]),
            )

        assert count_lines(get_document(9)) == [9]
        assert count_lines(get_document(8)) == [5, 5]
        # One row can not be moved to a page without the title
        assert count_lines(get_document(7, n=1)) == [7]
        with pytest.raises(ValueError, match="It is 6, but at least 7 lines are"):
            get_document(6, n=1).rtf_encode()

    def test_rows_are_moved_to_a_long_footnote(self):
        def count(n: int) -> list[int]:
            footnote = rtf.RTFFootnote(text=list("12345678"))
            document = rtf.RTFDocument(
                df=pl.DataFrame({"id": range(n)}),
                rtf_page=rtf.RTFPage(nrow=10),
                rtf_column_header=[],
                rtf_footnote=footnote,
            )
            return count_lines(document)

        assert count(2) == [10]
        assert count(3) == [1, 10]
        assert count(20) == [10, 8, 10]

    def test_empty_line_is_counted(self):
        document = rtf.RTFDocument(
            df=numbers(20),
            rtf_page=rtf.RTFPage(nrow=10),
            rtf_title=rtf.RTFTitle(text=["Title", "", "a\n"]),
            rtf_column_header=[HEADER],
        )
        assert count_lines(document) == [10, 10, 10, 10]

    def test_labels_of_subline_by_are_counted(self):
        df = pl.DataFrame({"s": ["S1\n(a)"] * 9 + ["S2"] * 2, "id": range(11)})
        document = rtf.RTFDocument(
            df=df,
            rtf_page=rtf.RTFPage(nrow=8),
            rtf_column_header=[],
            rtf_body=rtf.RTFBody(subline_by="s"),
        )
        # There is the same space on all pages
        assert count_lines(document) == [8, 5, 3]

    def test_nrow_without_space_for_a_row(self):
        document = rtf.RTFDocument(
            df=numbers(3).with_columns(g=pl.lit("G"), s=pl.lit("S")),
            rtf_page=rtf.RTFPage(nrow=8, page_footnote="first"),
            rtf_title=rtf.RTFTitle(text=["1", "2", "3"]),
            rtf_column_header=[HEADER],
            rtf_body=rtf.RTFBody(page_by="g", subline_by="s"),
            rtf_footnote=rtf.RTFFootnote(text=["1", "2"]),
        )
        message = (
            r"Increase `nrow` of `RTFPage`. It is 8, but at least 9 lines are required "
            r"for one row of the table and title \(3\), subline_by labels \(1\), "
            r"column header \(1\), page_by labels \(1\), footnote \(2\)"
        )
        with pytest.raises(ValueError, match=message):
            document.rtf_encode()

    def test_no_page_has_more_lines_than_nrow(self):
        random = Random(1)

        def text(n: int = 3) -> str:
            return "\n".join("a" * random.randint(1, n))

        def get_table(first: int) -> pl.DataFrame:
            n = random.randint(1, 30)
            groups = sorted(random.choices("ABC", k=n))
            labels = {group: f"{group}\n{text()}" for group in "ABC"}
            return pl.DataFrame(
                {
                    "g": [labels[group] for group in groups],
                    "id": range(first, first + n),
                    "x": [text(4) for _ in range(n)],
                }
            )

        for _ in range(60):
            n_tables = random.choice([1, 1, 2, 3])
            tables = [get_table(100 * i) for i in range(n_tables)]
            nrow = random.randint(22, 30)
            locations = {
                name: random.choice(["first", "last", "all"])
                for name in ("page_title", "page_footnote", "page_source")
            }
            document = rtf.RTFDocument(
                df=tables,
                rtf_page=rtf.RTFPage(nrow=nrow, **locations),
                rtf_title=rtf.RTFTitle(text=[text(), text()]),
                rtf_column_header=[
                    [rtf.RTFColumnHeader(text=["ID", text()])] for _ in tables
                ],
                rtf_body=[
                    rtf.RTFBody(
                        **random.choice([{"page_by": "g"}, {"subline_by": "g"}])
                    )
                    for _ in tables
                ],
                rtf_footnote=rtf.RTFFootnote(text=text(), as_table=n_tables > 1),
                rtf_source=rtf.RTFSource(text=text()),
            )
            pages = get_labels(document)
            rows = [int(row) for page in pages for row in page if row.isdigit()]
            assert rows == [row for table in tables for row in table["id"]]
            assert max(count_lines(document)) <= nrow


class TestFixedRowsPerPage:
    def pages(self, n: int = 20, columns=None, nrow: int = 40, **kwargs):
        document = rtf.RTFDocument(
            df=pl.DataFrame({**(columns or {}), "id": range(1, n + 1)}),
            rtf_page=rtf.RTFPage(nrow=nrow),
            rtf_column_header=[],
            rtf_body=rtf.RTFBody(**kwargs),
        )
        return get_labels(document)

    @pytest.mark.parametrize(
        ("rows_per_page", "expected"),
        [
            ([5, 6], [5, 6, 6, 3]),
            (8, [8, 8, 4]),
            ((20,), [20]),
            ([30], [20]),
            (pl.Series([5, 15]), [5, 15]),
        ],
    )
    def test_last_number_is_used_for_other_pages(self, rows_per_page, expected):
        pages = self.pages(rows_per_page=rows_per_page)
        assert [len(page) for page in pages] == expected

    def test_labels_are_not_counted(self):
        groups = {"g": ["G1"] * 10 + ["G2"] * 10}
        pages = self.pages(columns=groups, page_by="g", rows_per_page=6)
        assert [len(page) for page in pages] == [7, 8, 7, 3]
        assert pages[1] == ["G1", "7", "8", "9", "10", "G2", "11", "12"]

    def test_warning_for_long_pages(self):
        message = (
            r"Page 1, 3 defined by `rows_per_page` has more lines than `nrow` of "
            r"`RTFPage` \(5\)"
        )
        with pytest.warns(UserWarning, match=message):
            pages = self.pages(rows_per_page=[6, 5, 9], nrow=5)
        assert [len(page) for page in pages] == [6, 5, 9]

    @staticmethod
    def long_pages(nrow: int = 5) -> rtf.RTFDocument:
        return rtf.RTFDocument(
            df=numbers(8),
            rtf_page=rtf.RTFPage(nrow=nrow),
            rtf_body=rtf.RTFBody(rows_per_page=8),
        )

    @pytest.mark.parametrize(
        "call",
        [
            "document.rtf_encode()",
            "document.write_rtf(path)",
            "document.write_docx(path, converter=converter)",
            "document.write_html(path, converter=converter)",
            "document.write_pdf(path, converter=converter)",
            "rtf.RTFEncodingEngine().encode_document(document)",
            "adapter.validate_python(document)",  # Pydantic calls rtf_encode()
        ],
    )
    def test_warning_for_each_document(self, call, tmp_path):
        """The default filter displays the same warning of a line only once."""

        class Converter:
            def convert(self, input_files, output_dir, **kwargs):
                return input_files.rename(output_dir / "converted")

        variables = {
            "rtf": rtf,
            "documents": [self.long_pages(), self.long_pages()],
            "path": tmp_path / "file",
            "converter": Converter(),
            "adapter": TypeAdapter(
                Annotated[rtf.RTFDocument, AfterValidator(rtf.RTFDocument.rtf_encode)]
            ),
        }
        program = f"for document in documents:\n    {call}"
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("default")
            exec(compile(program, "program.py", "exec"), variables)
        locations = [(warning.filename, warning.lineno) for warning in caught]
        assert locations == [("program.py", 2)] * 2

    def test_filters_of_the_warning(self):
        def count(action, **kwargs):
            with warnings.catch_warnings(record=True) as caught:
                warnings.filterwarnings(action, **kwargs)
                for _ in range(2):
                    self.long_pages(nrow=6).rtf_encode()
            return len(caught)

        assert count("always") == 2
        assert count("once") == 1
        assert count("ignore") == 0
        assert count("ignore", message="Page 1 defined by") == 0
        assert count("ignore", module=__name__) == 0
        with pytest.raises(UserWarning, match="Page 1 defined by"):
            count("error")

    @pytest.mark.parametrize(
        "value", [[], 0, [5, 0], [-1], 2.5, float("inf"), "5", True]
    )
    def test_invalid_value(self, value):
        with pytest.raises(ValueError, match="rows_per_page"):
            rtf.RTFBody(rows_per_page=value)

    def test_list_of_tables(self):
        with pytest.raises(ValueError, match="`rows_per_page` of RTFBody is not supp"):
            rtf.RTFDocument(
                df=[numbers(3), numbers(3)],
                rtf_body=[rtf.RTFBody(), rtf.RTFBody(rows_per_page=2)],
            )

    def test_list_with_one_table_that_is_displayed(self):
        """Like in r2rtf, a table without rows and column header is not displayed."""

        def encode(tables, bodies, **kwargs):
            document = rtf.RTFDocument(
                df=tables, rtf_body=[rtf.RTFBody(**body) for body in bodies], **kwargs
            )
            return document.rtf_encode()

        empty, table = numbers(0), numbers(3)
        fixed = {"rows_per_page": [2, 1]}
        expected = encode([table], [fixed])
        assert expected.count("\\page{") == 1
        for body in ({"as_colheader": False}, {"as_colheader": False, **fixed}):
            assert encode([empty, table], [body, fixed]) == expected
            assert encode([table, empty], [fixed, body]) == expected
        headers = [[None], [rtf.RTFColumnHeader()]]
        output = encode([empty, table], [{}, fixed], rtf_column_header=headers)
        assert output == expected

        # The number of rows of a table that is not displayed has no effect
        bodies = [{"as_colheader": False, **fixed}, {}, {}]
        assert encode([empty, table, table], bodies) == encode([table] * 2, [{}, {}])

        # A table without rows is displayed if it has a column header
        with pytest.raises(ValueError, match="`rows_per_page` of RTFBody is not supp"):
            encode([empty, table], [{}, fixed])


class TestSeveralTables:
    def document(self, tables, headers, bodies=None, **kwargs) -> rtf.RTFDocument:
        return rtf.RTFDocument(
            df=tables,
            rtf_column_header=[[header] for header in headers],
            rtf_body=bodies or [rtf.RTFBody() for _ in tables],
            rtf_title=rtf.RTFTitle(text="Title"),
            rtf_footnote=rtf.RTFFootnote(text="Footnote"),
            **kwargs,
        )

    def test_rows_of_all_tables_are_counted(self):
        tables = [numbers(30), numbers(30, 31), numbers(30, 61)]
        document = self.document(tables, [HEADER, None, None])
        pages = get_labels(document)

        assert [len(page) for page in pages] == [39, 39, 14]
        assert [row for page in pages for row in page] == [
            "ID",
            *(str(i) for i in range(1, 91)),
            "Footnote",
        ]
        assert document.rtf_encode().count("{\\f0 Title}") == 3

    def test_title_of_the_first_table_is_on_each_page(self):
        document = self.document(
            [numbers(5), numbers(5, 6), numbers(5, 11)],
            [HEADER, None, None],
            rtf_page=rtf.RTFPage(nrow=8),
        )
        assert document.rtf_encode().count("{\\f0 Title}") == 3
        assert count_lines(document) == [8, 8, 4]

    def test_first_row_does_not_fit_below_the_last_table(self):
        df = pl.DataFrame({"g": ["G"] * 2, "id": [6, 7]})
        document = self.document(
            [numbers(5), df],
            [HEADER, None],
            [rtf.RTFBody(), rtf.RTFBody(page_by="g")],
            rtf_page=rtf.RTFPage(nrow=8),
        )
        assert get_labels(document) == [
            ["ID", "1", "2", "3", "4", "5"],
            ["G", "6", "7", "Footnote"],
        ]

    def test_table_longer_than_a_page(self):
        tables = [numbers(10), numbers(90, 11), numbers(5, 101)]
        pages = get_labels(self.document(tables, [HEADER, HEADER, None]))
        assert [len(page) for page in pages] == [39, 39, 32]
        # The header of a table is repeated on each page that starts with the table
        assert [page.count("ID") for page in pages] == [2, 1, 1]
        assert [page[0] for page in pages] == ["ID"] * 3

    @pytest.mark.parametrize("column", ["page_by", "subline_by"])
    def test_table_with_new_page(self, column):
        df = numbers(4, 6).with_columns(g=pl.Series(["G1", "G1", "G2", "G2"]))
        kwargs = {"new_page": True} if column == "page_by" else {}
        bodies = [rtf.RTFBody(), rtf.RTFBody(**{column: "g"}, **kwargs), rtf.RTFBody()]
        document = self.document(
            [numbers(5), df, numbers(3, 10)], [HEADER, HEADER, None], bodies
        )
        label = [["G1"], ["G2"]] if column == "page_by" else [[], []]
        assert get_labels(document) == [
            ["ID", "1", "2", "3", "4", "5"],
            ["ID", *label[0], "6", "7"],
            ["ID", *label[1], "8", "9", "10", "11", "12", "Footnote"],
        ]

    def test_borders_of_each_page(self):
        tables = [numbers(4), numbers(4, 5), numbers(4, 9)]
        document = self.document(
            tables, [HEADER, None, None], rtf_page=rtf.RTFPage(nrow=8)
        )
        output = document.rtf_encode()
        rows = [
            (
                re.findall(r"\{\\f0 ([^}]*)\}\\cell", row)[0],
                re.findall(r"\\clbrdrt(?:\\(brdr(?!w)[a-z]+))?\\brdrw", row)[0],
                re.findall(r"\\clbrdrb(?:\\(brdr(?!w)[a-z]+))?\\brdrw", row)[0],
            )
            for row in output.split("\\trowd")[1:]
        ]
        assert [len(page) for page in get_labels(document)] == [7, 7]
        assert [text for text, top, _ in rows if top] == [
            "ID",
            "1",
            "5",
            "7",
            "9",
        ]
        # There is a double line only at the end of the last table
        assert {text: bottom for text, _, bottom in rows if bottom} == {
            "4": "brdrs",
            "6": "brdrs",
            "8": "brdrs",
            "12": "brdrs",
            "Footnote": "brdrdb",
        }

    def test_table_without_rows(self):
        tables = [numbers(2), numbers(0), numbers(2, 3)]
        document = self.document(tables, [HEADER, None, None])
        assert get_labels(document) == [["ID", "1", "2", "3", "4", "Footnote"]]

    @pytest.mark.parametrize(("n", "pages"), [(7, 1), (8, 2)])
    def test_last_table_without_rows(self, n, pages):
        """A table without rows has no labels, and only needs a line for the header."""
        df = pl.DataFrame({"g": ["G"] * n, "x": ["1"] * n})
        document = rtf.RTFDocument(
            df=[df, df.clear()],
            rtf_page=rtf.RTFPage(nrow=10),
            rtf_column_header=[[rtf.RTFColumnHeader(text="X")]] * 2,
            rtf_body=[rtf.RTFBody(page_by="g")] * 2,
        )
        assert len(get_rows(document)) == pages

    def test_too_many_lines_without_rows(self):
        def encode(nrow, **kwargs):
            return rtf.RTFDocument(
                df=numbers(0),
                rtf_page=rtf.RTFPage(nrow=nrow),
                rtf_title=rtf.RTFTitle(text=["1", "2"]),
                rtf_body=rtf.RTFBody(**kwargs),
                rtf_footnote=rtf.RTFFootnote(text="Footnote"),
            ).rtf_encode()

        assert "\\page{" not in encode(4)
        message = (
            r"at least 4 lines are required for title \(2\), column header \(1\), foot"
        )
        with pytest.raises(ValueError, match=message):
            encode(3)
        # The number of rows defines the pages
        with pytest.warns(UserWarning, match=r"Page 1 defined by .* \(3\)"):
            assert "\\page{" not in encode(3, rows_per_page=5)
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            encode(4, rows_per_page=5)

    def test_labels_of_table_without_rows(self):
        """The lines that are reserved for labels are not required."""

        def encode(nrow):
            df = pl.DataFrame({"g": [], "x": []}, schema={"g": str, "x": str})
            return rtf.RTFDocument(
                df=df,
                rtf_page=rtf.RTFPage(nrow=nrow),
                rtf_title=rtf.RTFTitle(text=["1", "2"]),
                rtf_body=rtf.RTFBody(page_by="g"),
            ).rtf_encode()

        assert "\\page{" not in encode(3)
        with pytest.raises(
            ValueError, match=r"at least 3 lines .* for title \(2\), column"
        ):
            encode(2)

    def test_last_table_without_rows_on_a_new_page(self):
        """The title is only on the first page, so a new page has space."""
        document = rtf.RTFDocument(
            df=[numbers(2), numbers(0)],
            rtf_page=rtf.RTFPage(nrow=6, page_title="first"),
            rtf_title=rtf.RTFTitle(text=["1", "2", "3"]),
            rtf_body=[rtf.RTFBody(), rtf.RTFBody()],
            rtf_footnote=rtf.RTFFootnote(text=["1", "2", "3", "4"]),
        )
        assert document.rtf_encode().count("\\page{") == 1

    def test_default_headers(self):
        """Each table has the names of its columns, unless a header is defined."""

        def encode(bodies, **kwargs):
            document = rtf.RTFDocument(
                df=[pl.DataFrame({"a": ["1"]}), pl.DataFrame({"b": ["2"]})],
                rtf_body=bodies,
                **kwargs,
            )
            return get_labels(document)

        default, no_header = rtf.RTFBody(), rtf.RTFBody(as_colheader=False)
        header = [rtf.RTFColumnHeader()]
        assert encode([default, default]) == [["a", "1", "b", "2"]]
        assert encode([default, no_header]) == [["a", "1", "2"]]
        assert encode([no_header, default]) == [["1", "b", "2"]]
        assert encode([default, default], rtf_column_header=header) == [["a", "1", "2"]]

    def test_first_table_fills_the_first_page(self):
        document = rtf.RTFDocument(
            df=[
                pl.DataFrame({"g": ["G"], "x": ["1\n2\n3\n4"]}),
                pl.DataFrame({"x": range(5)}),
            ],
            rtf_page=rtf.RTFPage(nrow=8, page_title="first"),
            rtf_title=rtf.RTFTitle(text=["1", "2", "3"]),
            rtf_column_header=[[None], [None]],
            rtf_body=[rtf.RTFBody(page_by="g"), rtf.RTFBody()],
        )
        assert count_lines(document) == [8, 5]


class TestTextFormat:
    """The width of bold text gives the number of lines."""

    # Fills one line in regular text, and two lines in bold text
    TEXT = " ".join(["kkk"] * 27)

    @pytest.mark.parametrize(
        "component",
        [
            "rtf_title",
            "rtf_subline",
            "rtf_column_header",
            "rtf_footnote",
            "rtf_source",
            "footnote not in a table",
            "body",
            "page_by",
            "subline_by",
        ],
    )
    def test_page_breaks(self, component):
        assert self.count_pages(component, self.TEXT, "") == 1
        assert self.count_pages(component, self.TEXT, "b") == 2
        rich_text = rtf.rich_text(f"{{.strong {self.TEXT}}}")
        assert self.count_pages(component, rich_text, "") == 2

    def count_pages(self, component: str, text: str, text_format: str) -> int:
        """Count the pages of a table with 5 rows, a text, and `nrow=6`."""
        df = pl.DataFrame({"x": range(5)})
        body: dict[str, Any] = {}
        arguments: dict[str, Any] = {"rtf_column_header": []}
        attributes: dict[str, Any] = {"text_format": text_format, "text_font_size": 9}
        if component == "body":
            df = pl.DataFrame({"x": [text, *"12345"]})
            body = attributes
        elif component in ("page_by", "subline_by"):
            df = df.select(pl.lit(text).alias("g"), "x")
            body = {component: "g", "text_format": [text_format, ""]}
            if component == "page_by":
                # A line of each page is reserved for labels that are repeated
                df = df.head(4)
        elif component == "footnote not in a table":
            arguments["rtf_footnote"] = rtf.RTFFootnote(
                text=text, as_table=False, **attributes
            )
        else:
            name = component.removeprefix("rtf_").title().replace("_", "")
            value = getattr(rtf, f"RTF{name}")(text=text, **attributes)
            arguments[component] = [value] if component.endswith("header") else value
        document = rtf.RTFDocument(
            df=df,
            rtf_page=rtf.RTFPage(nrow=6),
            rtf_body=rtf.RTFBody(**body),
            **arguments,
        )
        return document.rtf_encode().count("\\page{") + 1

    def test_calculate_lines(self):
        for text_format, n_lines in [("", 1), ("b", 2)]:
            title = rtf.RTFTitle(text_format=text_format, text_font_size=9)
            assert title.calculate_lines(self.TEXT, 6.05) == n_lines


class TestGroups:
    def groups(self, values, **kwargs) -> list[list[str]]:
        df = pl.DataFrame({"g": values, "id": range(1, len(values) + 1)})
        return get_labels(
            rtf.RTFDocument(
                df=df,
                rtf_body=rtf.RTFBody(**kwargs),
                rtf_column_header=[],
            )
        )

    def test_missing_value_is_a_group_of_group_by(self):
        labels = self.groups(["G1", "G1", None, None, "G2", "G2"], group_by="g")
        assert labels == [["G1", "", "", "", "G2", ""]]

    @pytest.mark.parametrize("name", ["page_by", "subline_by"])
    def test_missing_value_has_no_label(self, name):
        nan = float("nan")
        for values in (
            ["G1", None, "G2"],
            ["G1", None, "G1", "G2"],
            [1.0, 1.0, nan, nan],
            [nan, 1.0, nan],
        ):
            message = f"`{name}` column 'g' has missing values"
            with pytest.raises(ValueError, match=message):
                self.groups(values, **{name: "g"})

    def test_nan_is_a_missing_value_of_group_by(self):
        nan = float("nan")
        labels = self.groups([1.5, 1.5, nan, None, nan, 2.0], group_by="g")
        assert labels == [["1.5", "", "", "", "", "2"]]
        with pytest.raises(ValueError, match=r"Row 3 .* \(g is missing\)"):
            self.groups([nan, 1.0, None], group_by="g")

    @pytest.mark.parametrize("name", ["page_by", "subline_by", "group_by"])
    def test_values_with_the_same_text_are_a_group(self, name):
        """Like in r2rtf, a group has the values that are displayed in the same way."""
        groups = {
            "page_by": [["0.3", "1", "2", "3", "0.4", "4"]],
            "subline_by": [["1", "2", "3"], ["4"]],
            "group_by": [["0.3", "", "", "0.4"]],
        }
        assert self.groups([0.3, 0.1 + 0.2, 0.3, 0.4], **{name: "g"}) == groups[name]
        # These values have a different text
        labels = self.groups(["0.3", "0.30", "0.3 ", "0.4"], group_by="g")
        assert labels == [["0.3", "0.30", "0.3 ", "0.4"]]
        with pytest.raises(ValueError, match=r"Row 3 .* \(g='0.3'\)"):
            self.groups([0.3, 0.30000000001, 0.1 + 0.2], **{name: "g"})

    def test_first_row_with_values_with_the_same_text(self):
        values = [0.3, 0.1 + 0.2, 0.4, 0.4]
        labels = self.groups(values, page_by="g", pageby_row="first_row")
        assert labels == [["1", "2", "3", "4"]]

    @pytest.mark.parametrize("name", ["page_by", "subline_by", "group_by"])
    def test_column_is_named_twice(self, name):
        message = rf"`{name}` has columns more than once: \['g'\]"
        with pytest.raises(ValueError, match=message):
            self.groups(["G1", "G1", "G2"], **{name: ["g", "g"]})
        with pytest.raises(ValueError, match=message):
            self.groups([], **{name: ["g", "g"]})

    @pytest.mark.parametrize("name", ["page_by", "subline_by", "group_by"])
    def test_rows_of_group_are_not_together(self, name):
        with pytest.raises(ValueError, match="not properly grouped by 'g'. Row 3"):
            self.groups(["G1", "G2", "G1", "G2"], **{name: "g"})

    @pytest.mark.parametrize("n_tables", [1, 2])
    def test_page_border_without_column_header(self, n_tables):
        """The first row of the document has the border of the page, not its copies."""

        def get_borders(first: str, **kwargs) -> list[tuple[str, str]]:
            df = pl.DataFrame({"g": [first] * 4 + ["G2"] * 2, "id": range(1, 7)})
            output = rtf.RTFDocument(
                df=[df] * n_tables,
                rtf_page=rtf.RTFPage(nrow=5 if n_tables == 1 else 40),
                rtf_body=[
                    rtf.RTFBody(page_by="g", as_colheader=False, **kwargs)
                    for _ in range(n_tables)
                ],
            ).rtf_encode()
            return [
                (
                    re.findall(r"\{\\f0 ([^}]*)\}", row)[0],
                    re.findall(r"\\clbrdrt(?:\\(brdr(?!w)[a-z]+))?\\brdrw", row)[0],
                )
                for row in output.split("\\trowd")[1:]
            ]

        borders = get_borders("G1")
        assert borders[:3] == [("G1", "brdrdb"), ("1", "brdrs"), ("2", "")]
        # The label on the next page, or in the next table
        i = borders.index(("G1", "brdrs"))
        assert borders[i + 1][1] == "brdrs"

        assert get_borders("-----")[:3] == [("1", "brdrdb"), ("2", ""), ("3", "")]
        borders = get_borders("G1", pageby_row="first_row")
        assert borders[:3] == [("1", "brdrdb"), ("2", ""), ("3", "")]

    def test_groups_without_label(self):
        labels = self.groups(["-----", "G1", "-----", "G2"], page_by="g")
        assert labels == [["1", "G1", "2", "3", "G2", "4"]]

    @pytest.mark.parametrize("pageby_row", ["column", "first_row"])
    @pytest.mark.parametrize("page_by", ["g", ["g", "h"]])
    @pytest.mark.parametrize("n_rows", [2, 10, 20])
    def test_groups_without_label_and_group_by(self, n_rows, page_by, pageby_row):
        """The groups can be on the same page, or on different pages."""
        df = pl.DataFrame(
            {
                "g": ["-----"] * n_rows + ["G2"] * n_rows + ["-----"] * n_rows,
                "h": ["-----"] * 3 * n_rows,
                "k": [f"K{i // 2}" for i in range(3 * n_rows)],
                "id": [f"R{i}" for i in range(3 * n_rows)],
            }
        )
        body = rtf.RTFBody(page_by=page_by, pageby_row=pageby_row, group_by="k")
        rtf_text = rtf.RTFDocument(df=df, rtf_body=body).rtf_encode()
        # The first row of a group is repeated on the next page if it is a label
        rows = dict.fromkeys(re.findall(r"\{\\f0 (R\d+)\}", rtf_text))
        assert list(rows) == [f"R{i}" for i in range(3 * n_rows)]
        values = dict.fromkeys(re.findall(r"\{\\f0 (K\d+)\}", rtf_text))
        assert list(values) == [f"K{i}" for i in range(3 * n_rows // 2)]

    def test_groups_without_label_in_other_groups(self):
        df = pl.DataFrame(
            {
                "a": ["A1"] * 4 + ["A2"] * 4,
                "b": ["-----", "-----", "B2", "B2"] * 2,
                "id": range(1, 9),
            }
        )
        document = rtf.RTFDocument(
            df=df, rtf_column_header=[], rtf_body=rtf.RTFBody(page_by=["a", "b"])
        )
        assert get_labels(document) == [
            ["A1", "1", "2", "B2", "3", "4", "A2", "5", "6", "B2", "7", "8"]
        ]

    @pytest.mark.parametrize("pageby_row", ["column", "first_row"])
    def test_groups_without_label_use_no_line(self, pageby_row):
        def get_pages(label: str) -> list[list[str]]:
            df = pl.DataFrame({"g": [label] * 6, "id": range(1, 7)})
            document = rtf.RTFDocument(
                df=df,
                rtf_page=rtf.RTFPage(nrow=5),
                rtf_column_header=[],
                rtf_body=rtf.RTFBody(page_by="g", pageby_row=pageby_row),
            )
            return get_labels(document)

        # One line of each page is reserved for a label
        assert get_pages("-----") == [["1", "2", "3", "4"], ["5", "6"]]
        first = {
            "column": [["G", "1", "2", "3"], ["G", "4", "5", "6"]],
            "first_row": [["1", "2", "3", "4"], ["1", "5", "6"]],
        }
        assert get_pages("G") == first[pageby_row]

    def test_repeated_labels_of_several_columns_in_first_row(self):
        df = pl.DataFrame(
            {
                "g": ["G1"] * 9,
                "h": ["H1"] * 3 + ["H2"] * 6,
                "id": range(1, 10),
            }
        )
        document = rtf.RTFDocument(
            df=df,
            rtf_page=rtf.RTFPage(nrow=8),
            rtf_column_header=[],
            rtf_body=rtf.RTFBody(page_by=["g", "h"], pageby_row="first_row"),
        )
        # Row 1 is the label of G1 and H1, and row 4 is the label of H2
        assert get_labels(document) == [
            ["1", "2", "3", "4", "5", "6"],
            ["1", "4", "7", "8", "9"],
        ]

    def test_repeated_label_has_the_attributes_of_its_group(self):
        df = pl.DataFrame({"g": ["G"] * 9, "id": range(9)})
        body = rtf.RTFBody(page_by="g", text_format=("b", *[""] * 8))
        document = rtf.RTFDocument(
            df=df,
            rtf_page=rtf.RTFPage(nrow=6),
            rtf_column_header=[],
            rtf_body=body,
        )
        assert document.rtf_encode().count("{\\f0\\b G}") == 2

    def test_same_value_in_new_group(self):
        df = pl.DataFrame(
            {"s": ["S1", "S1", "S2", "S2"], "g": ["G"] * 4, "h": ["H"] * 4}
        ).with_columns(id=pl.Series(range(1, 5)))
        body = rtf.RTFBody(subline_by="s", page_by="g", group_by="h")
        document = rtf.RTFDocument(df=df, rtf_column_header=[], rtf_body=body)
        assert get_rows(document) == [
            [["G"], ["H", "1"], ["", "2"]],
            [["G"], ["H", "3"], ["", "4"]],
        ]

    def test_first_row_with_a_new_group_below(self):
        df = pl.DataFrame({"g": ["A"] * 3, "h": ["-----", "H", "H"], "x": ["1"] * 3})
        body = rtf.RTFBody(page_by=["g", "h"], pageby_row="first_row")
        with pytest.raises(ValueError, match="the group 'A' of 'g' has no row below"):
            rtf.RTFDocument(df=df, rtf_body=body).rtf_encode()

    def test_first_row_without_other_rows(self):
        with pytest.raises(ValueError, match="the group 'G2' of 'g' has no row"):
            self.groups(["G1", "G1", "G2"], page_by="g", pageby_row="first_row")

    def test_label_is_not_at_the_end_of_a_page(self):
        df = pl.DataFrame({"g": ["G1"] * 5 + ["G2"] * 3, "id": range(1, 9)})
        document = rtf.RTFDocument(
            df=df,
            rtf_page=rtf.RTFPage(nrow=8),
            rtf_column_header=[],
            rtf_body=rtf.RTFBody(page_by="g"),
        )
        for page in get_labels(document):
            assert page[-1] not in ("G1", "G2")


@pytest.mark.parametrize("space", [1, 1.5, 2])
def test_line_space_is_counted(space):
    text = ["T"] * 4
    # Each line has its own line space
    title = rtf.RTFTitle(text=text[:3], text_space=[1, 1.5, space])
    assert count_text_lines(title, 6) == -(-(2.5 + space) // 1)
    for component in (
        rtf.RTFTitle(text=text, text_space=space),
        rtf.RTFSubline(text=text, text_space=space),
        rtf.RTFFootnote(text=text, text_space=space),
        rtf.RTFFootnote(text=text, text_space=space, as_table=False),
        rtf.RTFSource(text=text, text_space=space),
    ):
        assert count_text_lines(component, 6) == 4 * space


def test_line_space_of_one_row():
    df = numbers(10)
    page = rtf.RTFPage(nrow=6)
    space = [[1]] * 10
    space[2] = [2]
    document = rtf.RTFDocument(
        df=df, rtf_page=page, rtf_body=rtf.RTFBody(text_space=space, as_colheader=False)
    )
    # The third row has two lines, the other rows have one
    assert [len(rows) for rows in get_rows(document)] == [5, 5]

    # Two labels with four lines, and three rows with six lines
    df = pl.DataFrame({"s": ["Site"] * 8, "r": ["Region"] * 8, "a": range(8)})
    document = rtf.RTFDocument(
        df=df,
        rtf_page=rtf.RTFPage(nrow=10),
        rtf_body=rtf.RTFBody(subline_by=["s", "r"], text_space=2, as_colheader=False),
    )
    assert [len(rows) for rows in get_rows(document)] == [3, 3, 2]
