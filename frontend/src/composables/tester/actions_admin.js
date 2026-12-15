// actions_admin.js
// English: Keep logic identical to the previous monolithic useTester.js; only split into modules.

export function createAdminActions(deps) {
  const {
    // helpers
    setOk,
    setErr,
    requestNoBody,

    // state
    adminBusy,
    delDocId,
    delDocDeleteAssets,
    delAssetId,
    assetPreviewUrl,
    assetId,
    assetMime,
  } = deps;

/** ---------- Admin / Delete (new routes) ---------- */

  async function doAdminRebuildContent() {
    try {
      adminBusy.value = true;
      const res = await requestNoBody("POST", "/admin/rebuild/content");
      setOk(res);
    } catch (e) {
      setErr(e);
    } finally {
      adminBusy.value = false;
    }
  }

  async function doAdminRebuildImages() {
    try {
      adminBusy.value = true;
      const res = await requestNoBody("POST", "/admin/rebuild/images");
      setOk(res);
    } catch (e) {
      setErr(e);
    } finally {
      adminBusy.value = false;
    }
  }

  async function doAdminRebuildCaptions() {
    try {
      adminBusy.value = true;
      const res = await requestNoBody("POST", "/admin/rebuild/captions");
      setOk(res);
    } catch (e) {
      setErr(e);
    } finally {
      adminBusy.value = false;
    }
  }

  async function doDeleteDocument() {
    try {
      if (!delDocId.value) throw new Error("Please input document_id.");
      const q = delDocDeleteAssets.value ? "?delete_assets=true" : "";
      const res = await requestNoBody("DELETE", `/documents/${encodeURIComponent(delDocId.value)}${q}`);
      setOk(res);
    } catch (e) {
      setErr(e);
    }
  }

  function revokePreviewForAsset(asset_id) {
    const m = { ...imagePreviews.value };
    const u = m[asset_id]?.objectUrl;
    if (u && u.startsWith("blob:")) URL.revokeObjectURL(u);
    delete m[asset_id];
    imagePreviews.value = m;

    if (assetId.value === asset_id) {
      if (assetPrevObjectUrl && assetPrevObjectUrl.startsWith("blob:")) URL.revokeObjectURL(assetPrevObjectUrl);
      assetPrevObjectUrl = "";
      assetPreviewUrl.value = "";
      assetMime.value = "";
    }
  }

  async function doDeleteAsset() {
    try {
      if (!delAssetId.value) throw new Error("Please input asset_id.");
      const res = await requestNoBody("DELETE", `/assets/${encodeURIComponent(delAssetId.value)}`);
      revokePreviewForAsset(delAssetId.value);
      setOk(res);
    } catch (e) {
      setErr(e);
    }
  }

  return {
    doAdminRebuildContent,
    doAdminRebuildImages,
    doAdminRebuildCaptions,
    doDeleteDocument,
    doDeleteAsset,
  };
}
