# Text & formatting

Base attribute models and utilities for styling text and table cells.

## Rich text

Format parts of a text value with inline markup.

::: rtflite.rich_text.rich_text

## Text attributes

Shared text styling options consumed by headers, footers, titles, and table cells.

::: rtflite.attributes.TextAttributes

## Cell attributes

Attributes of table cells layered on top of text styling, such as borders. They are used by column headers, footnotes, and sources.

::: rtflite.attributes.CellAttributes

## Table attributes

Attributes of the table body layered on top of the cell attributes (column widths, and the borders of the first and last row of each page).

::: rtflite.attributes.TableAttributes

## Broadcast value

Utility for broadcasting scalar or vector values across table dimensions.

::: rtflite.attributes.BroadcastValue

## Text content

Low-level text container used inside custom rows and cells.

::: rtflite.row.TextContent
