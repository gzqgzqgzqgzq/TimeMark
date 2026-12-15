// actions_utility_space.js
// English: Keep logic identical to the previous monolithic useTester.js; only split into modules.

export function createUtilitySpaceActions(deps) {
  const {
    // helpers
    setOk,
    setErr,
    requestNoBody,
    requestJson,

    // utility state
    healthPath,
    pingPath,
    debugSettingsPath,

    // signed asset url state
    assetUrlAssetId,
    assetUrlExpiresS,

    // faces
    assetFacesAssetId,
    assetId,

    // space management
    spaceManageSpaceId,
    spaceManageMemberUserId,
    spaceManageMemberRole,
    spaceId,
  } = deps;

/* ---------- Utility + Asset URL actions ---------- */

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

  function _resolveSpacePathId() {
    const sid = (spaceManageSpaceId.value || "").trim() || (spaceId.value || "").trim();
    if (!sid) {
      throw new Error("space_id is required (select Space in Config or input space_id here)");
    }
    return sid;
  }

  async function doListSpaceMembers() {
    try {
      const sid = _resolveSpacePathId();
      const data = await requestNoBody("GET", `/spaces/${encodeURIComponent(sid)}/members`);
      setOk(data);
    } catch (e) {
      setErr(e);
    }
  }

  async function doUpdateSpaceMemberRole() {
    try {
      const sid = _resolveSpacePathId();
      const uid = (spaceManageMemberUserId.value || "").trim();
      if (!uid) throw new Error("member_user_id is required");
      const role = (spaceManageMemberRole.value || "").trim().toLowerCase();
      if (!["viewer", "editor", "owner"].includes(role)) throw new Error("role must be viewer|editor|owner");

      const data = await requestJson("PATCH", `/spaces/${encodeURIComponent(sid)}/members/${encodeURIComponent(uid)}`, {
        role,
      });
      setOk(data);
    } catch (e) {
      setErr(e);
    }
  }

  async function doRemoveSpaceMember() {
    try {
      const sid = _resolveSpacePathId();
      const uid = (spaceManageMemberUserId.value || "").trim();
      if (!uid) throw new Error("member_user_id is required");

      const ok = window.confirm(
        `Remove member ${uid} from ${sid}?\n\nNote: backend will block removing the last owner.`
      );
      if (!ok) return;

      const data = await requestNoBody(
        "DELETE",
        `/spaces/${encodeURIComponent(sid)}/members/${encodeURIComponent(uid)}`
      );
      setOk(data);
    } catch (e) {
      setErr(e);
    }
  }

  async function doLeaveSpace() {
    try {
      const sid = _resolveSpacePathId();
      const ok = window.confirm(
        `Leave space ${sid}?\n\nNote: backend will block leaving if you are the last owner.`
      );
      if (!ok) return;

      const data = await requestNoBody("POST", `/spaces/${encodeURIComponent(sid)}/leave`);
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

    doListSpaceMembers,
    doUpdateSpaceMemberRole,
    doRemoveSpaceMember,
    doLeaveSpace,
  };
}
