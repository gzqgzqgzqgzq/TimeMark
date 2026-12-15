import { getBlob } from "../../api.js";
import {
  apiGetAssetUrl,
  apiListAssetFaces,
  apiListAudioAssets,
  apiListAllSpaceAssets,
  apiListSpaceDocuments
} from "../../apiContract";
import {ref} from "vue";

/**
 * Asset preview + signed URL + faces endpoints.
 */
export function createAssets(ctx) {
  let assetPrevObjectUrl = "";
  const assetsSpaceId = ref("");
  const assetsItems = ref([]);
  const assetsLoading = ref(false);

  async function doGetAssetPreview() {
    try {
      if (!ctx.assetId.value) throw new Error("Please input asset_id.");

      // cleanup previous preview if it was a blob URL
      if (assetPrevObjectUrl && assetPrevObjectUrl.startsWith("blob:")) {
        try {
          URL.revokeObjectURL(assetPrevObjectUrl);
        } catch {
          // ignore
        }
      }
      assetPrevObjectUrl = "";
      ctx.assetPreviewUrl.value = "";
      ctx.assetMime.value = "";

      const id = String(ctx.assetId.value || "").trim();
      const encoded = encodeURIComponent(id);

      // 1) Prefer JSON signed-url endpoint: GET /assets/{asset_id}/url
      let bestUrl = "";
      let ctHint = "";
      try {
                const data = await apiGetAssetUrl(ctx.cfg.value, ctx.assetId.value, { expires_s: 3600 });
        const u = String(data?.url || "").trim();
        if (u) bestUrl = u;
        ctHint = String(data?.content_type || data?.mime || data?.mime_type || "").trim();
      } catch {
        // ignore and fallback to blob mode
      }

      // 2) OSS signed URL: use it directly in <img src="..."> to avoid CORS fetch
      if (bestUrl && /^https?:\/\//i.test(bestUrl)) {
        // best-effort content-type inference
        if (ctHint) {
          ctx.assetMime.value = ctHint;
        } else {
          const lower = bestUrl.toLowerCase();
          if (lower.includes(".jpg") || lower.includes(".jpeg")) ctx.assetMime.value = "image/jpeg";
          else if (lower.includes(".png")) ctx.assetMime.value = "image/png";
          else if (lower.includes(".webp")) ctx.assetMime.value = "image/webp";
          else if (lower.includes(".gif")) ctx.assetMime.value = "image/gif";
        }

        assetPrevObjectUrl = bestUrl;
        ctx.assetPreviewUrl.value = bestUrl;

        ctx.globalError.value = "";
        ctx.lastJson.value = {
          ok: true,
          asset_id: id,
          mode: "signed_url",
          url: bestUrl,
          content_type: ctx.assetMime.value || "",
        };
        ctx.rightTab.value = "asset";
        return;
      }

      // 3) Local asset: fetch bytes through backend with auth header -> blob URL
      const rel = ctx.normalizePathForClient
        ? ctx.normalizePathForClient(bestUrl || `/assets/${encoded}`)
        : (bestUrl || `/assets/${encoded}`);

      const { objectUrl, contentType } = await getBlob(ctx.cfg.value, rel);
      assetPrevObjectUrl = objectUrl;
      ctx.assetPreviewUrl.value = objectUrl;
      ctx.assetMime.value = contentType;

      ctx.globalError.value = "";
      ctx.lastJson.value = {
        ok: true,
        asset_id: id,
        mode: "blob",
        source: rel,
        content_type: contentType,
      };
      ctx.rightTab.value = "asset";
    } catch (e) {
      ctx.setErr(e);
    }
  }

  /**
   * Revoke preview object URLs and remove cached image previews by asset_id.
   * Called when deleting assets (to avoid stale blob URLs).
   */
  function revokePreviewForAsset(asset_id) {
    const m = { ...ctx.imagePreviews.value };
    const u = m[asset_id]?.objectUrl;
    if (u && u.startsWith("blob:")) {
      try {
        URL.revokeObjectURL(u);
      } catch {
        // ignore
      }
    }
    delete m[asset_id];
    ctx.imagePreviews.value = m;

    if (ctx.assetId.value === asset_id) {
      if (assetPrevObjectUrl && assetPrevObjectUrl.startsWith("blob:")) {
        try {
          URL.revokeObjectURL(assetPrevObjectUrl);
        } catch {
          // ignore
        }
      }
      assetPrevObjectUrl = "";
      ctx.assetPreviewUrl.value = "";
      ctx.assetMime.value = "";
    }
  }

  async function doGetAssetUrl() {
    try {
      if (!ctx.assetUrlAssetId.value) throw new Error("Please input asset_id.");
            const expires_s = Number(ctx.assetUrlExpiresS.value || 3600);
      const res = await apiGetAssetUrl(ctx.cfg.value, ctx.assetUrlAssetId.value, { expires_s });
      ctx.setOk(res);
      ctx.rightTab.value = "last";
    } catch (e) {
      ctx.setErr(e);
    }
  }

  async function doGetAssetFaces() {
    try {
      if (!ctx.assetFacesAssetId.value) throw new Error("Please input asset_id.");
            const res = await apiListAssetFaces(ctx.cfg.value, ctx.assetFacesAssetId.value);
      ctx.setOk(res);
      ctx.rightTab.value = "last";
    } catch (e) {
      ctx.setErr(e);
    }
  }

  // Cleanup: revoke preview blob URL if any.
  ctx._registerCleanup?.(() => {
    if (assetPrevObjectUrl && assetPrevObjectUrl.startsWith("blob:")) {
      try {
        URL.revokeObjectURL(assetPrevObjectUrl);
      } catch {
        // ignore
      }
    }
    assetPrevObjectUrl = "";
  });

  async function doListAudioAssets() {
    try {
      ctx.audioAssetsLoading.value = true;

      const query = {
        kind: ctx.audioListKind?.value ? String(ctx.audioListKind.value).trim() : null,
        include_url: true,
        limit: Number(ctx.audioListLimit?.value || 50),
        offset: Number(ctx.audioListOffset?.value || 0),
      };

      const res = await apiListAudioAssets(ctx.cfg.value, query);

      ctx.audioAssets.value = Array.isArray(res?.items) ? res.items : [];
      ctx.setOk(res);
      return res;
    } catch (e) {
      ctx.setErr(e);
      throw e;
    } finally {
      ctx.audioAssetsLoading.value = false;
    }
  }

  // return {
  //   assetPrevObjectUrl,
  //   doGetAssetPreview,
  //   revokePreviewForAsset,
  //   doGetAssetUrl,
  //   doListAudioAssets,
  //   doGetAssetFaces,
  // };

  function setFromResponse(resp) {
    assetsItems.value = Array.isArray(resp?.items) ? resp.items : [];
  }

  async function doListSpaceAssets(params = {}) {
    try {
      assetsLoading.value = true;
      const sid = String(assetsSpaceId.value || ctx.spaceId.value || "").trim();
      if (!sid) throw new Error("space_id is required");

      const pagedResp = await apiListAllSpaceAssets(ctx.cfg.value, sid, params);

      ctx.setOk(pagedResp);
      setFromResponse(pagedResp);
      ctx.rightTab.value = "last";
      return pagedResp;
    } catch (e) {
      ctx.setErr(e);
      throw e;
    } finally {
      assetsLoading.value = false;
    }
  }

// ✅ 只保留一个 return，把所有能力都导出
  return {
    // preview / url / faces / audio
    assetPrevObjectUrl,
    doGetAssetPreview,
    revokePreviewForAsset,
    doGetAssetUrl,
    doListAudioAssets,
    doGetAssetFaces,

    // space assets list
    assetsSpaceId,
    assetsItems,
    assetsLoading,
    doListSpaceAssets,
  };
}
