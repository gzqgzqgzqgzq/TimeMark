from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any, Callable, Tuple, List
from uuid import uuid4

from fastapi import Header, HTTPException, Request

from app.core.config import settings
from app.core.storage.db import get_session
from app.core.storage.models import UserRow, SpaceRow, SpaceMemberRow, UserSessionRow
from app.core.utils.space import normalize_space_id, DEFAULT_SPACE_ID


ROLE_LEVEL = {"viewer": 1, "editor": 2, "owner": 3}

log = logging.getLogger(__name__)


def _role_ok(actual: str, required: str) -> bool:
    return ROLE_LEVEL.get((actual or "").strip().lower(), 0) >= ROLE_LEVEL.get(required, 999)


# -------------------------
# Password hashing (PBKDF2)
# -------------------------
_PBKDF2_ITER = 200_000
_SALT_BYTES = 16
_DKLEN = 32


def hash_password(password: str) -> str:
    if not password or len(password) < 6:
        raise ValueError("Password too short (min 6 chars).")

    salt = os.urandom(_SALT_BYTES)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITER, dklen=_DKLEN)
    salt_b64 = base64.urlsafe_b64encode(salt).decode("ascii").rstrip("=")
    dk_b64 = base64.urlsafe_b64encode(dk).decode("ascii").rstrip("=")
    return f"pbkdf2_sha256${_PBKDF2_ITER}${salt_b64}${dk_b64}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algo, iters_s, salt_b64, dk_b64 = password_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iters = int(iters_s)
        salt = base64.urlsafe_b64decode(_pad_b64(salt_b64))
        dk_expected = base64.urlsafe_b64decode(_pad_b64(dk_b64))
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters, dklen=len(dk_expected))
        return hmac.compare_digest(dk, dk_expected)
    except Exception:
        return False


def _pad_b64(s: str) -> str:
    return s + "=" * ((4 - len(s) % 4) % 4)


# -------------------------
# Minimal JWT (HS256)
# -------------------------
def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64url_decode(s: str) -> bytes:
    return base64.urlsafe_b64decode(_pad_b64(s))


def jwt_encode(payload: Dict[str, Any], secret: str) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    header_b64 = _b64url(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url(sig)}"


def jwt_decode(token: str, secret: str) -> Dict[str, Any]:
    try:
        header_b64, payload_b64, sig_b64 = token.split(".", 2)
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        sig = _b64url_decode(sig_b64)

        expected = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
        if not hmac.compare_digest(sig, expected):
            raise HTTPException(status_code=401, detail="Invalid token signature")

        header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
        if header.get("alg") != "HS256":
            raise HTTPException(status_code=401, detail="Invalid token alg")

        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))

        now = int(datetime.now(timezone.utc).timestamp())
        exp = int(payload.get("exp", 0))
        if exp and now > exp:
            raise HTTPException(status_code=401, detail="Token expired")

        return payload
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")


def issue_access_token(user: UserRow) -> str:
    # Always require a real secret to sign tokens
    if not settings.jwt_secret:
        raise HTTPException(status_code=500, detail="JWT_SECRET is not configured")

    now = datetime.now(timezone.utc)
    access_ttl = int(getattr(settings, "jwt_access_ttl_s", 86400))
    payload = {
        "sub": user.id,
        "email": user.email,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=access_ttl)).timestamp()),
        "jti": uuid4().hex,
    }
    return jwt_encode(payload, settings.jwt_secret)


def _parse_bearer(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2:
        return None
    scheme, token = parts[0].lower(), parts[1].strip()
    if scheme != "bearer" or not token:
        return None
    return token


@dataclass(frozen=True)
class AuthContext:
    user: Optional[UserRow]
    is_admin_bypass: bool = False

    @property
    def user_id(self) -> Optional[str]:
        return self.user.id if self.user else None

    @property
    def email(self) -> Optional[str]:
        return self.user.email if self.user else None

    @property
    def is_global_admin(self) -> bool:
        return bool(getattr(self.user, "is_global_admin", False)) if self.user else False


def require_login(
    request: Request,
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
) -> AuthContext:
    # Optional dev/no-auth mode: still NO API-key bypass, just bypass everything when AUTH_REQUIRE_LOGIN=0
    if not getattr(settings, "auth_require_login", True):
        return AuthContext(user=None, is_admin_bypass=True)

    token = _parse_bearer(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="Missing bearer token")

    if not settings.jwt_secret:
        raise HTTPException(status_code=500, detail="JWT_SECRET is not configured")

    payload = jwt_decode(token, settings.jwt_secret)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token subject")

    with get_session() as db:
        user = db.query(UserRow).filter(UserRow.id == user_id).one_or_none()
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        # English: Block disabled/deleted users.
        if bool(getattr(user, "is_disabled", False)) or getattr(user, "deleted_at", None) is not None:
            raise HTTPException(status_code=403, detail="User is disabled")

    return AuthContext(user=user, is_admin_bypass=False)

def require_global_admin(
    request: Request,
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
) -> AuthContext:
    """
    English:
    System-wide admin dependency. Does NOT grant access to any space content automatically.
    Only protects /admin/* APIs.
    """
    ctx = require_login(request=request, authorization=authorization)
    if ctx.is_admin_bypass:
        return ctx
    if not ctx.is_global_admin:
        raise HTTPException(status_code=403, detail="Global admin required")
    return ctx


@dataclass(frozen=True)
class SpaceAuthContext:
    space_id: str
    role: str
    user: Optional[UserRow]
    is_admin_bypass: bool = False

    @property
    def user_id(self) -> Optional[str]:
        return self.user.id if self.user else None

    @property
    def email(self) -> Optional[str]:
        return self.user.email if self.user else None


def _read_space_header(request: Request, x_space_id: Optional[str]) -> Optional[str]:
    """English: read X-Space-Id from dependency-injected header or raw request headers."""
    raw = x_space_id if x_space_id is not None else request.headers.get("X-Space-Id")
    if raw is None:
        return None
    raw = str(raw).strip()
    return raw if raw else None


def require_space_role(
    required_role: str,
    *,
    require_header: bool = True,
    allow_single_space_fallback: bool = False,
    allow_deleted_space: bool = False,
) -> Callable[..., SpaceAuthContext]:
    """English:
    Space-scoped authorization dependency.

    Behavior when X-Space-Id is missing:
    - Default: always 400. Space-scoped APIs must be explicit.
    - Compatibility can be enabled per-call with require_header=False and
      allow_single_space_fallback=True, but normal application routes should not
      rely on backend guessing a space.

    Soft-deleted spaces:
    - By default, a soft-deleted space behaves like "not found" for space-scoped APIs.
    - Set allow_deleted_space=True to bypass this check (only for admin/restore flows).
    """

    def _dep(
        request: Request,
        authorization: Optional[str] = Header(default=None, alias="Authorization"),
        x_space_id: Optional[str] = Header(default=None, alias="X-Space-Id"),
    ) -> SpaceAuthContext:
        # Optional dev/no-auth mode: header-only space id, role=owner.
        # English: In dev mode, keep behavior flexible to avoid blocking local testing.
        if not getattr(settings, "auth_require_login", True):
            sid = normalize_space_id(_read_space_header(request, x_space_id))
            return SpaceAuthContext(space_id=sid, role="owner", user=None, is_admin_bypass=True)

        # English: Validate login (JWT) and load user.
        ctx = require_login(request=request, authorization=authorization)
        if ctx.is_admin_bypass:
            # Should not happen when auth_require_login=True, but keep safe.
            sid = normalize_space_id(_read_space_header(request, x_space_id))
            return SpaceAuthContext(space_id=sid, role="owner", user=None, is_admin_bypass=True)

        assert ctx.user is not None and ctx.user_id is not None
        user = ctx.user
        user_id = ctx.user_id

        raw_sid = _read_space_header(request, x_space_id)

        with get_session() as db:
            if raw_sid:
                sid = normalize_space_id(raw_sid)
                row = (
                    db.query(SpaceMemberRow, SpaceRow)
                    .join(SpaceRow, SpaceRow.id == SpaceMemberRow.space_id)
                    .filter(SpaceMemberRow.user_id == user_id, SpaceMemberRow.space_id == sid)
                    .one_or_none()
                )
                if not row:
                    raise HTTPException(status_code=403, detail="Not a member of this space")
                m, sp = row
                if (not allow_deleted_space) and getattr(sp, "deleted_at", None) is not None:
                    raise HTTPException(status_code=404, detail="Space not found")
            else:
                # Missing header
                if require_header:
                    raise HTTPException(status_code=400, detail="Missing X-Space-Id")

                rows = (
                    db.query(SpaceMemberRow, SpaceRow)
                    .join(SpaceRow, SpaceRow.id == SpaceMemberRow.space_id)
                    .filter(SpaceMemberRow.user_id == user_id)
                    .order_by(SpaceMemberRow.created_at.asc())
                    .all()
                )

                if not allow_deleted_space:
                    rows = [(m, sp) for (m, sp) in rows if getattr(sp, "deleted_at", None) is None]

                if not rows:
                    raise HTTPException(
                        status_code=400,
                        detail="No space selected (user has no space membership)",
                    )

                if len(rows) == 1 and allow_single_space_fallback:
                    m, sp = rows[0]
                    sid = m.space_id
                else:
                    # English: Never pick the first membership silently.
                    space_ids = [m.space_id for (m, _sp) in rows]
                    log.warning(
                        "Missing X-Space-Id; refusing silent fallback. "
                        "user_id=%s method=%s path=%s memberships=%s",
                        user_id,
                        getattr(request, "method", "?"),
                        getattr(getattr(request, "url", None), "path", "?"),
                        space_ids,
                    )
                    raise HTTPException(
                        status_code=400,
                        detail="Missing X-Space-Id (user has multiple spaces)",
                    )

            if not _role_ok((m.role or "").strip().lower(), required_role):
                raise HTTPException(status_code=403, detail="Insufficient role")

            role = (m.role or "viewer").strip().lower()

        return SpaceAuthContext(space_id=sid, role=role, user=user, is_admin_bypass=False)

    return _dep



def require_space_role_strict(required_role: str) -> Callable[..., SpaceAuthContext]:
    """English: strict variant that always requires X-Space-Id (no fallback)."""
    return require_space_role(required_role, require_header=True, allow_single_space_fallback=False)


# English: strict variants that always require X-Space-Id.
require_viewer_strict = require_space_role_strict("viewer")
require_editor_strict = require_space_role_strict("editor")
require_owner_strict = require_space_role_strict("owner")

# English: public aliases are strict too. Space-scoped APIs should not guess the
# target space from membership count because that produces inconsistent behavior.
require_viewer = require_viewer_strict
require_editor = require_editor_strict
require_owner = require_owner_strict


# -------------------------
# Refresh sessions (for /auth/refresh, /auth/logout)
# -------------------------
def _refresh_ttl_seconds() -> int:
    # Default: 30 days
    return int(getattr(settings, "jwt_refresh_ttl_s", 30 * 24 * 3600))


def _hash_refresh_token(raw_token: str, secret: Optional[str] = None) -> str:
    """Return a keyed hash of the refresh token.

    Compatibility note:
    - Some older call sites pass only `raw_token` (no `secret`).
      In that case we fall back to `settings.jwt_secret`.
    """
    if secret is None:
        if not settings.jwt_secret:
            raise HTTPException(status_code=500, detail="JWT_SECRET is not configured")
        secret = settings.jwt_secret
    # Store only a keyed hash, never the raw token
    return hmac.new(secret.encode("utf-8"), raw_token.encode("utf-8"), hashlib.sha256).hexdigest()


def _new_refresh_token() -> str:
    # URL-safe random token
    return secrets.token_urlsafe(48)


from typing import Tuple
from datetime import datetime

# ...

def _create_refresh_session(db, user_id: str) -> Tuple[str, str, datetime]:
    # English: returns (session_id, refresh_token_raw, refresh_expires_at)
    if not settings.jwt_secret:
        raise HTTPException(status_code=500, detail="JWT_SECRET is not configured")

    raw = _new_refresh_token()
    ttl = _refresh_ttl_seconds()
    now = datetime.utcnow()
    expires_at = now + timedelta(seconds=ttl)

    sess = UserSessionRow(
        id=uuid4().hex,
        user_id=user_id,
        refresh_token_hash=_hash_refresh_token(raw, settings.jwt_secret),
        created_at=now,
        expires_at=expires_at,
        revoked_at=None,
    )
    db.add(sess)
    db.flush()

    # IMPORTANT: keep v1/auth.py unpacking compatible
    return sess.id, raw, expires_at



def _is_session_valid(sess: Optional[UserSessionRow]) -> bool:
    if not sess:
        return False
    if sess.revoked_at is not None:
        return False
    if sess.expires_at is not None and sess.expires_at < datetime.utcnow():
        return False
    return True


def _revoke_session(sess: UserSessionRow) -> None:
    sess.revoked_at = datetime.utcnow()


def _ensure_default_space_exists(db) -> None:
    sp = db.query(SpaceRow).filter(SpaceRow.id == DEFAULT_SPACE_ID).one_or_none()
    if sp:
        return
    sp = SpaceRow(id=DEFAULT_SPACE_ID, name="Default")
    db.add(sp)
    db.flush()

# -------------------------
# Backward-compatible helpers (keep old v1/auth imports working)
# -------------------------

def _auth_jwt_secret() -> str:
    # English: return the JWT secret used for signing/verification
    if not settings.jwt_secret:
        raise HTTPException(status_code=500, detail="JWT_SECRET is not configured")
    return settings.jwt_secret


def _jwt_decode(token: str, secret: Optional[str] = None) -> Dict[str, Any]:
    # English: legacy signature wrapper for jwt_decode
    return jwt_decode(token, secret or _auth_jwt_secret())


def _read_bearer_token(request_or_authorization: Any) -> str:
    """English: legacy helper that reads Authorization header and returns bearer token.

    Compatibility note:
    - Some call sites pass a Starlette `Request`.
    - Some call sites pass the raw header string (e.g. FastAPI Header dependency).
    """
    auth_value: Optional[str]
    if hasattr(request_or_authorization, "headers"):
        auth_value = request_or_authorization.headers.get("Authorization")
    else:
        auth_value = request_or_authorization
    token = _parse_bearer(auth_value)
    if not token:
        raise HTTPException(status_code=401, detail="Missing bearer token")
    return token
