"""Producer filter of the pipeline: finds PDFs in the input folder, or reads them from a find
list (extract --from-csv, 010)."""

from spdf.discovery.cloud import is_cloud_only
from spdf.discovery.listing import (
    ListFormatError,
    ListRow,
    ListTable,
    read_list,
    stat_listed,
    table_from_rows,
)
from spdf.discovery.scanner import discover

__all__ = [
    "ListFormatError",
    "ListRow",
    "ListTable",
    "discover",
    "is_cloud_only",
    "read_list",
    "stat_listed",
    "table_from_rows",
]
