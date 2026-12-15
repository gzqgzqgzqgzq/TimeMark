/**
 * Space members management (mainly used by advanced testers).
 *
 * Backend enforces X-Space-Id to match {space_id} in path.
 * We therefore temporarily override cfg.spaceId for these calls.
 */

import { ref } from "vue";
import {
  apiListSpaceMembers,
  apiUpdateSpaceMemberRole,
  apiRemoveSpaceMember,
  apiCreateInvite,
} from "../../apiContract";

export function createSpaceMembers(ctx) {
  // Expose state on ctx so other tester UIs can bind to it.
  const members = ref([]);
  const membersBusy = ref(false);

  // Legacy form fields (kept for compatibility with any older UI bindings)
  const membersUserId = ref("");
  const membersRole = ref("viewer");

  function _resolveSpacePathId(sid) {
    const s = (sid ?? "").trim();
    return s || ctx.spaceId?.value || "";
  }

  function _cfgForSpace(spaceId) {
    // Do NOT mutate ctx.cfg.value in place.
    return { ...(ctx.cfg?.value || {}), spaceId };
  }

  async function doListSpaceMembers(sid) {
    const spaceId = _resolveSpacePathId(sid);
    if (!spaceId) {
      ctx.setErr("Missing space_id");
      return [];
    }

    membersBusy.value = true;
    try {
      const data = await apiListSpaceMembers(_cfgForSpace(spaceId), spaceId);
      members.value = Array.isArray(data) ? data : (data?.results || []);
      ctx.setOk({ ok: true, space_id: spaceId, count: members.value.length });
      return members.value;
    } catch (e) {
      ctx.setErr(e);
      throw e;
    } finally {
      membersBusy.value = false;
    }
  }

  /**
   * NOTE: There is no "POST /spaces/{space_id}/members" in the current backend.
   * Adding new members is done via invites.
   * We keep this method name for compatibility but implement it as "create invite".
   */
  async function doAddSpaceMember(sid, userId, role) {
    const spaceId = _resolveSpacePathId(sid);
    if (!spaceId) {
      ctx.setErr("Missing space_id");
      return null;
    }

    membersBusy.value = true;
    try {
      const invite = await apiCreateInvite(_cfgForSpace(spaceId), spaceId, {
        role: role || membersRole.value || "viewer",
      });
      ctx.setOk({
        ok: true,
        space_id: spaceId,
        note: "Invite created (send code to user).",
        requested_user_id: userId || undefined,
        invite,
      });
      return invite;
    } catch (e) {
      ctx.setErr(e);
      throw e;
    } finally {
      membersBusy.value = false;
    }
  }

  async function doUpdateSpaceMemberRole(sid, memberUserId, role) {
    const spaceId = _resolveSpacePathId(sid);
    if (!spaceId) {
      ctx.setErr("Missing space_id");
      return null;
    }
    if (!memberUserId) {
      ctx.setErr("Missing member_user_id");
      return null;
    }

    membersBusy.value = true;
    try {
      const data = await apiUpdateSpaceMemberRole(_cfgForSpace(spaceId), spaceId, memberUserId, {
        role: role || membersRole.value || "viewer",
      });
      ctx.setOk(data);
      await doListSpaceMembers(spaceId);
      return data;
    } catch (e) {
      ctx.setErr(e);
      throw e;
    } finally {
      membersBusy.value = false;
    }
  }

  async function doRemoveSpaceMember(sid, memberUserId) {
    const spaceId = _resolveSpacePathId(sid);
    if (!spaceId) {
      ctx.setErr("Missing space_id");
      return null;
    }
    if (!memberUserId) {
      ctx.setErr("Missing member_user_id");
      return null;
    }

    membersBusy.value = true;
    try {
      const data = await apiRemoveSpaceMember(_cfgForSpace(spaceId), spaceId, memberUserId);
      ctx.setOk(data);
      await doListSpaceMembers(spaceId);
      return data;
    } catch (e) {
      ctx.setErr(e);
      throw e;
    } finally {
      membersBusy.value = false;
    }
  }

  return {
    members,
    membersBusy,
    membersUserId,
    membersRole,
    doListSpaceMembers,
    doAddSpaceMember,
    doUpdateSpaceMemberRole,
    doRemoveSpaceMember,
  };
}
