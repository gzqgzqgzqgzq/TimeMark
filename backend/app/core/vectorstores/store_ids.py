from __future__ import annotations

import uuid
from typing import Literal


# English: A fixed namespace used for deterministic UUIDv5 generation.
# Do NOT change this value once you have data in production, otherwise IDs will change.
_NAMESPACE = uuid.UUID("3a3a12b9-8a7e-4c24-9a0f-0a4f3afbbd66")


def stable_store_id(kind: Literal["chunk", "asset"], space_id: str, object_id: str) -> str:
    """Return a stable vector-store ID.

    English:
    We want an ID that:
    - Is stable across rebuilds (so we can upsert/delete incrementally)
    - Works with Qdrant filters (multi-tenant) without relying on local monotonically increasing ints

    Implementation: UUIDv5(namespace, f"{kind}:{space_id}:{object_id}").

    Notes:
    - For content, use object_id = chunk_id.
    - For images, use object_id = asset_id.
    """

    key = f"{kind}:{space_id}:{object_id}"
    return str(uuid.uuid5(_NAMESPACE, key))
