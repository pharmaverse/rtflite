"""RTF Figure encoding service.

This module provides services for encoding images into RTF format.
"""

from ..core.constants import RTFMeasurements
from ..figure import rtf_read_figure
from ..input import RTFFigure

_FORMATS = {"png": "\\pngblip", "jpeg": "\\jpegblip", "emf": "\\emfblip"}
_ALIGNMENTS = {"left": "\\ql", "center": "\\qc", "right": "\\qr"}


class RTFFigureService:
    """Service for encoding figures/images in RTF format."""

    @staticmethod
    def encode_figures(rtf_figure: RTFFigure) -> list[str]:
        """Encode each figure as a paragraph with a picture.

        Args:
            rtf_figure: RTFFigure object containing image file paths and settings

        Returns:
            RTF string of each figure
        """
        paragraph = (
            "\\pard\\hyphpar\\sb180\\sa180\\fi0\\li0\\ri0"
            f"{_ALIGNMENTS[rtf_figure.fig_align]}"
        )
        figures = []
        for i, (data, figure_format) in enumerate(
            zip(*rtf_read_figure(rtf_figure.figures), strict=True)
        ):
            width, height = (
                # The last width and height is used for all figures after it
                RTFMeasurements.inch_to_twip(values[min(i, len(values) - 1)])
                for values in (rtf_figure.fig_width, rtf_figure.fig_height)
            )
            # r2rtf writes the picture before the paragraph, where some word processors
            # do not use the alignment of the paragraph
            figures.append(
                f"{{{paragraph}{{\\pict{_FORMATS[figure_format]}"
                f"\\picwgoal{width}\\pichgoal{height} {data.hex()}}}\\par}}"
            )
        return figures
