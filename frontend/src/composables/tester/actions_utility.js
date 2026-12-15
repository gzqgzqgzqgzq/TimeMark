// Auto-refactor: split from useTester.js (logic unchanged)
export function createUtilityActions(deps) {
  const {
    setOk,
    setErr,
    requestNoBody,
    utilAssetId,
    utilAssetPath,
    utilAssetUrl,
  } = deps;

async function doGetHealth() {
  try {
    const data = await requestNoBody("GET", healthPath.value.trim() || "/health");
    setOk(data);
  } catch (e) {
    setErr(e);
  }
}

async function doGetPing() {
  try {
    const data = await requestNoBody("GET", pingPath.value.trim() || "/ping");
    setOk(data);
  } catch (e) {
    setErr(e);
  }
}

async function doGetDebugSettings() {
  try {
    const data = await requestNoBody("GET", debugSettingsPath.value.trim() || "/debug/settings");
    setOk(data);
  } catch (e) {
    setErr(e);
  }
}

async function doGetAssetUrl() {
  try {
    const aid = assetUrlAssetId.value.trim();
    if (!aid) throw new Error("asset_id is required");
    const exp = Number(assetUrlExpiresS.value || 3600);
    const data = await requestNoBody("GET", `/assets/${encodeURIComponent(aid)}/url?expires_s=${exp}`);
    setOk(data);
  } catch (e) {
    setErr(e);
  }
}

async function doGetAssetFaces() {
  try {
    const aid = (assetFacesAssetId.value || "").trim() || (assetId.value || "").trim();
    if (!aid) throw new Error("asset_id is required (fill Asset Preview id or type one)");
    const data = await requestNoBody("GET", `/assets/${encodeURIComponent(aid)}/faces`);
    setOk(data);
  } catch (e) {
    setErr(e);
  }
}

  return {
    doGetHealth,
    doGetPing,
    doGetDebugSettings,
    doGetAssetUrl,
    doGetAssetFaces,
  };
}
