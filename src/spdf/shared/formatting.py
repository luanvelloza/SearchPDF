"""Number and size formatting in Brazilian Portuguese (shared by report and cli)."""

from __future__ import annotations


def format_int(n: int) -> str:
    """Brazilian thousands separator: 10482 -> '10.482'."""
    return f"{n:,}".replace(",", ".")


def format_bytes(n: int) -> str:
    """Human size with a decimal comma: 2.3 GB -> '2,3 GB'."""
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            text = f"{size:.0f}" if unit == "B" else f"{size:.1f}"
            return f"{text.replace('.', ',')} {unit}"
        size /= 1024
    raise AssertionError("unreachable")


def format_duration(seconds: float) -> str:
    """Approximate duration: 'menos de 1 min', 'cerca de 25 min', 'cerca de 3 h 10 min'."""
    if seconds < 60:
        return "menos de 1 min"
    minutes = round(seconds / 60)
    hours, rest = divmod(minutes, 60)
    if not hours:
        return f"cerca de {rest} min"
    return f"cerca de {hours} h" + (f" {rest} min" if rest else "")
