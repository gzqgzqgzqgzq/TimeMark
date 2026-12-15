from __future__ import annotations

import secrets
from collections import Counter
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from uuid import uuid4

from app.core.storage.asset_urls import asset_best_url
from app.core.storage.db import get_session
from app.core.storage.models import SpaceMemberRow, SpaceRow, UserRow, DocumentRow, AssetRow
from app.core.utils.space import normalize_space_id, canon_id, split_canon_id

from app.api.v1.openapi_models import (
    ListSpacesResponse,
    SpaceCreateResponse,
    SpaceInviteCreateResponse,
    SpaceJoinResponse,
    SpaceMembersListResponse,
    SpaceMemberUpdateResponse,
    OkResponse,
    SpaceDeleteResponse,
    SpaceRestoreResponse, DocumentListResponse, AssetListResponse,
)

from app.core.storage.models import (
    DocumentRow,
    ChunkRow,
    VectorRow,
    AssetRow,
    AssetFaceRow,
    AssetPersonRow,
    AssetVectorRow,
    AssetFaceOverrideRow,
    PersonRow,
    PersonClusterRow,
    PersonClusterLinkRow,
    DocumentPersonRow,
    PersonRelationRow,
    StoryRow,
    StoryAssetRow,
    StoryDocumentRow,
)

from app.core.storage.oss_client import delete_object, parse_oss_uri
from app.core.storage import imm_client
from app.core.vectorstores.qdrant_store import delete_space_points
from app.core.config import settings

# Optional: invites table may be added later via migration.
try:
    from app.core.storage.models import SpaceInviteRow  # type: ignore
except Exception:  # pragma: no cover
    SpaceInviteRow = None  # type: ignore

from app.core.auth import AuthContext, SpaceAuthContext, require_login, require_owner, require_viewer


class CreateSpaceRequest(BaseModel):
    name: str = Field(default="My Family")


class CreateInviteRequest(BaseModel):
    role: str = Field(default="viewer", description="viewer|editor")
    ttl_hours: int = Field(default=72, ge=1, le=24 * 30)
    max_uses: int = Field(default=1, ge=1, le=100)


class JoinSpaceRequest(BaseModel):
    code: str


class UpdateMemberRoleRequest(BaseModel):
    role: str = Field(..., description="viewer|editor")


router = APIRouter(tags=["spaces"])


@router.get("/spaces", responses={200: {"model": ListSpacesResponse}})
def list_my_spaces(
    include_deleted: bool = False,
    ctx: AuthContext = Depends(require_login),
):
    if ctx.is_admin_bypass:
        raise HTTPException(status_code=400, detail="Admin bypass cannot list user spaces")
    assert ctx.user_id is not None

    with get_session() as db:
        if ctx.is_global_admin:
            q = db.query(SpaceRow).order_by(SpaceRow.created_at.desc())
            if not include_deleted:
                q = q.filter(SpaceRow.deleted_at.is_(None))
            spaces = q.all()

            own_memberships = (
                db.query(SpaceMemberRow)
                .filter(SpaceMemberRow.user_id == ctx.user_id)
                .all()
            )
            role_by_space_id = {
                mem.space_id: (mem.role or "viewer").strip().lower()
                for mem in own_memberships
            }

            results = []
            for sp in spaces:
                deleted_at = getattr(sp, "deleted_at", None)
                purge_at = getattr(sp, "purge_at", None)
                results.append(
                    {
                        "space_id": sp.id,
                        "name": sp.name,
                        "role": role_by_space_id.get(sp.id, "global_admin"),
                        "is_deleted": deleted_at is not None,
                        "deleted_at": (deleted_at.isoformat() + "Z") if deleted_at else None,
                        "deleted_by_user_id": getattr(sp, "deleted_by_user_id", None),
                        "purge_at": (purge_at.isoformat() + "Z") if purge_at else None,
                    }
                )
            return {"results": results}

        q = (
            db.query(SpaceRow, SpaceMemberRow)
            .join(SpaceMemberRow, SpaceMemberRow.space_id == SpaceRow.id)
            .filter(SpaceMemberRow.user_id == ctx.user_id)
            .order_by(SpaceMemberRow.created_at.asc())
        )
        if not include_deleted:
            q = q.filter(SpaceRow.deleted_at.is_(None))
        rows = q.all()

        results = []
        for sp, mem in rows:
            deleted_at = getattr(sp, "deleted_at", None)
            purge_at = getattr(sp, "purge_at", None)
            results.append(
                {
                    "space_id": sp.id,
                    "name": sp.name,
                    "role": (mem.role or "viewer").strip().lower(),
                    "is_deleted": deleted_at is not None,
                    "deleted_at": (deleted_at.isoformat() + "Z") if deleted_at else None,
                    "deleted_by_user_id": getattr(sp, "deleted_by_user_id", None),
                    "purge_at": (purge_at.isoformat() + "Z") if purge_at else None,
                }
            )
        return {"results": results}

@router.post("/spaces", responses={200: {"model": SpaceCreateResponse}})
def create_space(req: CreateSpaceRequest, ctx: AuthContext = Depends(require_login)):
    if ctx.is_admin_bypass:
        raise HTTPException(status_code=400, detail="Admin bypass cannot create space")
    assert ctx.user_id is not None

    sid = f"space_{uuid4().hex[:12]}"
    with get_session() as db:
        try:
            sp = SpaceRow(id=sid, name=(req.name or "My Family"))
            db.add(sp)
            db.flush()

            db.add(SpaceMemberRow(space_id=sid, user_id=ctx.user_id, role="owner"))
            db.commit()
            return {"ok": True, "space_id": sid, "name": sp.name, "role": "owner"}
        except Exception:
            db.rollback()
            raise


@router.delete("/spaces/{space_id}", responses={200: {"model": SpaceDeleteResponse}})
def soft_delete_space(space_id: str, ctx: AuthContext = Depends(require_login)):
    """English:
    Soft delete (logical delete) a space.

    - Requires the caller to be an owner of the target space.
    - Does NOT require X-Space-Id header (path param is the source of truth).
    - Does NOT delete any underlying data; only marks the space deleted.
    """
    if ctx.is_admin_bypass:
        raise HTTPException(status_code=400, detail="Admin bypass cannot delete space")
    assert ctx.user_id is not None

    sid = normalize_space_id(space_id)

    with get_session() as db:
        if not ctx.is_global_admin:
            # Ownership check (independent from X-Space-Id)
            mem = (
                db.query(SpaceMemberRow)
                .filter(SpaceMemberRow.space_id == sid, SpaceMemberRow.user_id == ctx.user_id)
                .one_or_none()
            )
            if not mem or (mem.role or "").strip().lower() != "owner":
                raise HTTPException(status_code=403, detail="Insufficient role")

        sp = db.query(SpaceRow).filter(SpaceRow.id == sid).one_or_none()
        if not sp:
            raise HTTPException(status_code=404, detail="Space not found")

        already_deleted = getattr(sp, "deleted_at", None) is not None
        if not already_deleted:
            now = datetime.utcnow()
            sp.deleted_at = now
            sp.deleted_by_user_id = ctx.user_id
            sp.purge_at = now + timedelta(days=30)
            db.commit()

        deleted_at = getattr(sp, "deleted_at", None)
        purge_at = getattr(sp, "purge_at", None)

        return {
            "ok": True,
            "space_id": sid,
            "deleted": True,
            "already_deleted": already_deleted,
            "deleted_at": (deleted_at.isoformat() + "Z") if deleted_at else None,
            "deleted_by_user_id": getattr(sp, "deleted_by_user_id", None),
            "purge_at": (purge_at.isoformat() + "Z") if purge_at else None,
        }


@router.post("/spaces/{space_id}/restore", responses={200: {"model": SpaceRestoreResponse}})
def restore_space(space_id: str, ctx: AuthContext = Depends(require_login)):
    """English:
    Restore (undo soft delete) for a space.

    - Requires the caller to be an owner of the target space.
    - Does NOT require X-Space-Id header (path param is the source of truth).
    """
    if ctx.is_admin_bypass:
        raise HTTPException(status_code=400, detail="Admin bypass cannot restore space")
    assert ctx.user_id is not None

    sid = normalize_space_id(space_id)

    with get_session() as db:
        if not ctx.is_global_admin:
            mem = (
                db.query(SpaceMemberRow)
                .filter(SpaceMemberRow.space_id == sid, SpaceMemberRow.user_id == ctx.user_id)
                .one_or_none()
            )
            if not mem or (mem.role or "").strip().lower() != "owner":
                raise HTTPException(status_code=403, detail="Insufficient role")

        sp = db.query(SpaceRow).filter(SpaceRow.id == sid).one_or_none()
        if not sp:
            raise HTTPException(status_code=404, detail="Space not found")

        already_restored = getattr(sp, "deleted_at", None) is None
        if not already_restored:
            sp.deleted_at = None
            sp.deleted_by_user_id = None
            sp.purge_at = None
            db.commit()

        return {
            "ok": True,
            "space_id": sid,
            "restored": True,
            "already_restored": already_restored,
        }


@router.post("/spaces/{space_id}/invites", responses={200: {"model": SpaceInviteCreateResponse}})
def create_invite(space_id: str, req: CreateInviteRequest, sctx: SpaceAuthContext = Depends(require_owner)):
    if SpaceInviteRow is None:
        raise HTTPException(status_code=501, detail="Invite feature not enabled (missing SpaceInviteRow migration)")

    # Ensure header space matches path space to avoid confusion.
    if normalize_space_id(space_id) != normalize_space_id(sctx.space_id):
        raise HTTPException(status_code=400, detail="X-Space-Id must match space_id in path")

    role = (req.role or "viewer").strip().lower()
    if role not in ("viewer", "editor"):
        raise HTTPException(status_code=400, detail="Invite role must be viewer or editor")

    code = secrets.token_urlsafe(12).replace("-", "").replace("_", "")[:16]
    expires_at = datetime.utcnow() + timedelta(hours=int(req.ttl_hours))

    with get_session() as db:
        inv = SpaceInviteRow(  # type: ignore
            code=code,
            space_id=sctx.space_id,
            role=role,
            created_by_user_id=(sctx.user_id if not sctx.is_admin_bypass else None),
            expires_at=expires_at,
            max_uses=int(req.max_uses),
            used_count=0,
        )
        db.add(inv)
        db.commit()

    return {
        "ok": True,
        "space_id": sctx.space_id,
        "code": code,
        "role": role,
        "expires_at": expires_at.isoformat() + "Z",
        "max_uses": int(req.max_uses),
    }


@router.post("/spaces/join", responses={200: {"model": SpaceJoinResponse}})
def join_space(req: JoinSpaceRequest, ctx: AuthContext = Depends(require_login)):
    if ctx.is_admin_bypass:
        raise HTTPException(status_code=400, detail="Admin bypass cannot join space")
    if SpaceInviteRow is None:
        raise HTTPException(status_code=501, detail="Invite feature not enabled (missing SpaceInviteRow migration)")
    assert ctx.user_id is not None

    code = (req.code or "").strip()
    with get_session() as db:
        inv = db.query(SpaceInviteRow).filter(SpaceInviteRow.code == code).one_or_none()  # type: ignore
        if not inv:
            raise HTTPException(status_code=400, detail="Invalid invite code")
        if getattr(inv, "expires_at", None) and datetime.utcnow() > inv.expires_at:
            raise HTTPException(status_code=400, detail="Invite code expired")
        if int(getattr(inv, "used_count", 0)) >= int(getattr(inv, "max_uses", 1)):
            raise HTTPException(status_code=400, detail="Invite code exceeded max uses")

        # English: Do not allow joining a soft-deleted space
        sp = db.query(SpaceRow).filter(SpaceRow.id == inv.space_id).one_or_none()
        if not sp or getattr(sp, "deleted_at", None) is not None:
            raise HTTPException(status_code=400, detail="Space is deleted")

        exists_m = (
            db.query(SpaceMemberRow)
            .filter(SpaceMemberRow.space_id == inv.space_id, SpaceMemberRow.user_id == ctx.user_id)
            .one_or_none()
        )
        invite_role = (getattr(inv, "role", None) or "viewer").strip().lower()
        if invite_role == "owner":
            # Historical owner invites should not create additional owners after the single-owner policy.
            invite_role = "editor"
        if invite_role not in ("viewer", "editor"):
            invite_role = "viewer"

        if not exists_m:
            db.add(SpaceMemberRow(space_id=inv.space_id, user_id=ctx.user_id, role=invite_role))

        inv.used_count = int(getattr(inv, "used_count", 0)) + 1
        db.commit()

        return {"ok": True, "space_id": inv.space_id, "role": invite_role}


@router.get("/spaces/{space_id}/members", responses={200: {"model": SpaceMembersListResponse}})
def list_space_members(space_id: str, sctx: SpaceAuthContext = Depends(require_owner)):
    # Ensure header space matches path space to avoid confusion.
    if normalize_space_id(space_id) != normalize_space_id(sctx.space_id):
        raise HTTPException(status_code=400, detail="X-Space-Id must match space_id in path")

    with get_session() as db:
        rows = (
            db.query(SpaceMemberRow, UserRow)
            .join(UserRow, UserRow.id == SpaceMemberRow.user_id)
            .filter(SpaceMemberRow.space_id == sctx.space_id)
            .order_by(SpaceMemberRow.created_at.asc())
            .all()
        )
        return {
            "space_id": sctx.space_id,
            "results": [
                {
                    "user_id": u.id,
                    "email": u.email,
                    "role": (m.role or "viewer"),
                    "joined_at": (m.created_at.isoformat() + "Z") if m.created_at else None,
                }
                for m, u in rows
            ],
        }


@router.patch("/spaces/{space_id}/members/{member_user_id}", responses={200: {"model": SpaceMemberUpdateResponse}})
def update_space_member_role(
    space_id: str,
    member_user_id: str,
    req: UpdateMemberRoleRequest,
    sctx: SpaceAuthContext = Depends(require_owner),
):
    if normalize_space_id(space_id) != normalize_space_id(sctx.space_id):
        raise HTTPException(status_code=400, detail="X-Space-Id must match space_id in path")

    new_role = (req.role or "").strip().lower()
    if new_role not in ("viewer", "editor"):
        raise HTTPException(status_code=400, detail="Member role must be viewer or editor")

    with get_session() as db:
        m = (
            db.query(SpaceMemberRow)
            .filter(SpaceMemberRow.space_id == sctx.space_id, SpaceMemberRow.user_id == member_user_id)
            .one_or_none()
        )
        if not m:
            raise HTTPException(status_code=404, detail="Member not found")

        old_role = (m.role or "viewer").strip().lower()

        # Protect: cannot remove the last owner
        if old_role == "owner" and new_role != "owner":
            owners = (
                db.query(SpaceMemberRow)
                .filter(SpaceMemberRow.space_id == sctx.space_id, SpaceMemberRow.role == "owner")
                .count()
            )
            if owners <= 1:
                raise HTTPException(status_code=400, detail="Cannot demote the last owner")

        m.role = new_role
        db.commit()

        return {"ok": True, "space_id": sctx.space_id, "user_id": member_user_id, "role": new_role}


@router.delete("/spaces/{space_id}/members/{member_user_id}", responses={200: {"model": OkResponse}})
def remove_space_member(space_id: str, member_user_id: str, sctx: SpaceAuthContext = Depends(require_owner)):
    if normalize_space_id(space_id) != normalize_space_id(sctx.space_id):
        raise HTTPException(status_code=400, detail="X-Space-Id must match space_id in path")

    with get_session() as db:
        m = (
            db.query(SpaceMemberRow)
            .filter(SpaceMemberRow.space_id == sctx.space_id, SpaceMemberRow.user_id == member_user_id)
            .one_or_none()
        )
        if not m:
            return {"ok": True}  # idempotent

        old_role = (m.role or "viewer").strip().lower()

        # Protect: cannot remove the last owner
        if old_role == "owner":
            owners = (
                db.query(SpaceMemberRow)
                .filter(SpaceMemberRow.space_id == sctx.space_id, SpaceMemberRow.role == "owner")
                .count()
            )
            if owners <= 1:
                raise HTTPException(status_code=400, detail="Cannot remove the last owner")

        db.delete(m)
        db.commit()
        return {"ok": True}


@router.post("/spaces/{space_id}/leave", responses={200: {"model": OkResponse}})
def leave_space(space_id: str, sctx: SpaceAuthContext = Depends(require_viewer)):
    """
    English:
    Member leaves the space by themselves.
    Requires a real logged-in user (no admin bypass).
    """
    if sctx.is_admin_bypass or not sctx.user_id:
        raise HTTPException(status_code=400, detail="Login required to leave a space")

    if normalize_space_id(space_id) != normalize_space_id(sctx.space_id):
        raise HTTPException(status_code=400, detail="X-Space-Id must match space_id in path")

    with get_session() as db:
        m = (
            db.query(SpaceMemberRow)
            .filter(SpaceMemberRow.space_id == sctx.space_id, SpaceMemberRow.user_id == sctx.user_id)
            .one_or_none()
        )
        if not m:
            return {"ok": True}

        old_role = (m.role or "viewer").strip().lower()

        if old_role == "owner":
            owners = (
                db.query(SpaceMemberRow)
                .filter(SpaceMemberRow.space_id == sctx.space_id, SpaceMemberRow.role == "owner")
                .count()
            )
            if owners <= 1:
                raise HTTPException(status_code=400, detail="Cannot leave as the last owner")

        db.delete(m)
        db.commit()
        return {"ok": True}

@router.get("/spaces/{space_id}/documents", responses={200: {"model": DocumentListResponse}})
def list_space_documents(space_id: str, sctx: SpaceAuthContext = Depends(require_viewer)):
    if normalize_space_id(space_id) != normalize_space_id(sctx.space_id):
        raise HTTPException(status_code=400, detail="Login required to view the documents of this space")
    if normalize_space_id(space_id) != normalize_space_id(sctx.space_id):
        raise HTTPException(status_code=400, detail="X-Space-Id must match space_id in path")
    with get_session() as db:
        rows = (
            db.query(DocumentRow)
            .filter(DocumentRow.space_id == sctx.space_id)
            # .order_by(DocumentRow.created_at.desc(), DocumentRow.document_id.asc())
            # .limit(100)
            .all()
        )
        return {
            'ok': True,
            'space_id': space_id,
            'items': [
                {
                    'id': r.id,
                    'space_id': r.space_id,
                    'content_hash': r.content_hash,
                    'created_at': r.created_at,
                    'source_type': r.source_type,
                    'metadata_json': r.metadata_json
                }
                for r in rows
            ]
        }

_ASSET_BACKEND_PREFIX = "/v1"
_ASSET_DEFAULT_TTL_S = 3600

def _asset_url(asset: AssetRow, *, expires_s: int = _ASSET_DEFAULT_TTL_S) -> str:
    """English: OSS -> signed URL; local -> backend /v1/assets/{id}."""
    return asset_best_url(asset, expires_s=expires_s, backend_prefix=_ASSET_BACKEND_PREFIX)

def _require_member_role(db, *, space_id: str, user_id: str, required: str = "viewer") -> str:
    """English: Space membership check for path-param space_id endpoints."""
    row = (
        db.query(SpaceMemberRow, SpaceRow)
        .join(SpaceRow, SpaceRow.id == SpaceMemberRow.space_id)
        .filter(SpaceMemberRow.user_id == user_id, SpaceMemberRow.space_id == space_id)
        .one_or_none()
    )
    if not row:
        raise HTTPException(status_code=403, detail="Not a member of this space")

    mem, sp = row
    if getattr(sp, "deleted_at", None) is not None:
        raise HTTPException(status_code=404, detail="Space not found")

    role = (mem.role or "viewer").strip().lower()
    role_level = {"viewer": 1, "editor": 2, "owner": 3}
    if role_level.get(role, 0) < role_level.get(required, 999):
        raise HTTPException(status_code=403, detail="Insufficient role")
    return role

@router.get("/spaces/{space_id}/assets", responses={200: {"model": AssetListResponse}})
def list_assets_in_space(
    space_id: str,
    include_url: bool = False,
    include_total: bool = False,
    mime_prefix: Optional[str] = None,
    kind: Optional[str] = None,
    document_id: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    order: str = "desc",
    ctx: AuthContext = Depends(require_login),
):
    if ctx.is_admin_bypass:
        raise HTTPException(status_code=400, detail="Admin bypass cannot list space assets")
    assert ctx.user_id is not None

    sid = normalize_space_id(space_id)

    doc_id_canon = None
    if document_id:
        doc_id_canon = canon_id(sid, document_id)

    if order not in ("asc", "desc"):
        raise HTTPException(status_code=400, detail="Invalid order")
    if limit < 1 or limit > 500 or offset < 0:
        raise HTTPException(status_code=400, detail="Invalid limit/offset")

    with get_session() as db:
        _require_member_role(db, space_id=sid, user_id=ctx.user_id, required="viewer")

        q = db.query(AssetRow).filter(AssetRow.space_id == sid)
        if mime_prefix:
            q = q.filter(AssetRow.mime.like(f"{mime_prefix}%"))
        if doc_id_canon:
            q = q.filter(AssetRow.document_id == doc_id_canon)
        if kind:
            q = q.filter(AssetRow.metadata_json.like(f'%"kind":"{kind}"%'))

        if order == "asc":
            q = q.order_by(AssetRow.created_at.asc(), AssetRow.id.asc())
        else:
            q = q.order_by(AssetRow.created_at.desc(), AssetRow.id.desc())

        db_total = int(q.count()) if include_total else None
        rows = q.offset(offset).limit(limit).all()

    items = []
    for a in rows:
        try:
            _sid2, aid_raw = split_canon_id(a.id)
        except Exception:
            aid_raw = a.id

        url = None
        if include_url:
            p = str(a.path or "")
            is_oss = (a.storage_backend == "oss") or p.startswith("oss://")
            if is_oss:
                url = _asset_url(a, expires_s=_ASSET_DEFAULT_TTL_S)
            else:
                url = f"{_ASSET_BACKEND_PREFIX}/assets/{aid_raw}"

        items.append(
            {
                "asset_id": aid_raw,
                "asset_id_canon": a.id,
                "document_id": getattr(a, "document_id", None),
                "mime": getattr(a, "mime", ""),
                "path": getattr(a, "path", ""),
                "created_at": getattr(a, "created_at", None).isoformat() if getattr(a, "created_at", None) else None,
                "captured_at": getattr(a, "captured_at", None).isoformat() if getattr(a, "captured_at", None) else None,
                "storage_backend": getattr(a, "storage_backend", "local"),
                "url": url,
                "caption": getattr(a, "caption", ""),
            }
        )

    return {
        "ok": True,
        "space_id": sid,
        "db_total": db_total,
        "limit": limit,
        "offset": offset,
        "returned": len(items),
        "items": items,
    }

def _is_image_asset_for_face_cleanup(asset: AssetRow) -> bool:
    mime_s = str(getattr(asset, "mime", "") or "").lower().strip()
    path_s = str(getattr(asset, "path", "") or "").lower().strip()
    image_exts = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff")
    return mime_s.startswith("image/") or any(path_s.endswith(ext) for ext in image_exts)


def _collect_purgeable_oss_uris_for_space(db, sid: str, assets: list[AssetRow]) -> list[str]:
    """
    Return OSS URIs whose remaining references are ALL inside the purged space.
    Only these URIs are safe to delete physically and from IMM dataset metadata.
    """
    space_uris: list[str] = []
    for a in assets:
        p = str(getattr(a, "path", "") or "")
        if p.startswith("oss://"):
            space_uris.append(p)

    if not space_uris:
        return []

    in_space_counter = Counter(space_uris)
    unique_uris = list(in_space_counter.keys())

    rows = db.query(AssetRow.path).filter(AssetRow.path.in_(unique_uris)).all()
    global_counter = Counter(str(r[0] or "") for r in rows if r and r[0])

    purgeable = []
    for uri, cnt_in_space in in_space_counter.items():
        if global_counter.get(uri, 0) == cnt_in_space:
            purgeable.append(uri)

    return sorted(set(purgeable))


def _delete_oss_objects_by_uris(uris: list[str]) -> dict:
    """
    Best-effort delete OSS objects by URI.
    Used by purge to avoid deleting shared assets referenced by other spaces.
    """
    deleted = 0
    failed: list[dict] = []
    seen = set()

    for raw in uris:
        uri = str(raw or "").strip()
        if not uri or uri in seen:
            continue
        seen.add(uri)
        try:
            bucket, key = parse_oss_uri(uri)
            delete_object(key=key, bucket_name=bucket)
            deleted += 1
        except Exception as e:
            failed.append({"uri": uri, "error": str(e)})

    return {"deleted": deleted, "failed": failed}


def _delete_asset_oss_objects(assets: list[AssetRow]) -> dict:
    """
    Best-effort delete OSS objects for assets.

    Try in this order:
      1) asset.path if it is `oss://bucket/key`
      2) asset.oss_bucket + asset.oss_key
    """
    deleted = 0
    failed: list[dict] = []

    for a in assets:
        try:
            bucket = None
            key = None
            version_id = getattr(a, "oss_version_id", None)

            p = str(getattr(a, "path", "") or "")
            if p.startswith("oss://"):
                bucket, key = parse_oss_uri(p)
            else:
                bucket = getattr(a, "oss_bucket", None)
                key = getattr(a, "oss_key", None)

            # Not an OSS-backed asset
            if not bucket or not key:
                continue

            delete_object(key=key, version_id=version_id, bucket_name=bucket)
            deleted += 1

        except Exception as e:
            failed.append(
                {
                    "asset_id": getattr(a, "id", None),
                    "path": getattr(a, "path", None),
                    "oss_bucket": getattr(a, "oss_bucket", None),
                    "oss_key": getattr(a, "oss_key", None),
                    "error": str(e),
                }
            )

    return {"deleted": deleted, "failed": failed}

@router.delete("/spaces/{space_id}/purge", responses={200: {"model": OkResponse}})
def purge_space(
    space_id: str,
    allow_active: bool = False,
    ctx: AuthContext = Depends(require_login),
):
    """
    Hard delete a space and ALL data inside it (documents/assets/people/links),
    plus best-effort delete OSS objects and Qdrant points for this space_id.

    - Requires owner role
    - Irreversible
    """
    if ctx.is_admin_bypass:
        raise HTTPException(status_code=400, detail="Admin bypass cannot purge space")
    assert ctx.user_id is not None

    sid = normalize_space_id(space_id)

    # --- Qdrant purge result (best-effort) ---
    qdrant_result = {"attempted": False, "collections": {}, "skipped_reason": None}

    with get_session() as db:
        # 1) owner check
        if not ctx.is_global_admin:
            mem = (
                db.query(SpaceMemberRow)
                .filter(SpaceMemberRow.space_id == sid, SpaceMemberRow.user_id == ctx.user_id)
                .one_or_none()
            )
            if not mem or (mem.role or "").strip().lower() != "owner":
                raise HTTPException(status_code=403, detail="Insufficient role")

        sp = db.query(SpaceRow).filter(SpaceRow.id == sid).one_or_none()
        if not sp:
            raise HTTPException(status_code=404, detail="Space not found")

        if (getattr(sp, "deleted_at", None) is None) and (not allow_active):
            raise HTTPException(
                status_code=400,
                detail="Space is not soft-deleted. Soft-delete first or pass allow_active=true.",
            )

        # 2) read assets BEFORE deleting rows (need path for OSS / IMM cleanup)
        assets_in_space = db.query(AssetRow).filter(AssetRow.space_id == sid).all()
        purgeable_uris = _collect_purgeable_oss_uris_for_space(db, sid, assets_in_space)
        purgeable_face_uris = [u for u in purgeable_uris if any(str(getattr(a, "path", "") or "") == u and _is_image_asset_for_face_cleanup(a) for a in assets_in_space)]

        # 3) delete IMM file meta for purgeable image URIs (best-effort)
        imm_result = {
            "attempted": False,
            "requested": len(purgeable_face_uris),
            "ok": None,
            "batches": 0,
            "results": [],
            "failed": [],
            "skipped_reason": None,
        }
        if purgeable_face_uris and settings.imm_project_name and settings.imm_dataset_name:
            try:
                imm_result["attempted"] = True
                imm_result = {
                    **imm_result,
                    **imm_client.chunked_batch_delete_file_meta(
                        project_name=settings.imm_project_name,
                        dataset_name=settings.imm_dataset_name,
                        uris=purgeable_face_uris,
                    ),
                }
            except Exception as e:
                imm_result["attempted"] = True
                imm_result["failed"] = [{"uris": purgeable_face_uris, "error": str(e)}]
        elif not purgeable_face_uris:
            imm_result["skipped_reason"] = "no_purgeable_face_uris"
        else:
            imm_result["skipped_reason"] = "imm_not_configured"

        # 4) delete OSS objects (best-effort, only globally-unreferenced URIs)
        oss_result = _delete_oss_objects_by_uris(purgeable_uris)

        # 5) delete Qdrant points by space_id (best-effort)
        # We try all known collections. Missing collections are ignored.
        try:
            cols = [
                getattr(settings, "qdrant_content_collection", "rag_content"),
                getattr(settings, "qdrant_image_collection", "rag_images"),
                getattr(settings, "qdrant_caption_collection", "rag_captions"),
                getattr(settings, "qdrant_people_collection", "rag_people"),
            ]
            qdrant_result["attempted"] = True
            for col in cols:
                try:
                    ok_or_missing = delete_space_points(col, sid)
                    # True=deleted request success, False=collection missing (ignored)
                    qdrant_result["collections"][col] = ("deleted" if ok_or_missing else "missing_ignored")
                except Exception as e:
                    qdrant_result["collections"][col] = f"error: {e}"
        except Exception as e:
            qdrant_result["attempted"] = False
            qdrant_result["skipped_reason"] = str(e)

        # 6) DB hard delete (order matters)
        # --- stories related ---
        n_story_assets = (
            db.query(StoryAssetRow)
            .filter(StoryAssetRow.space_id == sid)
            .delete(synchronize_session=False)
        )
        n_story_documents = (
            db.query(StoryDocumentRow)
            .filter(StoryDocumentRow.space_id == sid)
            .delete(synchronize_session=False)
        )
        n_stories = (
            db.query(StoryRow)
            .filter(StoryRow.space_id == sid)
            .delete(synchronize_session=False)
        )

        # --- assets related ---
        n_asset_face_overrides = (
            db.query(AssetFaceOverrideRow)
            .filter(AssetFaceOverrideRow.space_id == sid)
            .delete(synchronize_session=False)
        )
        n_asset_people = (
            db.query(AssetPersonRow)
            .filter(AssetPersonRow.space_id == sid)
            .delete(synchronize_session=False)
        )
        n_asset_faces = (
            db.query(AssetFaceRow)
            .filter(AssetFaceRow.space_id == sid)
            .delete(synchronize_session=False)
        )
        n_asset_vectors = (
            db.query(AssetVectorRow)
            .filter(AssetVectorRow.space_id == sid)
            .delete(synchronize_session=False)
        )
        n_assets = (
            db.query(AssetRow)
            .filter(AssetRow.space_id == sid)
            .delete(synchronize_session=False)
        )

        # --- people related ---
        n_person_cluster_links = (
            db.query(PersonClusterLinkRow)
            .filter(PersonClusterLinkRow.space_id == sid)
            .delete(synchronize_session=False)
        )
        n_person_clusters = (
            db.query(PersonClusterRow)
            .filter(PersonClusterRow.space_id == sid)
            .delete(synchronize_session=False)
        )
        n_document_people = (
            db.query(DocumentPersonRow)
            .filter(DocumentPersonRow.space_id == sid)
            .delete(synchronize_session=False)
        )
        n_person_relations = (
            db.query(PersonRelationRow)
            .filter(PersonRelationRow.space_id == sid)
            .delete(synchronize_session=False)
        )
        n_members = (
            db.query(SpaceMemberRow)
            .filter(SpaceMemberRow.space_id == sid)
            .delete(synchronize_session=False)
        )
        n_people = (
            db.query(PersonRow)
            .filter(PersonRow.space_id == sid)
            .delete(synchronize_session=False)
        )

        # --- documents related ---
        # vectors -> chunks -> documents
        n_vectors = (
            db.query(VectorRow)
            .filter(VectorRow.space_id == sid)
            .delete(synchronize_session=False)
        )
        n_chunks = (
            db.query(ChunkRow)
            .filter(ChunkRow.space_id == sid)
            .delete(synchronize_session=False)
        )
        n_documents = (
            db.query(DocumentRow)
            .filter(DocumentRow.space_id == sid)
            .delete(synchronize_session=False)
        )

        # --- invites ---
        n_invites = 0
        try:
            if SpaceInviteRow is not None:
                n_invites = (
                    db.query(SpaceInviteRow)
                    .filter(SpaceInviteRow.space_id == sid)
                    .delete(synchronize_session=False)
                )
        except Exception:
            n_invites = 0

        # --- delete space row ---
        db.delete(sp)
        db.commit()

        clustering_result = {
            "attempted": False,
            "result": None,
            "error": None,
            "skipped_reason": None,
        }
        if imm_result.get("attempted") and (imm_result.get("requested") or 0) > 0 and settings.imm_project_name and settings.imm_dataset_name:
            try:
                clustering_result["attempted"] = True
                clustering_result["result"] = imm_client.create_figure_clustering_task(
                    project_name=settings.imm_project_name,
                    dataset_name=settings.imm_dataset_name,
                )
            except Exception as e:
                clustering_result["attempted"] = True
                clustering_result["error"] = str(e)
        elif (imm_result.get("requested") or 0) <= 0:
            clustering_result["skipped_reason"] = "no_purgeable_face_uris"
        else:
            clustering_result["skipped_reason"] = "imm_not_configured"

        return {
            "ok": True,
            "space_id": sid,
            "purged": True,
            "deleted_counts": {
                "stories": int(n_stories or 0),
                "story_assets": int(n_story_assets or 0),
                "story_documents": int(n_story_documents or 0),
                "documents": int(n_documents or 0),
                "chunks": int(n_chunks or 0),
                "vectors": int(n_vectors or 0),
                "assets": int(n_assets or 0),
                "asset_faces": int(n_asset_faces or 0),
                "asset_people": int(n_asset_people or 0),
                "asset_vectors": int(n_asset_vectors or 0),
                "asset_face_overrides": int(n_asset_face_overrides or 0),
                "people": int(n_people or 0),
                "person_clusters": int(n_person_clusters or 0),
                "person_cluster_links": int(n_person_cluster_links or 0),
                "space_members": int(n_members or 0),
                "space_invites": int(n_invites or 0),
            },
            "oss": oss_result,
            "imm": imm_result,
            "clustering": clustering_result,
            "qdrant": qdrant_result,
            "note": "UserRow has no space_id column; membership is stored in space_members which is deleted.",
        }
