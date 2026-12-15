"""Consumer filter of the pipeline: run aggregation, the relatorio.csv and the find list.

The terminal (console, fill_console, console_listener) is imported from its own modules, by the
CLI only: the pipelines import this package without importing the terminal (012 R4, R12).
"""

from spdf.report.accumulator import RunAccumulator
from spdf.report.csv_report import REPORT_NAME, write_csv
from spdf.report.find_csv import FIND_COLUMNS, find_rows, write_find_csv
from spdf.shared.formatting import format_bytes, format_int

__all__ = [
    "FIND_COLUMNS",
    "REPORT_NAME",
    "RunAccumulator",
    "find_rows",
    "format_bytes",
    "format_int",
    "write_csv",
    "write_find_csv",
]
