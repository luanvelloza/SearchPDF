"""What older versions left readable on disk, taken care of at the start of the two interfaces
(014, research R7, FR-012)."""

from __future__ import annotations

from spdf.extraction import default_cache_dir, delete_legacy_text
from spdf.shared import places, protect_old_file


def clean_legacy_data() -> int:
    """Protect the old history of the window and delete the old OCR text of this installation.

    Returns how many pages of text were deleted now, to be told once to the person. What is in
    use is tried again at the next start.
    """
    folder = places.window_dir()
    protect_old_file(folder / places.OLD_HISTORY_NAME, folder / places.HISTORY_NAME)
    return delete_legacy_text(default_cache_dir())


__all__ = ["clean_legacy_data"]
