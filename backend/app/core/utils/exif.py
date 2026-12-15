# app/core/utils/exif.py
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional, Tuple, Dict, Any

from PIL import Image, ExifTags
import io


@dataclass
class ExifInfo:
    captured_at: Optional[datetime] = None
    gps_latlon: Optional[Tuple[float, float]] = None
    camera_model: Optional[str] = None
    raw: Dict[str, Any] = None


def _parse_exif_datetime(s: str) -> Optional[datetime]:
    """
    English: EXIF datetime often looks like '2004:01:02 03:04:05'.
    Return naive datetime (local/unknown tz) for storage.
    """
    s = (s or "").strip()
    if not s:
        return None
    for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s, fmt)
        except Exception:
            pass
    return None


def _rational_to_float(x) -> Optional[float]:
    try:
        # PIL may give IFDRational
        return float(x)
    except Exception:
        try:
            # tuple like (num, den)
            return float(x[0]) / float(x[1])
        except Exception:
            return None


def _dms_to_deg(dms, ref: str) -> Optional[float]:
    """
    English: Convert degree/minute/second rationals into decimal degree.
    """
    if not dms or len(dms) < 3:
        return None
    d = _rational_to_float(dms[0])
    m = _rational_to_float(dms[1])
    s = _rational_to_float(dms[2])
    if d is None or m is None or s is None:
        return None
    deg = d + (m / 60.0) + (s / 3600.0)
    ref = (ref or "").upper().strip()
    if ref in ("S", "W"):
        deg = -deg
    return deg


def extract_exif_info(raw_bytes: bytes) -> ExifInfo:
    """
    English:
    Best-effort EXIF extraction. Never raises for malformed images.
    """
    info = ExifInfo(captured_at=None, gps_latlon=None, camera_model=None, raw={})

    try:
        img = Image.open(io.BytesIO(raw_bytes))
        exif = img.getexif()
        if not exif:
            return info

        # Build tag-name mapping
        tag_map = {}
        for k, v in exif.items():
            name = ExifTags.TAGS.get(k, str(k))
            tag_map[name] = v

        # Datetime
        dt = None
        for key in ("DateTimeOriginal", "DateTimeDigitized", "DateTime"):
            if key in tag_map:
                dt = _parse_exif_datetime(str(tag_map.get(key)))
                if dt is not None:
                    break
        info.captured_at = dt

        # Camera model
        model = tag_map.get("Model")
        if model:
            info.camera_model = str(model).strip()

        # GPS
        gps_ifd = tag_map.get("GPSInfo")
        if gps_ifd and isinstance(gps_ifd, dict):
            gps_map = {}
            for gk, gv in gps_ifd.items():
                gname = ExifTags.GPSTAGS.get(gk, str(gk))
                gps_map[gname] = gv

            lat = _dms_to_deg(gps_map.get("GPSLatitude"), str(gps_map.get("GPSLatitudeRef", "")))
            lon = _dms_to_deg(gps_map.get("GPSLongitude"), str(gps_map.get("GPSLongitudeRef", "")))
            if lat is not None and lon is not None:
                info.gps_latlon = (lat, lon)

        # Raw dump (optional)
        info.raw = {
            "captured_at": info.captured_at.isoformat() if info.captured_at else None,
            "gps_latlon": list(info.gps_latlon) if info.gps_latlon else None,
            "camera_model": info.camera_model,
        }
        return info

    except Exception:
        # English: fail open. Do not break ingest.
        return info
