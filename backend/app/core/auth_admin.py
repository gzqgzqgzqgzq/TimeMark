from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Optional

from fastapi import Request
from sqlalchemy import inspect as sa_inspect

from app.core.config import settings
from app.core.storage.db import get_session
from app.core.storage.models import UserRow, AuditLogRow, SpaceRow, SpaceMemberRow


def _users_table_ready(db) -> bool:
    insp = sa_inspect(db.bind)

    if not insp.has_table("users"):
        return False

    cols = {c["name"] for c in insp.get_columns("users")}
    required = {"id", "email", "is_global_admin"}
    return required.issubset(cols)


def _space_tables_ready(db) -> bool:
    insp = sa_inspect(db.bind)

    required_tables = {"users", "spaces", "space_members"}
    for table_name in required_tables:
        if not insp.has_table(table_name):
            return False

    users_cols = {c["name"] for c in insp.get_columns("users")}
    spaces_cols = {c["name"] for c in insp.get_columns("spaces")}
    members_cols = {c["name"] for c in insp.get_columns("space_members")}

    return (
        {"id", "email", "password_hash", "is_global_admin"}.issubset(users_cols)
        and {"id", "name"}.issubset(spaces_cols)
        and {"space_id", "user_id", "role"}.issubset(members_cols)
    )


def ensure_legacy_default_admin() -> dict:
    """
    English:
    Idempotently create the legacy default admin account + default space
    for fresh local/dev DBs.

    Safe with foreign keys ON because creation order is:
    users -> spaces -> space_members
    """
    if not settings.legacy_default_admin_enable:
        return {"ok": False, "skipped": "LEGACY_DEFAULT_ADMIN_ENABLE is false"}

    email = (settings.legacy_default_admin_email or "").strip().lower()
    password = settings.legacy_default_admin_password or ""
    user_id = (settings.legacy_default_admin_user_id or "user_default").strip()
    space_id = (settings.legacy_default_admin_space_id or "space_default").strip()
    space_name = (settings.legacy_default_admin_space_name or "Default Space").strip()
    role = (settings.legacy_default_admin_role or "owner").strip().lower()

    if not email:
        return {"ok": False, "skipped": "LEGACY_DEFAULT_ADMIN_EMAIL is empty"}

    if not password:
        return {"ok": False, "skipped": "LEGACY_DEFAULT_ADMIN_PASSWORD is empty"}

    if role not in {"viewer", "editor", "owner"}:
        raise ValueError("LEGACY_DEFAULT_ADMIN_ROLE must be one of viewer/editor/owner")

    from app.core.auth import hash_password

    with get_session() as db:
        if not _space_tables_ready(db):
            return {"ok": False, "skipped": "users/spaces/space_members tables not initialized yet"}

        user = db.query(UserRow).filter(UserRow.email == email).one_or_none()
        if user is None:
            user = UserRow(
                id=user_id,
                email=email,
                password_hash=hash_password(password),
                is_global_admin=True,
                is_disabled=False,
            )
            db.add(user)
            db.flush()
        else:
            changed = False

            if not user.password_hash:
                user.password_hash = hash_password(password)
                changed = True

            if not user.is_global_admin:
                user.is_global_admin = True
                changed = True

            if user.is_disabled:
                user.is_disabled = False
                user.disabled_at = None
                changed = True

            if changed:
                db.flush()

        space = db.query(SpaceRow).filter(SpaceRow.id == space_id).one_or_none()
        if space is None:
            space = SpaceRow(id=space_id, name=space_name)
            db.add(space)
            db.flush()
        elif not space.name:
            space.name = space_name
            db.flush()

        membership = (
            db.query(SpaceMemberRow)
            .filter(SpaceMemberRow.space_id == space.id, SpaceMemberRow.user_id == user.id)
            .one_or_none()
        )
        if membership is None:
            membership = SpaceMemberRow(space_id=space.id, user_id=user.id, role=role)
            db.add(membership)
            db.flush()
        elif membership.role != role:
            membership.role = role
            db.flush()

        db.commit()
        return {
            "ok": True,
            "user_id": user.id,
            "email": user.email,
            "space_id": space.id,
            "role": role,
        }


def bootstrap_global_admin(email: str = "") -> dict:
    email = (email or "").strip().lower()
    if not email:
        return {"ok": False, "skipped": "BOOTSTRAP_ADMIN_EMAIL not set"}

    with get_session() as db:
        if not _users_table_ready(db):
            return {"ok": False, "skipped": "users table not initialized yet"}

        any_admin = db.query(UserRow).filter(UserRow.is_global_admin == True).first()  # noqa: E712
        if any_admin:
            return {"ok": False, "skipped": "global admin already exists"}

        user = db.query(UserRow).filter(UserRow.email == email).one_or_none()
        if not user:
            return {"ok": False, "skipped": f"user not found: {email}"}

        user.is_global_admin = True
        db.commit()
        return {"ok": True, "email": email, "user_id": user.id}


def write_audit_log(
    *,
    actor_user_id: Optional[str],
    actor_email: Optional[str],
    action: str,
    target_type: Optional[str] = None,
    target_id: Optional[str] = None,
    space_id: Optional[str] = None,
    request: Optional[Request] = None,
    detail: Optional[dict[str, Any]] = None,
) -> None:
    try:
        method = None
        path = None
        ip = None
        ua = None
        if request is not None:
            method = getattr(request, "method", None)
            path = getattr(getattr(request, "url", None), "path", None)
            ip = getattr(getattr(request, "client", None), "host", None)
            ua = request.headers.get("User-Agent")

        detail_json = json.dumps(detail, ensure_ascii=False) if detail is not None else None

        with get_session() as db:
            row = AuditLogRow(
                actor_user_id=actor_user_id,
                actor_email=actor_email,
                action=action,
                target_type=target_type,
                target_id=target_id,
                space_id=space_id,
                method=method,
                path=path,
                ip=ip,
                user_agent=ua,
                detail_json=detail_json,
                created_at=datetime.utcnow(),
            )
            db.add(row)
            db.commit()
    except Exception:
        return
