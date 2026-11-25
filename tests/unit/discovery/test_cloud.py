import pytest

from spdf.discovery import is_cloud_only


@pytest.mark.parametrize(
    "attrs, expected",
    [
        (0x00400000, True),   # FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS (Files On-Demand)
        (0x00040000, True),   # FILE_ATTRIBUTE_RECALL_ON_OPEN
        (0x00001000, True),   # FILE_ATTRIBUTE_OFFLINE
        (0x00400000 | 0x20, True),
        (0x20, False),        # FILE_ATTRIBUTE_ARCHIVE, a normal local file
        (0x0, False),
    ],
)
def test_cloud_only_attributes(attrs: int, expected: bool):
    assert is_cloud_only(attrs) is expected
