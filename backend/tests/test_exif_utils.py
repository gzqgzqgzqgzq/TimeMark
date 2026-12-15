from datetime import datetime

from app.core.utils.exif import _dms_to_deg, _parse_exif_datetime, _rational_to_float, extract_exif_info


def test_parse_exif_datetime_supports_standard_formats():
    assert _parse_exif_datetime("2004:01:02 03:04:05") == datetime(2004, 1, 2, 3, 4, 5)
    assert _parse_exif_datetime("2004-01-02 03:04:05") == datetime(2004, 1, 2, 3, 4, 5)
    assert _parse_exif_datetime("bad value") is None


def test_rational_and_dms_helpers_convert_values_correctly():
    assert _rational_to_float((3, 2)) == 1.5
    lat = _dms_to_deg(((30, 1), (15, 1), (0, 1)), "N")
    lon = _dms_to_deg(((120, 1), (30, 1), (0, 1)), "W")
    assert lat == 30.25
    assert lon == -120.5


def test_extract_exif_info_fails_open_for_invalid_bytes():
    info = extract_exif_info(b"not-an-image")
    assert info.captured_at is None
    assert info.gps_latlon is None
    assert info.camera_model is None
    assert info.raw == {}
