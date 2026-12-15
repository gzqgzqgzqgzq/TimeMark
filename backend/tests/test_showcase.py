"""Run the real app with local providers, separate from unit-test stubs and user data."""

import os
from pathlib import Path
import shutil
import subprocess
import sys

from scripts.init_demo import create_config


ROOT = Path(__file__).resolve().parents[1]


def test_create_config_is_private_and_idempotent(tmp_path):
    shutil.copyfile(ROOT / ".env.example", tmp_path / ".env.example")
    assert create_config(tmp_path)
    config = tmp_path / ".env"
    before = config.read_bytes()
    assert not create_config(tmp_path)
    assert config.read_bytes() == before
    assert b"JWT_SECRET=\n" not in before
    assert b"JWT_SECRET=\n" in (ROOT / ".env.example").read_bytes().replace(b"\r\n", b"\n")


def test_showcase_round_trip(tmp_path):
    # Do not inherit the developer's API credentials, database URL, or provider flags.
    allowed = {"SYSTEMROOT", "PATH", "TMP", "TEMP", "TMPDIR", "HOME", "USERPROFILE", "WINDIR"}
    env = {k: v for k, v in os.environ.items() if k.upper() in allowed}
    env.update(PYTHONPATH=str(ROOT), PYTHONUTF8="1", TIMEMARK_TEST_ROOT=str(tmp_path))
    shutil.copyfile(ROOT / ".env.example", tmp_path / ".env.example")
    assert create_config(tmp_path)
    subprocess.run(
        [sys.executable, str(ROOT / "tests" / "showcase_scenario.py")],
        cwd=tmp_path, env=env, timeout=120, check=True,
    )


def test_reload_index_in_unicode_directory(tmp_path):
    from app.core.vectorstores.faiss_store import FaissIndex

    path = str(tmp_path / "家庭 相册" / "content.index.faiss")
    index = FaissIndex(index_path=path, dim=2)
    index.load_or_create()
    index.add([[1, 0], [0, 1]])
    restarted = FaissIndex(index_path=path, dim=2)
    restarted.load_or_create()
    assert restarted.search([1, 0], top_k=1) == ([0], [1.0])
