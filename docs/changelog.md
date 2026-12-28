# Changelog

## rtflite 2.7.0

This version is aligned with the development version of r2rtf in
[elong0527/r2rtf](https://github.com/elong0527/r2rtf). The article
[rtflite and r2rtf](https://pharmaverse.github.io/rtflite/articles/r2rtf/) lists the
remaining differences. Released versions of r2rtf have more differences.

Before you update existing programs:

- Tables can have more pages. The lines of titles, column headers, footnotes, and
  sources count for `nrow` now. Increase `nrow` if you need the earlier number of rows
  on a page.
- Arguments that had no effect before, such as misspelled names, lists with the wrong
  number of values, or values with the wrong type, are errors now. The message names the
  argument and the allowed values.
- Compare the output of important tables with the earlier version.

### New features

- Add `rich_text()` for inline formatting within a text value, for example
  `rtf.rich_text("n=50 {.strong (75%)}")`. The `theme` argument defines tags with
  any combination of font, font size, format, color, and background color.
  Formatted text works in table cells, column headers, titles, footnotes, and
  all other text components (#41). A list or a column of a data frame gives a list, and
  `None` is a missing value (#313). Use `\{` and `\}` to display braces directly after a
  tag, as in `{.alert \{1, 2\}}` (#399).
- Column headers can be written as in r2rtf, for example
  `RTFColumnHeader(text="A | B | C")`. A header with a different number of cells
  than the table spans the width of the table (#245).
- `text_space` and `text_font_size` accept fractional values such as `1.5` and
  `9.5` (#244).
- Border styles and vertical justification accept the names used by r2rtf, such
  as `"dash"` and `"middle"` (#246).
- Add the page numbers `\pagenumber_hardcoding` and `\totalpage`, which are
  written as numbers by rtflite, to all text (#232).
- Add `text_indent_reference` to `RTFFootnote` and `RTFSource`. The value
  `"page_margin"` is the name used by r2rtf, and `"page"` still works (#236).
- `RTFPage(use_color=True)` writes the table with all colors of r2rtf (#237).
- `LibreOfficeConverter()` finds names with a version in the `PATH`, such as
  `libreoffice24.8` (#374).
- `write_rtf()`, `write_docx()`, `write_html()`, `write_pdf()`, and the functions that
  combine files return the path of the file. The functions that combine files accept
  a single path and `Path` objects, and create missing directories (#238, #249).
- Footnotes and sources do not need `as_table=False` in documents with figures (#249).
- Export `rtf_read_figure()` (#249).
- Add `rows_per_page` to `RTFBody`, which defines the number of rows on each page, for
  example `rows_per_page=[5, 6]` (#316). In a list of tables, only one table can be
  displayed. Tables without rows and column header do not count (#406). Each document
  with a page that has more lines than `nrow` has a warning, also in a loop. It names the
  line of your program that writes the document.
- The width of a `page_by` column can be 0 in `col_rel_width` of `RTFBody`. The row above
  each group with its value is not displayed, for example if the column only defines the
  pages with `new_page=True`. The width of a `subline_by` column can be 0 too, which has no
  effect. The widths can leave out the `subline_by` columns only. An
  `RTFColumnHeader` without text can have the width 0 for these columns too.
- `cell_nrow` of `RTFColumnHeader`, `RTFFootnote`, and `RTFSource` defines the lines
  that are counted for page breaks. Before, it had no effect (#297).
- `get_string_width()` has the argument `text_format` for the width of bold and italic
  text (#328).
- Add the font SimSun, `text_font=11`, and the arguments `border_color_first` and
  `border_color_last` of `RTFPage`, like in r2rtf (#320).
- `write_html()` writes one HTML file with the figures inside. Before, each figure was
  a separate file next to the HTML file (#301).
- Type checkers, such as mypy, use the type annotations of rtflite. The arguments of the
  components accept all forms of values. If you assign a value to a component, type
  checkers only accept the type in the API reference, for example
  `body.text_format = ["b"]`, and report the short form `"b"`. Both work when the program
  runs. mypy needs decimal numbers in a list of sizes or spaces, such as
  `body.text_font_size = [9.0]`. The constructor of your own subclass of a component also
  has the types in the API reference, unless it defines `__init__(self, **data: Any)`.
  The result of `LibreOfficeConverter.convert()` is a `Path` for one file, and a
  sequence of them for a list of files.
- Tables are written faster than with rtflite 2.6.0. In a test, a table with 1,000 rows
  took 0.3 seconds instead of 0.9, and 0.2 seconds instead of 14 with `page_by` or
  `subline_by`. `assemble_rtf()` needs more time than before, because it reads the
  complete files: 0.8 seconds instead of 0.2 for 38 MB.

### Breaking changes

These changes can cause errors in code that ran before, in most cases with
output that was not as requested.

- Unknown arguments, such as `RTFPage(orientaton="landscape")`, are errors, and
  values are checked when they are assigned to a component. Before, unknown
  arguments were ignored (#235).
- Lists must have the right number of values: one, or one for each column, line of
  text, or header cell. Tuples have one value for each row of the table. Before,
  values were repeated or dropped (#244). The same applies to `col_rel_width`
  (#245).
- `RTFDocument` does not modify its components, so they can be used for several
  documents. Resolved column widths are no longer visible in
  `rtf_body.col_rel_width` (#245).
- `text`, and the attributes of titles and other text components, are stored as
  lists instead of tuples (#244).
- `text_justification="d"` is the same as `"j"`, like in r2rtf (#246).
- Backslashes and braces in text are displayed unless they are part of a LaTeX
  command, a shortcut such as `{^a}`, or a known RTF control word, such as `\fs18`, or
  `\cell` of a table row. LaTeX commands with `text_convert=False` are displayed too.
  Before, they were hidden or damaged the document. Use `\\` for a backslash before a name
  that is a command (#231).
- `pageby_row="first_row"` uses the first row of each group as its label, like in
  r2rtf. The value of the `page_by` column is not displayed. Before, the argument had
  no effect, or displayed the value with `new_page=True`. Remove the argument to
  display the value. A group without a row below its label is an error (#239).
- `page_by`, `subline_by`, and `group_by` cannot have the same column, or a column more
  than once. The rows of each `page_by` and `subline_by` group must be together, and
  their values cannot be missing. Use `"-----"` for `page_by` groups without a label. At
  least one column of the table must be in none of `page_by` and `subline_by` (#242).
- NaN is a missing value for `page_by`, `subline_by`, and `group_by`, and numbers with the
  same text, such as `0.3` and `0.1 + 0.2`, are the same value. If other values are between
  them, this is an error for `group_by` too, because the rows of a group must be together
  (#406, #408).
- `assemble_rtf()` without input files is an error. Before, it did nothing (#238).
- `RTFPage(nrow=...)` without space for one row of the table is an error. Before,
  pages had more lines than `nrow` (#314). The same applies to a table without rows if the
  title and other text do not fit (#328).
- The output of `assemble_rtf()` must have the extension `.rtf`, and the output of
  `assemble_docx()` and `concatenate_docx()` the extension `.docx` (#323).
- `landscape` of `assemble_docx()` and `concatenate_docx()` must be `True`, `False`, or a
  list of them. Before, other values such as `1` were used, or gave an unclear message
  (#323).
- Values must have the right type. Numbers cannot be strings or booleans, for example
  `nrow="12"` or `nrow=True`, and booleans can only be `True` or `False`, not `"off"`
  or `1`. Before, these values were converted (#319).
- `text_space` can only be 1, 1.5, or 2, like in r2rtf (#319).
- `cell_height` and `cell_justification` must be the same for all cells of a row. Before,
  only the value of the first column was used (#319).
- `fig_width` and `fig_height` of `RTFFigure` must have one value, or one value for
  each figure. Before, missing values were filled with the last value, and additional
  values were ignored (#322).
- Columns with lists, structs, binary data, or other objects are an error that names
  the column. Before, structs and binary data were displayed as Python code, and lists
  had an unclear error. The same applies to periods and intervals of pandas (#324).
- `None` is the default value of every argument of a component, and of `rtf_page`,
  `rtf_column_header`, and `rtf_body`. Before, it was an error for some arguments, such
  as `border_color_left`, and `RTFPageHeader(text=None)` had no text. Use `text=""` for
  no page header (#350).
- An empty list as `col_rel_width` of `RTFBody`, a nested list with more than one level
  for the lines of a text, and `rtf_column_header` or `rtf_body` in a document with
  figures are errors. Before, they had no effect (#370).
- Figures must have the extension `.png`, `.jpg`, `.jpeg`, or `.emf`, like in r2rtf.
  Before, other names of these formats, such as `.jfif`, were also accepted (#377).
- A data frame without columns is an error. Before, the document had no table (#351).
- `model_dump()` of a component has only the values that are set, so that the result
  creates the same component. Before, values that were not set became values of the
  copy, which changed the format of `page_by` labels (#368).
- Remove the argument `fig_pos` of `RTFFigure`, which had no effect (#249).
- Remove arguments of `RTFColumnHeader`, `RTFFootnote`, and `RTFSource` that had no
  effect: `border_first`, `border_last`, `border_color_first`, and `border_color_last`,
  and `col_rel_width` of `RTFFootnote` and `RTFSource` (#318).
- `LibreOfficeConverter()` does not search `/tmp/soffice` and `/tmp/libreoffice`
  anymore, because all users of a computer can write programs to this directory. Use
  `LibreOfficeConverter(executable_path="/tmp/soffice")` for this path (#374).
- Remove `PageBreakCalculator.find_page_breaks()` and
  `RTFPagination.calculate_available_space()`, and the arguments `spanning_columns` and
  `additional_rows_per_page` of the methods of `PageBreakCalculator`. The result of
  `calculate_row_metadata()` has the page of each row, and its argument `space` the lines
  that are not available for rows.
- A data frame as `text` of `RTFColumnHeader` must have one row, or one column. Before, only
  the first row was displayed.

### Deprecations

- `RTFConfiguration` is deprecated, because it has no effect on documents. Use the
  arguments of `RTFPage`, `RTFBody`, and the other components (#253).

### Changes in output

These changes match the output of r2rtf for the same arguments.

- Page headers, page footers, and sublines convert LaTeX commands and shortcuts by
  default. Sublines have a font size of 12 and more space above and below. Page
  headers and footers have a paragraph for each line (#232).
- Left-aligned titles and sublines, and footnotes and sources with
  `as_table=False`, start at the left edge of the table instead of the page margin,
  and right-aligned ones end at its right edge. This moves text on landscape pages
  by 0.25 inches. Use `text_indent_reference="page_margin"` for the earlier
  position (#236).
- `page_by` and `subline_by` labels are left-aligned, and rows with `page_by` labels
  have a border above and below, unless the body sets these attributes. `subline_by`
  labels have the text attributes of their column, and a paragraph for each
  column (#243).
- `text_background_color` fills table cells instead of only the text (#237).
- Page breaks can be at other rows. All lines of titles, sublines, column headers,
  repeated labels, footnotes, and sources are counted. A footnote that is only on the
  last page does not take space on other pages. The number of lines of a row depends
  on the font, font size, and indentation of its cells (#241).
- Pages do not have more lines than `nrow`, unless one row is higher than a page or
  `rows_per_page` is used. Titles and footnotes on the first page and `subline_by`
  labels are counted, and `cell_nrow` replaces the estimated number of lines (#314).
- Line breaks and long text are counted in all text, such as column headers, titles,
  footnotes, and labels. Line breaks that are not displayed because of
  `text_convert=False` are not counted (#315).
- `text_space` is counted. A line of a title, row, or label with `text_space=2` has the
  height of two lines. It is an error if `nrow` is too small for these lines (#421).
- `cell_height` is the space between the text of neighboring cells, and not the height of a
  row. Values larger than 0.15, the default, leave less space for the text, so page breaks
  can change. Before, a table could have more pages than planned (#409).
- The values `"-----"` and `""` of a `subline_by` column are displayed. `"-----"` only
  has a special meaning for `page_by` (#317).
- A `page_by` group with the label `"-----"` uses no line of the page (#295).
- Documents with several data frames have page breaks with a title, column header, and
  borders on each page. Before, the tables could be longer than a page (#240).
- Without `rtf_column_header`, each data frame of a document has a header with the names of
  its columns. Before, only the first one had it. Use `RTFBody(as_colheader=False)` for a
  data frame without header (#328).
- `new_page=True` displays the `page_by` value above each group and removes the column
  from the table, as without `new_page`. `pageby_header=False` omits the labels, not
  the column header, if a group continues on a new page (#239).
- Floating-point numbers have up to 15 significant digits and no zeros at the end, for
  example `3` instead of `3.0`. Dates with the time midnight have no time, and NaN is
  an empty cell. Convert numbers to text for a fixed number of digits (#248).
- Whole numbers with 16 to 18 digits in columns of floating-point numbers, for example
  `1234567890123456`, have all digits. Before, they were displayed as
  `1.23456789012346e+15`. In pandas, a column of integers with a missing value has this
  type. Seconds have no zeros at the end, for example `09:30:15.5` (#352).
- Decimal numbers do not have an exponent, for example `0.00000000` instead of `0E-8`.
- Dates with a time and a time zone do not have the offset, such as `-05:00`, like in
  r2rtf (#351).
- `write_rtf()` writes a line break at the end of the file, and the functions that
  write files do not print the path (#249).
- Figures have the subline on each page, and the same space and line breaks as in
  r2rtf. Footnotes and sources below a figure start at the page margin (#255).
- Column positions are rounded like in the development version of r2rtf. For table
  widths that are not a whole number of twips, such as on A4 landscape pages, borders
  can move by one twip (#321). The same applies to the space between cells for some
  values of `cell_height`.
- Text with several formats, such as `"ub"`, has them in the order of the argument.
  Before, the order was alphabetical. Text with a background color and without a
  text color is black (#255).
- A word that is wider than its cell, such as an identifier, is planned with several
  lines, so listings can have more pages (#358).
- `\pagenumber_hardcoding` in a page header or footer is the page of the table also in a
  file from `assemble_rtf()` or `concatenate_docx()`, like in a title. For this, the
  numbers of `\pagenumber` start again with each of these files (#355).
- `>=` and `<=` are replaced by the symbol only. Before, a space was added after the
  symbol (#309).
- `RTFColumnHeader(text="")` displays no header. Before, it was an empty row (#328).
- Page headers and footers do not have the code for hyphenation by default, like in
  r2rtf. Use `text_hyphenation=True` to add it (#328).

### Bug fixes

- Column headers without `col_rel_width` have the same widths as the columns below them in
  tables with `page_by` or `subline_by`. Before, they were too narrow (#328).
- Fix the default page header, which was displayed as "Page 1of 2", and tokens such
  as `\pagenumber` in page headers, which were displayed or removed (#232).
- Fix `border_width` and `border_color_*`, which had no effect, and black
  backgrounds, which were not displayed (#237).
- Fix wrong colors in documents that are encoded in several threads at the same time
  (#364).
- Black text has the color black. Before, it had the automatic color of the program that
  displays the file, which can be white on a dark background. In `assemble_rtf()`, black
  text of a file of r2rtf without a color table has the automatic color, and not a color
  of another file (#366).
- Fix colors by number in text, such as `{\cf552 High}`. The number is the position in
  the table of all colors of r2rtf, where 1 is white. Before, there was no color table, or
  the number belonged to one of the few colors of the document. The displayed text
  `\\f10` does not add the font SimSun anymore (#367).
- Text such as `\cf<red>` is displayed. Only groups in the form of `rich_text()`, such as
  `{\cf<red> High}`, have colors by name. A `font_size` of a theme that is not a number,
  such as `"9"`, is an error (#373).
- Fix footnotes and sources with several lines in a table. A backslash at the end of a
  line removed the line break, and braces at the start of a line were not displayed
  (#365).
- A format in one value of a list of footnotes or sources in a table, such as `^` in
  `"kg/m^2"`, or `\b`, ends with this value. Before, all lines below it had this format, and
  were small and raised. A format that is switched off in a later value continues, as in
  `["\\i a", "b\\i0  c"]` (#396).
- A number or hyphen directly after an RTF control word without a parameter is displayed,
  as in `LS mean\line-0.53`, `18\endash64`, and `10\super9/L`. Before, programs displayed
  only `.53`, because they read `-0` as a part of the control word. `\super0` and `\sub0`
  do not change, because some programs switch the format off (#398).
- A line break between two words is displayed as a space with `text_convert=False`. Before,
  the words were joined. A carriage return (`"\r"`) without a line feed joined two words as
  well, as in `"Headache\rNausea"`, and is a line break now. Other carriage returns do not
  change, for example at the end of a text, next to a space, or directly after a control
  word (#397).
- LaTeX accents, such as `\bar{x}` and `\hat{\beta}`, are displayed on their argument, if it
  is one character or command. Before, the accent was missing (#400).
- Header cells such as `"A | \u00a0\u00a0n (%)"` keep their no-break spaces, the names of
  columns are displayed without spaces around them, and columns without names have no
  header, like in r2rtf (#371).
- Lines of a title with the justifications `"d"` and `"j"` are separate paragraphs, and
  an empty text can have attributes with several values, like in r2rtf (#372).
- Fix `subline_by` with `page_by` starting a new page for each `page_by` group, and
  `subline_by` labels with symbols (#243).
- Fix `assemble_rtf()` changing colors, orientations, and page headers. Each file is a
  section with its own page setup, and the color and font tables are combined (#238).
- Fix `assemble_rtf()` for files that start with a table, without a title. In
  LibreOffice, they were on the same page as the file before them, or had its page size
  (#328).
- Fix `assemble_rtf()` for a file without a page header or footer after a file that has
  one. It has an empty one with a height of 1 point. Only a page that is completely full
  can still continue on another page (#411).
- Fix `assemble_rtf()` for files that were opened and saved in LibreOffice. The second and
  later files start on a new page with their own page header. Before, their tables could
  be missing (#412).
- Fix `concatenate_docx()`. The second and later files had the pictures, page headers,
  page footers, page size, and margins of the first file, and could have wrong or empty
  pages. Content that cannot be copied, such as footnotes of Word, is an error (#343).
- `assemble_docx()` uses the page size of each file, instead of Letter for all of them.
- Fix `group_by` with `page_by` or `subline_by`. Values are displayed again in each
  `page_by` group, and can be repeated in different groups. Fix missing values, which
  were part of the group above, and nested `page_by` labels that were not displayed
  after a `"-----"` value (#242).
- Values of `page_by`, `subline_by`, and `group_by` that are displayed as the same text,
  such as `0.3` and `0.1 + 0.2`, are in the same group, like in r2rtf (#406).
- Fix `RTFPage(border_first="")`, which did not remove the border, tables without
  rows, which had no border at the end, and the page setup after the first page,
  which had a different size and no landscape orientation (#247).
- The border below a table without rows has the same type and colors as in a table with
  rows. Before, it did not use all values of `border_last` and `border_color_last` of the
  body (#328).
- Fix unbalanced braces and backslashes in text, such as `"BMI }25"` or
  `"C:\data"`, which removed text or made the document unreadable (#231).
- Fix characters such as the degree sign, micro sign, and accented letters, which
  were displayed as two wrong characters, and characters after U+FFFF, such as
  emoji. RTF output only has ASCII characters (#230).
- Convert LaTeX commands like r2rtf if they are followed by a group or a unit, such
  as `\mu{g}` and `\mug`, or have an argument in brackets, such as `\sqrt[3]`.
  Write `\_` and `\^` for an underscore and a caret (#233).
- Convert `\times` and `\div`, like in r2rtf (#312).
- Fix the RTF control word `\lang1033`, which was displayed as a symbol. `\lang`
  without a number is still a LaTeX command. The list of control words is the same as in
  r2rtf.
  `\*` is displayed, unless it is at the start of an RTF group (#310).
- Report the name of the argument and the allowed values for invalid values,
  instead of `AttributeError: __field_name__`. Negative margins, figure sizes that
  are not positive, and `RTFFigure` without figures are errors (#234).
- Fix attributes with one value for each row, which started again with the first
  row on every page (#244).
- Fix titles, footnotes, and sources with different attributes for each line of
  text, which used the attributes of one line for all of them (#244).
- Fix `rtf_encode()` giving a different result when it is called again for a
  document with several sections (#245).
- Fix the `"striped"` border style, which was the same as `"engraved"`, and the
  font family of Cambria in the font table (#246).
- Fix pandas DataFrames, pyarrow Tables, and polars LazyFrames being rejected as
  input. Other data frames supported by narwhals work as well (#227). Text and ordinary
  numbers of pandas do not need pyarrow. Some other types do, such as `Float64` and times
  with a time zone, and are an error without it.
- Fix `RTFBody(as_colheader=False)` raising a `TypeError`. The first row of the table,
  which can be a `page_by` label, now has the top border of the table when there is no
  column header (#228, #410).
- `write_docx()`, `write_html()`, and `write_pdf()` raise `IsADirectoryError` if the
  path is an existing directory, like `write_rtf()`. Before, they wrote a file into the
  directory (#323). A path such as `"new/"` is an error as well (#363).
- An image file without content is an error. Before, the document had no picture (#362).
- The error of `concatenate_docx()` for a file that is not a DOCX file, or is damaged,
  has the name of the file. A directory as an input file is an error that names it, also
  for `assemble_rtf()` and `assemble_docx()` (#362).
- A table without rows has a warning if its page, which is defined by `rows_per_page`,
  has more lines than `nrow`, like in r2rtf (#362, #363).
- Columns of pandas with text and numbers, and an empty list of data frames, have clear
  error messages (#324).
- Fix `rtflite.__version__`, which was `"0.0.1"` for every release (#226).
- Fix line breaks (`"\n"`) in table cells raising a `RuntimeError`. The lines are
  counted for pagination (#229).
- Measure text in the same way on every platform, close to the widths used by
  r2rtf. Page breaks no longer depend on how Pillow was installed. Widths from
  `get_string_width()` in inches and millimeters do not depend on `dpi`, which
  now scales the width in pixels (#229).
- Fix the width of characters that the fonts of rtflite do not have, which changes page
  breaks. Chinese, Japanese, and Korean characters, full-width forms, and emoji are as
  wide as the font size, half-width forms have half of this width, and other characters
  have the width of the letter n. Before, the
  width depended on the font, and tables with Chinese text had too few page
  breaks. Text can also have a line break before and after these characters (#311).
- Bold and italic text in Times New Roman and Arial, and formatted parts of a text from
  `rich_text()`, are measured with their format, like in r2rtf. The width does not
  include kerning, which Word does not use by default (#328).
- Each line of a text with line breaks is measured on its own for page breaks. Only the
  first line has the indentation `text_indent_first` (#328).
- LaTeX commands, such as `\alpha`, are measured as their symbol for page breaks, unless
  `text_convert` is `False`. Before, the name of the command was measured (#291).
- `\pagenumber_hardcoding` and `\totalpage` are displayed directly after an RTF control
  word, such as `\tab\totalpage` (#291).
- Characters in RTF code, such as `\uc1\u8805*`, are measured as one character, and
  `\line` is a line break at the end of formatted text too. Before, page breaks could be
  at the wrong row (#311).
- Match r2rtf for footnotes and sources rendered as a table: the line above them
  is the bottom border of the last body row, they have a bottom border on every
  page, and hyphenation is off (#250).
- Fix text and background colors in multi-section and figure-only documents,
  which used indices that did not match the document color table (#41).
- Fix LaTeX symbols being dropped when directly followed by a superscript or
  subscript group, such as `\chi{^2}` (#41).
- `LibreOfficeConverter` stops all processes of LibreOffice after `timeout` seconds, and
  removes its temporary files. Before, the conversion continued in another process
  (#375).
- `LibreOfficeConverter.convert()` has an error if different input files have the same
  output file, for example `a/ae.rtf` and `b/ae.rtf`, and writes no file. Before, only the
  output of the last file was kept with `overwrite=True` (#413).
- `write_html()` writes the numbers of the pages in the RTF code for `\pagenumber`,
  `\pagefield`, and `\pagenumber_hardcoding` in a page header or footer. Before, the
  numbers were wrong or missing, for example `Page 0 of 6` (#414).
- Values that are assigned to a component have the result of the same values in the
  constructor. For example, `page.orientation = "landscape"` also changes the size and
  the margins of the page. Before, they kept the values of a portrait page (#368).
- The text of a component, and `group_by`, `page_by`, and `subline_by`, can be a column
  of a data frame, such as `RTFFootnote(text=notes["note"])`. Wrong types in other
  arguments have an error that names the argument, and the files of `RTFFigure` are
  checked when it is created (#369).
- `assemble_rtf()` accepts files with a byte order mark of UTF-8, which some editors
  add. Characters in UTF-8, for example in files from r2rtf 1.3.1, are written as RTF
  code, so that they are displayed. Files with binary data, or with an additional brace
  after the end, are errors (#376).
- Paths of figures can start with `~`, like the paths of other files (#377). A name such
  as `~plot.png` is not an error.
- There is no space after `\landscape` in the RTF code, like in r2rtf (#376).
- ASCII and Latin-1 characters in Times New Roman, Arial, and Courier New have the same
  measured width as in r2rtf. The widths of Arial text and of tab characters were
  different (#359).

### Documentation

- Add the article "Coming from r2rtf" with the functions, arguments, and output that
  differ from r2rtf (#255). It has the forms of values for columns, rows, and cells, and
  all functions and classes that are only in rtflite (#378, #380, #402).
- The adverse events table of the article "AE summary" has numbers without decimals, and
  percentages with two decimals. Correct the descriptions of `subline_by`, of divider
  rows, and of the values for each cell (#379).
- The table of the example "Column widths" is not transposed anymore. The quick start
  describes that the index of a pandas data frame is not displayed (#405).
- The API reference and `model_json_schema()` have the default values of each component,
  such as the single borders of `RTFBody`. Before, they had the values of the base class,
  such as no borders (#403).

### Maintenance

- Compare the complete output with r2rtf in the tests, except for the differences in
  `tests/known_differences.py`. Record the version of r2rtf and check it every
  week (#255).
- Rewrite `AGENTS.md`, and test that its paths and commands exist. Use only ruff to sort
  imports (#252).
- Remove unused code, and check it with vulture. Run the examples in docstrings as
  tests (#253).
- Compare border styles, hyphenation, and cell widths in the tests with r2rtf
  output, which were ignored before (#250).
- Run the code of all documentation articles as tests, run the tests that need
  LibreOffice on pull requests, and check the code format (#251).
- Add the `all` extra, which installs all optional dependencies (#251).
- Add the license of the fonts to the files on PyPI. The license of the package is
  `MIT AND OFL-1.1`, because the package contains fonts with the SIL Open Font License.
- Require narwhals 1.23.0 or later (#227) and Pillow 9.1.0 or later (#229).
- Add templates for issues and pull requests (#251).
- Compare the output with the development version of r2rtf. The manifest
  of the R snapshots has the repository and commit of r2rtf (#325, #326).
- Edit the table of LaTeX symbols by hand, and compare it with the table of r2rtf in the
  tests. Remove `scripts/update_unicode_latex.py` (#254, #312).
- The version is a development version between releases (#327).
- Check the bodies of functions without type annotations with mypy (#251).
- Require Pydantic 2.1 or later, and test the oldest supported versions of the
  dependencies (#328).
- The files on PyPI include the license (#328).
- Build the documentation on pull requests (#328).
- `scripts/verify_ascii.py` fails if a file has other characters, and runs on pull
  requests (#353).
- All tests that need an optional package fail in CI if it is not installed (#381).
- The comparison with r2rtf includes the spaces at the start and end of lines (#380).
- Check with mypy that the type annotations accept the documented forms of values.

## rtflite 2.6.0

### Converters

- Verify compatibility with the current release version of LibreOffice (26.8.0.3).
  Isolate conversion profiles, add a configurable process timeout
  (120 seconds by default), and preserve existing output files when
  conversion fails (#214).
- Support LibreOffice's `extension:filter[:options]` syntax with correct output
  filenames. Fix `write_html()` dropping embedded images saved as sibling files
  by LibreOffice, and retain companion resources during conversion (#214).
- Fix relative executable paths, prefer the Windows console launcher during
  discovery, and remove the undeclared `packaging` dependency from
  version checks (#214).

### Maintenance

- Replace `hatchling` with `uv_build` as the build backend and declare the MIT
  license using the PEP 639 `license` field to eliminate the `uv build`
  warning (#215).
- Update GitHub Actions workflows to `actions/setup-python@v7` and refresh
  the disabled Codecov step to `codecov/codecov-action@v7` (#217).

## rtflite 2.5.4

### Bug fixes

- Normalize `rtf_body` sequences at the document boundary and fix mypy
  type narrowing for multi-section `rtf_body` handling (#202).
  `RTFDocument.rtf_body` is now typed as `RTFBody | list[RTFBody] | None`,
  with a field validator that converts non-list `Sequence[RTFBody]` inputs
  to `list[RTFBody]`. Single-section documents now reject multi-body
  containers with a clear error instead of failing with attribute access
  errors downstream.

### Dependencies

- Remove pandas and pyarrow from development dependencies (#194).

### Maintenance

- Add a script to automate sorting dependencies in `pyproject.toml` and
  re-sort pyproject dependencies using the script (#193).

## rtflite 2.5.3

### Documentation

- Update mkdocstrings settings to render Pydantic field metadata
  via `griffe-pydantic` in API reference docs (#189).
- Declare `RTFDocument._table_space` as a Pydantic private attribute to
  prevent mkdocstrings render errors in static mode (#189).
- Add Code Wiki link as README badge and site navigation link.
  This is a useful resource that helps developers and AI agents
  understand the codebase fast (#191).

## rtflite 2.5.2

### Documentation

- Migrated documentation site to use Zensical (#184, #185).

## rtflite 2.5.1

### Testing

- Migrated the RTF snapshot tests implementation to a proper solution
  `pytest-r-snapshot` to reduce boilerplate code and improve maintainability.
  The legacy fixture generation workflow is removed and the snapshots are
  stored under the standard location `tests/__r_snapshots__/` (#181).

## rtflite 2.5.0

### New features

- Added `RTFDocument.write_html` and `RTFDocument.write_pdf` for exporting RTF
  documents to HTML and PDF via LibreOffice, matching the `write_docx`
  conversion workflow (#176).

### Testing

- Added parameterized tests covering DOCX, HTML, and PDF exports, with a
  new `pdf` extra (`pypdf`) for PDF text extraction.
  Improved LibreOffice availability checks to skip integration tests
  when conversion is not working (#176).

## rtflite 2.4.0

### Breaking changes

- Removed the `executable_path` argument from `RTFDocument.write_docx`; pass
  `converter=LibreOfficeConverter(executable_path=...)` instead (#172).

### Improvements

- `RTFDocument.write_docx` now accepts a `converter=` instance to configure
  LibreOffice invocation (including custom executable paths) and to enable
  reusing a converter across multiple conversions (#172).

### Converters

- `LibreOfficeConverter(executable_path=...)` now accepts `Path` objects
  and resolves executable names via `PATH` when given
  (for example, `"soffice"`) (#172).

## rtflite 2.3.1

### Improvements

- Added `executable_path` parameter to `write_docx()` method (#170).
- Added `/tmp/soffice` and `/tmp/libreoffice` paths for Linux (#170).

## rtflite 2.3.0

### New features

- Added `concatenate_docx` function to merge DOCX outputs without manual
  field refreshes, preserving per-section orientation (#160).

### Testing

- Added DOCX concatenation coverage and centralized optional dependency
  skip markers for `python-docx` and LibreOffice to keep tests gated
  appropriately (#160).

### Documentation

- Updated the assembly article to use `concatenate_docx` in code examples and
  added a reference page for assemble function to the documentation site (#160).

## rtflite 2.2.0

### New features

- Added `RTFDocument.write_docx` to export tables as DOCX via LibreOffice,
  with `str`/`Path` input support and automatic parent directory creation (#156).
- Improved `write_rtf` to accept `Path` inputs and create missing output
  directories (#156).

### Documentation

- Expanded DOCX assembly guidance with toggle field caveats and `python-docx`
  concatenation examples (#157).
- Documented installing the `docx` extra in the README and assemble article,
  including `uv sync --extra docx` for developers (#155).

## rtflite 2.1.1

### Bug fixes

- Reduced packaging files size by excluding unnecessary files and directories (#152).
- Fixed an issue when paginating tables with `page_by` and `subline_by` (#152).

## rtflite 2.1.0

### New features

- Added `assemble_rtf` and `assemble_docx` functions for RTF and DOCX assembly (#142).

### Bug fixes

- Fixed an issue where `RTFPage` orientation was not correctly respected during assembly in certain edge cases (#141).

## rtflite 2.0.0

### Breaking changes

- Removed legacy pagination/encoding APIs, including `ContentDistributor`,
  `PageDict`/`AdvancedPaginationService`, and the `SinglePageStrategy`/
  `PaginatedStrategy` classes; dropped backwards-compatibility helpers
  such as `text_convert` and `get_color_index` (#138).

### Refactors

- Introduced a unified rendering pipeline (`UnifiedRTFEncoder`) with a strategy
  registry, page feature processor, and renderer that handle pagination,
  borders, and page headers consistently, including combined `page_by` and
  `subline_by` grouping (#138).
- Simplified public exports by re-exporting `RTFEncodingEngine`,
  `TableAttributes`, `RTFSubline`, and `get_string_width` from the top-level
  package while reorganizing core config/constants imports (#138).

### Testing and documentation

- Added regression tests for combined grouping and `page_by` column alignment,
  and removed obsolete advanced pagination tests; cleaned up RTF doc fixtures
  and trimmed pagination reference docs to match the new architecture (#138).

## rtflite 1.2.0

### Bug fixes

- Fixed `page_by` pagination when using `RTFPage(orientation="landscape")`,
  covering single- and multi-page tables and aligning documentation examples
  (#128, #131, #134).

### Maintenance

- Added GitHub Actions workflow to run `ruff check` for code linting,
  updated GitHub Actions workflows to use `actions/checkout@v6`,
  and updated badges in `README.md` (#133).

## rtflite 1.1.1

### New features

- Enhanced group-by divider filtering functionality to support the
  `-----` syntax (#118).

### Bug fixes

- Fixed text conversion issue for greater than or equal (>=) and less than or
  equal (<=) symbols (#119).

## rtflite 1.1.0

### Python version support

- Added Python 3.14 support by conditionally requiring pyarrow >= 22.0.0
  under Python 3.14 (#114).

### Linting and typing

- Added ruff linter configuration to `pyproject.toml` with popular rule sets
  and fixed all linting issues (#115).
- Refactored type annotations to use built-in generics and abstract base classes
  following modern typing best practices (#107).

### Documentation

- Added pharmaverse badge to the README (#108).
- Added `AGENTS.md` with guidelines for AI coding agents (#109).

### Maintenance

- Updated GitHub Actions workflows to use the latest `checkout` and
  `setup-python` versions (#114).
- Refactored the logo generation script to use ImageMagick, removing the
  R and hexSticker dependency (#111).

## rtflite 1.0.2

### Typing

- Adopted modern typing best practices: use `|` unions instead of
  `Union`/`Optional`, and built-in generics instead of `typing` aliases (#95).
- Resolved all mypy issues; type checks now pass cleanly (#97, #99, #101).
- Added a mypy GitHub Actions workflow for continuous type checking (#100).

### Testing

- Added a developer script to compare current RTF outputs with snapshots
  generated from documentation site articles (#102).

### Documentation

- Updated `CLAUDE.md` to replace outdated `.qmd`-based rendering instructions
  with the markdown-exec approach (#93).

## rtflite 1.0.1

### Bug fixes

- Fixed hard-coded font in pagination calculations to properly use
  user-selected fonts (#91).

### Dependencies

- Lowered minimum Pillow version to 8.0.0 with automatic font size type
  coercion to `int` for Pillow < 10.0.0 compatibility (#89).

### Documentation

- Improved readability and technical accuracy of documentation (#85, #86, #87).

## rtflite 1.0.0

This major release marks rtflite as production-ready for table, listing,
and figure generation in RTF format.
It introduces advanced pagination features, enhanced group handling,
complete color support, and significant architectural improvements
for better maintainability and performance.

### New features

- **Advanced pagination features**
    - Added the `subline_by` parameter for creating paragraph headers before each page group.
    - Enhanced `group_by` functionality with hierarchical value suppression within groups.
    - Implemented page context restoration for multi-page tables with `group_by`.

- **Enhanced color system**
    - Complete 657-color support with full r2rtf R package compatibility.

- **Text conversion improvements**
    - Text conversion (LaTeX to Unicode) enabled by default for all components.
    - Better handling of special characters and symbols.
    - Enhanced validation for text conversion operations.

- **Table formatting**
    - Added the `as_table` parameter for `RTFFootnote` and `RTFSource` components.
    - Auto-inheritance of `col_rel_width` from `rtf_body` to `rtf_column_header`.
    - Improved handling of table borders and footnote placement.

### Architecture improvements

- **Service-oriented architecture**
    - Introduced dedicated service layer for complex operations.
    - Implemented strategy pattern for encoding (`SinglePageStrategy`, `PaginatedStrategy`).
    - Created `RTFEncodingEngine` for strategy orchestration.

- **Code organization**
    - Consolidated constants and eliminated magic numbers throughout the codebase.
    - Method decomposition and improved input validation.
    - Cleaner public interfaces with thorough error handling.

### Dependency changes

- Removed numpy and pandas as hard dependencies.
- Moved pyarrow to development dependencies.
- Now uses narwhals for DataFrame abstraction.
- Prefer polars as the primary DataFrame interface.

### Documentation

- Added vignette-style articles to document the new features.
- Reorganized API reference for better user experience.
- Renamed documentation files to use hyphens consistently.
- Updated all examples to use modern best practices.
- Fixed Polars `DataOrientationWarning` in documentation examples.

### Testing

- Added single-page RTF tests with fixtures generated by r2rtf.
- Added extensive multi-page tests for the `as_table` feature.

## rtflite 0.1.3

### Documentation

- Add contributing guidelines to make it easy for onboarding new developers
  to the recommended development workflow (#25).
- Update `README.md` to add hyperlink to the R package r2rtf (#24).

### Maintenance

- Remove the strict version requirement for the development dependency
  mkdocs-autorefs (#21).

## rtflite 0.1.2

### Maintenance

- Manage project with uv (#19).
- Update the logo image generation workflow to use web fonts (#18).

## rtflite 0.1.1

### Documentation

- Use absolute URL to replace relative path for logo image in `README.md`,
  for proper rendering on PyPI (#16).

## rtflite 0.1.0

### New features

- Introduced core RTF document components, such as `RTFDocument`, `RTFPage`,
  `RTFTitle`, `RTFColumnHeader`, and `RTFBody`. These classes establish the
  foundation for composing structured RTF documents with a text encoding
  pipeline. Use Pydantic for data validation.
- Implemented string width calculation using Pillow with metric-compatible fonts.
  This will be incorporated in the pagination and layout algorithms in
  future releases.
- Implemented a LibreOffice-based document converter for RTF to PDF conversion
  with automatic LibreOffice detection mechanisms under Linux, macOS, and Windows.

### Documentation

- Added an article on creating baseline characteristics tables.
- Integrated code coverage reports via pytest-cov into the documentation site.
