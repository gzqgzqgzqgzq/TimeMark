import pytest

from app.core.utils.space import (
    DEFAULT_SPACE_ID,
    SEP,
    canon_id,
    is_default_space,
    normalize_space_id,
    split_canon_id,
)


def test_normalize_space_id_uses_default_for_empty_values():
    assert normalize_space_id(None) == DEFAULT_SPACE_ID
    assert normalize_space_id("") == DEFAULT_SPACE_ID
    assert normalize_space_id("   ") == DEFAULT_SPACE_ID


def test_is_default_space_detects_default_and_non_default():
    assert is_default_space(None) is True
    assert is_default_space("space_default") is True
    assert is_default_space("team_alpha") is False


def test_canon_id_keeps_raw_id_for_default_space():
    assert canon_id(DEFAULT_SPACE_ID, "doc_1") == "doc_1"


def test_canon_id_prefixes_non_default_space():
    assert canon_id("team_alpha", "doc_1") == f"team_alpha{SEP}doc_1"


def test_canon_id_does_not_double_prefix_same_space():
    cid = f"team_alpha{SEP}doc_1"
    assert canon_id("team_alpha", cid) == cid


def test_canon_id_keeps_other_space_canonical_id_unchanged():
    other = f"team_beta{SEP}doc_1"
    assert canon_id("team_alpha", other) == other


def test_canon_id_rejects_blank_raw_id():
    with pytest.raises(ValueError):
        canon_id("team_alpha", "   ")


def test_split_canon_id_parses_default_and_non_default_forms():
    assert split_canon_id("doc_1") == (DEFAULT_SPACE_ID, "doc_1")
    assert split_canon_id(f"team_alpha{SEP}doc_1") == ("team_alpha", "doc_1")


def test_split_canon_id_rejects_missing_raw_part():
    with pytest.raises(ValueError):
        split_canon_id(f"team_alpha{SEP}")
