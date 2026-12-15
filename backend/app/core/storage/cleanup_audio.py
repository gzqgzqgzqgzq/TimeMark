"""Utilities to cleanup orphaned local audio files.

English:
- TTS audio is always written to local disk under STORAGE_DIR/assets/audio/**.
- When OSS upload is enabled, AssetRow.path becomes oss://..., and the local file becomes a cache.
- If you ever deleted AssetRow rows (or reset the DB) without deleting files on disk,
  these cached audio files will remain.

This module provides a safe cleanup routine:
- Only touches STORAGE_DIR/assets/audio/**
- Only deletes files whose sha256 (filename stem) is not referenced by ANY AssetRow.sha256
  (global dedup safety across spaces).
"""

from __future__ import annotations

import os
import re
from typing import Dict, Any, List

from app.core.config import settings
from app.core.storage.db import get_session
from app.core.storage.models import AssetRow


_SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def _audio_root() -> str:
    return os.path.join(os.path.abspath(settings.storage_dir), "assets", "audio")


def _iter_audio_files() -> List[str]:
    root = _audio_root()
    if not os.path.isdir(root):
        return []

    out: List[str] = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for fn in filenames:
            # We only care about actual files.
            p = os.path.join(dirpath, fn)
            if os.path.isfile(p):
                out.append(p)
    return out


def _sha_from_path(path: str) -> str | None:
    base = os.path.basename(path)
    stem, _ext = os.path.splitext(base)
    s = stem.strip().lower()
    if _SHA_RE.match(s):
        return s
    return None


def cleanup_orphan_audio_files(*, dry_run: bool = True, limit: int = 5000) -> Dict[str, Any]:
    """Cleanup local audio files that are not referenced by the DB.

    Args:
      dry_run: if True, do not delete; only report what would be deleted.
      limit: maximum number of files to delete (or report) in one call.

    Returns:
      { ok, dry_run, scanned, orphan_candidates, deleted, deleted_paths_sample }
    """

    files = _iter_audio_files()
    scanned = len(files)

    # Collect all referenced sha256 values in DB.
    with get_session() as db:
        referenced = set(r[0] for r in db.query(AssetRow.sha256).filter(AssetRow.sha256.isnot(None)).all())

    orphan_paths: List[str] = []
    for p in files:
        sha = _sha_from_path(p)
        if not sha:
            # Skip unexpected filenames.
            continue
        if sha not in referenced:
            orphan_paths.append(p)

    orphan_candidates = len(orphan_paths)
    to_process = orphan_paths[: max(0, int(limit or 0))]

    deleted_paths: List[str] = []
    if not dry_run:
        for p in to_process:
            try:
                os.remove(p)
                deleted_paths.append(p.replace("\\", "/"))
            except OSError:
                continue

    return {
        "ok": True,
        "dry_run": bool(dry_run),
        "storage_dir": os.path.abspath(settings.storage_dir).replace("\\", "/"),
        "audio_root": _audio_root().replace("\\", "/"),
        "scanned": scanned,
        "orphan_candidates": orphan_candidates,
        "limit": int(limit or 0),
        "would_delete": len(to_process) if dry_run else None,
        "deleted": len(deleted_paths) if not dry_run else None,
        "deleted_paths_sample": (to_process[:10] if dry_run else deleted_paths[:10]),
        "note": "Only deletes STORAGE_DIR/assets/audio/** files whose sha256 is not referenced by ANY AssetRow.sha256.",
    }
