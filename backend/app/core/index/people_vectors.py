from __future__ import annotations

"""People vector index (Qdrant-only).

English:
This module builds and queries a dedicated Qdrant collection that stores one vector per
*root/canonical* person (people table). It is used as a fallback when lexical matching
cannot confidently map the query to a PersonRow.

Design goals:
- Multi-tenant: points include payload {space_id, person_id, display_name}.
- Root-only indexing: merged/source people are NOT stored as separate vectors.
- Merge-aware text: a root person's vector text includes names/aliases from all merged members,
  so queries referring to a merged source name can still match the root via vector search.
"""

import json
import re
import threading
import random
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from sqlalchemy import or_

from app.core.config import settings
from app.core.providers.embeddings import get_embedding_provider
from app.core.storage.db import get_session
from app.core.storage.models import PersonRow
from app.core.vectorstores.qdrant_store import (
    delete_points,
    ensure_collection,
    filter_space,
    get_client,
    recreate_collection,
    search,
    search_with_payload,
    upsert,
)

from app.core.vectorstores.store_ids import stable_store_id

from qdrant_client.models import FilterSelector


PEOPLE_INDEX_LOCK = threading.Lock()


def _vector_store() -> str:
    return (getattr(settings, "vector_store", "faiss") or "faiss").lower().strip()


def _enabled() -> bool:
    return bool(getattr(settings, "people_vec_enable", False))


def _qdrant_people_collection() -> str:
    return getattr(settings, "qdrant_people_collection", "rag_people")


def _is_cjk_name(s: str) -> bool:
    s = (s or "").strip()
    return bool(re.fullmatch(r"[\u4e00-\u9fff]{2,4}", s))


def _compact_text(s: str) -> str:
    """English: remove whitespace + punctuation to help normalize mixed queries."""
    if not s:
        return ""
    return re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "", s)


def _safe_json_list(s: Optional[str]) -> List[str]:
    if not s:
        return []
    try:
        v = json.loads(s)
        if isinstance(v, list):
            out = []
            for x in v:
                if isinstance(x, str) and x.strip():
                    out.append(x.strip())
            return out
    except Exception:
        return []
    return []


@dataclass
class _PersonGroup:
    root_id: str
    display_name: str
    names: List[str]


def _resolve_merge_chain(pid: str, id_to_merge: Dict[str, Optional[str]]) -> str:
    """English: resolve merged_into chain to ultimate root."""
    cur = (pid or "").strip()
    seen: Set[str] = set()
    while cur and cur not in seen:
        seen.add(cur)
        nxt = (id_to_merge.get(cur) or "").strip() or None
        if not nxt:
            break
        cur = nxt
    return cur or pid


def _build_root_groups(rows: Sequence[PersonRow]) -> Dict[str, _PersonGroup]:
    """English:
    Build root->group mapping, where group contains names/aliases from ALL merged members.
    """
    id_to_merge: Dict[str, Optional[str]] = {}
    id_to_row: Dict[str, PersonRow] = {}
    for r in rows:
        pid = str(r.id)
        id_to_row[pid] = r
        id_to_merge[pid] = (str(r.merged_into_person_id).strip() if getattr(r, "merged_into_person_id", None) else None)

    root_to_names: Dict[str, List[str]] = {}
    root_to_display: Dict[str, str] = {}

    for r in rows:
        pid = str(r.id)
        root = _resolve_merge_chain(pid, id_to_merge)

        # Root display name: prefer the root row's display_name, fallback to current.
        if root not in root_to_display:
            root_row = id_to_row.get(root)
            root_to_display[root] = (getattr(root_row, "display_name", None) or getattr(r, "display_name", None) or "").strip()

        names: List[str] = []
        dn = (getattr(r, "display_name", None) or "").strip()
        if dn:
            names.append(dn)
        names.extend(_safe_json_list(getattr(r, "aliases_json", None)))

        if names:
            root_to_names.setdefault(root, []).extend(names)

    out: Dict[str, _PersonGroup] = {}
    for root, names in root_to_names.items():
        # De-dup keep order
        uniq: List[str] = list(dict.fromkeys([x.strip() for x in names if x.strip()]))
        out[root] = _PersonGroup(root_id=root, display_name=(root_to_display.get(root, "") or "").strip(), names=uniq)
    return out


def build_person_search_text(names: Sequence[str]) -> str:
    """English:
    Build a compact search text that includes:
    - display names + aliases
    - derived nicknames (Chinese: surname/given-name, 小/老/阿 + surname)
    - common family titles (叔叔/伯伯/阿姨/舅舅...) with surname
    - English token variants (first/last, lowercase)

    This text is embedded and stored as the person's vector.
    """
    base: List[str] = [x.strip() for x in names if isinstance(x, str) and x.strip()]
    base = list(dict.fromkeys(base))

    variants: List[str] = []
    variants.extend(base)

    # Derived forms
    surnames: Set[str] = set()

    for n in base:
        if _is_cjk_name(n):
            # e.g., 蔡徐坤 -> 蔡, 徐坤
            surnames.add(n[0])
            if len(n) >= 3:
                variants.append(n[-2:])
            # common prefixes in family/social context
            variants.append("小" + n[0])
            variants.append("老" + n[0])
            variants.append("阿" + n[0])

        # English tokens
        toks = re.findall(r"[A-Za-z]{2,}", n)
        if toks:
            low = [t.lower() for t in toks]
            variants.extend(low)
            variants.append(" ".join(low))

        # Also keep a compact variant to tolerate punctuation/spacing.
        c = _compact_text(n)
        if c and c != n:
            variants.append(c)

    # Family titles (surname + title)
    family_titles = [
        "叔叔",
        "伯伯",
        "舅舅",
        "姑父",
        "姨夫",
        "阿姨",
        "姑姑",
        "姨妈",
        "舅妈",
        "奶奶",
        "爷爷",
        "外公",
        "外婆",
        "哥哥",
        "姐姐",
        "弟弟",
        "妹妹",
    ]
    for sn in sorted(list(surnames)):
        for t in family_titles:
            variants.append(sn + t)

    # De-dup + cap to avoid too long inputs
    uniq = list(dict.fromkeys([x for x in variants if x and len(x) <= 64]))
    if len(uniq) > 80:
        uniq = uniq[:80]

    return " ; ".join(uniq)


def rebuild_people_index(*, batch_size: int = 64, space_id: str | None = None) -> Dict[str, object]:
    """Rebuild the people vector collection from DB (people table).

    English:
    - If space_id is None: recreate the collection from scratch.
    - If space_id is set: only rebuild vectors for that space_id (delete old points for that space, then upsert).
    """
    store = _vector_store()
    if not _enabled():
        return {"ok": True, "store": store, "enabled": False, "note": "People vectors disabled (PEOPLE_VEC_ENABLE=0)."}
    if store != "qdrant":
        return {"ok": False, "store": store, "enabled": True, "note": "People vectors require VECTOR_STORE=qdrant."}

    embedder = get_embedding_provider()
    dim = int(embedder.dim)
    collection = _qdrant_people_collection()

    with PEOPLE_INDEX_LOCK:
        with get_session() as db:
            rows: List[PersonRow] = (
                db.query(PersonRow)
                .filter(PersonRow.space_id == space_id) if space_id else db.query(PersonRow)
            ).order_by(PersonRow.space_id.asc(), PersonRow.id.asc()).all()

        # Group by (space_id, root_id)
        by_space: Dict[str, List[PersonRow]] = {}
        for r in rows:
            by_space.setdefault(str(r.space_id), []).append(r)

        # Prepare collection
        if space_id:
            # English: Partial rebuild for a single space - keep other spaces intact.
            ensure_collection(collection, dim=dim)
            c = get_client()
            # Delete old points for this space_id using payload filter.
            c.delete(
                collection_name=collection,
                points_selector=FilterSelector(filter=filter_space(space_id)),
                wait=True,
            )
        else:
            # English: Full rebuild - recreate collection.
            recreate_collection(collection, dim=dim)

        ids: List[str] = []
        vectors: List[List[float]] = []
        payloads: List[Dict[str, object]] = []

        for sid, srows in by_space.items():
            groups = _build_root_groups(srows)
            # Only index roots that are actual roots (merged_into_person_id is empty)
            root_ids = set(groups.keys())
            root_rows = {str(r.id): r for r in srows}
            true_roots = [rid for rid in root_ids if not (getattr(root_rows.get(rid), "merged_into_person_id", None) or "").strip()]

            texts: List[Tuple[str, str, str]] = []  # (sid, root_id, text)
            for rid in sorted(true_roots):
                g = groups.get(rid)
                if not g:
                    continue
                text = build_person_search_text(g.names)
                if text.strip():
                    texts.append((sid, rid, text))

            for start in range(0, len(texts), batch_size):
                batch = texts[start : start + batch_size]
                vecs = embedder.embed_documents([t for (_, _, t) in batch])
                for (bsid, rid, _), v in zip(batch, vecs):
                    # English: Qdrant point IDs must be uint or UUID. We use a stable UUIDv5
                    # derived from (kind, space_id, root_person_id) so rebuild/upsert/delete stay consistent.
                    ids.append(stable_store_id("person", bsid, rid))
                    vectors.append(list(v))
                    payloads.append({"space_id": bsid, "person_id": rid, "kind": "person"})

        # Upsert in chunks
        up_batch = 256
        for start in range(0, len(ids), up_batch):
            upsert(
                collection,
                ids=ids[start : start + up_batch],
                vectors=vectors[start : start + up_batch],
                payloads=payloads[start : start + up_batch],
            )

    return {
        "ok": True,
        "store": "qdrant",
        "enabled": True,
        "collection": collection,
        "dim": dim,
        "scope": ("space" if space_id else "all"),
        "space_id": space_id,
        "root_people_vectors": len(ids),
        "people_total": len(rows),
        "note": ("Rebuilt people vectors for space_id=%s (root-only; merge-aware)." % space_id) if space_id else "Rebuilt people vectors from people table (root-only; merge-aware).",
    }


def upsert_people_roots(*, space_id: str, root_person_ids: Sequence[str]) -> Dict[str, object]:
    """English:
    Best-effort incremental upsert for one or more root people.

    - If an id is not a root anymore (merged into another), its point will be deleted.
    - If an id no longer exists, its point will be deleted.
    """
    store = _vector_store()
    ids_req = [str(x).strip() for x in (root_person_ids or []) if str(x).strip()]
    ids_req = list(dict.fromkeys(ids_req))
    if not ids_req:
        return {"ok": True, "store": store, "enabled": _enabled(), "upserted": 0, "deleted": 0}

    if not _enabled() or store != "qdrant":
        return {"ok": True, "store": store, "enabled": _enabled(), "note": "People vectors disabled or not using Qdrant."}

    embedder = get_embedding_provider()
    collection = _qdrant_people_collection()
    ensure_collection(collection, dim=int(embedder.dim))

    with PEOPLE_INDEX_LOCK:
        with get_session() as db:
            rows: List[PersonRow] = db.query(PersonRow).filter(PersonRow.space_id == space_id).all()

        id_to_row = {str(r.id): r for r in rows}

        groups = _build_root_groups(rows)

        to_delete: List[str] = []
        to_upsert: List[Tuple[str, str]] = []  # (root_id, text)

        for rid in ids_req:
            r = id_to_row.get(rid)
            if not r:
                to_delete.append(stable_store_id("person", space_id, rid))
                continue
            if (getattr(r, "merged_into_person_id", None) or "").strip():
                # Not a root anymore
                to_delete.append(stable_store_id("person", space_id, rid))
                continue
            g = groups.get(rid)
            if not g:
                to_delete.append(stable_store_id("person", space_id, rid))
                continue
            text = build_person_search_text(g.names)
            if not text.strip():
                to_delete.append(stable_store_id("person", space_id, rid))
                continue
            to_upsert.append((rid, text))

        # Delete first
        if to_delete:
            delete_points(collection, to_delete)

        # Upsert vectors
        if to_upsert:
            vecs = embedder.embed_documents([t for (_, t) in to_upsert])
            upsert(
                collection,
                ids=[stable_store_id("person", space_id, rid) for (rid, _) in to_upsert],
                vectors=[list(v) for v in vecs],
                payloads=[{"space_id": space_id, "person_id": rid, "kind": "person"} for (rid, _) in to_upsert],
            )

    return {
        "ok": True,
        "store": "qdrant",
        "enabled": True,
        "collection": collection,
        "upserted": len(to_upsert),
        "deleted": len(to_delete),
    }


def delete_people_roots(*, space_id: str, root_person_ids: Sequence[str]) -> Dict[str, object]:
    store = _vector_store()
    ids_req = [str(x).strip() for x in (root_person_ids or []) if str(x).strip()]
    ids_req = list(dict.fromkeys(ids_req))
    if not ids_req:
        return {"ok": True, "store": store, "enabled": _enabled(), "deleted": 0}
    if not _enabled() or store != "qdrant":
        return {"ok": True, "store": store, "enabled": _enabled(), "deleted": 0}

    embedder = get_embedding_provider()
    collection = _qdrant_people_collection()
    ensure_collection(collection, dim=int(embedder.dim))
    delete_points(collection, [stable_store_id("person", space_id, rid) for rid in ids_req])
    return {"ok": True, "store": "qdrant", "enabled": True, "deleted": len(ids_req)}


def search_people_roots(
    *,
    space_id: str,
    query_text: str,
    top_k: int = 5,
    min_score: float = 0.0,
) -> List[str]:
    """English: vector search people roots by query text."""
    if not _enabled() or _vector_store() != "qdrant":
        return []
    q = (query_text or "").strip()
    if not q:
        return []

    embedder = get_embedding_provider()
    collection = _qdrant_people_collection()
    ensure_collection(collection, dim=int(embedder.dim))

    qv = embedder.embed_query(q)
    _ids, scores, payloads = search_with_payload(
        collection,
        qv,
        top_k=int(top_k),
        query_filter=filter_space(space_id),
    )

    out: List[str] = []
    for s, p in zip(scores, payloads):
        if float(s) < float(min_score):
            continue
        pid = (p or {}).get("person_id")
        if pid:
            out.append(str(pid))
    # de-dup keep order
    return list(dict.fromkeys(out))



def people_index_health(*, space_id: str | None = None, sample_size: int = 20) -> Dict[str, object]:
    """English: Compare DB people vs Qdrant people vectors and optionally sample-check existence.

    Notes:
    - This endpoint does NOT call embedding. It only uses DB + Qdrant metadata APIs.
    - It is meant for operational visibility (eventual consistency / drift detection).
    """
    store = _vector_store()
    enabled = _enabled()
    collection = _qdrant_people_collection()

    if not enabled:
        return {
            "ok": True,
            "store": store,
            "enabled": False,
            "collection": collection,
            "space_id": space_id,
            "note": "People vectors disabled (PEOPLE_VEC_ENABLE=0).",
        }
    if store != "qdrant":
        return {
            "ok": False,
            "store": store,
            "enabled": True,
            "collection": collection,
            "space_id": space_id,
            "note": "People vectors require VECTOR_STORE=qdrant.",
        }

    # DB counts
    with get_session() as db:
        q_all = db.query(PersonRow)
        if space_id:
            q_all = q_all.filter(PersonRow.space_id == space_id)
        people_total = int(q_all.count())

        q_roots = db.query(PersonRow).filter(
            or_(
                PersonRow.merged_into_person_id == None,  # noqa: E711
                PersonRow.merged_into_person_id == "",
            )
        )
        if space_id:
            q_roots = q_roots.filter(PersonRow.space_id == space_id)
        root_people_total = int(q_roots.count())

        root_rows: List[PersonRow] = q_roots.all()

    # Qdrant count
    c = get_client()
    q_filter = filter_space(space_id) if space_id else None
    qdrant_count: int | None = None
    qdrant_error: str | None = None
    try:
        cnt = c.count(collection_name=collection, count_filter=q_filter, exact=True)
        qdrant_count = int(getattr(cnt, "count", 0))
    except Exception as e:
        qdrant_error = str(e)

    # Sample existence check
    sample_size = int(sample_size or 0)
    sample_size = max(0, min(sample_size, 200))

    samples: List[Dict[str, object]] = []
    missing: List[str] = []
    checked = 0

    if qdrant_error is None and sample_size > 0 and root_rows:
        # Choose sample from root people
        if len(root_rows) <= sample_size:
            chosen = root_rows
        else:
            chosen = random.sample(root_rows, sample_size)

        # Build qdrant point ids (stable UUID)
        point_ids = [stable_store_id("person", str(r.space_id), str(r.id)) for r in chosen]

        try:
            pts = c.retrieve(collection_name=collection, ids=point_ids, with_payload=True, with_vectors=False)
            got_ids = set([str(p.id) for p in pts])
        except Exception as e:
            qdrant_error = str(e)
            got_ids = set()

        for r, pid in zip(chosen, point_ids):
            found = pid in got_ids
            checked += 1
            if not found:
                missing.append(str(r.id))
            samples.append(
                {
                    "space_id": str(r.space_id),
                    "person_id": str(r.id),
                    "point_id": pid,
                    "found": bool(found),
                }
            )

    coverage = None
    if checked > 0:
        coverage = float(checked - len(missing)) / float(checked)

    return {
        "ok": qdrant_error is None,
        "store": "qdrant",
        "enabled": True,
        "collection": collection,
        "space_id": space_id,
        "db_people_total": people_total,
        "db_root_people_total": root_people_total,
        "qdrant_points_count": qdrant_count,
        "sample_size": sample_size,
        "sample_checked": checked,
        "sample_missing": len(missing),
        "sample_coverage": coverage,
        "missing_person_ids": missing[:50],
        "samples": samples,
        "error": qdrant_error,
        "note": "Counts compare DB vs Qdrant; sample checks confirm existence of root points.",
    }
