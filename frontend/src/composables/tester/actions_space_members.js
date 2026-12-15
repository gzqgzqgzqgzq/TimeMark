// Auto-refactor: split from useTester.js (logic unchanged)
export function createSpaceMemberActions(deps) {
  const {
    setOk,
    setErr,
    requestNoBody,
    requestJson,
    spmSpaceId,
    spmRole,
    spmMemberEmail,
    spmListSpace,
    spmListResults,
  } = deps;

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
    doListSpaceMembers,
    doUpdateSpaceMemberRole,
    doRemoveSpaceMember,
    doLeaveSpace,
  };
}
