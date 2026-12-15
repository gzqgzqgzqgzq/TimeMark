import importlib
import sys
import types
from dataclasses import dataclass
from datetime import datetime, timezone

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient


class FakeColumn:
    def __init__(self, table, key):
        self.table = table
        self.key = key

    def __eq__(self, other):
        return ("eq", self.table, self.key, other)

    def asc(self):
        return ("asc", self.table, self.key)

    def is_(self, other):
        return ("is", self.table, self.key, other)


class FakeState:
    def __init__(self):
        self.users = {}
        self.spaces = {}
        self.memberships = []


@dataclass
class FakeUser:
    id: str
    email: str = "user@example.com"
    is_global_admin: bool = False
    is_disabled: bool = False
    deleted_at: object = None


@dataclass
class FakeSpace:
    id: str
    deleted_at: object = None
    created_at: object = None


@dataclass
class FakeMember:
    user_id: str
    space_id: str
    role: str = "viewer"
    created_at: object = None


class FakeQuery:
    def __init__(self, state, targets):
        self.state = state
        self.targets = targets
        self.conditions = []

    def join(self, *args, **kwargs):
        return self

    def filter(self, *conditions):
        self.conditions.extend(conditions)
        return self

    def order_by(self, *args, **kwargs):
        return self

    def _eq_value(self, table, key):
        for cond in self.conditions:
            if isinstance(cond, tuple) and len(cond) == 4 and cond[0] == "eq" and cond[1] == table and cond[2] == key:
                value = cond[3]
                # Ignore column-to-column join predicates.
                if isinstance(value, FakeColumn):
                    continue
                return value
        return None

    def one_or_none(self):
        target_names = tuple(getattr(t, "__name__", str(t)) for t in self.targets)

        if target_names == ("UserRow",):
            user_id = self._eq_value("users", "id")
            return self.state.users.get(user_id)

        if target_names == ("SpaceMemberRow", "SpaceRow"):
            user_id = self._eq_value("space_members", "user_id")
            space_id = self._eq_value("space_members", "space_id")
            for member in self.state.memberships:
                if member.user_id == user_id and member.space_id == space_id:
                    space = self.state.spaces.get(space_id)
                    return (member, space) if space else None
            return None

        raise AssertionError(f"Unsupported one_or_none target: {target_names}")

    def all(self):
        target_names = tuple(getattr(t, "__name__", str(t)) for t in self.targets)
        if target_names == ("SpaceMemberRow", "SpaceRow"):
            user_id = self._eq_value("space_members", "user_id")
            rows = []
            for member in self.state.memberships:
                if member.user_id != user_id:
                    continue
                space = self.state.spaces.get(member.space_id)
                if space:
                    rows.append((member, space))
            return rows
        raise AssertionError(f"Unsupported all target: {target_names}")


class FakeSession:
    def __init__(self, state):
        self.state = state

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def query(self, *targets):
        return FakeQuery(self.state, targets)


@pytest.fixture()
def auth_env(monkeypatch):
    state = FakeState()

    fake_config = types.ModuleType("app.core.config")
    fake_config.settings = types.SimpleNamespace(
        jwt_secret="unit-test-secret",
        jwt_access_ttl_s=3600,
        auth_require_login=True,
    )

    fake_db = types.ModuleType("app.core.storage.db")
    fake_db.get_session = lambda: FakeSession(state)

    fake_models = types.ModuleType("app.core.storage.models")

    class UserRow(FakeUser):
        pass

    UserRow.id = FakeColumn("users", "id")

    class SpaceRow(FakeSpace):
        pass

    SpaceRow.id = FakeColumn("spaces", "id")
    SpaceRow.deleted_at = FakeColumn("spaces", "deleted_at")

    class SpaceMemberRow(FakeMember):
        pass

    SpaceMemberRow.user_id = FakeColumn("space_members", "user_id")
    SpaceMemberRow.space_id = FakeColumn("space_members", "space_id")
    SpaceMemberRow.created_at = FakeColumn("space_members", "created_at")

    class UserSessionRow:
        pass

    fake_models.UserRow = UserRow
    fake_models.SpaceRow = SpaceRow
    fake_models.SpaceMemberRow = SpaceMemberRow
    fake_models.UserSessionRow = UserSessionRow

    monkeypatch.setitem(sys.modules, "app.core.config", fake_config)
    monkeypatch.setitem(sys.modules, "app.core.storage.db", fake_db)
    monkeypatch.setitem(sys.modules, "app.core.storage.models", fake_models)

    sys.modules.pop("app.core.auth", None)
    auth_module = importlib.import_module("app.core.auth")
    return types.SimpleNamespace(auth=auth_module, state=state, models=fake_models)


@pytest.fixture()
def auth_client(auth_env):
    auth = auth_env.auth
    app = FastAPI()

    @app.get("/viewer")
    def viewer(ctx=Depends(auth.require_viewer)):
        return {"space_id": ctx.space_id, "role": ctx.role, "user_id": ctx.user_id}

    @app.post("/editor")
    def editor(ctx=Depends(auth.require_editor)):
        return {"space_id": ctx.space_id, "role": ctx.role}

    @app.post("/owner")
    def owner(ctx=Depends(auth.require_owner)):
        return {"space_id": ctx.space_id, "role": ctx.role}

    @app.get("/compat-fallback")
    def compat_fallback(
        ctx=Depends(
            auth.require_space_role(
                "viewer",
                require_header=False,
                allow_single_space_fallback=True,
            )
        )
    ):
        return {"space_id": ctx.space_id, "role": ctx.role}

    @app.get("/global-admin")
    def global_admin(ctx=Depends(auth.require_global_admin)):
        return {"user_id": ctx.user_id, "is_global_admin": ctx.is_global_admin}

    return TestClient(app)


def _token(auth, user_id="u1"):
    return auth.jwt_encode({"sub": user_id, "exp": 4102444800}, "unit-test-secret")


def _auth_headers(auth, user_id="u1", space_id="space_a"):
    return {
        "Authorization": f"Bearer {_token(auth, user_id)}",
        "X-Space-Id": space_id,
    }


def _seed_user_space(auth_env, *, user_id="u1", space_id="space_a", role="viewer", is_global_admin=False, deleted_space=False, disabled=False):
    state = auth_env.state
    state.users[user_id] = FakeUser(
        id=user_id,
        email=f"{user_id}@example.com",
        is_global_admin=is_global_admin,
        is_disabled=disabled,
    )
    state.spaces[space_id] = FakeSpace(
        id=space_id,
        deleted_at=(datetime.now(timezone.utc) if deleted_space else None),
    )
    state.memberships.append(FakeMember(user_id=user_id, space_id=space_id, role=role))


def test_space_api_requires_bearer_token(auth_env, auth_client):
    res = auth_client.get("/viewer", headers={"X-Space-Id": "space_a"})
    assert res.status_code == 401
    assert "bearer" in res.json()["detail"].lower()


def test_api_key_header_does_not_bypass_login(auth_env, auth_client):
    res = auth_client.get("/viewer", headers={"X-API-Key": "dev-key", "X-Space-Id": "space_a"})
    assert res.status_code == 401
    assert "bearer" in res.json()["detail"].lower()


def test_space_api_requires_explicit_space_header_even_for_single_membership(auth_env, auth_client):
    _seed_user_space(auth_env, role="viewer")
    res = auth_client.get("/viewer", headers={"Authorization": f"Bearer {_token(auth_env.auth)}"})
    assert res.status_code == 400
    assert "X-Space-Id" in res.json()["detail"]


def test_viewer_can_read_own_space(auth_env, auth_client):
    _seed_user_space(auth_env, role="viewer")
    res = auth_client.get("/viewer", headers=_auth_headers(auth_env.auth, space_id="space_a"))
    assert res.status_code == 200
    assert res.json() == {"space_id": "space_a", "role": "viewer", "user_id": "u1"}


def test_user_cannot_access_space_where_they_are_not_a_member(auth_env, auth_client):
    _seed_user_space(auth_env, role="owner", space_id="space_a")
    auth_env.state.spaces["space_b"] = FakeSpace(id="space_b")

    res = auth_client.get("/viewer", headers=_auth_headers(auth_env.auth, space_id="space_b"))
    assert res.status_code == 403
    assert "not a member" in res.json()["detail"].lower()


def test_deleted_space_is_hidden_from_normal_space_apis(auth_env, auth_client):
    _seed_user_space(auth_env, role="owner", deleted_space=True)
    res = auth_client.get("/viewer", headers=_auth_headers(auth_env.auth, space_id="space_a"))
    assert res.status_code == 404
    assert "space not found" in res.json()["detail"].lower()


def test_viewer_cannot_call_editor_or_owner_endpoints(auth_env, auth_client):
    _seed_user_space(auth_env, role="viewer")

    editor_res = auth_client.post("/editor", headers=_auth_headers(auth_env.auth, space_id="space_a"))
    owner_res = auth_client.post("/owner", headers=_auth_headers(auth_env.auth, space_id="space_a"))

    assert editor_res.status_code == 403
    assert owner_res.status_code == 403
    assert "insufficient role" in editor_res.json()["detail"].lower()


def test_editor_can_edit_but_cannot_manage_owner_endpoints(auth_env, auth_client):
    _seed_user_space(auth_env, role="editor")

    editor_res = auth_client.post("/editor", headers=_auth_headers(auth_env.auth, space_id="space_a"))
    owner_res = auth_client.post("/owner", headers=_auth_headers(auth_env.auth, space_id="space_a"))

    assert editor_res.status_code == 200
    assert editor_res.json()["role"] == "editor"
    assert owner_res.status_code == 403


def test_owner_can_access_owner_endpoint(auth_env, auth_client):
    _seed_user_space(auth_env, role="owner")
    res = auth_client.post("/owner", headers=_auth_headers(auth_env.auth, space_id="space_a"))
    assert res.status_code == 200
    assert res.json()["role"] == "owner"


def test_disabled_user_token_is_rejected(auth_env, auth_client):
    _seed_user_space(auth_env, role="owner", disabled=True)
    res = auth_client.get("/viewer", headers=_auth_headers(auth_env.auth, space_id="space_a"))
    assert res.status_code == 403
    assert "disabled" in res.json()["detail"].lower()


def test_global_admin_dependency_rejects_normal_user(auth_env, auth_client):
    _seed_user_space(auth_env, role="owner", is_global_admin=False)
    res = auth_client.get("/global-admin", headers={"Authorization": f"Bearer {_token(auth_env.auth)}"})
    assert res.status_code == 403
    assert "global admin" in res.json()["detail"].lower()


def test_global_admin_dependency_accepts_global_admin(auth_env, auth_client):
    _seed_user_space(auth_env, role="viewer", is_global_admin=True)
    res = auth_client.get("/global-admin", headers={"Authorization": f"Bearer {_token(auth_env.auth)}"})
    assert res.status_code == 200
    assert res.json() == {"user_id": "u1", "is_global_admin": True}


def test_explicit_compat_fallback_only_works_for_single_space(auth_env, auth_client):
    _seed_user_space(auth_env, role="viewer", space_id="space_a")
    headers = {"Authorization": f"Bearer {_token(auth_env.auth)}"}

    single_res = auth_client.get("/compat-fallback", headers=headers)
    assert single_res.status_code == 200
    assert single_res.json()["space_id"] == "space_a"

    auth_env.state.spaces["space_b"] = FakeSpace(id="space_b")
    auth_env.state.memberships.append(FakeMember(user_id="u1", space_id="space_b", role="viewer"))

    multi_res = auth_client.get("/compat-fallback", headers=headers)
    assert multi_res.status_code == 400
    assert "X-Space-Id" in multi_res.json()["detail"]
