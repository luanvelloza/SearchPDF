"""Consumer filter of the pipeline: console output and the relatorio.csv."""

from spdf.report.console import ConsoleUI, RunAccumulator, format_bytes, format_int

__all__ = ["ConsoleUI", "RunAccumulator", "format_bytes", "format_int"]
