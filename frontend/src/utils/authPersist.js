// Persist AuthTesterModal session (access/refresh tokens) in localStorage.
// English-only comments.

const KEY = "rag_auth_session_v1";

export function loadAuthSession() {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return null;
    const obj = JSON.parse(raw);
    if (!obj || typeof obj !== "object") return null;
    return obj;
  } catch {
    return null;
  }
}

export function saveAuthSession(state) {
  try {
    localStorage.setItem(KEY, JSON.stringify(state || {}));
  } catch {
    // ignore
  }
}

export function clearAuthSession() {
  try {
    localStorage.removeItem(KEY);
  } catch {
    // ignore
  }
}
