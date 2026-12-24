"""Tests for the table of LaTeX commands."""

from rtflite.dictionary.unicode_latex import unicode_latex


def test_table_is_the_same_as_in_r2rtf(r_snapshot):
    # ```{r, unicode_latex}
    # table <- r2rtf:::unicode_latex
    # cat(paste(table$unicode, table$latex, table$int), sep = "\n")
    # ```
    lines = r_snapshot.read_text("unicode_latex", ext=".txt").splitlines()
    assert [" ".join(map(str, row)) for row in unicode_latex] == lines


def test_rows_are_unique_and_in_order():
    codes = [int(code, 16) for code, _, _ in unicode_latex]
    commands = [command for _, command, _ in unicode_latex]
    assert codes == [number for _, _, number in unicode_latex]
    assert codes == sorted(set(codes))
    assert len(commands) == len(set(commands))
