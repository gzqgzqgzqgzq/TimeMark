import { ref } from "vue";
import { apiListSpaces } from "../../apiContract";

/**
 * Spaces dropdown state + list endpoint.
 */
export function createSpaces(ctx) {
  // Cached spaces list for dropdown UI.
  // Shape: [{ space_id, name, role? }]
  const spacesList = ref([]);
  const spacesLoading = ref(false);

  function normalizeSpaces(arr) {
    const out = [];
    for (const x of arr || []) {
      const sid = x?.space_id || x?.id;
      if (!sid) continue;
      out.push({
        space_id: sid,
        name: x?.name || x?.title || sid,
        role: x?.role || x?.member_role || null,
      });
    }
    return out;
  }

  function mergeSpaces(existing, incoming) {
    const out = [];
    const seen = new Set();
    const push = (x) => {
      if (!x?.space_id) return;
      if (seen.has(x.space_id)) return;
      seen.add(x.space_id);
      out.push(x);
    };

    for (const x of existing || []) push(x);
    for (const x of incoming || []) {
      // Prefer incoming name/role if present
      const sid = x.space_id;
      const found = (existing || []).find((e) => e.space_id === sid);
      push({
        space_id: sid,
        name: x.name || found?.name || sid,
        role: x.role || found?.role || null,
      });
    }
    return out;
  }

  function setSpacesFromResponse(resp) {
    const arr = resp?.results || resp?.spaces || resp?.items || [];
    const incoming = normalizeSpaces(arr);

    // Replace list with backend truth — never keep stale entries.
    spacesList.value = incoming;

    // If current spaceId is no longer in the list, reset to first available or clear.
    const cur = ctx.spaceId.value;
    if (cur && !incoming.some((s) => s.space_id === cur)) {
      ctx.spaceId.value = incoming[0]?.space_id || "";
    }

    // Best-effort default only when user hasn't picked anything yet.
    if (!ctx.spaceId.value) {
      const sid = resp?.active_space_id || resp?.space_id || incoming?.[0]?.space_id;
      if (sid) ctx.spaceId.value = sid;
    }
  }

  async function doListSpaces() {
    try {
      spacesLoading.value = true;

      const resp = await apiListSpaces({
        apiPrefix: ctx.apiPrefix.value,
        apiKeyHeader: ctx.apiKeyHeader.value,
        apiKey: ctx.apiKey.value,
        spaceId: ctx.spaceId.value, // 传了也没关系，apiContract 内部会 includeSpace=false
      });

      ctx.setOk(resp);
      setSpacesFromResponse(resp);
    } catch (e) {
      ctx.setErr(e);
    } finally {
      spacesLoading.value = false;
    }
  }

  return {
    spacesList,
    spacesLoading,
    doListSpaces,
    setSpacesFromResponse,
  };
}
