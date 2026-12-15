from app.api.v1.id_utils import (
    _augment_asset_fields,
    _augment_chunk_fields,
    _augment_doc_fields,
    _id_raw_and_canon,
)


def test_id_raw_and_canon_handles_none_and_blank():
    assert _id_raw_and_canon("team_alpha", None) == (None, None)
    assert _id_raw_and_canon("team_alpha", "   ") == (None, None)


def test_id_raw_and_canon_from_raw_value():
    raw, cid = _id_raw_and_canon("team_alpha", "doc_1")
    assert raw == "doc_1"
    assert cid == "team_alpha::doc_1"


def test_id_raw_and_canon_from_canonical_value():
    raw, cid = _id_raw_and_canon("team_alpha", "team_alpha::doc_1")
    assert raw == "doc_1"
    assert cid == "team_alpha::doc_1"


def test_augment_doc_fields_adds_canonical_field_and_normalizes_raw():
    obj = {"document_id": "team_alpha::doc_1"}
    _augment_doc_fields("team_alpha", obj)
    assert obj["document_id"] == "doc_1"
    assert obj["document_id_canon"] == "team_alpha::doc_1"


def test_augment_asset_fields_adds_canonical_field_and_normalizes_raw():
    obj = {"asset_id": "asset_1"}
    _augment_asset_fields("team_alpha", obj)
    assert obj["asset_id"] == "asset_1"
    assert obj["asset_id_canon"] == "team_alpha::asset_1"


def test_augment_chunk_fields_keeps_chunk_id_and_adds_raw_and_canon():
    obj = {"chunk_id": "team_alpha::chunk_1", "document_id": "doc_1"}
    _augment_chunk_fields("team_alpha", obj)
    assert obj["chunk_id"] == "team_alpha::chunk_1"
    assert obj["chunk_id_canon"] == "team_alpha::chunk_1"
    assert obj["chunk_id_raw"] == "chunk_1"
    assert obj["document_id"] == "doc_1"
    assert obj["document_id_canon"] == "team_alpha::doc_1"
