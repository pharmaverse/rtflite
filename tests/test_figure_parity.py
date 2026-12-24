"""Documents with figures that must match the output of r2rtf."""

import rtflite as rtf

from .utils_snapshot import assert_parity


def write_figures(path, *names: str) -> list[str]:
    """Write files that have the name, but not the content, of an image."""
    for name in names:
        (path / name).write_bytes(bytes([0, 1, 254, 255]))
    return [str(path / name) for name in names]


def test_figures(r_snapshot, tmp_path):
    # ```{r, figures}
    # library(r2rtf)
    # files <- file.path(tempdir(), c("figure.png", "figure.emf"))
    # for (file in files) writeBin(as.raw(c(0, 1, 254, 255)), file)
    # files |>
    #   rtf_read_figure() |>
    #   rtf_page_footer("Page \\chpgn of \\totalpage") |>
    #   rtf_title("Title", "Page \\pagenumber of \\totalpage") |>
    #   rtf_subline("Subline") |>
    #   rtf_footnote(c("Footnote 1", "Footnote 2")) |>
    #   rtf_source("Source") |>
    #   rtf_figure(fig_width = c(6, 4.25), fig_height = 3.3) |>
    #   rtf_encode(doc_type = "figure") |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        rtf_figure=rtf.RTFFigure(
            figures=write_figures(tmp_path, "figure.png", "figure.emf"),
            fig_width=[6, 4.25],
            fig_height=3.3,
        ),
        rtf_page_footer=rtf.RTFPageFooter(text="Page \\chpgn of \\totalpage"),
        rtf_title=rtf.RTFTitle(text=["Title", "Page \\pagenumber of \\totalpage"]),
        rtf_subline=rtf.RTFSubline(text="Subline"),
        rtf_footnote=rtf.RTFFootnote(text=["Footnote 1", "Footnote 2"]),
        rtf_source=rtf.RTFSource(text="Source"),
    )
    assert_parity(r_snapshot, document, "figures")


def test_figures_landscape(r_snapshot, tmp_path):
    # ```{r, figures_landscape}
    # library(r2rtf)
    # files <- file.path(tempdir(), c("1.png", "2.png", "3.png"))
    # for (file in files) writeBin(as.raw(c(0, 1, 254, 255)), file)
    # files |>
    #   rtf_read_figure() |>
    #   rtf_page(orientation = "landscape") |>
    #   rtf_title("Title") |>
    #   rtf_footnote("Footnote") |>
    #   rtf_source("Source", text_justification = "l") |>
    #   rtf_figure() |>
    #   rtf_encode(
    #     doc_type = "figure",
    #     page_title = "first",
    #     page_footnote = "first",
    #     page_source = "all"
    #   ) |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    document = rtf.RTFDocument(
        rtf_figure=rtf.RTFFigure(
            figures=write_figures(tmp_path, "1.png", "2.png", "3.png")
        ),
        rtf_page=rtf.RTFPage(
            orientation="landscape",
            page_title="first",
            page_footnote="first",
            page_source="all",
        ),
        rtf_title=rtf.RTFTitle(text="Title"),
        rtf_footnote=rtf.RTFFootnote(text="Footnote"),
        rtf_source=rtf.RTFSource(text="Source", text_justification="l"),
    )
    assert_parity(r_snapshot, document, "figures_landscape")


def test_figure_alignment(r_snapshot, tmp_path):
    # ```{r, figure_alignment}
    # library(r2rtf)
    # files <- file.path(tempdir(), c("left.png", "center.jpg", "right.jpeg"))
    # for (file in files) writeBin(as.raw(c(0, 1, 254, 255)), file)
    # rtf_read_figure(files) |>
    #   rtf_figure(fig_align = "right", fig_width = 2, fig_height = c(1, 2, 3)) |>
    #   rtf_encode(doc_type = "figure") |>
    #   write_rtf(tempfile()) |>
    #   readLines() |>
    #   cat(sep = "\n")
    # ```
    names = ["left.png", "center.jpg", "right.jpeg"]
    document = rtf.RTFDocument(
        rtf_figure=rtf.RTFFigure(
            figures=write_figures(tmp_path, *names),
            fig_align="right",
            fig_width=2,
            fig_height=[1, 2, 3],
        ),
    )
    assert_parity(r_snapshot, document, "figure_alignment")
