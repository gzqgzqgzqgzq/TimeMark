from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from uuid import uuid4

from app.api.v1.openapi_models import (
    AuthLoginResponse,
    AuthRegisterResponse,
    AuthRefreshResponse,
    AuthLogoutResponse,
    AuthMeResponse,
)

from app.core.storage.db import get_session
from app.core.storage.models import (
    UserRow, SpaceRow, SpaceMemberRow, UserSessionRow,
    UserOnboardingRow,
)

# Optional: invites table may be added later via migration.
try:
    from app.core.storage.models import SpaceInviteRow  # type: ignore
except Exception:  # pragma: no cover
    SpaceInviteRow = None  # type: ignore

from app.core.auth import (
    AuthContext,
    require_login,
    hash_password,
    verify_password,
    issue_access_token,
    _create_refresh_session,
    _hash_refresh_token,
    _is_session_valid,
    _revoke_session,
    _parse_bearer,
    _read_bearer_token,
    _jwt_decode,
    _auth_jwt_secret,
)


class RegisterRequest(BaseModel):
    email: str
    password: str

    # If true, create a new space and make the user owner (optional).
    create_space: bool = False
    space_name: str = "My Family"

    # If provided, join an existing space via invite code.
    join_code: Optional[str] = None



class LoginRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    # If provided, revoke this refresh session.
    refresh_token: Optional[str] = None

    # If true, revoke all sessions for current user (requires Bearer access token).
    all_sessions: bool = False


router = APIRouter(tags=["auth"])


@router.post("/auth/register", responses={200: {"model": AuthRegisterResponse}})
def auth_register(req: RegisterRequest):
    email = (req.email or "").strip().lower()
    password = req.password or ""

    if "@" not in email or "." not in email:
        raise HTTPException(status_code=400, detail="Invalid email")

    try:
        pw_hash = hash_password(password)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    with get_session() as db:
        exists = db.query(UserRow).filter(UserRow.email == email).one_or_none()
        if exists:
            raise HTTPException(status_code=409, detail="Email already registered")

        uid = uuid4().hex
        user = UserRow(id=uid, email=email, password_hash=pw_hash)
        db.add(user)
        db.flush()
        db.add(UserOnboardingRow(user_id=uid))

        joined_space_id: Optional[str] = None

        # Option A: create a new space (optional)
        if bool(req.create_space):
            sid = f"space_{uuid4().hex[:12]}"
            sp = SpaceRow(id=sid, name=(req.space_name or "My Family"))
            db.add(sp)
            db.flush()
            db.add(SpaceMemberRow(space_id=sid, user_id=uid, role="owner"))
            joined_space_id = sid

        # Option B: join existing space via invite code
        elif req.join_code:
            if SpaceInviteRow is None:
                raise HTTPException(status_code=501, detail="Invite feature not enabled (missing SpaceInviteRow migration)")
            code = (req.join_code or "").strip()
            inv = db.query(SpaceInviteRow).filter(SpaceInviteRow.code == code).one_or_none()
            if not inv:
                raise HTTPException(status_code=400, detail="Invalid invite code")
            if getattr(inv, "expires_at", None) and datetime.utcnow() > inv.expires_at:
                raise HTTPException(status_code=400, detail="Invite code expired")
            if int(getattr(inv, "used_count", 0)) >= int(getattr(inv, "max_uses", 1)):
                raise HTTPException(status_code=400, detail="Invite code exceeded max uses")

            exists_m = (
                db.query(SpaceMemberRow)
                .filter(SpaceMemberRow.space_id == inv.space_id, SpaceMemberRow.user_id == uid)
                .one_or_none()
            )
            if not exists_m:
                db.add(SpaceMemberRow(space_id=inv.space_id, user_id=uid, role=(inv.role or "viewer")))
            inv.used_count = int(getattr(inv, "used_count", 0)) + 1
            joined_space_id = inv.space_id

        _sess_id, refresh_token, refresh_expires_at = _create_refresh_session(db, uid)
        db.commit()
        token = issue_access_token(user)

        spaces = (
            db.query(SpaceRow)
            .join(SpaceMemberRow, SpaceMemberRow.space_id == SpaceRow.id)
            .filter(SpaceMemberRow.user_id == uid)
            .filter(SpaceRow.deleted_at.is_(None))
            .all()
        )

        return {
            "ok": True,
            "user_id": uid,
            "email": email,
            "access_token": token,
            "token_type": "bearer",
            "refresh_token": refresh_token,
            "refresh_expires_at": refresh_expires_at.isoformat() + "Z",
            "spaces": [{"space_id": s.id, "name": s.name} for s in spaces],
            "active_space_id": joined_space_id,
        }


@router.post("/auth/login", responses={200: {"model": AuthLoginResponse}})
def auth_login(req: LoginRequest):
    email = (req.email or "").strip().lower()
    password = req.password or ""

    with get_session() as db:
        user = db.query(UserRow).filter(UserRow.email == email).one_or_none()
        if not user or not user.password_hash:
            raise HTTPException(status_code=401, detail="Invalid email or password")

        if not verify_password(password, user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid email or password")

        # ---- ADD: block disabled/deleted users ----
        if getattr(user, "deleted_at", None) is not None:
            raise HTTPException(status_code=403, detail="User deleted")
        if getattr(user, "is_disabled", False):
            raise HTTPException(status_code=403, detail="User disabled")
        # ------------------------------------------

        token = issue_access_token(user)

        _sess_id, refresh_token, refresh_expires_at = _create_refresh_session(db, user.id)
        db.commit()

        spaces = (
            db.query(SpaceRow)
            .join(SpaceMemberRow, SpaceMemberRow.space_id == SpaceRow.id)
            .filter(SpaceMemberRow.user_id == user.id)
            .filter(SpaceRow.deleted_at.is_(None))
            .all()
        )

        return {
            "ok": True,
            "user_id": user.id,
            "email": user.email,
            "access_token": token,
            "token_type": "bearer",
            "refresh_token": refresh_token,
            "refresh_expires_at": refresh_expires_at.isoformat() + "Z",
            "spaces": [{"space_id": s.id, "name": s.name} for s in spaces],
        }


@router.post("/auth/refresh", responses={200: {"model": AuthRefreshResponse}})
def auth_refresh(req: RefreshRequest):
    """
    English:
    Exchange a valid refresh token for a new access token.
    Security: refresh token is rotated (old session revoked).
    """
    raw = (req.refresh_token or "").strip()
    if not raw:
        raise HTTPException(status_code=400, detail="refresh_token required")

    token_hash = _hash_refresh_token(raw)

    with get_session() as db:
        sess = db.query(UserSessionRow).filter(UserSessionRow.refresh_token_hash == token_hash).one_or_none()
        if not sess or not _is_session_valid(sess):
            raise HTTPException(status_code=401, detail="Invalid refresh token")

        user = db.query(UserRow).filter(UserRow.id == sess.user_id).one_or_none()
        if not user:
            raise HTTPException(status_code=401, detail="Invalid refresh token")

        # ---- ADD: block disabled/deleted users (and revoke this session) ----
        if getattr(user, "deleted_at", None) is not None or getattr(user, "is_disabled", False):
            _revoke_session(sess)
            db.commit()
            raise HTTPException(status_code=403, detail="User disabled or deleted")
        # -------------------------------------------------------------------

        # Rotate refresh token: revoke old session, create a new session.
        _revoke_session(sess)
        _new_sess_id, new_refresh_token, new_refresh_expires_at = _create_refresh_session(db, user.id)
        db.commit()

        access = issue_access_token(user)

        spaces = (
            db.query(SpaceRow)
            .join(SpaceMemberRow, SpaceMemberRow.space_id == SpaceRow.id)
            .filter(SpaceMemberRow.user_id == user.id)
            .filter(SpaceRow.deleted_at.is_(None))
            .all()
        )

        return {
            "ok": True,
            "user_id": user.id,
            "email": user.email,
            "access_token": access,
            "token_type": "bearer",
            "refresh_token": new_refresh_token,
            "refresh_expires_at": new_refresh_expires_at.isoformat() + "Z",
            "spaces": [{"space_id": s.id, "name": s.name} for s in spaces],
        }


@router.post("/auth/logout", responses={200: {"model": AuthLogoutResponse}})
def auth_logout(
    req: LogoutRequest,
    authorization: Optional[str] = Header(None, alias="Authorization"),
):
    """
    English:
    - If all_sessions=true: revoke all refresh sessions for current user (requires Bearer access token).
    - Else: revoke the refresh token session provided in body (Bearer is optional).
    """
    # English: parse bearer token if present; do NOT throw if header is missing.
    bearer = _parse_bearer(authorization)

    bearer_user_id: Optional[str] = None
    if bearer:
        payload = _jwt_decode(bearer, secret=_auth_jwt_secret())
        bearer_user_id = str(payload.get("sub") or "") or None

    with get_session() as db:
        if bool(req.all_sessions):
            if not bearer_user_id:
                raise HTTPException(status_code=401, detail="Bearer access token required for all_sessions=true")

            now = datetime.utcnow()
            q = db.query(UserSessionRow).filter(
                UserSessionRow.user_id == bearer_user_id,
                UserSessionRow.revoked_at.is_(None),
            )
            count = q.update({UserSessionRow.revoked_at: now}, synchronize_session=False)
            db.commit()
            return {"ok": True, "revoked": int(count)}

        raw = (req.refresh_token or "").strip()
        if not raw:
            raise HTTPException(status_code=400, detail="refresh_token required unless all_sessions=true")

        token_hash = _hash_refresh_token(raw)
        sess = db.query(UserSessionRow).filter(UserSessionRow.refresh_token_hash == token_hash).one_or_none()
        if sess:
            # English: Optional binding: if bearer exists, ensure same user.
            if bearer_user_id and sess.user_id != bearer_user_id:
                db.commit()
                return {"ok": True}
            _revoke_session(sess)
            db.commit()

        return {"ok": True}


@router.get("/auth/me", responses={200: {"model": AuthMeResponse}})
def auth_me(ctx: AuthContext = Depends(require_login)):
    if ctx.is_admin_bypass:
        raise HTTPException(status_code=400, detail="Admin bypass cannot call /auth/me")

    assert ctx.user_id is not None
    with get_session() as db:
        # Re-read user to ensure latest flags (admin/disabled) are reflected.
        user = db.query(UserRow).filter(UserRow.id == ctx.user_id).one_or_none()
        if not user:
            raise HTTPException(status_code=401, detail="User not found")

        spaces = (
            db.query(SpaceRow, SpaceMemberRow)
            .join(SpaceMemberRow, SpaceMemberRow.space_id == SpaceRow.id)
            .filter(SpaceMemberRow.user_id == ctx.user_id)
            .filter(SpaceRow.deleted_at.is_(None))
            .order_by(SpaceMemberRow.created_at.asc())
            .all()
        )

        return {
            "ok": True,
            "user_id": ctx.user_id,
            "email": ctx.email,

            # English: Admin flags for UI and client-side gating.
            "is_global_admin": bool(getattr(user, "is_global_admin", False)),
            "is_disabled": bool(getattr(user, "is_disabled", False)),

            "spaces": [{"space_id": sp.id, "name": sp.name, "role": m.role} for sp, m in spaces],
        }


_STEP_COLUMNS = {
    1: "step1_capture",
    2: "step2_organize",
    3: "step3_search",
    4: "step4_stories",
    5: "step5_people",
}


@router.get("/user/onboarding-progress")
def onboarding_progress(ctx: AuthContext = Depends(require_login)):
    """Return per-user onboarding step completion."""
    if ctx.is_admin_bypass:
        return {"steps": [], "completed_percent": 0}

    assert ctx.user_id is not None

    with get_session() as db:
        row = db.query(UserOnboardingRow).filter(
            UserOnboardingRow.user_id == ctx.user_id
        ).one_or_none()

        if not row:
            row = UserOnboardingRow(user_id=ctx.user_id)
            db.add(row)
            db.commit()

        steps = [
            {"id": i, "label": label, "done": bool(getattr(row, col))}
            for i, (col, label) in zip(
                range(1, 6),
                [
                    ("step1_capture", "Capture"),
                    ("step2_organize", "Organize"),
                    ("step3_search", "Search"),
                    ("step4_stories", "Stories"),
                    ("step5_people", "People"),
                ],
            )
        ]
        done_count = sum(1 for s in steps if s["done"])
        return {
            "steps": steps,
            "completed_percent": round(done_count / len(steps) * 100),
        }


class OnboardingMarkRequest(BaseModel):
    step: int = Field(ge=1, le=5)


@router.patch("/user/onboarding-progress")
def mark_onboarding_step(
    req: OnboardingMarkRequest,
    ctx: AuthContext = Depends(require_login),
):
    """Mark a single onboarding step as done. Idempotent."""
    if ctx.is_admin_bypass:
        raise HTTPException(status_code=400, detail="Admin bypass cannot update onboarding")

    assert ctx.user_id is not None
    col_name = _STEP_COLUMNS[req.step]

    with get_session() as db:
        row = db.query(UserOnboardingRow).filter(
            UserOnboardingRow.user_id == ctx.user_id
        ).one_or_none()

        if not row:
            row = UserOnboardingRow(user_id=ctx.user_id)
            db.add(row)
            db.flush()

        setattr(row, col_name, True)
        db.commit()

        steps = [
            {"id": i, "label": label, "done": bool(getattr(row, col))}
            for i, (col, label) in zip(
                range(1, 6),
                [
                    ("step1_capture", "Capture"),
                    ("step2_organize", "Organize"),
                    ("step3_search", "Search"),
                    ("step4_stories", "Stories"),
                    ("step5_people", "People"),
                ],
            )
        ]
        done_count = sum(1 for s in steps if s["done"])
        return {
            "steps": steps,
            "completed_percent": round(done_count / len(steps) * 100),
        }
