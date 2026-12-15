from __future__ import annotations

from app.core.config import settings


class UploadTooLargeError(ValueError):
    pass


def upload_max_bytes() -> int:
    return max(1, int(getattr(settings, "upload_max_bytes", 1 * 1024 * 1024) or 0))


def format_bytes(size: int) -> str:
    n = float(max(0, int(size or 0)))
    units = ["B", "KB", "MB", "GB"]
    idx = 0
    while n >= 1024 and idx < len(units) - 1:
        n /= 1024
        idx += 1
    if idx == 0:
        return f"{int(n)} {units[idx]}"
    return f"{n:.1f} {units[idx]}".replace(".0 ", " ")


def assert_upload_size(raw: bytes, *, label: str = "File") -> None:
    max_bytes = upload_max_bytes()
    actual = len(raw or b"")
    if actual > max_bytes:
        raise UploadTooLargeError(
            f"{label} is too large ({format_bytes(actual)}). "
            f"Maximum upload size is {format_bytes(max_bytes)}."
        )
