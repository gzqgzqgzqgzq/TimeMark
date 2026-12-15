from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _read(rel_path: str) -> str:
    return (ROOT / rel_path).read_text(encoding="utf-8")


def test_space_role_public_aliases_remain_strict():
    auth_src = _read("app/core/auth.py")
    assert "require_viewer = require_viewer_strict" in auth_src
    assert "require_editor = require_editor_strict" in auth_src
    assert "require_owner = require_owner_strict" in auth_src


def test_require_login_does_not_accept_api_key_bypass():
    auth_src = _read("app/core/auth.py").lower()
    assert "auth_allow_api_key_bypass" not in auth_src
    assert "x-api-key" not in auth_src


def test_debug_settings_endpoints_require_global_admin():
    main_src = _read("app/main.py")
    utility_src = _read("app/api/v1/utility.py")

    assert "require_global_admin" in main_src
    assert "def debug_settings_root(_ctx: AuthContext = Depends(require_global_admin))" in main_src
    assert "require_global_admin" in utility_src
    assert "def debug_settings(_ctx: AuthContext = Depends(require_global_admin))" in utility_src


def test_relation_routes_use_strict_space_dependencies():
    relations_src = _read("app/api/v1/relations.py")
    assert "require_viewer_strict" in relations_src
    assert "require_editor_strict" in relations_src
    assert "Depends(require_viewer_strict)" in relations_src
    assert "Depends(require_editor_strict)" in relations_src

    # English: relations should not accidentally use fallback-capable public aliases.
    assert "Depends(require_viewer)" not in relations_src
    assert "Depends(require_editor)" not in relations_src
