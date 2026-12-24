# Pagination

Metadata-driven pagination utilities and strategies used by the unified encoder.

## RTFPagination

Page dimensions and the number of lines on each page.

::: rtflite.pagination.RTFPagination

## PageBreakCalculator

Estimates the number of lines of each row, and assigns rows to pages like r2rtf.

::: rtflite.pagination.PageBreakCalculator

## PageSpace

::: rtflite.pagination.PageSpace

## PagePosition

::: rtflite.pagination.PagePosition

## Pagination contexts and registry

::: rtflite.pagination.PaginationContext

::: rtflite.pagination.PageContext

::: rtflite.pagination.StrategyRegistry

::: rtflite.pagination.PaginationStrategy

## Built-in strategies

::: rtflite.pagination.strategies.defaults.DefaultPaginationStrategy

::: rtflite.pagination.strategies.grouping.PageByStrategy

::: rtflite.pagination.strategies.grouping.SublineStrategy

## Page feature processing

::: rtflite.pagination.processor.PageFeatureProcessor
