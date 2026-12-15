<template>
  <div v-if="open" class="atmOverlay" @click.self="emit('close')">
    <div class="atmModal">
      <div class="atmHeader">
        <div class="atmTitle">Auth & Space Tester</div>
        <button class="atmClose" @click="emit('close')">✕</button>
      </div>

      <div class="atmBody">
        <div class="atmGrid">
          <!-- Left: actions -->
          <div class="atmCol">
            <section class="atmCard">
              <div class="atmCardTitle">Backend</div>
              <div class="atmRow">
                <div class="atmLabel">API Prefix</div>
                <input class="atmInput" v-model="apiPrefixLocal" placeholder="/v1 or http://127.0.0.1:8000/v1" />
              </div>
              <div class="atmHint">
                English: Uses relative fetch. Keep the same prefix as your main tester (usually <code>/v1</code>).
              </div>
              <div class="atmBtnRow">
                <button class="atmBtn" @click="doPing">GET /ping</button>
                <button class="atmBtn" @click="doMe" :disabled="!hasAccessToken">GET /auth/me</button>
              </div>
            </section>

            <section class="atmCard">
              <div class="atmCardTitle">Register</div>
              <div class="atmRow">
                <div class="atmLabel">Email</div>
                <input class="atmInput" v-model="regEmail" placeholder="u@example.com" />
              </div>
              <div class="atmRow">
                <div class="atmLabel">Password</div>
                <input class="atmInput" v-model="regPassword" type="password" placeholder=">= 6 chars" />
              </div>

              <div class="atmRow">
                <label class="atmCheck">
                  <input type="checkbox" v-model="regCreateSpace" />
                  <span>Create a new space (optional)</span>
                </label>
              </div>
              <div class="atmRow" v-if="regCreateSpace">
                <div class="atmLabel">Space Name</div>
                <input class="atmInput" v-model="regSpaceName" placeholder="My Family" />
              </div>

              <div class="atmRow">
                <div class="atmLabel">Join Code</div>
                <input class="atmInput" v-model="regJoinCode" placeholder="optional" />
              </div>

              <div class="atmBtnRow">
                <button class="atmBtnPrimary" @click="doRegister">POST /auth/register</button>
              </div>
              <div class="atmHint">
                English: Choose one of (create_space) or (join_code) or neither.
              </div>
            </section>

            <section class="atmCard">
              <div class="atmCardTitle">Login</div>
              <div class="atmRow">
                <div class="atmLabel">Email</div>
                <input class="atmInput" v-model="loginEmail" placeholder="u@example.com" />
              </div>
              <div class="atmRow">
                <div class="atmLabel">Password</div>
                <input class="atmInput" v-model="loginPassword" type="password" placeholder="password" />
              </div>
              <div class="atmBtnRow">
                <button class="atmBtnPrimary" @click="doLogin">POST /auth/login</button>
                <button class="atmBtn" @click="applyToTester" :disabled="!hasAccessToken">Apply token to main tester</button>
              </div>
              <div class="atmHint">
                English: "Apply" sets main tester header to <code>Authorization</code> and value to <code>Bearer &lt;token&gt;</code>.
              </div>
            </section>

            <section class="atmCard">
              <div class="atmCardTitle">Refresh / Logout</div>
              <div class="atmBtnRow">
                <button class="atmBtn" @click="doRefresh" :disabled="!hasRefreshToken">POST /auth/refresh</button>
                <button class="atmBtn" @click="doLogout" :disabled="!canLogout">POST /auth/logout</button>
              </div>
              <div class="atmHint" v-if="!hasRefreshToken && hasAccessToken && !logoutAll">
                English: Backend requires <code>refresh_token</code> for normal logout. Either refresh/login again to get a refresh token, or tick "Logout all sessions".
              </div>
              <div class="atmRow">
                <label class="atmCheck">
                  <input type="checkbox" v-model="logoutAll" />
                  <span>Logout all sessions</span>
                </label>
              </div>
            </section>

            <section class="atmCard">
              <div class="atmCardTitle">Spaces</div>
              <div class="atmRow">
                <div class="atmLabel">Active Space</div>
                <div style="display:flex; gap:8px; align-items:center;">
                  <div style="flex:1; display:flex; flex-direction:column; gap:6px;">
                    <select class="atmInput" v-model="pickedSpaceId">
                      <option value="">(pick from all spaces)</option>
                      <option v-for="s in spacesList" :key="s.space_id" :value="s.space_id">
                        {{ s.name }} ({{ s.space_id }})
                      </option>
                    </select>
                    <input class="atmInput" v-model="activeSpaceId" placeholder="space_xxx (manual)" />
                  </div>
                  <button class="atmBtn" @click="applySpaceToMain" :disabled="!tester || !activeSpaceId">Apply</button>
                </div>
              </div>

              <div class="atmBtnRow">
                <button class="atmBtn" @click="doListSpaces" :disabled="!accessToken">GET /spaces</button>
              </div>

              <div class="atmRow">
                <div class="atmLabel">Create Space Name</div>
                <input class="atmInput" v-model="createSpaceName" placeholder="Family B" />
              </div>
              <div class="atmBtnRow">
                <button class="atmBtn" @click="doCreateSpace" :disabled="!accessToken">POST /spaces</button>
              </div>

              <div class="atmRow">
                <div class="atmLabel">Invite Role</div>
                <select class="atmInput" v-model="inviteRole">
                  <option value="viewer">viewer</option>
                  <option value="editor">editor</option>
                  <option value="owner">owner</option>
                </select>
              </div>
              <div class="atmRow">
                <div class="atmLabel">Invite TTL (hours)</div>
                <input class="atmInput" v-model.number="inviteTtlHours" type="number" min="1" />
              </div>
              <div class="atmRow">
                <div class="atmLabel">Max Uses</div>
                <input class="atmInput" v-model.number="inviteMaxUses" type="number" min="1" />
              </div>
              <div class="atmBtnRow">
                <button class="atmBtn" @click="doCreateInvite" :disabled="!accessToken || !activeSpaceId">POST /spaces/{id}/invites</button>
              </div>

              <div class="atmRow">
                <div class="atmLabel">Join Code</div>
                <input class="atmInput" v-model="joinCode" placeholder="invite code" />
              </div>
              <div class="atmBtnRow">
                <button class="atmBtn" @click="doJoinSpace" :disabled="!accessToken || !joinCode">POST /spaces/join</button>
              </div>

              <div class="atmBtnRow">
                <button class="atmBtn" @click="doMembers" :disabled="!accessToken || !targetSpaceId">GET /spaces/{id}/members</button>
              </div>

              <div class="atmRow">
                <div class="atmLabel">Target Space (optional)</div>
                <input class="atmInput" v-model="manageSpaceId" placeholder="(empty = Active Space)" />
              </div>

              <div class="atmRow">
                <div class="atmLabel">member_user_id</div>
                <input class="atmInput" v-model="manageMemberUserId" placeholder="user_id" />
              </div>

              <div class="atmRow">
                <div class="atmLabel">role</div>
                <select class="atmInput" v-model="manageMemberRole">
                  <option value="viewer">viewer</option>
                  <option value="editor">editor</option>
                  <option value="owner">owner</option>
                </select>
              </div>

              <div class="atmBtnRow">
                <button class="atmBtn" @click="doUpdateMemberRole" :disabled="!accessToken || !targetSpaceId || !manageMemberUserId">PATCH /spaces/{id}/members/{user}</button>
                <button class="atmBtn" @click="doRemoveMember" :disabled="!accessToken || !targetSpaceId || !manageMemberUserId">DELETE /spaces/{id}/members/{user}</button>
                <button class="atmBtn" @click="doLeaveSpace" :disabled="!accessToken || !targetSpaceId">POST /spaces/{id}/leave</button>
              </div>

              <div class="atmHint">
                English: Active Space is shared with the main tester via <code>X-Space-Id</code>.
              </div>
            </section>
          </div>

          <!-- Right: tokens + result -->
          <div class="atmCol">
            <section class="atmCard">
              <div class="atmCardTitle">Session</div>
              <div class="atmRow">
                <div class="atmLabel">Access Token</div>
                <textarea class="atmTextarea" rows="4" v-model="accessToken" placeholder="(filled after login/register)"></textarea>
              </div>
              <div class="atmRow">
                <div class="atmLabel">Refresh Token</div>
                <textarea class="atmTextarea" rows="3" v-model="refreshToken" placeholder="(filled after login/register)"></textarea>
              </div>
              <div class="atmRow">
                <div class="atmLabel">Refresh Expires</div>
                <input class="atmInput" v-model="refreshExpiresAt" placeholder="2026-..." />
              </div>
              <div class="atmBtnRow">
                <button class="atmBtn" @click="copy(accessToken)" :disabled="!accessToken">Copy access</button>
                <button class="atmBtn" @click="copy(refreshToken)" :disabled="!refreshToken">Copy refresh</button>
                <button class="atmBtn" @click="applyToTester" :disabled="!hasAccessToken">Apply token to main tester</button>
              </div>
            </section>

            <section class="atmCard">
              <div class="atmCardTitle">Last Response</div>
              <div v-if="error" class="atmError">{{ error }}</div>
              <textarea class="atmTextarea" rows="22" v-model="lastPretty" readonly></textarea>
              <div class="atmBtnRow">
                <button class="atmBtn" @click="clearResult">Clear</button>
                <button class="atmBtn" @click="copy(lastPretty)" :disabled="!lastPretty">Copy JSON</button>
              </div>
            </section>

            <section class="atmCard">
              <div class="atmCardTitle">Notes</div>
              <ul class="atmList">
                <li>Set <code>AUTH_REQUIRE_LOGIN=1</code> and <code>JWT_SECRET</code> in backend .env.</li>
                <li>Main tester config: set Header=Authorization, Value=Bearer &lt;access&gt;.</li>
                <li>If you want to test multiple spaces, update <code>Active Space</code> and click "Apply token" (main tester will send this space as X-Space-Id).</li>
              </ul>
            </section>
          </div>
        </div>
      </div>

      <div class="atmFooter">
        <button class="atmBtn" @click="emit('close')">Close</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, inject, ref, watch } from "vue";
import { loadAuthSession, saveAuthSession, clearAuthSession } from "../utils/authPersist";
import { normalizeAuthSession } from "../contract/authNormalize";
import {
  apiPing,
  apiMe,
  apiRegister,
  apiLogin,
  apiRefresh,
  apiLogout,
  apiListSpaces,
  apiCreateSpace,
  apiCreateInvite,
  apiJoinSpace,
  apiListSpaceMembers,
  apiUpdateSpaceMemberRole,
  apiRemoveSpaceMember,
  apiLeaveSpace,
} from "../apiContract";

const props = defineProps({
  open: { type: Boolean, default: false },
});

const emit = defineEmits(["close"]);

// Access main tester via provide/inject (optional but nice).
const tester = inject("tester", null);

// English: Shared spaces list from the main tester (if available).
const spacesList = computed(() => tester?.spacesList?.value ?? []);

function normalizeApiPrefix(input) {
  const raw = String(input ?? "").trim();
  if (!raw || raw === "/") return "";
  // Absolute URL: keep as-is (without trailing slash).
  if (/^https?:\/\//i.test(raw)) return raw.replace(/\/+$/, "");
  // Relative prefix: ensure leading slash, strip trailing slashes.
  const s = raw.replace(/\/+$/, "");
  return s.startsWith("/") ? s : `/${s}`;
}

function mergeSpaces(existing, incoming, currentId) {
  const out = [];
  const seen = new Set();
  const push = (x) => {
    if (!x?.space_id) return;
    if (seen.has(x.space_id)) return;
    seen.add(x.space_id);
    out.push(x);
  };

  const cur = existing.find((x) => x?.space_id === currentId);
  if (cur) push(cur);

  for (const x of incoming || []) push(x);
  for (const x of existing || []) push(x);

  return out;
}

// --------------------
// Local UI state
// --------------------

const apiPrefixLocal = ref(normalizeApiPrefix(tester?.apiPrefix?.value ?? (import.meta.env.VITE_API_PREFIX || "/v1")));

const regEmail = ref("");
const regPassword = ref("");
const regCreateSpace = ref(true);
const regSpaceName = ref("My Family");
const regJoinCode = ref("");

const loginEmail = ref("");
const loginPassword = ref("");

const accessToken = ref("");
const refreshToken = ref("");
const refreshExpiresAt = ref("");

const pingOk = ref(null);
const pingAt = ref("");
const meEmail = ref("");

const activeSpaceId = ref("");
const pickedSpaceId = ref("");
const createSpaceName = ref("My Family");

// Invite / join / members management
const inviteRole = ref("viewer");
const inviteTtlHours = ref(24);
const inviteMaxUses = ref(1);
const joinCode = ref("");

const manageSpaceId = ref("");
const targetSpaceId = computed(() => manageSpaceId.value || activeSpaceId.value || "");
const manageMemberUserId = ref("");
const manageMemberRole = ref("viewer");

const logoutAll = ref(false);

const last = ref(null);

const lastPretty = computed(() => (last.value ? JSON.stringify(last.value, null, 2) : ""));
const error = ref("");

// --------------------
// Derived state
// --------------------

const mainBearerToken = computed(() => {
  const h = tester?.apiKeyHeader?.value || "";
  const v = tester?.apiKey?.value || "";
  if (String(h).toLowerCase() !== "authorization") return "";
  return String(v || "");
});

const effectiveAccessToken = computed(() => {
  // If user already applied to main tester, allow UI to reflect that state.
  const cur = String(accessToken.value || "").trim();
  if (cur) return cur;

  const bearer = String(mainBearerToken.value || "").trim();
  if (bearer.toLowerCase().startsWith("bearer ")) return bearer.slice(7).trim();
  return "";
});

const hasAccessToken = computed(() => !!String(effectiveAccessToken.value || "").trim());
const hasRefreshToken = computed(() => !!String(refreshToken.value || "").trim());

const canLogout = computed(() => (logoutAll.value ? hasAccessToken.value : hasRefreshToken.value));

function cfgNoAuth() {
  return { apiPrefix: normalizeApiPrefix(apiPrefixLocal.value || "") };
}

function cfgAuth(spaceId = "") {
  const token = String(effectiveAccessToken.value || "").trim();
  const sid = String(spaceId || activeSpaceId.value || "").trim();
  return {
    apiPrefix: normalizeApiPrefix(apiPrefixLocal.value || ""),
    apiKeyHeader: token ? "Authorization" : "",
    apiKey: token ? `Bearer ${token}` : "",
    spaceId: sid,
  };
}

function setSessionFromResponse(resp) {
  const patch = normalizeAuthSession(resp || {});
  if (patch?.access_token) accessToken.value = patch.access_token;
  if (patch?.refresh_token) refreshToken.value = patch.refresh_token;
  if (patch?.refresh_expires_at) refreshExpiresAt.value = patch.refresh_expires_at;
  if (patch?.email) meEmail.value = patch.email;
  if (patch?.active_space_id && !activeSpaceId.value) activeSpaceId.value = patch.active_space_id;
}

// --------------------
// Persistence / restore
// --------------------

function restoreAuthSessionForUI() {
  const saved = loadAuthSession();
  if (!saved) return;
  if (saved.apiPrefixLocal) apiPrefixLocal.value = normalizeApiPrefix(saved.apiPrefixLocal);
  if (saved.accessToken) accessToken.value = saved.accessToken;
  if (saved.refreshToken) refreshToken.value = saved.refreshToken;
  if (saved.refreshExpiresAt) refreshExpiresAt.value = saved.refreshExpiresAt;
  if (saved.activeSpaceId) activeSpaceId.value = saved.activeSpaceId;
  if (saved.pickedSpaceId) pickedSpaceId.value = saved.pickedSpaceId;
}

// --------------------
// Actions
// --------------------

async function doPing() {
  try {
    error.value = "";
    const resp = await apiPing(cfgNoAuth());
    last.value = resp;
    pingOk.value = resp?.ok ?? true;
    pingAt.value = new Date().toISOString();
  } catch (e) {
    error.value = e?.message || String(e);
    pingOk.value = false;
    pingAt.value = new Date().toISOString();
  }
}

async function doMe() {
  try {
    error.value = "";
    const resp = await apiMe(cfgAuth(""));
    last.value = resp;
    // Best effort: unify email key
    meEmail.value = resp?.email || resp?.user?.email || "";
  } catch (e) {
    error.value = e?.message || String(e);
  }
}

async function doRegister() {
  try {
    error.value = "";
    const body = {
      email: String(regEmail.value || "").trim(),
      password: String(regPassword.value || ""),
      create_space: !!regCreateSpace.value,
      space_name: String(regSpaceName.value || "").trim(),
      join_code: String(regJoinCode.value || "").trim() || null,
    };
    const resp = await apiRegister(cfgNoAuth(), body);
    last.value = resp;
    setSessionFromResponse(resp);


    // English: Make main tester usable immediately.
    applyToTester();
    // After register/login, refresh spaces list.
    await doListSpaces();
  } catch (e) {
    error.value = e?.message || String(e);
  }
}

async function doLogin() {
  try {
    error.value = "";
    const body = {
      email: String(loginEmail.value || "").trim(),
      password: String(loginPassword.value || ""),
    };
    const resp = await apiLogin(cfgNoAuth(), body);
    last.value = resp;
    setSessionFromResponse(resp);

    // English: Make main tester usable immediately.
    applyToTester();
    await doListSpaces();
  } catch (e) {
    error.value = e?.message || String(e);
  }
}

async function doRefresh() {
  try {
    error.value = "";
    if (!hasRefreshToken.value) throw new Error("No refresh_token");
    const resp = await apiRefresh(cfgNoAuth(), { refresh_token: String(refreshToken.value || "") });
    last.value = resp;
    setSessionFromResponse(resp);
  } catch (e) {
    error.value = e?.message || String(e);
  }
}

async function doLogout() {
  try {
    error.value = "";
    const body = {
      refresh_token: String(refreshToken.value || "").trim() || null,
      all_sessions: !!logoutAll.value,
    };

    // For \"logout all sessions\", backend typically requires Authorization.
    const cfg = logoutAll.value ? cfgAuth("") : cfgNoAuth();
    const resp = await apiLogout(cfg, body);
    last.value = resp;

    // Clear local UI session
    accessToken.value = "";
    refreshToken.value = "";
    refreshExpiresAt.value = "";
    meEmail.value = "";
    activeSpaceId.value = "";
    pickedSpaceId.value = "";
    manageSpaceId.value = "";
    joinCode.value = "";
    clearAuthSession();

    // Clear main tester auth so UI & requests match the logout.
    if (tester?.apiKeyHeader) tester.apiKeyHeader.value = "";
    if (tester?.apiKey) tester.apiKey.value = "";
  } catch (e) {
    error.value = e?.message || String(e);
  }
}

async function doListSpaces() {
  try {
    error.value = "";
    const resp = await apiListSpaces(cfgAuth(""));
    last.value = resp;

    const arr = resp?.results || resp?.spaces || resp?.items || [];
    const incoming = Array.isArray(arr)
      ? arr
          .map((x) => ({
            space_id: x?.space_id || x?.id,
            name: x?.name || x?.title || (x?.space_id || x?.id),
            role: x?.role || x?.member_role || null,
          }))
          .filter((x) => !!x.space_id)
      : [];

    if (tester?.spacesList) {
      const existing = tester.spacesList.value || [];
      tester.spacesList.value = mergeSpaces(existing, incoming, activeSpaceId.value);
    }

    // IMPORTANT: Do not override user's selection when refreshing.
    if (!activeSpaceId.value) {
      const sid = resp?.active_space_id || resp?.space_id || incoming?.[0]?.space_id;
      if (sid) activeSpaceId.value = sid;
    }
  } catch (e) {
    error.value = e?.message || String(e);
  }
}

async function doCreateSpace() {
  try {
    error.value = "";
    const body = { name: createSpaceName.value || "My Family" };
    const resp = await apiCreateSpace(cfgAuth(""), body);
    last.value = resp;
    if (resp?.space_id) activeSpaceId.value = resp.space_id;
    await doListSpaces();
  } catch (e) {
    error.value = e?.message || String(e);
  }
}

async function doCreateInvite() {
  try {
    error.value = "";
    const sid = String(activeSpaceId.value || "").trim();
    if (!sid) throw new Error("Pick a space_id first");
    const body = { role: inviteRole.value, ttl_hours: inviteTtlHours.value, max_uses: inviteMaxUses.value };
    const resp = await apiCreateInvite(cfgAuth(sid), sid, body);
    last.value = resp;
    if (resp?.code) joinCode.value = resp.code;
  } catch (e) {
    error.value = e?.message || String(e);
  }
}

async function doJoinSpace() {
  try {
    error.value = "";
    const body = { code: joinCode.value };
    const resp = await apiJoinSpace(cfgAuth(""), body);
    last.value = resp;
    if (resp?.space_id) activeSpaceId.value = resp.space_id;
    await doListSpaces();
  } catch (e) {
    error.value = e?.message || String(e);
  }
}

async function doMembers() {
  try {
    error.value = "";
    const sid = String(targetSpaceId.value || "").trim();
    if (!sid) throw new Error("No space selected");
    const resp = await apiListSpaceMembers(cfgAuth(sid), sid);
    last.value = resp;
  } catch (e) {
    error.value = e?.message || String(e);
  }
}

async function doUpdateMemberRole() {
  try {
    error.value = "";
    const sid = String(targetSpaceId.value || "").trim();
    const uid = String(manageMemberUserId.value || "").trim();
    if (!sid) throw new Error("No space selected");
    if (!uid) throw new Error("No user_id");
    const resp = await apiUpdateSpaceMemberRole(cfgAuth(sid), sid, uid, { role: manageMemberRole.value });
    last.value = resp;
  } catch (e) {
    error.value = e?.message || String(e);
  }
}

async function doRemoveMember() {
  try {
    error.value = "";
    const sid = String(targetSpaceId.value || "").trim();
    const uid = String(manageMemberUserId.value || "").trim();
    if (!sid) throw new Error("No space selected");
    if (!uid) throw new Error("No user_id");
    const ok = window.confirm(`Remove member ${uid} from ${sid}?`);
    if (!ok) return;
    const resp = await apiRemoveSpaceMember(cfgAuth(sid), sid, uid);
    last.value = resp;
  } catch (e) {
    error.value = e?.message || String(e);
  }
}

async function doLeaveSpace() {
  try {
    error.value = "";
    const sid = String(targetSpaceId.value || "").trim();
    if (!sid) throw new Error("No space selected");
    const ok = window.confirm(`Leave space ${sid}?`);
    if (!ok) return;
    const resp = await apiLeaveSpace(cfgAuth(sid), sid);
    last.value = resp;

    // Best effort: refresh spaces after leaving
    if (sid === activeSpaceId.value) {
      activeSpaceId.value = "";
      manageSpaceId.value = "";
    }
    await doListSpaces();
  } catch (e) {
    error.value = e?.message || String(e);
  }
}

function clearResult() {
  last.value = null;
  error.value = "";
}

async function copy(text) {
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    // ignore
  }
}

function applySpaceToMain() {
  if (!tester) return;
  if (tester?.spaceId) tester.spaceId.value = activeSpaceId.value || tester.spaceId.value || "";
}

function applyToTester() {
  if (!tester) return;
  if (!hasAccessToken.value) return;
  // Keep API prefix unchanged. Only set auth header/value.
  tester.apiKeyHeader.value = "Authorization";
  tester.apiKey.value = `Bearer ${String(effectiveAccessToken.value || "").trim()}`;

  // Sync active space to main tester.
  if (tester.spaceId) tester.spaceId.value = activeSpaceId.value || tester.spaceId.value || "";

  // Persist modal session so refresh keeps UI consistent.
  saveAuthSession({
    apiPrefixLocal: apiPrefixLocal.value || "",
    accessToken: effectiveAccessToken.value || "",
    refreshToken: refreshToken.value || "",
    refreshExpiresAt: refreshExpiresAt.value || "",
    activeSpaceId: activeSpaceId.value || "",
    pickedSpaceId: pickedSpaceId.value || "",
  });
}

// --------------------
// Watchers
// --------------------

watch(
  () => props.open,
  (v) => {
    if (!v) return;
    restoreAuthSessionForUI();
    // On open, keep api prefix consistent with main tester if present.
    if (tester?.apiPrefix?.value) apiPrefixLocal.value = normalizeApiPrefix(tester.apiPrefix.value);
    if (tester?.spaceId?.value) activeSpaceId.value = tester.spaceId.value;

    // If we already have a token but no cached spaces, auto-load once for dropdown UI.
    if (hasAccessToken.value && tester?.spacesList && ((tester?.spacesList?.value?.length ?? 0) === 0)) {
      doListSpaces();
    }
  },
  { immediate: true }
);

watch(
  () => apiPrefixLocal.value,
  (v) => {
    apiPrefixLocal.value = normalizeApiPrefix(v);
  }
);

watch(
  () => activeSpaceId.value,
  () => {
    // Keep the "picked" dropdown in sync once user selects.
    if (activeSpaceId.value) pickedSpaceId.value = activeSpaceId.value;
  }
);

watch(
  () => pickedSpaceId.value,
  (v) => {
    if (v && v !== activeSpaceId.value) activeSpaceId.value = v;
  }
);

// Save UI state as user types.
watch(
  () => ({
    apiPrefixLocal: apiPrefixLocal.value,
    accessToken: accessToken.value,
    refreshToken: refreshToken.value,
    refreshExpiresAt: refreshExpiresAt.value,
    activeSpaceId: activeSpaceId.value,
    pickedSpaceId: pickedSpaceId.value,
  }),
  (v) => saveAuthSession(v),
  { deep: true }
);
</script>

<style scoped>
.atmOverlay {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  z-index: 9999;
}

.atmModal {
  width: min(1200px, 96vw);
  height: min(880px, 92vh);
  background: #18322c;
  color: #e2e8f0;
  border-radius: 12px;
  box-shadow: 0 10px 40px rgba(0,0,0,0.35);
  border: 1px solid rgba(148,163,184,0.2);
  display: flex;
  flex-direction: column;
}

.atmHeader {
  padding: 12px 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid rgba(148,163,184,0.2);
}

.atmTitle { font-weight: 700; font-size: 14px; letter-spacing: 0.4px; }
.atmClose {
  background: transparent;
  border: 1px solid rgba(148,163,184,0.3);
  color: #e2e8f0;
  border-radius: 8px;
  padding: 6px 10px;
  cursor: pointer;
}

.atmBody { padding: 14px; overflow: auto; flex: 1; }

.atmGrid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
@media (max-width: 980px) {
  .atmGrid { grid-template-columns: 1fr; }
}

.atmCol { display: flex; flex-direction: column; gap: 12px; }
.atmCard {
  background: rgba(15, 23, 42, 0.65);
  border: 1px solid rgba(148,163,184,0.18);
  border-radius: 12px;
  padding: 12px;
}

.atmCardTitle { font-weight: 700; margin-bottom: 8px; font-size: 13px; }

.atmRow {
  display: grid;
  grid-template-columns: 140px 1fr;
  gap: 10px;
  align-items: center;
  margin-bottom: 8px;
}

.atmLabel { font-size: 12px; color: rgba(226,232,240,0.85); }

.atmInput, .atmTextarea, select.atmInput {
  width: 100%;
  background-color: rgba(2,6,23,0.55);
  border: 1px solid rgba(148,163,184,0.25);
  color: #e2e8f0;
  border-radius: 10px;
  padding: 8px 10px;
  font-size: 12px;
  outline: none;
}

select.atmInput {
  appearance: none;
  -webkit-appearance: none;
  -moz-appearance: none;
  background-color: rgba(2,6,23,0.55);
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'%3E%3Cpath fill='%2394a3b8' d='M2 4l4 4 4-4'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 10px center;
  background-size: 12px;
  padding-right: 28px;
  cursor: pointer;
}

.atmTextarea { resize: vertical; }

.atmBtnRow { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 6px; }

.atmBtn, .atmBtnPrimary {
  background: rgba(2,6,23,0.55);
  border: 1px solid rgba(148,163,184,0.25);
  color: #e2e8f0;
  border-radius: 10px;
  padding: 8px 10px;
  font-size: 12px;
  cursor: pointer;
}

.atmBtnPrimary {
  background: rgba(59,130,246,0.25);
  border-color: rgba(59,130,246,0.45);
}

.atmBtn:disabled, .atmBtnPrimary:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.atmHint { font-size: 12px; color: rgba(226,232,240,0.75); margin-top: 6px; }
.atmHint code { background: rgba(2,6,23,0.55); padding: 2px 6px; border-radius: 8px; }

.atmError {
  background: rgba(239,68,68,0.15);
  border: 1px solid rgba(239,68,68,0.35);
  color: #fecaca;
  padding: 8px 10px;
  border-radius: 10px;
  font-size: 12px;
  margin-bottom: 8px;
}

.atmList { margin: 0; padding-left: 18px; font-size: 12px; color: rgba(226,232,240,0.8); }
.atmList code { background: rgba(2,6,23,0.55); padding: 2px 6px; border-radius: 8px; }

.atmFooter {
  padding: 12px 14px;
  border-top: 1px solid rgba(148,163,184,0.2);
  display: flex;
  justify-content: flex-end;
}
</style>