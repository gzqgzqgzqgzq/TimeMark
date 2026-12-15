/**
 * Admin utilities and delete endpoints.
 *
 * Phase1-Part5:
 * - Admin endpoints now go through typed contract wrappers (apiContract.ts)
 * - Delete document / asset remains on the existing request helpers (will be migrated later)
 */

import { ref } from "vue";

import {
  apiAdminRebuildContent,
  apiAdminRebuildImages,
  apiAdminRebuildCaptions,
  apiAdminCleanupAudio,
  apiListSpaces,
  apiSoftDeleteSpace,
  apiRestoreSpace,
  apiDeleteDocument,
  apiDeleteAsset,
  apiListAllSpaceAssets,
  apiListSpaceDocuments,
  apiListAudioAssets,
  apiAdminMetaRagRecent,
  apiAdminMetaRagGet,
  apiAdminMetaRagClear,
  apiPurgeSpace,
} from "../../apiContract";

export function createAdmin(ctx) {


// --- Meta-RAG Debug (Phase4) ---
const metaRagLimit = ref(50);
const metaRagKind = ref(""); // "" | "answer" | "prepare"
const metaRagSpaceId = ref("");
const metaRagItems = ref([]);
const metaRagSelectedId = ref("");
const metaRagSelected = ref(null);

function _normalizeMetaRagItems(arr) {
  const out = [];
  for (const x of arr || []) {
    const id = x?.debug_id || x?.id;
    if (!id) continue;
    out.push({
      debug_id: id,
      created_at: x?.created_at || x?.ts || x?.time || null,
      kind: x?.kind || null,
      space_id: x?.space_id || null,
      route: x?.route || x?.strategy?.route || x?.trace?.route || null,
      policy: x?.policy || x?.strategy?.policy || x?.trace?.retrieval_plan?.policy || null,
      query: x?.query || x?.original_query || x?.trace?.original_query || null,
      _raw: x,
    });
  }
  return out;
}

async function doAdminMetaRagRecent() {
  ctx.adminBusy.value = true;
  try {
    const q = {
      limit: Math.max(1, Math.min(200, Number(metaRagLimit.value || 50))),
      space_id: String(metaRagSpaceId.value || "").trim() || undefined,
      kind: String(metaRagKind.value || "").trim() || undefined,
    };
    const res = await apiAdminMetaRagRecent(ctx.cfg.value, q);
    ctx.setOk(res);

    const items = res?.items || res?.results || res?.records || [];
    metaRagItems.value = _normalizeMetaRagItems(items);
  } catch (e) {
    ctx.setErr(e);
  } finally {
    ctx.adminBusy.value = false;
  }
}

async function doAdminMetaRagGet(debugIdMaybe) {
  const did = String(debugIdMaybe || metaRagSelectedId.value || "").trim();
  if (!did) return;
  ctx.adminBusy.value = true;
  try {
    const res = await apiAdminMetaRagGet(ctx.cfg.value, did);
    ctx.setOk(res);
    metaRagSelectedId.value = did;
    metaRagSelected.value = res;
  } catch (e) {
    ctx.setErr(e);
  } finally {
    ctx.adminBusy.value = false;
  }
}

async function doAdminMetaRagClear() {
  const ok = window.confirm("Clear Meta-RAG debug buffer? (in-memory only)");
  if (!ok) return;
  ctx.adminBusy.value = true;
  try {
    const res = await apiAdminMetaRagClear(ctx.cfg.value);
    ctx.setOk(res);
    metaRagItems.value = [];
    metaRagSelectedId.value = "";
    metaRagSelected.value = null;
  } catch (e) {
    ctx.setErr(e);
  } finally {
    ctx.adminBusy.value = false;
  }
}

  // --- Space management (soft delete / restore) ---
  // English: Keep this on the Admin page, not in Auth modal, to avoid clutter.
  const spaceMgmtIncludeDeleted = ref(false);
  const spaceMgmtTargetSpaceId = ref("");
  const spaceMgmtSpaces = ref([]);

  function _normalizeSpacesForMgmt(arr) {
    const out = [];
    for (const x of arr || []) {
      const sid = x?.space_id || x?.id;
      if (!sid) continue;
      out.push({
        space_id: sid,
        name: x?.name || x?.title || sid,
        role: x?.role || x?.member_role || null,
        is_deleted: !!(x?.is_deleted ?? x?.deleted ?? false),
        deleted_at: x?.deleted_at || null,
        purge_at: x?.purge_at || x?.hard_delete_at || null,
      });
    }
    return out;
  }

  async function doAdminListSpacesForMgmt() {
    ctx.adminBusy.value = true;
    try {
      const res = await apiListSpaces(ctx.cfg.value, {
        include_deleted: !!spaceMgmtIncludeDeleted.value,
      });
      ctx.setOk(res);

      const arr = res?.results || res?.spaces || res?.items || [];
      spaceMgmtSpaces.value = _normalizeSpacesForMgmt(arr);
    } catch (e) {
      ctx.setErr(e);
    } finally {
      ctx.adminBusy.value = false;
    }
  }

  async function doAdminSoftDeleteSpace(spaceIdMaybe) {
    ctx.adminBusy.value = true;
    try {
      const sid =
        typeof spaceIdMaybe === "string" && spaceIdMaybe.trim()
          ? spaceIdMaybe.trim()
          : String(spaceMgmtTargetSpaceId.value || "").trim();

      if (!sid) throw new Error("Please input space_id.");

      const res = await apiSoftDeleteSpace(ctx.cfg.value, sid);
      ctx.setOk(res);

      // Best-effort: refresh list so UI reflects new deleted state.
      await doAdminListSpacesForMgmt();

      // If user just deleted the active space used by the main tester, switch away to avoid breaking other calls.
      if (ctx.spaceId?.value === sid) {
        const alt = (spaceMgmtSpaces.value || []).find((s) => s?.space_id && s.space_id !== sid && !s.is_deleted);
        ctx.spaceId.value = alt?.space_id || "";
      }
    } catch (e) {
      ctx.setErr(e);
    } finally {
      ctx.adminBusy.value = false;
    }
  }

  async function doAdminRestoreSpace(spaceIdMaybe) {
    ctx.adminBusy.value = true;
    try {
      const sid =
        typeof spaceIdMaybe === "string" && spaceIdMaybe.trim()
          ? spaceIdMaybe.trim()
          : String(spaceMgmtTargetSpaceId.value || "").trim();

      if (!sid) throw new Error("Please input space_id.");

      const res = await apiRestoreSpace(ctx.cfg.value, sid);
      ctx.setOk(res);

      // Best-effort: refresh list.
      await doAdminListSpacesForMgmt();
    } catch (e) {
      ctx.setErr(e);
    } finally {
      ctx.adminBusy.value = false;
    }
  }

  async function doAdminRebuildContent() {
    ctx.adminBusy.value = true;
    try {
      const res = await apiAdminRebuildContent(ctx.cfg.value);
      ctx.setOk(res);
    } catch (e) {
      ctx.setErr(e);
    } finally {
      ctx.adminBusy.value = false;
    }
  }

  async function doAdminRebuildImages() {
    ctx.adminBusy.value = true;
    try {
      const res = await apiAdminRebuildImages(ctx.cfg.value);
      ctx.setOk(res);
    } catch (e) {
      ctx.setErr(e);
    } finally {
      ctx.adminBusy.value = false;
    }
  }

  async function doAdminRebuildCaptions() {
    ctx.adminBusy.value = true;
    try {
      const res = await apiAdminRebuildCaptions(ctx.cfg.value);
      ctx.setOk(res);
    } catch (e) {
      ctx.setErr(e);
    } finally {
      ctx.adminBusy.value = false;
    }
  }

  async function doAdminCleanupAudioOrphans() {
    ctx.adminBusy.value = true;
    try {
      const dry = !!ctx.cleanupAudioDryRun.value;
      const limit = ctx.cleanupAudioLimit.value ? Number(ctx.cleanupAudioLimit.value) : undefined;
      const res = await apiAdminCleanupAudio(ctx.cfg.value, dry, limit);
      ctx.setOk(res);
    } catch (e) {
      ctx.setErr(e);
    } finally {
      ctx.adminBusy.value = false;
    }
  }

  // ===== Existing delete utilities (still using legacy request helpers) =====

function _rawIdMaybe(value) {
  const s = String(value || "").trim();
  if (!s) return "";
  return s.includes("::") ? s.split("::").slice(1).join("::") : s;
}

function _notifyDataChanged(kind, payload = {}) {
  try {
    if (typeof window !== "undefined" && typeof window.dispatchEvent === "function") {
      window.dispatchEvent(new CustomEvent("rag-data-changed", {
        detail: { kind, ...payload },
      }));
    }
  } catch {
    // ignore UI notification failures
  }
}

async function _refreshManagedListsAfterMutation() {
  const sid = String(ctx.spaceId?.value || ctx.cfg?.value?.spaceId || "").trim();
  const cfg = ctx.cfg?.value || {};
  const tasks = [];

  if (sid && ctx.assetsItems?.value !== undefined) {
    tasks.push(
      apiListAllSpaceAssets(cfg, sid)
        .then((resp) => {
          ctx.assetsItems.value = Array.isArray(resp?.items) ? resp.items : [];
        })
        .catch(() => {})
    );
  }

  if (sid && ctx.documentsItems?.value !== undefined) {
    tasks.push(
      apiListSpaceDocuments(cfg, sid)
        .then((resp) => {
          ctx.documentsItems.value = Array.isArray(resp?.items) ? resp.items : [];
        })
        .catch(() => {})
    );
  }

  if (ctx.audioAssets?.value !== undefined) {
    tasks.push(
      apiListAudioAssets(cfg)
        .then((resp) => {
          ctx.audioAssets.value = Array.isArray(resp?.items) ? resp.items : [];
        })
        .catch(() => {})
    );
  }

  if (tasks.length) {
    await Promise.allSettled(tasks);
  }
}


// Note: Vue <button @click="fn"> passes the click event as the first arg.
// Keep this robust by reading ids from refs when arg is not a string.
async function doDeleteDocument(docIdMaybe) {
  ctx.adminBusy.value = true;
  try {
    const docId =
      typeof docIdMaybe === "string" && docIdMaybe.trim()
        ? docIdMaybe.trim()
        : String(ctx.delDocId?.value || "").trim();

    if (!docId) throw new Error("Please input document_id.");

    const params = { delete_assets: !!ctx.delDocDeleteAssets?.value };
    const res = await apiDeleteDocument(ctx.cfg.value, docId, params);

    const forcedAudioIds = Array.isArray(res?.forced_audio_asset_ids) ? res.forced_audio_asset_ids : [];
    for (const aid of forcedAudioIds) {
      const rawAid = _rawIdMaybe(aid);
      if (rawAid) ctx.revokePreviewForAsset?.(rawAid);
      ctx.revokePreviewForAsset?.(aid);
    }

    await _refreshManagedListsAfterMutation();
    _notifyDataChanged("document-delete", {
      document_id: docId,
      forced_audio_asset_ids: forcedAudioIds,
      response: res,
    });
    ctx.setOk(res);
  } catch (e) {
    ctx.setErr(e);
  } finally {
    ctx.adminBusy.value = false;
  }
}


async function doDeleteAsset(assetIdMaybe) {
  ctx.adminBusy.value = true;
  try {
    const assetId =
      typeof assetIdMaybe === "string" && assetIdMaybe.trim()
        ? assetIdMaybe.trim()
        : String(ctx.delAssetId?.value || "").trim();

    if (!assetId) throw new Error("Please input asset_id.");

    // Keep default behavior: delete only backend records unless backend is configured otherwise.
    const res = await apiDeleteAsset(ctx.cfg.value, assetId);

    // Avoid stale previews after deletion.
    try {
      ctx.revokePreviewForAsset?.(assetId);
      if (res?.asset_id_canon) ctx.revokePreviewForAsset?.(res.asset_id_canon);
    } catch {
      // ignore
    }

    await _refreshManagedListsAfterMutation();
    _notifyDataChanged("asset-delete", {
      asset_id: assetId,
      detached_document_id: res?.detached_document_id || null,
      linked_document_id: res?.linked_document_id || null,
      converted_source_audio_document: !!res?.converted_source_audio_document,
      response: res,
    });
    ctx.setOk(res);
  } catch (e) {
    ctx.setErr(e);
  } finally {
    ctx.adminBusy.value = false;
  }
}

  async function doAdminPurgeSpace(spaceIdMaybe) {
    ctx.adminBusy.value = true;
    try {
      const sid =
          typeof spaceIdMaybe === "string" && spaceIdMaybe.trim()
              ? spaceIdMaybe.trim()
              : String(spaceMgmtTargetSpaceId.value || "").trim();

      if (!sid) throw new Error("Please input space_id.");

      const res = await apiPurgeSpace(ctx.cfg.value, sid);
      ctx.setOk(res);

      // Best-effort refresh (可能 purge 后空间直接消失)
      await doAdminListSpacesForMgmt();

      if (ctx.spaceId?.value === sid) ctx.spaceId.value = "";
    } catch (e) {
      ctx.setErr(e);
    } finally {
      ctx.adminBusy.value = false;
    }
  }

  return {

// Meta-RAG Debug (Phase4)
metaRagLimit,
metaRagKind,
metaRagSpaceId,
metaRagItems,
metaRagSelectedId,
metaRagSelected,
doAdminMetaRagRecent,
doAdminMetaRagGet,
doAdminMetaRagClear,
    doAdminRebuildContent,
    doAdminRebuildImages,
    doAdminRebuildCaptions,
    doAdminCleanupAudioOrphans,
    spaceMgmtIncludeDeleted,
    spaceMgmtTargetSpaceId,
    spaceMgmtSpaces,
    doAdminListSpacesForMgmt,
    doAdminSoftDeleteSpace,
    doAdminRestoreSpace,
    doDeleteDocument,
    doDeleteAsset,
    doAdminPurgeSpace,
  };
}
