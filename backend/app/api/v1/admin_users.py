# app/api/v1/admin_users.py
from __future__ import annotations

from datetime import datetime
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func

from app.core.auth import AuthContext, require_global_admin
from app.core.auth_admin import write_audit_log
from app.core.storage.db import get_session
from app.core.storage.models import (
    SpaceInviteRow,
    SpaceMemberRow,
    SpaceRow,
    StoryRow,
    UserOnboardingRow,
    UserRow,
    UserSessionRow,
)

from app.api.v1.openapi_models import (
    AdminUserDisableResponse,
    AdminUserGlobalAdminFlagResponse,
    AdminUserDeleteResponse,
)


router = APIRouter(tags=["admin"])


class UserSpaceOut(BaseModel):
    space_id: str
    name: str
    role: str
    is_deleted: bool
    owner_count: int
    sole_owner: bool


class UserOut(BaseModel):
    id: str
    email: str
    created_at: datetime

    is_global_admin: bool
    is_disabled: bool
    disabled_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None
    spaces: List[UserSpaceOut] = Field(default_factory=list)


def _to_user_out(u: UserRow, spaces: Optional[List[UserSpaceOut]] = None) -> UserOut:
    return UserOut(
        id=u.id,
        email=u.email,
        created_at=u.created_at,
        is_global_admin=bool(getattr(u, "is_global_admin", False)),
        is_disabled=bool(getattr(u, "is_disabled", False)),
        disabled_at=getattr(u, "disabled_at", None),
        deleted_at=getattr(u, "deleted_at", None),
        spaces=spaces or [],
    )


def _user_spaces_for_admin(db, user_id: str) -> List[UserSpaceOut]:
    rows = (
        db.query(SpaceMemberRow, SpaceRow)
        .join(SpaceRow, SpaceRow.id == SpaceMemberRow.space_id)
        .filter(SpaceMemberRow.user_id == user_id)
        .order_by(SpaceMemberRow.created_at.asc())
        .all()
    )
    space_ids = [sp.id for _, sp in rows]
    owner_counts = {}
    if space_ids:
        owner_counts = {
            sid: int(count)
            for sid, count in (
                db.query(SpaceMemberRow.space_id, func.count(SpaceMemberRow.user_id))
                .filter(
                    SpaceMemberRow.space_id.in_(space_ids),
                    func.lower(SpaceMemberRow.role) == "owner",
                )
                .group_by(SpaceMemberRow.space_id)
                .all()
            )
        }

    out = []
    for mem, sp in rows:
        role = (mem.role or "viewer").strip().lower()
        owner_count = owner_counts.get(sp.id, 0)
        out.append(
            UserSpaceOut(
                space_id=sp.id,
                name=sp.name,
                role=role,
                is_deleted=getattr(sp, "deleted_at", None) is not None,
                owner_count=owner_count,
                sole_owner=role == "owner" and owner_count <= 1,
            )
        )
    return out


def _revoke_all_sessions(db, user_id: str) -> int:
    rows = (
        db.query(UserSessionRow)
        .filter(UserSessionRow.user_id == user_id, UserSessionRow.revoked_at.is_(None))
        .all()
    )
    now = datetime.utcnow()
    for s in rows:
        s.revoked_at = now
    return len(rows)


@router.get("/admin/users", response_model=List[UserOut])
def admin_list_users(
    request: Request,
    q: Optional[str] = Query(None, description="Substring match for email"),
    limit: int = Query(100, ge=1, le=500),
    ctx: AuthContext = Depends(require_global_admin),
):
    qq = (q or "").strip().lower()
    with get_session() as db:
        query = db.query(UserRow)
        if qq:
            query = query.filter(UserRow.email.like(f"%{qq}%"))
        users = query.order_by(UserRow.created_at.desc()).limit(limit).all()

    write_audit_log(
        actor_user_id=ctx.user_id,
        actor_email=ctx.email,
        action="admin_list_users",
        request=request,
        detail={"q": qq, "limit": limit},
    )
    return [_to_user_out(u) for u in users]


@router.get("/admin/users/{user_id}", response_model=UserOut)
def admin_get_user(
    user_id: str,
    request: Request,
    ctx: AuthContext = Depends(require_global_admin),
):
    with get_session() as db:
        u = db.query(UserRow).filter(UserRow.id == user_id).one_or_none()
        if not u:
            raise HTTPException(status_code=404, detail="User not found")
        spaces = _user_spaces_for_admin(db, user_id)

    write_audit_log(
        actor_user_id=ctx.user_id,
        actor_email=ctx.email,
        action="admin_get_user",
        target_type="user",
        target_id=user_id,
        request=request,
    )
    return _to_user_out(u, spaces)


@router.post("/admin/users/{user_id}/disable", responses={200: {"model": AdminUserDisableResponse}})
def admin_disable_user(
    user_id: str,
    request: Request,
    reason: Optional[str] = Query(None),
    ctx: AuthContext = Depends(require_global_admin),
):
    if ctx.user_id == user_id:
        raise HTTPException(status_code=400, detail="Cannot disable yourself")

    with get_session() as db:
        u = db.query(UserRow).filter(UserRow.id == user_id).one_or_none()
        if not u:
            raise HTTPException(status_code=404, detail="User not found")

        u.is_disabled = True
        u.disabled_at = datetime.utcnow()
        revoked = _revoke_all_sessions(db, user_id)
        db.commit()

    write_audit_log(
        actor_user_id=ctx.user_id,
        actor_email=ctx.email,
        action="admin_disable_user",
        target_type="user",
        target_id=user_id,
        request=request,
        detail={"reason": reason, "revoked_sessions": revoked},
    )
    return {"ok": True, "user_id": user_id, "is_disabled": True, "revoked_sessions": revoked}


@router.post("/admin/users/{user_id}/enable", responses={200: {"model": AdminUserDisableResponse}})
def admin_enable_user(
    user_id: str,
    request: Request,
    ctx: AuthContext = Depends(require_global_admin),
):
    with get_session() as db:
        u = db.query(UserRow).filter(UserRow.id == user_id).one_or_none()
        if not u:
            raise HTTPException(status_code=404, detail="User not found")

        u.is_disabled = False
        u.disabled_at = None
        db.commit()

    write_audit_log(
        actor_user_id=ctx.user_id,
        actor_email=ctx.email,
        action="admin_enable_user",
        target_type="user",
        target_id=user_id,
        request=request,
    )
    return {"ok": True, "user_id": user_id, "is_disabled": False}


@router.post("/admin/users/{user_id}/grant_global_admin", responses={200: {"model": AdminUserGlobalAdminFlagResponse}})
def admin_grant_global_admin(
    user_id: str,
    request: Request,
    ctx: AuthContext = Depends(require_global_admin),
):
    with get_session() as db:
        u = db.query(UserRow).filter(UserRow.id == user_id).one_or_none()
        if not u:
            raise HTTPException(status_code=404, detail="User not found")
        u.is_global_admin = True
        db.commit()

    write_audit_log(
        actor_user_id=ctx.user_id,
        actor_email=ctx.email,
        action="admin_grant_global_admin",
        target_type="user",
        target_id=user_id,
        request=request,
    )
    return {"ok": True, "user_id": user_id, "is_global_admin": True}


@router.post("/admin/users/{user_id}/revoke_global_admin", responses={200: {"model": AdminUserGlobalAdminFlagResponse}})
def admin_revoke_global_admin(
    user_id: str,
    request: Request,
    ctx: AuthContext = Depends(require_global_admin),
):
    # English: Prevent self-lockout.
    if ctx.user_id == user_id:
        raise HTTPException(status_code=400, detail="Cannot revoke yourself")

    with get_session() as db:
        u = db.query(UserRow).filter(UserRow.id == user_id).one_or_none()
        if not u:
            raise HTTPException(status_code=404, detail="User not found")

        # English: Idempotent behavior.
        if not bool(getattr(u, "is_global_admin", False)):
            write_audit_log(
                actor_user_id=ctx.user_id,
                actor_email=ctx.email,
                action="admin_revoke_global_admin_noop",
                target_type="user",
                target_id=user_id,
                request=request,
            )
            return {"ok": True, "user_id": user_id, "is_global_admin": False, "noop": True}

        # English: Prevent removing the last global admin.
        admin_count = db.query(UserRow).filter(UserRow.is_global_admin == True).count()  # noqa: E712
        if admin_count <= 1:
            raise HTTPException(status_code=409, detail="Cannot revoke the last global admin")

        u.is_global_admin = False
        db.commit()

    write_audit_log(
        actor_user_id=ctx.user_id,
        actor_email=ctx.email,
        action="admin_revoke_global_admin",
        target_type="user",
        target_id=user_id,
        request=request,
    )
    return {"ok": True, "user_id": user_id, "is_global_admin": False}


@router.delete("/admin/users/{user_id}", responses={200: {"model": AdminUserDeleteResponse}})
def admin_delete_user(
    user_id: str,
    request: Request,
    hard: bool = Query(False, description="Hard delete (dangerous). Default is soft delete."),
    ctx: AuthContext = Depends(require_global_admin),
):
    if ctx.user_id == user_id:
        raise HTTPException(status_code=400, detail="Cannot delete yourself")

    with get_session() as db:
        u = db.query(UserRow).filter(UserRow.id == user_id).one_or_none()
        if not u:
            raise HTTPException(status_code=404, detail="User not found")

        if not hard:
            # Soft delete: disable login + mark deleted_at
            u.is_disabled = True
            u.disabled_at = datetime.utcnow()
            u.deleted_at = datetime.utcnow()
            revoked = _revoke_all_sessions(db, user_id)
            db.commit()

            write_audit_log(
                actor_user_id=ctx.user_id,
                actor_email=ctx.email,
                action="admin_soft_delete_user",
                target_type="user",
                target_id=user_id,
                request=request,
                detail={"revoked_sessions": revoked},
            )
            return {"ok": True, "user_id": user_id, "deleted": True, "mode": "soft", "revoked_sessions": revoked}

        user_spaces = _user_spaces_for_admin(db, user_id)
        blocking_spaces = [s.model_dump() for s in user_spaces if s.sole_owner]
        if blocking_spaces:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Hard delete blocked: user is the only owner of one or more spaces. Purge those spaces or add another owner first.",
                    "blocking_spaces": blocking_spaces,
                    "removable_memberships": [s.model_dump() for s in user_spaces if not s.sole_owner],
                },
            )

        deleted_memberships = (
            db.query(SpaceMemberRow)
            .filter(SpaceMemberRow.user_id == user_id)
            .delete(synchronize_session=False)
        )

        # English: Detach invite creator references before deleting user.
        # This keeps invite records while removing FK references to the deleted user.
        detached_invites = (
            db.query(SpaceInviteRow)
            .filter(SpaceInviteRow.created_by_user_id == user_id)
            .update({SpaceInviteRow.created_by_user_id: None}, synchronize_session=False)
        )

        detached_deleted_spaces = (
            db.query(SpaceRow)
            .filter(SpaceRow.deleted_by_user_id == user_id)
            .update({SpaceRow.deleted_by_user_id: None}, synchronize_session=False)
        )

        detached_stories = (
            db.query(StoryRow)
            .filter(StoryRow.created_by_user_id == user_id)
            .update({StoryRow.created_by_user_id: None}, synchronize_session=False)
        )

        deleted_onboarding = (
            db.query(UserOnboardingRow)
            .filter(UserOnboardingRow.user_id == user_id)
            .delete(synchronize_session=False)
        )

        # Delete sessions
        deleted_sessions = (
            db.query(UserSessionRow)
            .filter(UserSessionRow.user_id == user_id)
            .delete(synchronize_session=False)
        )

        # Finally delete user
        deleted_users = (
            db.query(UserRow)
            .filter(UserRow.id == user_id)
            .delete(synchronize_session=False)
        )

        db.commit()

    write_audit_log(
        actor_user_id=ctx.user_id,
        actor_email=ctx.email,
        action="admin_hard_delete_user",
        target_type="user",
        target_id=user_id,
        request=request,
        detail={
            "detached_invites": int(detached_invites or 0),
            "detached_deleted_spaces": int(detached_deleted_spaces or 0),
            "detached_stories": int(detached_stories or 0),
            "deleted_onboarding": int(deleted_onboarding or 0),
            "deleted_memberships": int(deleted_memberships or 0),
            "deleted_sessions": int(deleted_sessions or 0),
            "deleted_users": int(deleted_users or 0),
        },
    )
    return {
        "ok": True,
        "user_id": user_id,
        "deleted": True,
        "mode": "hard",
        "deleted_memberships": int(deleted_memberships or 0),
    }
