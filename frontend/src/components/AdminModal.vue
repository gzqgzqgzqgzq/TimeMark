<template>
  <div v-if="open" class="admOverlay" @click.self="emit('close')">
    <div class="admModal">
      <div class="admHeader">
        <div class="admTitle">Admin Console</div>
        <button class="admClose" @click="emit('close')">✕</button>
      </div>

      <div class="admBody">
        <div class="admGrid">
          <!-- Left column -->
          <div class="admCol">
            <section class="admCard">
              <div class="admCardTitle">Session</div>
              <div class="admHint">
                English: This panel uses the same JWT token you set in the Auth Tester (Authorization: Bearer ...).
              </div>

              <div class="admRow">
                <div class="admLabel">Status</div>
                <div class="admValue">
                  <span v-if="!hasToken" class="admBad">Not logged in</span>
                  <span v-else-if="meLoading" class="admMuted">Loading...</span>
                  <span v-else-if="isGlobalAdmin" class="admGood">Global admin</span>
                  <span v-else class="admBad">Not a global admin</span>
                </div>
              </div>

              <div class="admBtnRow">
                <button class="admBtn" @click="loadMe" :disabled="!hasToken || busy">GET /auth/me</button>
                <button class="admBtn" @click="loadUsers" :disabled="!canUseAdmin || busy">GET /admin/users</button>
              </div>
            </section>

            <section class="admCard">
              <div class="admCardTitle">Users</div>

              <div class="admRow">
                <div class="admLabel">Query</div>
                <input class="admInput" v-model="q" placeholder="email contains..." />
              </div>

              <div class="admRow">
                <div class="admLabel">Limit</div>
                <input class="admInput" v-model.number="limit" type="number" min="1" max="500" />
              </div>

              <div class="admBtnRow">
                <button class="admBtnPrimary" @click="loadUsers" :disabled="!canUseAdmin || busy">Search</button>
                <button class="admBtn" @click="clearUsers" :disabled="busy">Clear</button>
              </div>

              <div class="admList" v-if="users.length">
                <div
                    class="admListItem"
                    v-for="u in users"
                    :key="u.id"
                    :class="{ active: selected && selected.id === u.id }"
                    @click="selectUser(u)"
                >
                  <div class="admListTitle">
                    <span class="admMono">{{ u.email }}</span>
                    <span v-if="u.is_global_admin" class="admTag">admin</span>
                    <span v-if="u.is_disabled" class="admTagWarn">disabled</span>
                  </div>
                  <div class="admListSub admMono">{{ u.id }}</div>
                </div>
              </div>

              <div v-else class="admHint">
                English: Click “Search” to load users. Selecting a user opens actions on the right.
              </div>
            </section>

            <section class="admCard">
              <div class="admCardTitle">Maintenance</div>
              <div class="admHint">
                English: These endpoints are protected by global admin and do not require X-Space-Id.
              </div>

              <div class="admBtnRow">
                <button class="admBtn" @click="rebuildContent" :disabled="!canUseAdmin || busy">POST /admin/rebuild/content</button>
                <button class="admBtn" @click="rebuildImages" :disabled="!canUseAdmin || busy">POST /admin/rebuild/images</button>
                <button class="admBtn" @click="rebuildCaptions" :disabled="!canUseAdmin || busy">POST /admin/rebuild/captions</button>
              </div>

              <div class="admDivider"></div>

              <div class="admHint">
                English: People index. The optional space_id below applies ONLY to the people endpoints in this section.
              </div>

              <div class="admRow">
                <div class="admLabel">People space_id</div>
                <div class="admValue">
                  <input class="admInput" v-model="peopleSpaceId" placeholder="(optional) space_xxx..." />
                </div>
              </div>

              <div class="admRow">
                <div class="admLabel">Health sample</div>
                <div class="admValue">
                  <input class="admInput" type="number" min="0" max="200" v-model.number="peopleHealthSampleSize" />
                </div>
              </div>

              <div class="admBtnRow">
                <button class="admBtn" @click="peopleHealth" :disabled="!canUseAdmin || busy">GET /admin/people/index/health</button>
                <button class="admBtn" @click="rebuildPeople" :disabled="!canUseAdmin || busy">POST /admin/rebuild/people</button>
              </div>
            </section>
          </div>

          <!-- Right column -->
          <div class="admCol">
            <section class="admCard">
              <div class="admCardTitle">Selected User</div>

              <div v-if="!selected" class="admHint">
                English: Select a user from the list to view details and run actions.
              </div>

              <div v-else>
                <div class="admRow">
                  <div class="admLabel">User ID</div>
                  <div class="admValue admMono">{{ selected.id }}</div>
                </div>
                <div class="admRow">
                  <div class="admLabel">Email</div>
                  <div class="admValue admMono">{{ selected.email }}</div>
                </div>
                <div class="admRow">
                  <div class="admLabel">Flags</div>
                  <div class="admValue">
                    <span v-if="selected.is_global_admin" class="admTag">global admin</span>
                    <span v-else class="admMuted">not admin</span>
                    <span v-if="selected.is_disabled" class="admTagWarn">disabled</span>
                  </div>
                </div>

                <div class="admDivider"></div>

                <div class="admRow">
                  <div class="admLabel">Reason</div>
                  <input class="admInput" v-model="reason" placeholder="optional (for audit log)" />
                </div>

                <div class="admBtnRow">
                  <button class="admBtn" @click="disableUser" :disabled="!canUseAdmin || busy || selected.is_disabled">Disable</button>
                  <button class="admBtn" @click="enableUser" :disabled="!canUseAdmin || busy || !selected.is_disabled">Enable</button>
                </div>

                <div class="admBtnRow">
                  <button class="admBtn" @click="grantAdmin" :disabled="!canUseAdmin || busy || selected.is_global_admin">Grant admin</button>
                  <button class="admBtn" @click="revokeAdmin" :disabled="!canUseAdmin || busy || !selected.is_global_admin">Revoke admin</button>
                </div>

                <div class="admDivider"></div>

                <div class="admRow">
                  <label class="admCheck">
                    <input type="checkbox" v-model="hardDelete" />
                    <span>Hard delete (dangerous)</span>
                  </label>
                </div>
                <div class="admBtnRow">
                  <button class="admBtnDanger" @click="deleteUser" :disabled="!canUseAdmin || busy">Delete user</button>
                </div>

                <div class="admHint">
                  English: Soft delete (default) disables login and marks deleted_at. Hard delete is blocked if the user still has space memberships.
                </div>
              </div>
            </section>

            <section class="admCard">
              <div class="admCardTitle">Output</div>
              <div v-if="error" class="admError">{{ error }}</div>
              <pre v-if="lastPretty" class="admPre">{{ lastPretty }}</pre>
              <div v-else class="admHint">English: Results will show here.</div>
            </section>
          </div>
        </div>
      </div>

      <div class="admFooter">
        <button class="admBtn" @click="emit('close')">Close</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, inject, ref, watch } from "vue";

import {
  apiMe,
  apiAdminListUsers,
  apiAdminGetUser,
  apiAdminDisableUser,
  apiAdminEnableUser,
  apiAdminGrantGlobalAdmin,
  apiAdminRevokeGlobalAdmin,
  apiAdminDeleteUser,
  apiAdminRebuildContent,
  apiAdminRebuildImages,
  apiAdminRebuildCaptions,
  apiAdminPeopleIndexHealth,
  apiAdminRebuildPeople,
} from "../apiContract";

const props = defineProps({
  open: { type: Boolean, default: false },
});

const emit = defineEmits(["close"]);

const tester = inject("tester", null);

function cfgFromTester() {
  return {
    apiPrefix: tester?.apiPrefix?.value || "/v1",
    apiKeyHeader: tester?.apiKeyHeader?.value || "Authorization",
    apiKey: tester?.apiKey?.value || "",
    // keep a spaceId around for any endpoints that might read it
    spaceId: tester?.spaceId?.value || "",
  };
}

const busy = ref(false);
const error = ref("");
const last = ref(null);

const me = ref(null);
const meLoading = ref(false);

const q = ref("");
const limit = ref(100);
const users = ref([]);
const selected = ref(null);

const reason = ref("");
const hardDelete = ref(false);

const peopleSpaceId = ref("");
const peopleHealthSampleSize = ref(20);

const lastPretty = computed(() => (last.value ? JSON.stringify(last.value, null, 2) : ""));

const hasToken = computed(() => {
  if (!tester) return false;
  const h = String(tester.apiKeyHeader?.value || "");
  const v = String(tester.apiKey?.value || "");
  return h.toLowerCase() === "authorization" && v.toLowerCase().startsWith("bearer ");
});

const isGlobalAdmin = computed(() => !!me.value?.is_global_admin || !!me.value?.isGlobalAdmin);
const canUseAdmin = computed(() => hasToken.value && isGlobalAdmin.value);

function setOk(data) {
  error.value = "";
  last.value = data;
}
function setErr(e) {
  error.value = e?.message || String(e);
  last.value = null;
}

async function loadMe() {
  try {
    meLoading.value = true;
    const data = await apiMe(cfgFromTester());
    me.value = data;
    setOk(data);
  } catch (e) {
    setErr(e);
  } finally {
    meLoading.value = false;
  }
}

async function loadUsers() {
  try {
    busy.value = true;
    const qq = (q.value || "").trim();
    const lim = Math.max(1, Math.min(500, Number(limit.value || 100)));
    const data = await apiAdminListUsers(cfgFromTester(), qq || undefined, lim);
    users.value = Array.isArray(data) ? data : (data?.results || []);
    if (users.value.length && !selected.value) selected.value = users.value[0];
    setOk({ ok: true, count: users.value.length, users: users.value });
  } catch (e) {
    setErr(e);
  } finally {
    busy.value = false;
  }
}

function clearUsers() {
  users.value = [];
  selected.value = null;
  last.value = null;
  error.value = "";
}

async function selectUser(u) {
  selected.value = u;
  try {
    busy.value = true;
    const data = await apiAdminGetUser(cfgFromTester(), u.id);
    selected.value = data;
    setOk(data);
  } catch (e) {
    setErr(e);
  } finally {
    busy.value = false;
  }
}

async function disableUser() {
  try {
    if (!selected.value?.id) throw new Error("No user selected");
    busy.value = true;
    const r = (reason.value || "").trim();
    const data = await apiAdminDisableUser(cfgFromTester(), selected.value.id, r || undefined);
    setOk(data);
    await selectUser({ id: selected.value.id });
    await loadUsers();
  } catch (e) {
    setErr(e);
  } finally {
    busy.value = false;
  }
}

async function enableUser() {
  try {
    if (!selected.value?.id) throw new Error("No user selected");
    busy.value = true;
    const data = await apiAdminEnableUser(cfgFromTester(), selected.value.id);
    setOk(data);
    await selectUser({ id: selected.value.id });
    await loadUsers();
  } catch (e) {
    setErr(e);
  } finally {
    busy.value = false;
  }
}

async function grantAdmin() {
  try {
    if (!selected.value?.id) throw new Error("No user selected");
    busy.value = true;
    const data = await apiAdminGrantGlobalAdmin(cfgFromTester(), selected.value.id);
    setOk(data);
    await selectUser({ id: selected.value.id });
    await loadUsers();
    await loadMe();
  } catch (e) {
    setErr(e);
  } finally {
    busy.value = false;
  }
}

async function revokeAdmin() {
  try {
    if (!selected.value?.id) throw new Error("No user selected");
    busy.value = true;
    const data = await apiAdminRevokeGlobalAdmin(cfgFromTester(), selected.value.id);
    setOk(data);
    await selectUser({ id: selected.value.id });
    await loadUsers();
    await loadMe();
  } catch (e) {
    setErr(e);
  } finally {
    busy.value = false;
  }
}

async function deleteUser() {
  try {
    if (!selected.value?.id) throw new Error("No user selected");
    const ok = confirm(
        hardDelete.value
            ? "Hard delete is dangerous and may be blocked if the user still has space memberships. Continue?"
            : "Soft delete will disable login and mark deleted_at. Continue?"
    );
    if (!ok) return;

    busy.value = true;
    const data = await apiAdminDeleteUser(cfgFromTester(), selected.value.id, !!hardDelete.value);
    setOk(data);
    selected.value = null;
    await loadUsers();
  } catch (e) {
    setErr(e);
  } finally {
    busy.value = false;
  }
}

async function rebuildContent() {
  try {
    busy.value = true;
    const data = await apiAdminRebuildContent(cfgFromTester());
    setOk(data);
  } catch (e) {
    setErr(e);
  } finally {
    busy.value = false;
  }
}

async function rebuildImages() {
  try {
    busy.value = true;
    const data = await apiAdminRebuildImages(cfgFromTester());
    setOk(data);
  } catch (e) {
    setErr(e);
  } finally {
    busy.value = false;
  }
}

async function rebuildCaptions() {
  try {
    busy.value = true;
    const data = await apiAdminRebuildCaptions(cfgFromTester());
    setOk(data);
  } catch (e) {
    setErr(e);
  } finally {
    busy.value = false;
  }
}


async function peopleHealth() {
  try {
    busy.value = true;
    const sid = String(peopleSpaceId.value || "").trim();
    const nRaw = Number(peopleHealthSampleSize.value || 0);
    const n = Number.isFinite(nRaw) ? Math.max(0, Math.min(200, Math.floor(nRaw))) : 20;
    const data = await apiAdminPeopleIndexHealth(cfgFromTester(), n, sid || undefined);
    setOk(data);
  } catch (e) {
    setErr(e);
  } finally {
    busy.value = false;
  }
}

async function rebuildPeople() {
  try {
    busy.value = true;
    const sid = String(peopleSpaceId.value || "").trim();
    const data = await apiAdminRebuildPeople(cfgFromTester(), sid || undefined);
    setOk(data);
  } catch (e) {
    setErr(e);
  } finally {
    busy.value = false;
  }
}
watch(
    () => props.open,
    async (v) => {
      if (!v) return;
      if (hasToken.value) {
        await loadMe();
        if (isGlobalAdmin.value) await loadUsers();
      }
    }
);
</script>

<style scoped>
.admOverlay {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.55);
  z-index: 9999;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 18px;
}

.admModal {
  width: min(1180px, 96vw);
  height: min(720px, 90vh);
  background: #0b1220;
  color: #e5e7eb;
  border: 1px solid rgba(255,255,255,0.12);
  border-radius: 14px;
  box-shadow: 0 18px 60px rgba(0,0,0,0.45);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.admHeader {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 14px;
  border-bottom: 1px solid rgba(255,255,255,0.10);
}

.admTitle { font-weight: 800; letter-spacing: 0.2px; }

.admClose {
  border: 1px solid rgba(255,255,255,0.20);
  background: transparent;
  color: #e5e7eb;
  border-radius: 10px;
  padding: 6px 10px;
  cursor: pointer;
}

.admBody { padding: 14px; overflow: auto; flex: 1; }

.admGrid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.admCol { display: flex; flex-direction: column; gap: 14px; }

.admCard {
  background: rgba(255,255,255,0.04);
  border: 1px solid rgba(255,255,255,0.10);
  border-radius: 14px;
  padding: 12px;
}

.admCardTitle { font-weight: 800; margin-bottom: 10px; }

.admRow {
  display: grid;
  grid-template-columns: 110px 1fr;
  gap: 10px;
  align-items: center;
  margin: 8px 0;
}

.admLabel { font-size: 12px; opacity: 0.9; }
.admValue { font-size: 13px; }
.admInput {
  width: 100%;
  padding: 8px 10px;
  border-radius: 10px;
  border: 1px solid rgba(255,255,255,0.18);
  background: rgba(0,0,0,0.25);
  color: #e5e7eb;
}

.admBtnRow { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }

.admBtn, .admBtnPrimary, .admBtnDanger {
  border-radius: 12px;
  padding: 8px 10px;
  border: 1px solid rgba(255,255,255,0.18);
  background: rgba(255,255,255,0.08);
  color: #e5e7eb;
  cursor: pointer;
  font-weight: 700;
  font-size: 12px;
}

.admBtnPrimary {
  background: rgba(59,130,246,0.35);
  border-color: rgba(59,130,246,0.6);
}

.admBtnDanger {
  background: rgba(239,68,68,0.28);
  border-color: rgba(239,68,68,0.55);
}

.admBtn:disabled, .admBtnPrimary:disabled, .admBtnDanger:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.admHint {
  margin-top: 8px;
  font-size: 12px;
  opacity: 0.75;
  line-height: 1.35;
}

.admList {
  margin-top: 10px;
  border: 1px solid rgba(255,255,255,0.10);
  border-radius: 12px;
  overflow: auto;
  max-height: 240px;
}

.admListItem {
  padding: 10px 10px;
  border-bottom: 1px solid rgba(255,255,255,0.08);
  cursor: pointer;
}
.admListItem:last-child { border-bottom: none; }
.admListItem:hover { background: rgba(255,255,255,0.06); }
.admListItem.active { background: rgba(59,130,246,0.14); }

.admListTitle { display: flex; gap: 8px; align-items: center; }
.admListSub { opacity: 0.75; font-size: 12px; margin-top: 4px; }

.admTag, .admTagWarn {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid rgba(255,255,255,0.16);
  opacity: 0.9;
}
.admTagWarn {
  border-color: rgba(239,68,68,0.55);
  background: rgba(239,68,68,0.18);
}

.admDivider {
  height: 1px;
  background: rgba(255,255,255,0.10);
  margin: 12px 0;
}

.admError {
  color: #fecaca;
  background: rgba(239,68,68,0.14);
  border: 1px solid rgba(239,68,68,0.35);
  padding: 10px;
  border-radius: 12px;
  margin-bottom: 10px;
  font-size: 12px;
}

.admPre {
  background: rgba(0,0,0,0.30);
  border: 1px solid rgba(255,255,255,0.10);
  border-radius: 12px;
  padding: 10px;
  overflow: auto;
  max-height: 260px;
  font-size: 12px;
  line-height: 1.35;
  white-space: pre-wrap;
  word-break: break-word;
}

.admFooter {
  padding: 12px 14px;
  border-top: 1px solid rgba(255,255,255,0.10);
  display: flex;
  justify-content: flex-end;
}

.admMono { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace; }
.admGood { color: #86efac; }
.admBad { color: #fca5a5; }
.admMuted { opacity: 0.75; }

.admCheck {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: 12px;
  opacity: 0.9;
}

@media (max-width: 980px) {
  .admGrid { grid-template-columns: 1fr; }
}
</style>
