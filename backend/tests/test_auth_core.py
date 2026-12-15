import importlib
import sys
import types

import pytest
from fastapi import HTTPException


@pytest.fixture()
def auth_module(monkeypatch):
    fake_config = types.ModuleType("app.core.config")
    fake_config.settings = types.SimpleNamespace(
        jwt_secret="unit-test-secret",
        jwt_access_ttl_s=3600,
        auth_require_login=True,
    )

    fake_db = types.ModuleType("app.core.storage.db")
    def _unused_get_session():
        raise AssertionError("get_session should not be called in these tests")
    fake_db.get_session = _unused_get_session

    fake_models = types.ModuleType("app.core.storage.models")

    class UserRow:
        def __init__(self, id="user_1", email="u@example.com", is_global_admin=False):
            self.id = id
            self.email = email
            self.is_global_admin = is_global_admin

    fake_models.UserRow = UserRow
    fake_models.SpaceRow = type("SpaceRow", (), {})
    fake_models.SpaceMemberRow = type("SpaceMemberRow", (), {})
    fake_models.UserSessionRow = type("UserSessionRow", (), {})

    monkeypatch.setitem(sys.modules, "app.core.config", fake_config)
    monkeypatch.setitem(sys.modules, "app.core.storage.db", fake_db)
    monkeypatch.setitem(sys.modules, "app.core.storage.models", fake_models)

    sys.modules.pop("app.core.auth", None)
    mod = importlib.import_module("app.core.auth")
    return mod


def test_hash_and_verify_password_roundtrip(auth_module):
    hashed = auth_module.hash_password("abcdef")
    assert hashed.startswith("pbkdf2_sha256$")
    assert auth_module.verify_password("abcdef", hashed) is True
    assert auth_module.verify_password("wrongpass", hashed) is False


def test_hash_password_rejects_short_password(auth_module):
    with pytest.raises(ValueError):
        auth_module.hash_password("123")


def test_parse_bearer_accepts_valid_header_and_rejects_invalid(auth_module):
    assert auth_module._parse_bearer("Bearer abc.def") == "abc.def"
    assert auth_module._parse_bearer("bearer token123") == "token123"
    assert auth_module._parse_bearer("Basic xyz") is None
    assert auth_module._parse_bearer("Bearer   ") is None


def test_jwt_encode_and_decode_roundtrip(auth_module):
    token = auth_module.jwt_encode({"sub": "user_1", "exp": 4102444800}, "unit-test-secret")
    payload = auth_module.jwt_decode(token, "unit-test-secret")
    assert payload["sub"] == "user_1"


def test_jwt_decode_rejects_bad_signature(auth_module):
    token = auth_module.jwt_encode({"sub": "user_1", "exp": 4102444800}, "unit-test-secret")
    bad = token[:-1] + ("a" if token[-1] != "a" else "b")
    with pytest.raises(HTTPException) as exc:
        auth_module.jwt_decode(bad, "unit-test-secret")
    assert exc.value.status_code == 401


def test_jwt_decode_rejects_expired_token(auth_module):
    token = auth_module.jwt_encode({"sub": "user_1", "exp": 1}, "unit-test-secret")
    with pytest.raises(HTTPException) as exc:
        auth_module.jwt_decode(token, "unit-test-secret")
    assert exc.value.status_code == 401
    assert "expired" in str(exc.value.detail).lower()
