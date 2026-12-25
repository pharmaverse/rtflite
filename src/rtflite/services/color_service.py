"""Color management service for RTF documents.

This service provides comprehensive color validation, lookup, and RTF generation
capabilities using the full 657-color table from r2rtf.
"""

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

import polars as pl

from rtflite.dictionary.color_table import (
    name_to_rgb,
    name_to_rtf,
    name_to_type,
)
from rtflite.rich_text import find_rich_text_colors
from rtflite.rtf.syntax import has_control_word

# Colors of the document being encoded, with their indices in its color table. Documents
# can be encoded in several threads at the same time, and each has its own value.
_document_colors: ContextVar[Mapping[str, int] | None] = ContextVar(
    "document_colors", default=None
)
# Control words with a number that refers to the color table
_COLOR_WORDS = r"(?:cf|cb|chcbpat|chcfpat|highlight)0*[1-9]"


class ColorValidationError(ValueError):
    """Raised when a color validation fails."""

    pass


class ColorService:
    """Service for color validation, lookup, and RTF generation operations."""

    def __init__(self) -> None:
        """Initialize the color service with the comprehensive color table."""
        self._name_to_type = name_to_type
        self._name_to_rgb = name_to_rgb
        self._name_to_rtf = name_to_rtf

    def validate_color(self, color: str) -> bool:
        """Validate if a color name exists in the color table.

        Args:
            color: Color name to validate

        Returns:
            True if color exists, False otherwise
        """
        return color in self._name_to_type

    def get_color_index(self, color: str) -> int:
        """Get the RTF color table index for a color name.

        Args:
            color: Color name to look up

        Returns:
            Color index (1-based) for RTF color table

        Raises:
            ColorValidationError: If color name is invalid
        """
        if not self.validate_color(color):
            suggestions = self.get_color_suggestions(color)
            suggestion_text = (
                f" Did you mean: {', '.join(suggestions[:3])}?" if suggestions else ""
            )
            raise ColorValidationError(
                "Invalid color name "
                f"'{color}'. Must be one of 657 supported colors.{suggestion_text}"
            )

        return self._name_to_type[color]

    def get_color_rgb(self, color: str) -> tuple[int, int, int]:
        """Get RGB values for a color name.

        Args:
            color: Color name to look up

        Returns:
            RGB tuple (red, green, blue) with values 0-255

        Raises:
            ColorValidationError: If color name is invalid
        """
        if not self.validate_color(color):
            raise ColorValidationError(f"Invalid color name '{color}'")

        return self._name_to_rgb[color]

    def get_color_rtf_code(self, color: str) -> str:
        """Get RTF color definition code for a color name.

        Args:
            color: Color name to look up

        Returns:
            RTF color definition (e.g., "\\red255\\green0\\blue0;")

        Raises:
            ColorValidationError: If color name is invalid
        """
        if not self.validate_color(color):
            raise ColorValidationError(f"Invalid color name '{color}'")

        return self._name_to_rtf[color]

    def get_color_suggestions(
        self, partial_color: str, max_suggestions: int = 5
    ) -> Sequence[str]:
        """Get color name suggestions for partial matches.

        Args:
            partial_color: Partial or misspelled color name
            max_suggestions: Maximum number of suggestions to return

        Returns:
            List of suggested color names
        """
        partial_lower = partial_color.lower()

        # Exact match first
        if partial_lower in self._name_to_type:
            return [partial_lower]

        # Find colors that contain the partial string
        suggestions = []
        for color_name in self._name_to_type:
            if partial_lower in color_name.lower():
                suggestions.append(color_name)
                if len(suggestions) >= max_suggestions:
                    break

        # If no substring matches, find colors that start with same letter
        if not suggestions:
            first_char = partial_lower[0] if partial_lower else ""
            for color_name in self._name_to_type:
                if color_name.lower().startswith(first_char):
                    suggestions.append(color_name)
                    if len(suggestions) >= max_suggestions:
                        break

        return suggestions

    def validate_color_list(self, colors: str | Sequence[str]) -> Sequence[str]:
        """Validate a list of colors, converting single color to list.

        Args:
            colors: Single color name or list/tuple of color names

        Returns:
            Validated list of color names

        Raises:
            ColorValidationError: If any color name is invalid
        """
        if isinstance(colors, str):
            colors = [colors]
        elif isinstance(colors, tuple):
            colors = list(colors)
        elif not isinstance(colors, list):
            raise ColorValidationError(
                f"Colors must be string, list, or tuple, got {type(colors)}"
            )

        validated_colors = []
        for i, color in enumerate(colors):
            if not isinstance(color, str):
                raise ColorValidationError(
                    f"Color at index {i} must be string, got {type(color)}"
                )

            if not self.validate_color(color):
                suggestions = self.get_color_suggestions(color)
                suggestion_text = (
                    f" Did you mean: {', '.join(suggestions[:3])}?"
                    if suggestions
                    else ""
                )
                raise ColorValidationError(
                    f"Invalid color name '{color}' at index {i}.{suggestion_text}"
                )

            validated_colors.append(color)

        return validated_colors

    def needs_color_table(self, used_colors: Sequence[str] | None = None) -> bool:
        """Check if a color table is needed based on used colors.

        Args:
            used_colors: List of color names used in document

        Returns:
            True if color table is needed, False otherwise
        """
        return any(used_colors or [])

    def generate_rtf_color_table(self, used_colors: Sequence[str] | None = None) -> str:
        """Generate RTF color table definition for used colors.

        Args:
            used_colors: Color names used in the document.
                If None, includes all 657 colors.

        Returns:
            RTF color table definition string, or empty string if no color table needed
        """
        if used_colors is None:
            used_colors = list(self._name_to_type)
        elif not self.needs_color_table(used_colors):
            return ""

        colors = list(self._get_color_indices(used_colors))
        # The table with all colors is the one of r2rtf
        is_complete = len(colors) == self.get_color_count()
        start = "{\\colortbl\n;" if is_complete else "{\\colortbl;"

        # The first entry is empty. It is the default color with index 0.
        return "\n".join([start, *(self._name_to_rtf[name] for name in colors), "}"])

    def _get_color_indices(self, used_colors: Sequence[str]) -> dict[str, int]:
        """Get the index of each color in a table that only has the used colors."""
        colors = {color for color in used_colors if color}
        validated_colors = self.validate_color_list(list(colors))

        # Like in the table with all colors, colors are in the order of r2rtf
        validated_colors = sorted(validated_colors, key=self._name_to_type.__getitem__)
        return {color: index for index, color in enumerate(validated_colors, start=1)}

    def get_rtf_color_index(
        self, color: str, used_colors: Sequence[str] | None = None
    ) -> int:
        """Get the RTF color table index for a color in the context of
        a specific document

        Args:
            color: Color name to look up
            used_colors: Colors used in the document
                (determines table structure)

        Returns:
            Sequential color index in the RTF table (1-based for dense tables,
            original index for full tables), or 0, the default color, without a color

        Raises:
            ColorValidationError: If the color is not in the table
        """
        if not color:
            return 0

        # The colors of the document being encoded, or all colors
        indices = _document_colors.get()
        if used_colors is not None:
            indices = self._get_color_indices(used_colors)
        if indices is None:
            return self.get_color_index(color)
        if color not in indices:
            raise ColorValidationError(f"Color '{color}' is not in the color table")
        return indices[color]

    def get_all_color_names(self) -> Sequence[str]:
        """Get list of all available color names.

        Returns:
            Sorted list of all 657 color names
        """
        return sorted(self._name_to_type.keys())

    def get_color_count(self) -> int:
        """Get total number of available colors.

        Returns:
            Total count of available colors (657)
        """
        return len(self._name_to_type)

    def collect_document_colors(self, document) -> Sequence[str]:
        """Collect the colors that a document needs in its color table.

        Black is a color like all others. It is not the default color, which can be
        white on a dark background.

        Args:
            document: RTF document object

        Returns:
            List of unique color names used in the document. It has all colors if the
            page sets `use_color=True`, or if a text has a control word with the number
            of a color, such as `\\cf552`, which is its index in the table of all colors
        """
        all_colors = list(self._name_to_type)
        if document.rtf_page.use_color:
            return all_colors

        used_colors: set[str] = set()

        # Helper function to get the values of nested lists, where "" is no color
        def get_values(attr) -> set[str]:
            if isinstance(attr, (list, tuple)):
                return {value for item in attr for value in get_values(item)}
            return {attr or ""}

        # Helper function to extract colors from rich text in text content
        def extract_colors_from_text(text):
            if isinstance(text, str):
                if "\\" not in text:
                    return
                used_colors.update(find_rich_text_colors(text))
                if has_control_word(text, _COLOR_WORDS):
                    used_colors.update(all_colors)
            elif isinstance(text, pl.DataFrame):
                extract_colors_from_text(text.columns)
                for column in text.iter_columns():
                    if column.dtype in (pl.String, pl.Categorical, pl.Enum):
                        extract_colors_from_text(
                            column.cast(pl.String).unique().to_list()
                        )
            elif isinstance(text, (list, tuple)):
                for item in text:
                    extract_colors_from_text(item)

        # Bodies and headers can be nested in lists for the sections of a document
        def extract_colors_from_component(component):
            if isinstance(component, (list, tuple)):
                for item in component:
                    extract_colors_from_component(item)
            elif component is not None:
                # Footnotes and sources only have borders if they are a table
                has_borders = getattr(component, "as_table", True)
                for name in type(component).model_fields:
                    if "_color" in name and (
                        has_borders or not name.startswith("border_")
                    ):
                        used_colors.update(get_values(getattr(component, name)))
                # Text on a background is black if it has no color
                if get_values(getattr(component, "text_background_color", "")) - {
                    ""
                } and "" in get_values(component.text_color):
                    used_colors.add("black")
                extract_colors_from_text(getattr(component, "text", None))

        extract_colors_from_text(document.df)
        extract_colors_from_component(
            [
                document.rtf_page,
                document.rtf_page_header,
                document.rtf_page_footer,
                document.rtf_title,
                document.rtf_subline,
                document.rtf_column_header,
                document.rtf_body,
                document.rtf_footnote,
                document.rtf_source,
            ]
        )
        return list(used_colors - {""})

    @contextmanager
    def document_context(self, document) -> Iterator[None]:
        """Use the color table of a document for the indices of colors.

        Args:
            document: RTF document that is encoded in this context
        """
        colors = self._get_color_indices(self.collect_document_colors(document))
        token = _document_colors.set(colors)
        try:
            yield
        finally:
            _document_colors.reset(token)

    @property
    def document_colors(self) -> Sequence[str] | None:
        """Colors of the document being encoded, or None outside of encoding."""
        colors = _document_colors.get()
        return None if colors is None else list(colors)

    def get_color_info(self, color: str) -> Mapping[str, Any]:
        """Get comprehensive information about a color.

        Args:
            color: Color name to look up

        Returns:
            Dictionary with color information (name, index, rgb, rtf_code)

        Raises:
            ColorValidationError: If color name is invalid
        """
        if not self.validate_color(color):
            raise ColorValidationError(f"Invalid color name '{color}'")

        return {
            "name": color,
            "index": self._name_to_type[color],
            "rgb": self._name_to_rgb[color],
            "rtf_code": self._name_to_rtf[color],
        }


# Global color service instance
color_service = ColorService()


# Convenience functions for backward compatibility
def validate_color(color: str) -> bool:
    """Validate if a color name exists in the color table."""
    return color_service.validate_color(color)


def get_color_suggestions(
    partial_color: str, max_suggestions: int = 5
) -> Sequence[str]:
    """Get color name suggestions for partial matches."""
    return color_service.get_color_suggestions(partial_color, max_suggestions)
