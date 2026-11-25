"""Producer filter of the pipeline: finds PDFs in the input folder."""

from spdf.discovery.cloud import is_cloud_only
from spdf.discovery.scanner import discover

__all__ = ["discover", "is_cloud_only"]
