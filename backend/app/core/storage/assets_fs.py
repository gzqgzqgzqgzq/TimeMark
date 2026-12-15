# app/core/storage/assets_fs.py
import os
import hashlib
from io import BytesIO
from typing import Tuple

from PIL import Image


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sanitize_image_bytes(*, raw_bytes: bytes) -> Tuple[bytes, str, str]:
    """
    Returns (clean_bytes, mime, sha256).
    - Strips EXIF by re-encoding.
    - Converts to JPEG to standardize storage and embedding input.
    """
    img = Image.open(BytesIO(raw_bytes))
    img = img.convert("RGB")

    out = BytesIO()
    img.save(out, format="JPEG", quality=90, optimize=True)
    clean_bytes = out.getvalue()

    h = _sha256(clean_bytes)
    mime = "image/jpeg"
    return clean_bytes, mime, h


def save_sanitized_image_bytes(*, clean_bytes: bytes, assets_dir: str, sha256: str) -> str:
    """
    Save sanitized image bytes into the local assets directory if the file
    does not already exist. Returns a storage-relative path like assets/<sha>.jpg.
    """
    ensure_dir(assets_dir)

    filename = f"{sha256}.jpg"
    abs_path = os.path.join(assets_dir, filename)

    if not os.path.exists(abs_path):
        with open(abs_path, "wb") as f:
            f.write(clean_bytes)

    return os.path.join("assets", filename).replace("\\", "/")


def sanitize_and_save_image(*, raw_bytes: bytes, assets_dir: str) -> Tuple[str, str, str]:
    """
    Backward-compatible wrapper.
    Returns (rel_path, mime, sha256).
    """
    clean_bytes, mime, sha256 = sanitize_image_bytes(raw_bytes=raw_bytes)
    rel_path = save_sanitized_image_bytes(
        clean_bytes=clean_bytes,
        assets_dir=assets_dir,
        sha256=sha256,
    )
    return rel_path, mime, sha256
