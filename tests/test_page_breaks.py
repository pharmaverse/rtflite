"""Page breaks, labels, and headers of documents with one or several tables."""

import re

import polars as pl
import pytest

import rtflite as rtf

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


class TestRowsPerPage:
    """The numbers of rows are the numbers of r2rtf 1.3.1."""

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
            ({"text_font_size": 14}, [20, 21, 20, 3]),
            ({"text_font": 9}, [20, 21, 20, 3]),
            ({"cell_nrow": 4}, [10, 11, 11, 11, 10, 11, 3]),
        ],
    )
    def test_wrapped_text(self, kwargs, expected):
        df = pl.DataFrame({"x": ["Upper respiratory tract infection " * 3] * 60})
        body = rtf.RTFBody(text_justification="l", **kwargs)
        assert count_rows(df=df, rtf_body=body) == expected

    def test_line_breaks_are_counted(self):
        df = pl.DataFrame({"x": ["1\n2\n3"] * 26})
        assert count_rows(df=df) == [14, 14]

    def test_page_with_few_lines_has_at_least_one_row(self):
        page = rtf.RTFPage(nrow=2)
        title = rtf.RTFTitle(text=["1", "2", "3"])
        assert count_rows(df=numbers(3), rtf_page=page, rtf_title=title) == [2, 2, 2]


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

        assert [len(page) for page in pages] == [39, 38, 15]
        assert [row for page in pages for row in page] == [
            "ID",
            *(str(i) for i in range(1, 91)),
            "Footnote",
        ]
        assert document.rtf_encode().count("{\\f0 Title}") == 3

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
        # Three rows are moved to the last page to make space for the footnote
        assert [len(page) for page in get_labels(document)] == [7, 3, 4]
        assert [text for text, top, _ in rows if top] == [
            "ID",
            "1",
            "5",
            "7",
            "9",
            "10",
        ]
        # There is a double line only at the end of the last table
        assert {text: bottom for text, _, bottom in rows if bottom} == {
            "4": "brdrs",
            "6": "brdrs",
            "8": "brdrs",
            "9": "brdrs",
            "12": "brdrs",
            "Footnote": "brdrdb",
        }

    def test_table_without_rows(self):
        tables = [numbers(2), numbers(0), numbers(2, 3)]
        document = self.document(tables, [HEADER, None, None])
        assert get_labels(document) == [["ID", "1", "2", "3", "4", "Footnote"]]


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
        with pytest.raises(ValueError, match="'g' has missing values"):
            self.groups(["G1", None, "G2"], **{name: "g"})

    @pytest.mark.parametrize("name", ["page_by", "subline_by", "group_by"])
    def test_rows_of_group_are_not_together(self, name):
        with pytest.raises(ValueError, match="not properly grouped by 'g'. Row 3"):
            self.groups(["G1", "G2", "G1", "G2"], **{name: "g"})

    def test_groups_without_label(self):
        labels = self.groups(["-----", "G1", "-----", "G2"], page_by="g")
        assert labels == [["1", "G1", "2", "3", "G2", "4"]]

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

    def test_first_row_without_other_rows(self):
        with pytest.raises(ValueError, match="the group 'G2' of 'g' has only one"):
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
