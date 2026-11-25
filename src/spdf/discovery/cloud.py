"""OneDrive "Files On-Demand" detection from file attributes (research R5).

Reading the attributes from a directory listing does not trigger a download.
"""

from __future__ import annotations

FILE_ATTRIBUTE_OFFLINE = 0x00001000
FILE_ATTRIBUTE_RECALL_ON_OPEN = 0x00040000
FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS = 0x00400000

_CLOUD_MASK = (
    FILE_ATTRIBUTE_OFFLINE | FILE_ATTRIBUTE_RECALL_ON_OPEN | FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS
)


def is_cloud_only(attributes: int) -> bool:
    """True if the file content is not on the local disk (cloud-only placeholder)."""
    return bool(attributes & _CLOUD_MASK)
