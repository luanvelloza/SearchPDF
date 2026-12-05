"""Consumer filter of the pipeline: writes the new PDFs."""

from spdf.export.naming import sanitize_term
from spdf.export.writer import Exporter

__all__ = ["Exporter", "sanitize_term"]
