"""Record the golden reference (run once, with the 0.9.0 code): uv run python -m tests.golden.record

Runs tests/golden under pytest (same isolated cache and configuration as the tests) with
SPDF_GOLDEN_RECORD=1, which writes tests/golden/expected/<case>/*.txt instead of comparing.
"""

from __future__ import annotations

import os
import sys

import pytest

if __name__ == "__main__":
    os.environ["SPDF_GOLDEN_RECORD"] = "1"
    sys.exit(pytest.main(["tests/golden", "-q", "-p", "no:cacheprovider"]))
