// Centralized token refresh logic.
// Calls POST /auth/refresh with the stored refresh_token,
// saves the new token pair, and returns the new access_token.

import { loadAuthSession, saveAuthSession, clearAuthSession } from "./authPersist.js";
import { loadTesterState, saveTesterState } from "./persist.js";

let refreshPromise = null;

export const AUTH_UPDATED_EVENT = "rag-auth-updated";
export const AUTH_CLEARED_EVENT = "rag-auth-cleared";

function emitAuthEvent(name, detail = {}) {
  try {
    window.dispatchEvent(new CustomEvent(name, { detail }));
  } catch {
    // ignore non-browser / test environments
  }
}

export function getStoredAccessToken() {
  const session = loadAuthSession();
  return String(session?.access_token || session?.accessToken || "").trim();
}

export function getStoredRefreshToken() {
  const session = loadAuthSession();
  return String(session?.refresh_token || session?.refreshToken || "").trim();
}

export function getStoredActiveSpaceId() {
  const session = loadAuthSession();
  const fromSession = String(
    session?.active_space_id ||
    session?.activeSpaceId ||
    session?.pickedSpaceId ||
    ""
  ).trim();
  if (fromSession) return fromSession;

  try {
    const ts = loadTesterState() || {};
    return String(ts?.spaceId || "").trim();
  } catch {
    return "";
  }
}

export function getStoredSpacesList() {
  const session = loadAuthSession();
  if (Array.isArray(session?.spaces)) return session.spaces;
  if (Array.isArray(session?.spacesList)) return session.spacesList;
  try {
    const ts = loadTesterState() || {};
    if (Array.isArray(ts?.spacesList)) return ts.spacesList;
  } catch {
    // ignore
  }
  return [];
}

export function getStoredApiPrefix() {
  try {
    const raw = localStorage.getItem("rag_auth_session_v1");
    if (raw) {
      const obj = JSON.parse(raw);
      const p = String(obj?.apiPrefixLocal || "").trim();
      if (p) return p;
    }
  } catch { /* ignore */ }
  try {
    const raw2 = localStorage.getItem("rag_tester_state_v1");
    if (raw2) {
      const obj2 = JSON.parse(raw2);
      const p2 = String(obj2?.apiPrefix || "").trim();
      if (p2) return p2;
    }
  } catch { /* ignore */ }
  return String(import.meta.env?.VITE_API_PREFIX || "/v1").trim() || "/v1";
}

function getApiPrefix() {
  return getStoredApiPrefix();
}

function clearLocalAuth() {
  clearAuthSession();

  try {
    const ts = loadTesterState() || {};
    saveTesterState({
      ...ts,
      apiKeyHeader: "Authorization",
      apiKey: "",
      spaceId: "",
      spacesList: [],
    });
  } catch {
    // ignore
  }

  emitAuthEvent(AUTH_CLEARED_EVENT);
}

function persistNewTokens(session, data) {
  const accessToken = String(data?.access_token || "").trim();
  const refreshToken = String(data?.refresh_token || "").trim();

  if (!accessToken || !refreshToken) return null;

  const nextSession = {
    ...session,
    access_token: accessToken,
    refresh_token: refreshToken,
    refresh_expires_at: data.refresh_expires_at || session?.refresh_expires_at || "",
  };

  saveAuthSession(nextSession);

  // Also update tester state so pages/composables that read tester.cfg get the new token.
  try {
    const ts = loadTesterState() || {};
    saveTesterState({
      ...ts,
      apiKeyHeader: "Authorization",
      apiKey: `Bearer ${accessToken}`,
      spaceId: nextSession.active_space_id || nextSession.activeSpaceId || nextSession.pickedSpaceId || ts?.spaceId || "",
      spacesList: Array.isArray(nextSession.spaces) ? nextSession.spaces : (Array.isArray(ts?.spacesList) ? ts.spacesList : []),
    });
  } catch {
    // ignore
  }

  // localStorage "storage" does not fire in the same tab, so notify current Vue instances manually.
  emitAuthEvent(AUTH_UPDATED_EVENT, {
    access_token: accessToken,
    refresh_expires_at: nextSession.refresh_expires_at || "",
  });

  return accessToken;
}

async function doRefresh() {
  const session = loadAuthSession();
  const refreshToken = String(session?.refresh_token || session?.refreshToken || "").trim();
  if (!refreshToken) return null;

  const prefix = getApiPrefix();
  const url = `${prefix.replace(/\/+$/, "")}/auth/refresh`;

  let res;
  try {
    res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
  } catch {
    return null;
  }

  if (!res.ok) {
    clearLocalAuth();
    return null;
  }

  let data;
  try {
    data = await res.json();
  } catch {
    clearLocalAuth();
    return null;
  }

  const accessToken = persistNewTokens(session, data);
  if (!accessToken) {
    clearLocalAuth();
    return null;
  }

  return accessToken;
}

/**
 * Attempt to refresh the access token.
 * Coalesces concurrent calls so only one refresh request is in-flight.
 * Returns the new access_token, or null if refresh failed.
 */
export async function tryRefreshToken() {
  if (!refreshPromise) {
    refreshPromise = doRefresh().finally(() => {
      refreshPromise = null;
    });
  }
  return refreshPromise;
}
