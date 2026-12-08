"""format_duration (011 research R6)."""

from spdf.shared import format_duration


def test_under_a_minute():
    assert format_duration(0) == "menos de 1 min"
    assert format_duration(59) == "menos de 1 min"


def test_minutes_are_rounded():
    assert format_duration(25 * 60) == "cerca de 25 min"
    assert format_duration(25 * 60 + 31) == "cerca de 26 min"
    assert format_duration(60) == "cerca de 1 min"


def test_hours_and_minutes():
    assert format_duration(3 * 3600 + 10 * 60) == "cerca de 3 h 10 min"
    assert format_duration(2 * 3600) == "cerca de 2 h"
    assert format_duration(2 * 3600 + 20) == "cerca de 2 h"
    assert format_duration(59 * 60 + 50) == "cerca de 1 h"
