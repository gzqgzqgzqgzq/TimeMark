from __future__ import annotations
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from app.core.config import settings

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue,
    MatchAny,
    PointIdsList,
    FilterSelector,
)


_client: Optional[QdrantClient] = None


def get_client() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(
            url=settings.qdrant_url,
            api_key=(settings.qdrant_api_key or None),
            timeout=settings.timeout_s,
        )
    return _client

def _is_missing_collection_error(e: Exception) -> bool:
    """
    English: Return True only when the exception likely means 'collection not found'.
    """
    # qdrant-client often exposes status_code on exception or its response
    status = getattr(e, "status_code", None)
    if status == 404:
        return True

    resp = getattr(e, "response", None)
    resp_status = getattr(resp, "status_code", None) if resp is not None else None
    if resp_status == 404:
        return True

    msg = str(e).lower()
    # Best-effort text matching across qdrant-client versions
    if "not found" in msg or "doesn't exist" in msg or "404" in msg:
        return True

    return False

def ensure_collection(name: str, dim: int) -> None:
    """
    English:
    Ensure a Qdrant collection exists with the expected vector dimension.

    - If the collection exists, validate its vector size and raise ValueError on mismatch.
    - If the collection is missing (404 / not found), create it.
    - For other errors (auth/network), re-raise to avoid hiding root causes.
    """
    c = get_client()

    # 1) Try get collection info
    try:
        info = c.get_collection(name)
    except Exception as e:
        # Only create on "missing collection"
        if not _is_missing_collection_error(e):
            raise
        info = None

    # 2) Create if missing
    if info is None:
        c.create_collection(
            collection_name=name,
            vectors_config=VectorParams(size=int(dim), distance=Distance.DOT),
        )
        return

    # 3) Validate dimension (DO NOT swallow mismatch)
    try:
        vectors = info.config.params.vectors  # type: ignore[attr-defined]
        size = None

        # Common case: vectors is VectorParams
        if hasattr(vectors, "size"):
            size = int(getattr(vectors, "size"))

        # Named vectors case: vectors can be a dict/map
        if size is None and isinstance(vectors, dict) and vectors:
            first = next(iter(vectors.values()))
            if hasattr(first, "size"):
                size = int(getattr(first, "size"))
            elif isinstance(first, dict) and "size" in first:
                size = int(first["size"])

        # Dict case: {'size': ..., 'distance': ...}
        if size is None and isinstance(vectors, dict) and "size" in vectors:
            size = int(vectors["size"])

        if size is None:
            raise RuntimeError(f"Unable to detect vector size for collection={name}")

        if int(size) != int(dim):
            raise ValueError(f"Qdrant dim mismatch: {name} size={size}, expected={dim}")

    except Exception:
        # English: do NOT swallow. This is correctness-critical.
        raise


def recreate_collection(name: str, dim: int) -> None:
    """
    English: Drop and recreate collection (used by rebuild).
    """
    c = get_client()
    try:
        c.delete_collection(collection_name=name)
    except Exception:
        pass
    c.create_collection(
        collection_name=name,
        vectors_config=VectorParams(size=dim, distance=Distance.DOT),
    )


def filter_space(space_id: str) -> Filter:
    return Filter(must=[FieldCondition(key="space_id", match=MatchValue(value=space_id))])


def filter_space_and_asset_ids(space_id: str, asset_ids: Sequence[str]) -> Filter:
    return Filter(
        must=[
            FieldCondition(key="space_id", match=MatchValue(value=space_id)),
            FieldCondition(key="asset_id", match=MatchAny(any=list(asset_ids))),
        ]
    )


def upsert(
    collection: str,
    ids: Sequence[Union[str, int]],
    vectors: Sequence[Sequence[float]],
    payloads: Sequence[Dict[str, Any]],
) -> None:
    c = get_client()
    # English: Qdrant supports both integer and string point IDs. We normalize to strings.
    pts = [PointStruct(id=str(i), vector=list(v), payload=dict(p)) for i, v, p in zip(ids, vectors, payloads)]
    c.upsert(collection_name=collection, points=pts, wait=True)


def delete_points(collection: str, ids: Sequence[Union[str, int]]) -> None:
    if not ids:
        return
    c = get_client()
    c.delete(
        collection_name=collection,
        points_selector=PointIdsList(points=[str(x) for x in ids]),
        wait=True,
    )

def delete_by_filter(collection: str, query_filter: Filter) -> bool:
    """
    English:
    Delete points matching a payload filter.

    Returns:
      - True if deletion request succeeded
      - False if collection not found (missing) and we chose to ignore it
    """
    c = get_client()
    try:
        c.delete(
            collection_name=collection,
            points_selector=FilterSelector(filter=query_filter),
            wait=True,
        )
        return True
    except Exception as e:
        # ignore only when collection missing
        if _is_missing_collection_error(e):
            return False
        raise


def delete_space_points(collection: str, space_id: str) -> bool:
    """Convenience: delete all points in `collection` for a given space_id."""
    return delete_by_filter(collection, filter_space(space_id))


def search(
    collection: str,
    query_vector: Sequence[float],
    top_k: int,
    query_filter: Optional[Filter],
) -> Tuple[List[str], List[float]]:
    c = get_client()
    hits = c.search(
        collection_name=collection,
        query_vector=list(query_vector),
        query_filter=query_filter,
        limit=int(top_k),
        with_payload=False,
        with_vectors=False,
    )
    ids: List[str] = []
    scores: List[float] = []
    for h in hits:
        ids.append(str(h.id))
        scores.append(float(h.score))
    return ids, scores


def search_with_payload(
    collection: str,
    query_vector: Sequence[float],
    top_k: int,
    query_filter: Optional[Filter],
) -> Tuple[List[str], List[float], List[Dict[str, Any]]]:
    """English:
    Qdrant search returning payloads.

    - ids: point ids (string)
    - scores: similarity scores (float)
    - payloads: payload dicts (may be empty)

    This is used for caption-vector retrieval where we need asset_id from payload.
    """
    c = get_client()
    hits = c.search(
        collection_name=collection,
        query_vector=list(query_vector),
        query_filter=query_filter,
        limit=int(top_k),
        with_payload=True,
        with_vectors=False,
    )
    ids: List[str] = []
    scores: List[float] = []
    payloads: List[Dict[str, Any]] = []
    for h in hits:
        ids.append(str(h.id))
        scores.append(float(h.score))
        try:
            payloads.append(dict(h.payload or {}))
        except Exception:
            payloads.append({})
    return ids, scores, payloads
