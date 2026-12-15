<template>
  <section class="admin-page">
    <div class="page-intro">
      <p class="kicker">Internal workspace</p>
      <h1>Admin and diagnostic tools for rebuilding, cleanup, and demo support</h1>
      <p>
        This page is intentionally hidden from the main product flow. Use it for internal demos,
        maintenance actions, and tester-facing controls that should not appear in the public-facing
        navigation.
      </p>
    </div>

    <div class="warning-banner">
      <strong>Developer-only view</strong>
      <span>
        Keep this route out of the main user navigation. It is for internal maintenance, debug,
        and reset workflows.
      </span>
    </div>

    <!-- Admin gate -->
    <div v-if="!hasToken" class="gate-card">
      <strong>Not logged in</strong>
      <p>Please log in with a global admin account to use these tools.</p>
    </div>

    <div v-else-if="meLoading" class="gate-card">
      <p>Checking admin access...</p>
    </div>

    <div v-else-if="!isGlobalAdmin" class="gate-card gate-error">
      <strong>Access denied</strong>
      <p>Your account does not have the global admin flag. Contact an administrator.</p>
    </div>

    <!-- Admin content -->
    <template v-else>
      <div class="admin-workbench">
        <div class="operations-panel">
          <div class="operations-grid">
            <!-- Left operation column: Pipeline actions -->
            <div class="admin-column pipeline-column">
          <article class="panel-card actions-card">
            <div class="card-header">
              <div>
                <p class="kicker">Pipeline actions</p>
                <h2>Rebuild and sync</h2>
              </div>
              <span class="status-badge">Admin mode</span>
            </div>

            <div class="action-list">
              <div class="action-item">
                <div>
                  <strong>Rebuild content index</strong>
                  <p>Refresh searchable text and metadata vector structures.</p>
                </div>
                <button class="secondary-btn action-run-btn" type="button" :disabled="busy" @click="rebuildContent">
                  {{ busy && busyAction === "rebuildContent" ? "Running..." : "Rebuild" }}
                </button>
              </div>

              <div class="action-item">
                <div>
                  <strong>Rebuild image index</strong>
                  <p>Refresh image embeddings and caption structures.</p>
                </div>
                <button class="secondary-btn action-run-btn" type="button" :disabled="busy" @click="rebuildImages">
                  {{ busy && busyAction === "rebuildImages" ? "Running..." : "Rebuild" }}
                </button>
              </div>

              <div class="action-item">
                <div>
                  <strong>Rebuild caption embeddings</strong>
                  <p>Re-index caption text embeddings for search.</p>
                </div>
                <button class="secondary-btn action-run-btn" type="button" :disabled="busy" @click="rebuildCaptions">
                  {{ busy && busyAction === "rebuildCaptions" ? "Running..." : "Rebuild" }}
                </button>
              </div>

              <div class="action-item">
                <div>
                  <strong>Rebuild people index</strong>
                  <p>Re-run person linking and vector collection. Optional space filter below.</p>
                </div>
                <button class="secondary-btn action-run-btn" type="button" :disabled="busy" @click="rebuildPeople">
                  {{ busy && busyAction === "rebuildPeople" ? "Running..." : "Rebuild" }}
                </button>
              </div>

              <div class="action-item">
                <div>
                  <strong>Rebuild document-person links</strong>
                  <p>Update chapter-to-source relationships for reviewed materials.</p>
                </div>
                <button class="secondary-btn action-run-btn" type="button" :disabled="busy" @click="rebuildDocumentPeople">
                  {{ busy && busyAction === "rebuildDocumentPeople" ? "Running..." : "Rebuild" }}
                </button>
              </div>
            </div>

            <div class="inline-input-row">
              <label>
                <span class="input-label">People space_id (optional)</span>
                <input class="inline-input" v-model="peopleSpaceId" placeholder="space_xxx..." />
              </label>
            </div>
          </article>

          <article class="panel-card diagnostics-card">
            <div class="card-header">
              <div>
                <p class="kicker">System health</p>
                <h2>Diagnostics</h2>
              </div>
            </div>

            <div class="action-item">
              <div>
                <strong>People index health</strong>
                <p>Compare DB records vs Qdrant vector collection.</p>
              </div>
              <button class="secondary-btn" type="button" :disabled="busy" @click="checkPeopleHealth">
                {{ busy && busyAction === "peopleHealth" ? "Checking..." : "Check health" }}
              </button>
            </div>

            <div class="inline-input-row">
              <label>
                <span class="input-label">Sample size</span>
                <input class="inline-input inline-input-sm" v-model.number="healthSampleSize" type="number" min="0" max="200" />
              </label>
            </div>

            <div class="divider"></div>

            <div class="card-header sub-header">
              <div>
                <p class="kicker">Meta-RAG debug</p>
                <h2>Traces</h2>
              </div>
            </div>

            <div class="user-action-row">
              <input class="inline-input inline-input-sm" v-model.number="metaRagLimit" type="number" min="1" max="200" placeholder="Limit" />
              <input class="inline-input" v-model="metaRagKind" placeholder="Kind (optional)" />
              <button class="secondary-btn" type="button" :disabled="busy" @click="loadMetaRagRecent">Fetch</button>
              <button class="danger-btn-sm" type="button" :disabled="busy" @click="clearMetaRag">Clear</button>
            </div>
          </article>
            </div>

            <!-- Right operation column: User and maintenance actions -->
            <div class="admin-column management-column">
        <article class="panel-card cleanup-card">
          <div class="card-header">
            <div>
              <p class="kicker">User management</p>
              <h2>Accounts</h2>
            </div>
          </div>

          <div class="user-search-row">
            <input class="search-input" v-model="userQuery" placeholder="Search by email..." @keyup.enter="loadUsers" />
            <button class="secondary-btn" type="button" :disabled="busy" @click="loadUsers">Search</button>
          </div>

          <div class="user-list" v-if="users.length">
            <div
              class="user-item"
              v-for="u in users"
              :key="u.id"
              :class="{ active: selectedUser && selectedUser.id === u.id }"
              @click="selectUser(u)"
            >
              <div class="user-item-header">
                <span class="user-email">{{ u.email }}</span>
                <span v-if="u.is_global_admin" class="tag-admin">admin</span>
                <span v-if="u.is_disabled" class="tag-disabled">disabled</span>
              </div>
              <span class="user-id">{{ u.id }}</span>
            </div>
          </div>
          <div v-else class="empty-hint">Click Search to load users.</div>

          <!-- Selected user actions -->
          <div v-if="selectedUser" class="selected-user-card">
            <div class="selected-user-header">
              <strong>{{ selectedUser.email }}</strong>
              <div class="user-flags">
                <span v-if="selectedUser.is_global_admin" class="tag-admin">global admin</span>
                <span v-else class="tag-muted">not admin</span>
                <span v-if="selectedUser.is_disabled" class="tag-disabled">disabled</span>
              </div>
            </div>

            <div v-if="selectedUserSpaces.length" class="related-space-card">
              <div class="related-space-title">
                <strong>Related spaces</strong>
                <span>{{ selectedUserSpaces.length }}</span>
              </div>
              <button
                v-for="s in selectedUserSpaces"
                :key="s.space_id"
                class="related-space-item"
                type="button"
                @click="selectRelatedSpace(s)"
              >
                <span>
                  <span class="space-name">{{ s.name }}</span>
                  <span class="user-id">{{ s.space_id }}</span>
                </span>
                <span class="user-flags">
                  <span class="tag-muted">{{ s.role }}</span>
                  <span v-if="s.is_deleted" class="tag-disabled">deleted</span>
                  <span v-if="s.sole_owner" class="tag-disabled">only owner</span>
                </span>
              </button>
            </div>
            <div v-else class="empty-hint compact-hint">No related spaces.</div>

            <div class="user-action-row">
              <input class="inline-input" v-model="disableReason" placeholder="Reason (optional, for audit)" />
            </div>

            <div class="user-action-row">
              <button class="secondary-btn" type="button" :disabled="busy || selectedUser.is_disabled" @click="disableUser">Disable</button>
              <button class="secondary-btn" type="button" :disabled="busy || !selectedUser.is_disabled" @click="enableUser">Enable</button>
            </div>

            <div class="user-action-row">
              <button class="secondary-btn" type="button" :disabled="busy || selectedUser.is_global_admin" @click="grantAdmin">Grant admin</button>
              <button class="secondary-btn" type="button" :disabled="busy || !selectedUser.is_global_admin" @click="revokeAdmin">Revoke admin</button>
            </div>

            <div class="user-action-row danger-row">
              <label class="hard-delete-check">
                <input type="checkbox" v-model="hardDelete" />
                <span>Hard delete</span>
              </label>
              <button class="danger-btn" type="button" :disabled="busy" @click="deleteUser">Delete user</button>
            </div>
          </div>

        </article>

          <article class="panel-card maintenance-card">
          <div class="card-header">
            <div>
              <p class="kicker">Content maintenance</p>
              <h2>Cleanup</h2>
            </div>
          </div>

          <div class="action-item">
            <div>
              <strong>Cleanup orphan audio files</strong>
              <p>Remove local audio cache files with no matching DB record.</p>
            </div>
            <div class="cleanup-controls">
              <label class="hard-delete-check">
                <input type="checkbox" v-model="audioDryRun" />
                <span>Dry run</span>
              </label>
              <input class="inline-input inline-input-sm" v-model.number="audioLimit" type="number" min="1" max="1000" placeholder="Limit" />
              <button class="secondary-btn" type="button" :disabled="busy" @click="cleanupAudio">
                {{ busy && busyAction === "cleanupAudio" ? "Running..." : "Run cleanup" }}
              </button>
            </div>
          </div>

          <!-- Space management -->
          <div class="divider"></div>
          <div class="card-header sub-header">
            <div>
              <p class="kicker">Space management</p>
              <h2>Spaces</h2>
            </div>
            <button class="secondary-btn" type="button" :disabled="busy" @click="loadSpaces">Load spaces</button>
          </div>

          <div class="inline-input-row">
            <label>
              <span class="input-label">Target space_id</span>
              <input class="inline-input" v-model="spaceTargetId" placeholder="space_xxx..." />
            </label>
            <label class="hard-delete-check">
              <input type="checkbox" v-model="spaceIncludeDeleted" @change="loadSpaces" />
              <span>Show deleted</span>
            </label>
          </div>

          <div v-if="spaces.length" class="space-list">
            <div
              class="space-item"
              v-for="s in spaces"
              :key="s.space_id"
              :class="{ deleted: s.is_deleted }"
              @click="spaceTargetId = s.space_id"
            >
              <div class="space-item-header">
                <span class="space-name">{{ s.name }}</span>
                <span v-if="s.is_deleted" class="tag-disabled">deleted</span>
                <span v-if="s.role" class="tag-muted">{{ s.role }}</span>
              </div>
              <span class="user-id">{{ s.space_id }}</span>
            </div>
          </div>
          <div v-else class="empty-hint">Click "Load spaces" to list all spaces.</div>

          <div class="user-action-row">
            <button class="danger-btn-sm" type="button" :disabled="busy" @click="softDeleteSpace">Soft delete</button>
            <button class="secondary-btn" type="button" :disabled="busy" @click="restoreSpace">Restore</button>
            <button class="danger-btn" type="button" :disabled="busy" @click="purgeSpace">Hard purge</button>
          </div>

          <!-- Document / Asset delete -->
          <div class="divider"></div>
          <div class="card-header sub-header">
            <div>
              <p class="kicker">Delete content</p>
              <h2>Document / Asset</h2>
            </div>
          </div>

          <div class="action-item">
            <div>
              <strong>Delete document</strong>
              <p>Remove a document and optionally all its assets.</p>
            </div>
          </div>
          <div class="inline-input-row">
            <input class="inline-input" v-model="delDocId" placeholder="document_id..." />
            <label class="hard-delete-check">
              <input type="checkbox" v-model="delDocDeleteAssets" />
              <span>+ assets</span>
            </label>
            <button class="danger-btn-sm" type="button" :disabled="busy" @click="deleteDocument">Delete</button>
          </div>

          <div class="action-item">
            <div>
              <strong>Delete asset</strong>
              <p>Remove a single asset by ID.</p>
            </div>
          </div>
          <div class="inline-input-row">
            <input class="inline-input" v-model="delAssetId" placeholder="asset_id..." />
            <button class="danger-btn-sm" type="button" :disabled="busy" @click="deleteAsset">Delete</button>
          </div>
          </article>
            </div>
          </div>
        </div>

        <aside class="results-sidebar">
          <article class="panel-card output-card">
            <div class="card-header">
              <div>
                <p class="kicker">Output</p>
                <h2>Results</h2>
              </div>
              <button v-if="output" class="clear-output-btn" type="button" @click="output = null; outputError = ''">Clear</button>
            </div>

            <div v-if="outputError" class="output-error">{{ outputError }}</div>
            <pre v-if="outputPretty" class="output-pre">{{ outputPretty }}</pre>
            <div v-else class="empty-hint">Results will appear here after running an action.</div>
          </article>
        </aside>
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed, inject, onMounted, ref } from "vue";
import { useTester } from "../../composables/useTester";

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
  apiAdminRebuildPeople,
  apiAdminRebuildDocumentPeople,
  apiAdminPeopleIndexHealth,
  apiAdminCleanupAudio,
  apiAdminMetaRagRecent,
  apiAdminMetaRagClear,
  apiListSpaces,
  apiSoftDeleteSpace,
  apiRestoreSpace,
  apiPurgeSpace,
  apiDeleteDocument,
  apiDeleteAsset,
} from "../../apiContract";

const injectedTester = inject("tester", null);
const tester = injectedTester || useTester();

function cfgFromTester() {
  return {
    apiPrefix: tester.apiPrefix?.value || "/v1",
    apiKeyHeader: tester.apiKeyHeader?.value || "Authorization",
    apiKey: tester.apiKey?.value || "",
    spaceId: tester.spaceId?.value || "",
  };
}

// --- State ---
const busy = ref(false);
const busyAction = ref("");
const me = ref(null);
const meLoading = ref(false);

const userQuery = ref("");
const users = ref([]);
const selectedUser = ref(null);
const disableReason = ref("");
const hardDelete = ref(false);

const peopleSpaceId = ref("");
const healthSampleSize = ref(20);

const audioDryRun = ref(true);
const audioLimit = ref(100);

const metaRagLimit = ref(20);
const metaRagKind = ref("");

// Space management
const spaces = ref([]);
const spaceIncludeDeleted = ref(false);
const spaceTargetId = ref("");

// Document / asset delete
const delDocId = ref("");
const delDocDeleteAssets = ref(false);
const delAssetId = ref("");

const output = ref(null);
const outputError = ref("");

const outputPretty = computed(() => (output.value ? JSON.stringify(output.value, null, 2) : ""));
const selectedUserSpaces = computed(() => {
  const arr = selectedUser.value?.spaces;
  return Array.isArray(arr)
    ? arr.map((x) => ({
        space_id: x?.space_id || "",
        name: x?.name || x?.space_id || "",
        role: x?.role || "member",
        is_deleted: !!x?.is_deleted,
        sole_owner: !!x?.sole_owner,
      })).filter((x) => !!x.space_id)
    : [];
});

const hasToken = computed(() => {
  const h = String(tester.apiKeyHeader?.value || "");
  const v = String(tester.apiKey?.value || "");
  return h.toLowerCase() === "authorization" && v.toLowerCase().startsWith("bearer ");
});

const isGlobalAdmin = computed(() => !!me.value?.is_global_admin || !!me.value?.isGlobalAdmin);

// --- Helpers ---
function setOk(data, action) {
  outputError.value = "";
  output.value = data;
  busyAction.value = action || "";
}

function setErr(e) {
  const detail = e?.data?.detail;
  if (detail && typeof detail === "object") {
    const spaces = Array.isArray(detail.blocking_spaces)
      ? detail.blocking_spaces.map((s) => `${s.name || s.space_id} (${s.space_id})`).join(", ")
      : "";
    outputError.value = spaces
      ? `${detail.message || e?.message || "Action failed"} Blocking spaces: ${spaces}`
      : detail.message || e?.message || String(e);
  } else {
    outputError.value = e?.message || String(e);
  }
  output.value = null;
  busyAction.value = "";
}

function selectRelatedSpace(s) {
  if (!s?.space_id) return;
  spaceTargetId.value = s.space_id;
  peopleSpaceId.value = s.space_id;
}

async function runAction(action, fn) {
  try {
    busy.value = true;
    busyAction.value = action;
    const data = await fn();
    setOk(data, action);
    return data;
  } catch (e) {
    setErr(e);
  } finally {
    busy.value = false;
    if (busyAction.value === action) busyAction.value = "";
  }
}

// --- Admin check ---
async function loadMe() {
  try {
    meLoading.value = true;
    const data = await apiMe(cfgFromTester());
    me.value = data;
  } catch {
    me.value = null;
  } finally {
    meLoading.value = false;
  }
}

// --- Rebuild actions ---
async function rebuildContent() {
  await runAction("rebuildContent", () => apiAdminRebuildContent(cfgFromTester()));
}

async function rebuildImages() {
  await runAction("rebuildImages", () => apiAdminRebuildImages(cfgFromTester()));
}

async function rebuildCaptions() {
  await runAction("rebuildCaptions", () => apiAdminRebuildCaptions(cfgFromTester()));
}

async function rebuildPeople() {
  const sid = (peopleSpaceId.value || "").trim();
  await runAction("rebuildPeople", () => apiAdminRebuildPeople(cfgFromTester(), sid || undefined));
}

async function rebuildDocumentPeople() {
  await runAction("rebuildDocumentPeople", () => apiAdminRebuildDocumentPeople(cfgFromTester()));
}

// --- User management ---
async function loadUsers() {
  await runAction("loadUsers", async () => {
    const q = (userQuery.value || "").trim();
    const data = await apiAdminListUsers(cfgFromTester(), q || undefined, 100);
    users.value = Array.isArray(data) ? data : (data?.results || []);
    if (users.value.length && !selectedUser.value) {
      selectedUser.value = await apiAdminGetUser(cfgFromTester(), users.value[0].id);
    }
    return { ok: true, count: users.value.length };
  });
}

async function selectUser(u) {
  selectedUser.value = u;
  await runAction("selectUser", () => apiAdminGetUser(cfgFromTester(), u.id));
  if (output.value) selectedUser.value = output.value;
}

async function disableUser() {
  if (!selectedUser.value?.id) return;
  await runAction("disableUser", async () => {
    const r = (disableReason.value || "").trim();
    const data = await apiAdminDisableUser(cfgFromTester(), selectedUser.value.id, r || undefined);
    await selectUser({ id: selectedUser.value.id });
    await loadUsers();
    return data;
  });
}

async function enableUser() {
  if (!selectedUser.value?.id) return;
  await runAction("enableUser", async () => {
    const data = await apiAdminEnableUser(cfgFromTester(), selectedUser.value.id);
    await selectUser({ id: selectedUser.value.id });
    await loadUsers();
    return data;
  });
}

async function grantAdmin() {
  if (!selectedUser.value?.id) return;
  await runAction("grantAdmin", async () => {
    const data = await apiAdminGrantGlobalAdmin(cfgFromTester(), selectedUser.value.id);
    await selectUser({ id: selectedUser.value.id });
    await loadUsers();
    await loadMe();
    return data;
  });
}

async function revokeAdmin() {
  if (!selectedUser.value?.id) return;
  await runAction("revokeAdmin", async () => {
    const data = await apiAdminRevokeGlobalAdmin(cfgFromTester(), selectedUser.value.id);
    await selectUser({ id: selectedUser.value.id });
    await loadUsers();
    await loadMe();
    return data;
  });
}

async function deleteUser() {
  if (!selectedUser.value?.id) return;
  const ok = confirm(
    hardDelete.value
      ? "Hard delete will remove this user from related spaces where another owner remains. It will be blocked only when the user is the sole owner of a space. Continue?"
      : "Soft delete will disable login and mark deleted_at. Continue?"
  );
  if (!ok) return;

  await runAction("deleteUser", async () => {
    const data = await apiAdminDeleteUser(cfgFromTester(), selectedUser.value.id, !!hardDelete.value);
    selectedUser.value = null;
    await loadUsers();
    return data;
  });
}

// --- Cleanup ---
async function cleanupAudio() {
  await runAction("cleanupAudio", () =>
    apiAdminCleanupAudio(cfgFromTester(), !!audioDryRun.value, audioLimit.value || undefined)
  );
}

// --- Diagnostics ---
async function checkPeopleHealth() {
  const sid = (peopleSpaceId.value || "").trim();
  const n = Number.isFinite(healthSampleSize.value) ? Math.max(0, Math.min(200, Math.floor(healthSampleSize.value))) : 20;
  await runAction("peopleHealth", () =>
    apiAdminPeopleIndexHealth(cfgFromTester(), n, sid || undefined)
  );
}

async function loadMetaRagRecent() {
  const query = {};
  if (metaRagLimit.value) query.limit = metaRagLimit.value;
  const sid = (peopleSpaceId.value || "").trim();
  if (sid) query.space_id = sid;
  const kind = (metaRagKind.value || "").trim();
  if (kind) query.kind = kind;
  await runAction("metaRagRecent", () => apiAdminMetaRagRecent(cfgFromTester(), query));
}

async function clearMetaRag() {
  await runAction("clearMetaRag", () => apiAdminMetaRagClear(cfgFromTester()));
}

// --- Space management ---
async function loadSpaces() {
  await runAction("loadSpaces", async () => {
    const data = await apiListSpaces(cfgFromTester(), { include_deleted: !!spaceIncludeDeleted.value });
    const arr = data?.results || data?.spaces || data?.items || [];
    spaces.value = arr.map((x) => ({
      space_id: x?.space_id || "",
      name: x?.name || x?.space_id || "",
      role: x?.role || null,
      is_deleted: !!(x?.is_deleted ?? x?.deleted ?? false),
      deleted_at: x?.deleted_at || null,
    }));
    return { ok: true, count: spaces.value.length };
  });
}

async function softDeleteSpace() {
  const sid = (spaceTargetId.value || "").trim();
  if (!sid) { outputError.value = "Please input a space_id."; return; }
  await runAction("softDeleteSpace", async () => {
    const data = await apiSoftDeleteSpace(cfgFromTester(), sid);
    await loadSpaces();
    await tester.doListSpaces();
    return data;
  });
}

async function restoreSpace() {
  const sid = (spaceTargetId.value || "").trim();
  if (!sid) { outputError.value = "Please input a space_id."; return; }
  await runAction("restoreSpace", async () => {
    const data = await apiRestoreSpace(cfgFromTester(), sid);
    await loadSpaces();
    return data;
  });
}

async function purgeSpace() {
  const sid = (spaceTargetId.value || "").trim();
  if (!sid) { outputError.value = "Please input a space_id."; return; }
  const ok = confirm(`Hard-purge space "${sid}"? This permanently deletes all data and cannot be undone.`);
  if (!ok) return;
  await runAction("purgeSpace", async () => {
    const data = await apiPurgeSpace(cfgFromTester(), sid);
    await loadSpaces();
    await tester.doListSpaces();
    return data;
  });
}

// --- Document / Asset delete ---
async function deleteDocument() {
  const docId = (delDocId.value || "").trim();
  if (!docId) { outputError.value = "Please input a document_id."; return; }
  const ok = confirm(
    delDocDeleteAssets.value
      ? `Delete document "${docId}" AND all its assets? This cannot be undone.`
      : `Delete document "${docId}"?`
  );
  if (!ok) return;
  await runAction("deleteDocument", async () => {
    const data = await apiDeleteDocument(cfgFromTester(), docId, { delete_assets: !!delDocDeleteAssets.value });
    delDocId.value = "";
    return data;
  });
}

async function deleteAsset() {
  const assetId = (delAssetId.value || "").trim();
  if (!assetId) { outputError.value = "Please input an asset_id."; return; }
  const ok = confirm(`Delete asset "${assetId}"?`);
  if (!ok) return;
  await runAction("deleteAsset", async () => {
    const data = await apiDeleteAsset(cfgFromTester(), assetId);
    delAssetId.value = "";
    return data;
  });
}

// --- Init ---
onMounted(async () => {
  if (hasToken.value) {
    await loadMe();
    if (isGlobalAdmin.value) {
      await loadUsers();
    }
  }
});
</script>

<style scoped>
.admin-page {
  display: flex;
  flex-direction: column;
  gap: 18px;
  color: #172033;
}

.page-intro {
  display: grid;
  gap: 8px;
  max-width: 920px;
}

.page-intro h1 {
  margin: 0;
  max-width: 760px;
  font-size: clamp(1.65rem, 2.6vw, 2.25rem);
  line-height: 1.12;
  letter-spacing: 0;
  color: #10233f;
}

.page-intro p:last-child {
  margin: 0;
  max-width: 780px;
  color: #64748b;
  line-height: 1.6;
}

.warning-banner,
.action-item {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
}

.warning-banner {
  padding: 14px 16px;
  display: grid;
  gap: 4px;
  background: #fff8ed;
  border-color: #fed7aa;
}

.warning-banner strong {
  color: #9a3412;
}

.warning-banner span {
  color: #7c2d12;
  line-height: 1.6;
}

.gate-card {
  padding: 24px;
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  text-align: center;
}

.gate-card strong {
  display: block;
  margin-bottom: 8px;
}

.gate-card p {
  color: #64748b;
  margin: 0;
}

.gate-error {
  background: #fef2f2;
  border-color: #fecaca;
}

.gate-error strong {
  color: #b91c1c;
}

.admin-workbench {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 360px;
  gap: 16px;
  align-items: start;
}

.operations-panel {
  max-height: calc(100vh - 210px);
  min-width: 0;
  overflow-y: auto;
  padding-right: 4px;
}

.operations-panel::-webkit-scrollbar,
.output-pre::-webkit-scrollbar {
  width: 10px;
}

.operations-panel::-webkit-scrollbar-track,
.output-pre::-webkit-scrollbar-track {
  background: #f1f5f9;
  border-radius: 999px;
}

.operations-panel::-webkit-scrollbar-thumb,
.output-pre::-webkit-scrollbar-thumb {
  background: #cbd5e1;
  border: 2px solid #f1f5f9;
  border-radius: 999px;
}

.operations-grid {
  display: grid;
  grid-template-columns: minmax(340px, 0.95fr) minmax(440px, 1.05fr);
  gap: 16px;
  align-items: start;
}

.results-sidebar {
  position: sticky;
  top: 16px;
  align-self: start;
  height: calc(100vh - 210px);
  min-height: 360px;
}

.status-badge {
  padding: 6px 10px;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 800;
  white-space: nowrap;
  background: #dcfce7;
  color: #166534;
}

.admin-column,
.cleanup-card {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.action-list,
.admin-column {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.action-item {
  padding: 14px;
  background: #f8fafc;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.action-item strong {
  display: block;
  color: #1e293b;
  font-size: 0.93rem;
}

.action-item p {
  margin: 4px 0 0;
  color: #475569;
  line-height: 1.45;
  font-size: 0.86rem;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 14px;
}

.sub-header {
  margin-top: 4px;
}

.kicker {
  font-size: 0.78rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: #64748b;
  margin: 0 0 4px;
}

h2 {
  margin: 0;
  font-size: 1.1rem;
  color: #0f172a;
}

/* Buttons */
.secondary-btn,
.danger-btn,
.danger-btn-sm,
.clear-output-btn {
  min-height: 38px;
  border-radius: 8px;
  padding: 9px 14px;
  font-weight: 700;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  white-space: nowrap;
  transition: background-color 0.12s, border-color 0.12s, color 0.12s;
}

.secondary-btn {
  background: #f8fafc;
  color: #1f3f73;
  border: 1px solid #cbd5e1;
}

.secondary-btn:hover:not(:disabled) {
  background: #eef6ff;
  border-color: #93c5fd;
  color: #1d4ed8;
}

.danger-btn,
.danger-btn-sm {
  background: #fee2e2;
  color: #b91c1c;
  border: 1px solid #fecaca;
}

.danger-btn:hover:not(:disabled),
.danger-btn-sm:hover:not(:disabled) {
  background: #fecaca;
  border-color: #fca5a5;
}

.danger-btn-sm {
  min-height: 34px;
  padding: 7px 11px;
  font-size: 0.82rem;
}

.action-run-btn {
  min-width: 118px;
}

button:disabled,
.secondary-btn:disabled,
.danger-btn:disabled,
.danger-btn-sm:disabled,
.clear-output-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* Inline inputs */
.inline-input-row {
  display: flex;
  gap: 12px;
  align-items: center;
  padding: 4px 0;
  flex-wrap: wrap;
}

.input-label {
  font-size: 0.82rem;
  color: #64748b;
  margin-right: 8px;
}

.inline-input {
  padding: 8px 12px;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 0.88rem;
  background: white;
  flex: 1;
  min-width: 0;
}

.inline-input-sm {
  max-width: 100px;
}

.search-input {
  padding: 10px 14px;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 0.9rem;
  background: white;
  flex: 1;
  min-width: 0;
}

/* User management */
.user-search-row {
  display: flex;
  gap: 10px;
  align-items: center;
}

.user-list {
  max-height: 240px;
  overflow-y: auto;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  margin-top: 8px;
  background: #ffffff;
}

.user-item {
  padding: 10px 14px;
  border-bottom: 1px solid #f1f5f9;
  cursor: pointer;
}

.user-item:last-child {
  border-bottom: none;
}

.user-item:hover {
  background: #f8fafc;
}

.user-item.active {
  background: #f0faf6;
  box-shadow: inset 3px 0 0 #4ea785;
}

.user-item-header {
  display: flex;
  gap: 8px;
  align-items: center;
}

.user-email {
  font-weight: 600;
  font-size: 0.9rem;
}

.user-id {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 0.78rem;
  color: #94a3b8;
  margin-top: 2px;
  display: block;
}

.tag-admin,
.tag-disabled,
.tag-muted {
  font-size: 0.72rem;
  padding: 2px 8px;
  border-radius: 999px;
  font-weight: 700;
}

.tag-admin {
  background: #dff1ea;
  color: #1e40af;
}

.tag-disabled {
  background: #fee2e2;
  color: #b91c1c;
}

.tag-muted {
  background: #f1f5f9;
  color: #64748b;
}

.selected-user-card {
  margin-top: 12px;
  padding: 14px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
}

.selected-user-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
  flex-wrap: wrap;
  gap: 8px;
}

.related-space-card {
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  background: white;
  margin: 10px 0 12px;
  max-height: 240px;
  overflow: hidden;
  overflow-y: auto;
}

.related-space-title {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 12px;
  border-bottom: 1px solid #f1f5f9;
  color: #475569;
  font-size: 0.84rem;
}

.related-space-item {
  width: 100%;
  border: 0;
  border-bottom: 1px solid #f1f5f9;
  background: white;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  text-align: left;
  cursor: pointer;
}

.related-space-item:last-child {
  border-bottom: 0;
}

.related-space-item:hover {
  background: #f8fafc;
}

.user-flags {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.user-action-row {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-top: 8px;
  flex-wrap: wrap;
}

.danger-row {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid #fecdd3;
}

.hard-delete-check {
  display: flex;
  gap: 6px;
  align-items: center;
  font-size: 0.85rem;
  color: #64748b;
  cursor: pointer;
}

.empty-hint {
  font-size: 0.85rem;
  color: #94a3b8;
  padding: 12px 0;
}

.compact-hint {
  padding: 4px 0 10px;
}

.space-list {
  max-height: 200px;
  overflow-y: auto;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  margin-top: 8px;
  background: #ffffff;
}

.space-item {
  padding: 10px 14px;
  border-bottom: 1px solid #f1f5f9;
  cursor: pointer;
}

.space-item:last-child {
  border-bottom: none;
}

.space-item:hover {
  background: #f8fafc;
}

.space-item.deleted {
  opacity: 0.55;
}

.space-item-header {
  display: flex;
  gap: 8px;
  align-items: center;
}

.space-name {
  font-weight: 600;
  font-size: 0.9rem;
}

.cleanup-controls {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
}

.divider {
  height: 1px;
  background: #e2e8f0;
  margin: 10px 0;
}

/* Output */
.output-card {
  height: 100%;
  min-height: 360px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.output-error {
  color: #b91c1c;
  background: #fef2f2;
  border: 1px solid #fecaca;
  padding: 10px 14px;
  border-radius: 8px;
  font-size: 0.85rem;
  line-height: 1.5;
}

.output-pre {
  flex: 1;
  background: #111827;
  color: #e2e8f0;
  border-radius: 8px;
  padding: 14px;
  overflow: auto;
  max-height: none;
  font-size: 0.8rem;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}

.clear-output-btn {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  font-size: 0.78rem;
  color: #64748b;
}

.clear-output-btn:hover {
  background: #f8fafc;
  border-color: #cbd5e1;
}

.panel-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}

/* Responsive */
@media (max-width: 1250px) {
  .admin-workbench {
    grid-template-columns: 1fr;
  }

  .operations-panel {
    max-height: none;
    overflow: visible;
    padding-right: 0;
  }

  .operations-grid {
    grid-template-columns: 1fr;
  }

  .results-sidebar {
    position: static;
    height: auto;
    min-height: 0;
  }

  .output-card {
    min-height: 240px;
  }

  .output-pre {
    max-height: 360px;
  }
}

@media (max-width: 760px) {
  .action-item {
    flex-direction: column;
    align-items: stretch;
  }

  .user-action-row {
    flex-direction: column;
    align-items: stretch;
  }

  .cleanup-controls {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
