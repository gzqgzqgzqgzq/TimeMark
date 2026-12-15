# app/core/face/automation.py
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from typing import Any, Dict, Optional, List

from app.core.config import settings
from app.core.face.sync_service import FaceSyncService
from app.core.storage.db import get_session
from app.core.storage.models import AssetRow, SpaceRow

log = logging.getLogger(__name__)

_TASK: Optional[asyncio.Task] = None
_LOCK = asyncio.Lock()


def _state_path() -> str:
    storage_root = os.path.abspath(settings.storage_dir)
    os.makedirs(storage_root, exist_ok=True)
    return os.path.join(storage_root, "face_automation_state.json")


def _load_state() -> Dict[str, Any]:
    path = _state_path()
    try:
        with open(path, "r", encoding="utf-8") as f:
            obj = json.load(f)
        return obj if isinstance(obj, dict) else {}
    except FileNotFoundError:
        return {}
    except Exception:
        # English: Never crash the service due to a corrupted state file.
        return {}


def _save_state(state: Dict[str, Any]) -> None:
    path = _state_path()
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(state, ensure_ascii=False, indent=2))
        os.replace(tmp, path)
    except Exception:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass


def _asset_count() -> int:
    with get_session() as db:
        return int(db.query(AssetRow).count())


def _list_space_ids_with_assets() -> List[str]:
    """
    English:
    Return non-deleted space_ids that currently have assets.
    We only sync active spaces that still have assets to reduce useless provider calls.
    """
    with get_session() as db:
        rows = (
            db.query(AssetRow.space_id)
            .join(SpaceRow, SpaceRow.id == AssetRow.space_id)
            .filter(SpaceRow.deleted_at.is_(None))
            .distinct()
            .all()
        )
    sids = sorted({r[0] for r in rows if r and r[0]})
    return sids


def _provider_ready() -> bool:
    if settings.face_provider in ("off", "", None):
        return False

    # English: For now we only have IMM-backed provider. In future, other providers
    # may not use IMM project/dataset, but keeping this guard is still safe.
    if not settings.imm_project_name or not settings.imm_dataset_name:
        return False

    return True


async def start_face_automation() -> None:
    """Start background automation loop.

    English:
    - Only starts when FACE_AUTO_ENABLE=1
    - Single-process only. If you run multiple Uvicorn workers, each worker will start
      its own loop (duplicate tasks). In that case, keep workers=1 or implement a
      distributed lock later.
    """
    global _TASK

    if not settings.face_auto_enable:
        log.info("Face automation disabled (FACE_AUTO_ENABLE=0).")
        return

    if _TASK is not None and not _TASK.done():
        return

    _TASK = asyncio.create_task(_loop(), name="face_automation")
    log.info(
        "Face automation started: sync_interval=%ss, clustering_interval=%ss.",
        settings.face_auto_sync_interval_s,
        settings.face_auto_cluster_interval_s,
    )


async def stop_face_automation() -> None:
    global _TASK
    if _TASK is None:
        return

    try:
        _TASK.cancel()
        await _TASK
    except asyncio.CancelledError:
        pass
    finally:
        _TASK = None


async def _loop() -> None:
    svc = FaceSyncService()

    # English: Run a quick tick at startup so local DB gets populated without manual click.
    await _tick(svc, force_sync=True)

    while True:
        try:
            await asyncio.sleep(max(5, int(settings.face_auto_sync_interval_s)))
            await _tick(svc, force_sync=False)
        except asyncio.CancelledError:
            break
        except Exception:
            log.exception("Face automation loop error")


async def _tick(svc: FaceSyncService, *, force_sync: bool) -> None:
    # English: Prevent overlapping runs inside a process.
    async with _LOCK:
        if not _provider_ready():
            return

        project = settings.imm_project_name
        dataset = settings.imm_dataset_name

        now = int(time.time())
        state = _load_state()

        last_cluster_ts = int(state.get("last_clustering_ts") or 0)
        last_sync_ts = int(state.get("last_sync_ts") or 0)
        last_asset_count = int(state.get("last_asset_count") or -1)

        # ---- Decide whether to trigger clustering ----
        should_cluster = False
        cur_asset_count: Optional[int] = None

        if settings.face_auto_run_clustering:
            if now - last_cluster_ts >= int(settings.face_auto_cluster_interval_s):
                should_cluster = True

        if settings.face_auto_trigger_on_asset_change:
            # English: Heuristic - cheap and does not require schema changes.
            cur_asset_count = _asset_count()
            if last_asset_count == -1:
                # First run baseline
                state["last_asset_count"] = cur_asset_count
            elif cur_asset_count != last_asset_count:
                should_cluster = True

        if should_cluster:
            try:
                # English: Run blocking provider calls in a worker thread to avoid blocking event loop.
                res = await asyncio.to_thread(
                    svc.run_clustering,
                    project_name=project,
                    dataset_name=dataset,
                )
                state["last_clustering_ts"] = now
                state["last_clustering_result"] = res
                log.info("Face clustering triggered. result=%s", _short(res))
            except Exception:
                log.exception("Face clustering trigger failed")

        # ---- Decide whether to sync ----
        should_sync = force_sync or (now - last_sync_ts >= int(settings.face_auto_sync_interval_s)) or should_cluster
        if should_sync:
            try:
                space_ids = _list_space_ids_with_assets()

                if not space_ids:
                    # English: No assets yet; still update state so we don't look "stuck".
                    res = {"ok": True, "skipped": "no_assets"}
                    state["last_sync_ts"] = now
                    state["last_sync_result"] = res
                    log.info("Face sync skipped: no assets found.")
                else:
                    results_by_space: Dict[str, Any] = {}

                    for sid in space_ids:
                        # English: Run blocking sync in a thread to avoid blocking the async event loop.
                        r = await asyncio.to_thread(
                            svc.sync,
                            project_name=project,
                            dataset_name=dataset,
                            cluster_id=None,
                            max_clusters=int(settings.face_auto_sync_max_clusters),
                            max_results_per_query=int(settings.face_auto_sync_max_results_per_query),
                            space_id=sid,
                        )
                        results_by_space[sid] = r

                    state["last_sync_ts"] = now
                    state["last_sync_result"] = results_by_space
                    log.info("Face sync done for %d space(s). result=%s", len(space_ids), _short(results_by_space))

                    if settings.face_auto_trigger_on_asset_change:
                        if cur_asset_count is None:
                            cur_asset_count = _asset_count()
                        state["last_asset_count"] = cur_asset_count

            except Exception:
                log.exception("Face sync failed")

        _save_state(state)


def _short(obj: Any, max_len: int = 300) -> str:
    try:
        s = json.dumps(obj, ensure_ascii=False)
    except Exception:
        s = str(obj)
    return s if len(s) <= max_len else s[: max_len - 3] + "..."
