# app/core/utils/space.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

# English: Keep this consistent with your DB migration default / settings.
DEFAULT_SPACE_ID = "space_default"

# English: Delimiter for namespacing IDs across spaces.
# Choose a string unlikely to appear in user-provided IDs.
SEP = "::"


def normalize_space_id(space_id: Optional[str]) -> str:
    """
    English:
    Normalize space_id for consistent downstream usage.

    Rules:
      - None / empty / whitespace -> DEFAULT_SPACE_ID
      - strip whitespace
    """
    if space_id is None:
        return DEFAULT_SPACE_ID
    sid = str(space_id).strip()
    return sid or DEFAULT_SPACE_ID


def is_default_space(space_id: Optional[str]) -> bool:
    """
    English: Convenience helper.
    """
    return normalize_space_id(space_id) == DEFAULT_SPACE_ID


def canon_id(space_id: Optional[str], raw_id: str) -> str:
    """
    English:
    Create a canonical ID that is globally unique across spaces, without changing
    DB primary key design.

    - For DEFAULT space: keep raw_id as-is to preserve backward compatibility.
    - For non-default spaces: prefix with "<space_id>::<raw_id>".

    This allows different spaces to use the same logical IDs (document_id/asset_id/etc.)
    without colliding in tables where `id` is the primary key.
    """
    sid = normalize_space_id(space_id)
    rid = str(raw_id).strip()

    if not rid:
        raise ValueError("raw_id must be a non-empty string")

    if sid == DEFAULT_SPACE_ID:
        return rid

    # English: Avoid double-prefixing if already canonical.
    # If caller passes "spaceX::foo" while sid=spaceX, keep it unchanged.
    if rid.startswith(f"{sid}{SEP}"):
        return rid

    # English: If caller passes another space's canonical ID, we do NOT rewrite it.
    # That prevents accidental cross-space operations.
    if SEP in rid:
        return rid

    return f"{sid}{SEP}{rid}"


def split_canon_id(canonical_id: str) -> Tuple[str, str]:
    """
    English:
    Reverse of canon_id():
      - If canonical_id contains SEP, return (space_id, raw_id)
      - Otherwise return (DEFAULT_SPACE_ID, canonical_id)

    Note:
      This is purely a utility; it does not validate whether space exists.
    """
    cid = str(canonical_id).strip()
    if not cid:
        raise ValueError("canonical_id must be a non-empty string")

    if SEP not in cid:
        return DEFAULT_SPACE_ID, cid

    sid, rid = cid.split(SEP, 1)
    sid = sid.strip() or DEFAULT_SPACE_ID
    rid = rid.strip()
    if not rid:
        # English: edge case like "spaceX::"
        raise ValueError("canonical_id has empty raw_id part")
    return sid, rid


@dataclass(frozen=True)
class SpaceContext:
    """
    English:
    Optional convenience container if you want to pass around both ids.
    """
    space_id: str

    @property
    def is_default(self) -> bool:
        return self.space_id == DEFAULT_SPACE_ID

    def canon(self, raw_id: str) -> str:
        return canon_id(self.space_id, raw_id)
