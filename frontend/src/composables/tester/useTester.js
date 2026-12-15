import { onBeforeUnmount, watch } from "vue";

import { loadTesterState, saveTesterState } from "../../utils/persist";
import { loadAuthSession, saveAuthSession } from "../../utils/authPersist";
import { getStoredAccessToken, getStoredActiveSpaceId, getStoredSpacesList } from "../../utils/tokenRefresh";

import { createCore } from "./core";
import { createForms } from "./forms";
import { createNet } from "./net";
import { createSpaces } from "./spaces";
import { createPreviews } from "./previews";
import { createAssets } from "./assets";
import { createIngest } from "./ingest";
import { createQuery } from "./query";
import { createSpeech } from "./speech";
import { createStream } from "./stream";
import { createAdmin } from "./admin";
import { createMisc } from "./misc";
import { createSpaceMembers } from "./spaceMembers";
import { createImmPeople } from "./immPeople";
import { createPersonEdit } from "./personEdit";
import { createExportPdf } from "./exportPdf";
import { createDocuments } from "./documents";

/**
 * Assembles the tester composable from smaller modules.
 * Public API stays aligned with the legacy version.
 */
export function useTester() {
  const cleanupFns = [];

  // Shared context object passed to all modules.
  const ctx = {
    _registerCleanup(fn) {
      if (typeof fn === "function") cleanupFns.push(fn);
    },
  };

  Object.assign(ctx, createCore());
  Object.assign(ctx, createForms());
  Object.assign(ctx, createNet(ctx));
  Object.assign(ctx, createSpaces(ctx));
  Object.assign(ctx, createPreviews(ctx));
  Object.assign(ctx, createAssets(ctx));
  Object.assign(ctx, createIngest(ctx));
  Object.assign(ctx, createQuery(ctx));
  Object.assign(ctx, createSpeech(ctx));
  Object.assign(ctx, createStream(ctx));
  Object.assign(ctx, createAdmin(ctx));
  Object.assign(ctx, createMisc(ctx));
  Object.assign(ctx, createSpaceMembers(ctx));
  Object.assign(ctx, createImmPeople(ctx));
  Object.assign(ctx, createPersonEdit(ctx));
  Object.assign(ctx, createExportPdf(ctx));
  Object.assign(ctx, createDocuments(ctx));

  // Restore persisted session (token / space / prefix) so refresh won't log the user out.
  function normalizeSpacesForUi(arr) {
    return (Array.isArray(arr) ? arr : [])
      .map((x) => ({
        space_id: x?.space_id || x?.id,
        name: x?.name || x?.title || x?.space_id || x?.id,
        role: x?.role || x?.member_role || null,
      }))
      .filter((x) => !!x.space_id);
  }

  function applySavedTesterState(saved) {
    if (!saved || typeof saved !== "object") return;

    if (typeof saved.apiPrefix === "string" && saved.apiPrefix) ctx.apiPrefix.value = saved.apiPrefix;
    if (typeof saved.spaceId === "string" && saved.spaceId) ctx.spaceId.value = saved.spaceId;

    if (Array.isArray(saved.spacesList) && ctx.spacesList) {
      ctx.spacesList.value = normalizeSpacesForUi(saved.spacesList);
    }
  }

  function applyAuthSessionState() {
    const token = getStoredAccessToken();
    ctx.apiKeyHeader.value = "Authorization";
    ctx.apiKey.value = token ? `Bearer ${token}` : "";

    const sid = getStoredActiveSpaceId();
    if (sid) ctx.spaceId.value = sid;

    const spaces = normalizeSpacesForUi(getStoredSpacesList());
    if (spaces.length && ctx.spacesList) ctx.spacesList.value = spaces;
  }

  function reloadTesterStateFromStorage() {
    applySavedTesterState(loadTesterState());
    applyAuthSessionState();
  }

  reloadTesterStateFromStorage();

  window.addEventListener("rag-auth-updated", reloadTesterStateFromStorage);
  window.addEventListener("rag-auth-cleared", reloadTesterStateFromStorage);
  window.addEventListener("storage", reloadTesterStateFromStorage);
  cleanupFns.push(() => window.removeEventListener("rag-auth-updated", reloadTesterStateFromStorage));
  cleanupFns.push(() => window.removeEventListener("rag-auth-cleared", reloadTesterStateFromStorage));
  cleanupFns.push(() => window.removeEventListener("storage", reloadTesterStateFromStorage));

  // Persist session changes automatically.
  watch(
    () => ({
      apiPrefix: ctx.apiPrefix.value || "",
      apiKeyHeader: ctx.apiKeyHeader.value || "",
      apiKey: ctx.apiKey.value || "",
      spaceId: ctx.spaceId.value || "",
      spacesList: ctx.spacesList?.value || [],
    }),
    (v) => {
      const token = getStoredAccessToken();
      const normalized = {
        ...v,
        apiKeyHeader: "Authorization",
        apiKey: token ? `Bearer ${token}` : "",
      };
      saveTesterState(normalized);

      if (ctx.apiKeyHeader.value !== "Authorization") ctx.apiKeyHeader.value = "Authorization";
      if (ctx.apiKey.value !== normalized.apiKey) ctx.apiKey.value = normalized.apiKey;

      const authSession = loadAuthSession();
      if (authSession && typeof authSession === "object") {
        const prevId = authSession.active_space_id || authSession.pickedSpaceId || "";
        if (v.spaceId && v.spaceId !== prevId) {
          authSession.active_space_id = v.spaceId;
          authSession.pickedSpaceId = v.spaceId;
          if (Array.isArray(v.spacesList)) {
            authSession.spaces = v.spacesList;
          }
          saveAuthSession(authSession);
          window.dispatchEvent(new CustomEvent("rag-auth-updated"));
        }
      }
    },
    { deep: true }
  );


  // Final safety cleanup (abort streaming + revoke blob URLs)
  onBeforeUnmount(() => {
    for (const fn of cleanupFns) {
      try {
        fn();
      } catch {
        // ignore
      }
    }
  });

  // Hide internal fields
  delete ctx._registerCleanup;

  return ctx;
}
