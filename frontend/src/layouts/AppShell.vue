<template>
  <div class="app-shell">
    <aside class="sidebar">
      <div>
        <div class="brand">
          <img :src="timeMarkIcon" alt="TimeMark" class="brand-mark-img" />
          <div>
            <h1>TimeMark</h1>
            <p>Preserve life stories with care</p>
          </div>
        </div>

        <nav class="nav-links">
          <RouterLink to="/app" class="nav-link" exact-active-class="active">Dashboard</RouterLink>
          <RouterLink to="/app/capture" class="nav-link" active-class="active">Capture</RouterLink>
          <RouterLink to="/app/organize" class="nav-link" active-class="active">Organize</RouterLink>
          <RouterLink to="/app/search" class="nav-link" active-class="active">Search</RouterLink>
          <RouterLink to="/app/memoir" class="nav-link" active-class="active">Stories</RouterLink>
          <RouterLink to="/app/people" class="nav-link" active-class="active">People</RouterLink>
        </nav>
      </div>

      <div class="sidebar-footer">
        <p class="footer-label">Workspace</p>
        <div v-if="isLoggedIn" class="sidebar-space-picker" ref="spacePickerRef">
          <button class="space-trigger" type="button" @click.stop="spacePickerOpen = !spacePickerOpen">
            <span class="space-trigger-name">{{ activeSpaceName || "Select a space" }}</span>
            <svg class="space-trigger-arrow" :class="{ open: spacePickerOpen }" width="16" height="16" viewBox="0 0 20 20" fill="none">
              <path d="M5 8l5 5 5-5" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </button>
          <ul v-if="spacePickerOpen" class="space-dropdown">
            <li
              v-for="s in spaces"
              :key="s.space_id"
              class="space-option"
              :class="{ active: s.space_id === activeSpaceId }"
              @click="switchSpace(s.space_id)"
            >
              {{ s.name || s.space_id }}
            </li>
            <li v-if="!spaces.length" class="space-option empty">No spaces available</li>
            <li class="space-option refresh-option" @click="refreshSpaces">
              {{ refreshingSpaces ? "Refreshing..." : "↻ Refresh list" }}
            </li>
          </ul>
        </div>
        <div v-if="isLoggedIn" class="workspace-tools" aria-label="Family space tools">
          <button
              class="workspace-tool primary"
              type="button"
              :disabled="creatingSpace"
              @click="openCreateSpaceModal"
          >
            Create family space
          </button>
        </div>
        <div v-else class="workspace-card">
          <strong>Guest session</strong>
          <span>Sign in to open your memory space.</span>
        </div>

        <div class="footer-links">
          <button
              v-if="isLoggedIn"
              class="text-link-btn"
              type="button"
              @click="handleLogout"
          >
            Log out
          </button>
        </div>
      </div>
    </aside>

    <div class="main-area">
      <header class="topbar">
        <div class="topbar-copy">
          <p class="topbar-kicker">TimeMark Platform</p>
          <h2>{{ pageHeading }}</h2>
          <p class="topbar-subtitle">{{ pageSubtitle }}</p>
        </div>

        <div class="topbar-actions">
          <template v-if="isLoggedIn">
            <div class="space-action-group" aria-label="Current family space actions">
              <span class="role-badge" :class="`role-${currentUserRole || 'none'}`">
                {{ currentUserRoleLabel }}
              </span>

              <button
                  class="action-btn join-action-btn"
                  type="button"
                  @click="openJoinModal"
              >
                Join
              </button>

              <button
                  v-if="isOwner"
                  class="action-btn invite-action-btn"
                  type="button"
                  :disabled="!activeSpaceId"
                  @click="openInviteModal"
              >
                Invite
              </button>

              <button
                  v-if="isOwner"
                  class="action-btn manage-space-action-btn"
                  type="button"
                  :disabled="!activeSpaceId"
                  @click="openSpaceManageModal"
              >
                Manage
              </button>

              <button
                  v-if="canEdit"
                  class="action-btn family-action-btn"
                  type="button"
                  :disabled="!activeSpaceId"
                  @click="openFamilyModal"
              >
                Family
              </button>
            </div>

            <button
                class="btn-ghost mode-switch-btn"
                type="button"
                :title="modeSwitchTitle"
                @click="handleModeSwitch"
            >
              {{ modeSwitchLabel }}
            </button>
          </template>

          <template v-else>
            <RouterLink class="btn-ghost nav-btn" to="/login">Log in</RouterLink>
            <RouterLink class="btn-primary nav-btn" to="/signup">Sign up</RouterLink>
          </template>
        </div>
      </header>

      <main class="page-content">
        <RouterView />
      </main>
    </div>

    <div
        v-if="showCreateSpaceModal"
        class="modal-backdrop"
        @click.self="closeCreateSpaceModal"
    >
      <div class="modal-card" role="dialog" aria-modal="true" aria-labelledby="create-space-title">
        <div class="modal-head">
          <div>
            <p class="kicker">Family collaboration</p>
            <h3 id="create-space-title">Create a family space</h3>
          </div>

          <button
              class="modal-close"
              type="button"
              :disabled="creatingSpace"
              @click="closeCreateSpaceModal"
          >
            ×
          </button>
        </div>

        <p class="modal-subtitle">
          Create a new family space and switch into it immediately.
        </p>

        <form class="modal-form" @submit.prevent="handleCreateSpace">
          <label class="field">
            <span>Family space name</span>
            <input
                ref="spaceNameInput"
                v-model.trim="createSpaceName"
                type="text"
                maxlength="80"
                placeholder="For example: The Chen Family Archive"
                :disabled="creatingSpace"
            />
          </label>

          <div v-if="createSpaceError" class="alert alert-error">
            {{ createSpaceError }}
          </div>

          <div v-else-if="createSpaceSuccess" class="alert alert-success">
            {{ createSpaceSuccess }}
          </div>

          <div class="modal-actions">
            <button
                class="btn-ghost modal-btn"
                type="button"
                :disabled="creatingSpace"
                @click="closeCreateSpaceModal"
            >
              Cancel
            </button>

            <button
                class="btn-primary modal-btn"
                type="submit"
                :disabled="creatingSpace || !canCreateSpace"
            >
              {{ creatingSpace ? "Creating..." : "Create space" }}
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- Invite Modal -->
    <Teleport to="body">
      <div v-if="inviteModalOpen" class="modal-overlay" @click.self="inviteModalOpen = false">
        <div class="modal-card-overlay">
          <h3 class="modal-title-overlay">Invite Member</h3>
          <p class="modal-desc-overlay">Generate an invite code for <strong>{{ activeSpaceName }}</strong>. Share this code with the person you want to invite.</p>

          <div v-if="!inviteCode" class="modal-form-overlay">
            <label class="modal-field-overlay">
              <span>Role</span>
              <StyledSelect
                v-model="inviteRole"
                :options="inviteRoleOptions"
                variant="modal"
              />
            </label>
            <button class="modal-primary-btn-overlay" :disabled="inviteLoading" @click="doCreateInvite">
              {{ inviteLoading ? "Generating..." : "Generate Code" }}
            </button>
          </div>

          <div v-else class="invite-result">
            <p class="invite-label">Invite Code</p>
            <div class="invite-code-box">
              <code class="invite-code">{{ inviteCode }}</code>
              <button class="copy-btn" @click="copyInviteCode" :title="copied ? 'Copied!' : 'Copy'">
                <svg v-if="!copied" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1"/></svg>
                <svg v-else width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#16a34a" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
              </button>
            </div>
            <p class="invite-info" v-if="inviteExpires">Expires: {{ inviteExpires }}</p>
          </div>

          <div v-if="inviteError" class="alert alert-error">{{ inviteError }}</div>
          <button class="modal-close-btn-overlay" @click="inviteModalOpen = false">Close</button>
        </div>
      </div>
    </Teleport>

    <!-- Join Space Modal -->
    <Teleport to="body">
      <div v-if="joinModalOpen" class="modal-overlay" @click.self="joinModalOpen = false">
        <div class="modal-card-overlay">
          <h3 class="modal-title-overlay">Join Space</h3>
          <p class="modal-desc-overlay">Enter an invite code to join a family space.</p>

          <div class="modal-form-overlay">
            <label class="modal-field-overlay">
              <span>Invite Code</span>
              <input
                v-model.trim="joinCodeInput"
                type="text"
                class="modal-input-overlay"
                placeholder="Paste invite code here"
                @keydown.enter="doJoinSpace"
              />
            </label>
            <button class="modal-primary-btn-overlay" :disabled="joinLoading || !joinCodeInput" @click="doJoinSpace">
              {{ joinLoading ? "Joining..." : "Join Space" }}
            </button>
          </div>

          <div v-if="joinError" class="alert alert-error">{{ joinError }}</div>
          <div v-if="joinSuccess" class="alert alert-success">
            Successfully joined! Refreshing...
          </div>
          <button class="modal-close-btn-overlay" @click="joinModalOpen = false">Close</button>
        </div>
      </div>
    </Teleport>

    <!-- Space Management Modal -->
    <Teleport to="body">
      <div v-if="spaceManageModalOpen" class="modal-overlay" @click.self="closeSpaceManageModal">
        <div class="modal-card-overlay space-manage-modal-card">
          <div class="space-manage-header">
            <div>
              <h3 class="modal-title-overlay">Manage Space</h3>
              <p class="modal-desc-overlay">Members and permissions for <strong>{{ activeSpaceName }}</strong>.</p>
            </div>
            <button class="space-manage-refresh" type="button" :disabled="spaceManageLoading" @click="loadSpaceMembers">
              {{ spaceManageLoading ? "Loading..." : "Refresh" }}
            </button>
          </div>

          <div v-if="spaceManageError" class="alert alert-error">{{ spaceManageError }}</div>

          <div v-if="spaceManageLoading && !spaceMembers.length" class="family-loading">Loading members...</div>

          <div v-else-if="spaceMembers.length" class="space-member-list">
            <div
              v-for="m in spaceMembers"
              :key="m.user_id"
              class="space-member-row"
            >
              <div class="space-member-main">
                <strong>{{ m.email || m.user_id }}</strong>
                <span>{{ m.user_id }}</span>
              </div>

              <div class="space-member-controls">
                <StyledSelect
                  class="member-role-select"
                  variant="compact"
                  :model-value="m.role"
                  :options="memberRoleOptions"
                  :disabled="spaceManageBusy || isCurrentSessionMember(m)"
                  @update:modelValue="updateMemberRole(m, $event)"
                />
                <button
                  class="member-remove-btn"
                  type="button"
                  :disabled="spaceManageBusy || isCurrentSessionMember(m)"
                  :title="isCurrentSessionMember(m) ? 'Use leave-space flow to remove yourself' : 'Remove this member'"
                  @click="removeMember(m)"
                >
                  Remove
                </button>
              </div>
            </div>
          </div>

          <div v-else class="family-empty">No members found in this space.</div>

          <div class="space-delete-zone">
            <div>
              <strong>Delete this space</strong>
              <p>Soft-delete this family space for all members. A global admin can restore it later.</p>
            </div>
            <button
              class="space-delete-btn"
              type="button"
              :disabled="spaceManageBusy || !activeSpaceId"
              @click="deleteCurrentSpace"
            >
              Delete space
            </button>
          </div>

          <button class="modal-close-btn-overlay" @click="closeSpaceManageModal">Close</button>
        </div>
      </div>
    </Teleport>

    <!-- Family Relationships Modal -->
    <Teleport to="body">
      <div v-if="familyModalOpen" class="modal-overlay" @click.self="familyModalOpen = false">
        <div class="modal-card-overlay family-modal-card">
          <div class="family-modal-header">
            <h3 class="modal-title-overlay">Family Relationships</h3>
            <p class="modal-desc-overlay">Define family relationships for people in this space. This helps search understand queries like "my dad's photos".</p>
          </div>

          <div class="family-modal-body">
            <div v-if="familyLoading" class="family-loading">Loading...</div>
            <div v-if="familyError" class="alert alert-error">{{ familyError }}</div>

            <div v-if="!familyLoading" class="family-content">
              <div v-if="!familyPersons.length" class="family-section">
                <div class="family-empty">No people found in this space. Create people or tag faces in photos first.</div>
              </div>

              <template v-if="familyPersons.length">
                <!-- Self-person setup (compact) -->
                <div v-if="!myPersonId" class="family-self-hint">
                  <span>First, select which person is you:</span>
                  <div class="family-person-grid">
                    <button
                      v-for="p in familyPersons"
                      :key="p.id"
                      class="family-person-chip"
                      @click="setMyPerson(p.id)"
                    >
                      {{ p.display_name || p.id }}
                    </button>
                  </div>
                </div>
                <div v-else class="family-self-bar">
                  You are: <strong>{{ familyPersons.find(p => p.id === myPersonId)?.display_name || myPersonId }}</strong>
                  <button class="family-self-change" @click="myPersonId = ''">Change</button>
                </div>

                <!-- Set relationships -->
                <div class="family-section">
                  <h4 class="family-section-title">Set Relationships</h4>
                  <div class="family-rel-list">
                    <div
                      v-for="p in familyPersons"
                      :key="p.id"
                      class="family-rel-row"
                    >
                      <span class="family-rel-name">{{ p.display_name || p.id }}</span>
                      <StyledSelect
                        class="family-rel-select-control"
                        variant="compact"
                        :disabled="!myPersonId || p.id === myPersonId"
                        :model-value="getRelationFor(p.id)"
                        :options="relationSelectOptions"
                        @update:modelValue="setRelation(p.id, $event)"
                      />
                    </div>
                  </div>
                </div>

                <!-- Current relations summary -->
                <div v-if="visibleMyRelations.length" class="family-section">
                  <h4 class="family-section-title">Current Relations</h4>
                  <div class="family-rel-summary">
                    <span
                        v-for="r in visibleMyRelations"
                        :key="r.dst_person_id"
                        class="family-rel-tag"
                    >
                      {{ r.dst_display_name }} is my {{ r.relation_type }}
                      <button
                          class="family-rel-remove"
                          @click="deleteRelation(r.dst_person_id, r.relation_type)"
                          title="Remove"
                      >
                        ×
                      </button>
                    </span>
                  </div>
                </div>
              </template>
            </div>
          </div>

          <div class="family-modal-footer">
            <button class="modal-close-btn-overlay family-close-btn" @click="familyModalOpen = false">Close</button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from "vue";
import { RouterLink, RouterView, useRoute, useRouter } from "vue-router";
import timeMarkIcon from "../assets/TimeMark_white.png";
import StyledSelect from "../components/common/StyledSelect.vue";

import {
  apiCreateSpace,
  apiListSpaces,
  apiSoftDeleteSpace,
  apiCreateInvite,
  apiJoinSpace,
  apiListSpaceMembers,
  apiUpdateSpaceMemberRole,
  apiRemoveSpaceMember,
  apiListPersons,
  apiGetMyPerson,
  apiSetMyPerson,
  apiGetMyRelations,
  apiSetMyRelation,
  apiDeleteMyRelation,
  apiLogout,
} from "../apiContract";
import { loadAuthSession, saveAuthSession, clearAuthSession } from "../utils/authPersist";
import { loadTesterState, saveTesterState } from "../utils/persist";

const router = useRouter();
const route = useRoute();
const session = ref(null);

const spacePickerOpen = ref(false);
const spacePickerRef = ref(null);
const refreshingSpaces = ref(false);


const showCreateSpaceModal = ref(false);
const creatingSpace = ref(false);
const createSpaceName = ref("");
const createSpaceError = ref("");
const createSpaceSuccess = ref("");
const spaceNameInput = ref(null);

// --- Invite state ---
const inviteModalOpen = ref(false);
const inviteCode = ref("");
const inviteRole = ref("viewer");
const inviteRoleOptions = [
  { value: "viewer", label: "Viewer" },
  { value: "editor", label: "Editor" },
];
const inviteLoading = ref(false);
const inviteError = ref("");
const inviteExpires = ref("");
const copied = ref(false);

// --- Join state ---
const joinModalOpen = ref(false);
const joinCodeInput = ref("");
const joinLoading = ref(false);
const joinError = ref("");
const joinSuccess = ref(false);

// --- Space management state ---
const spaceManageModalOpen = ref(false);
const spaceManageLoading = ref(false);
const spaceManageBusy = ref(false);
const spaceManageError = ref("");
const spaceMembers = ref([]);
const memberRoleOptions = [
  { value: "viewer", label: "Viewer" },
  { value: "editor", label: "Editor" },
];

// --- Family state ---
const familyModalOpen = ref(false);
const familyPersons = ref([]);
const myPersonId = ref("");
const myRelations = ref([]);
const familyLoading = ref(false);
const familyError = ref("");

const relationTypes = [
  { key: "father", label: "爸爸 / Father" },
  { key: "mother", label: "妈妈 / Mother" },
  { key: "son", label: "儿子 / Son" },
  { key: "daughter", label: "女儿 / Daughter" },
  { key: "husband", label: "丈夫 / Husband" },
  { key: "wife", label: "妻子 / Wife" },
  { key: "brother", label: "兄弟 / Brother" },
  { key: "sister", label: "姐妹 / Sister" },
  { key: "grandfather", label: "爷爷 / Grandfather" },
  { key: "grandmother", label: "奶奶 / Grandmother" },
  { key: "grandson", label: "孙子 / Grandson" },
  { key: "granddaughter", label: "孙女 / Granddaughter" },
  { key: "uncle", label: "叔叔 / Uncle" },
  { key: "aunt", label: "阿姨 / Aunt" },
  { key: "nephew", label: "侄子 / Nephew" },
  { key: "niece", label: "侄女 / Niece" },
  { key: "cousin", label: "表亲 / Cousin" },
];
const relationSelectOptions = computed(() => [
  { value: "", label: "-- None --" },
  ...relationTypes.map((type) => ({ value: type.key, label: type.label })),
]);
const visibleMyRelations = computed(() => {
  const byPerson = new Map();

  for (const relation of myRelations.value) {
    if (!relation?.dst_person_id) continue;

    // 同一个人只显示最后一条关系，避免旧数据重复显示
    byPerson.set(relation.dst_person_id, relation);
  }

  return Array.from(byPerson.values());
});

const isLoggedIn = computed(() =>
    Boolean(session.value?.access_token || session.value?.accessToken)
);

const activeSpaceId = computed(() =>
    session.value?.active_space_id ||
    session.value?.activeSpaceId ||
    session.value?.pickedSpaceId ||
    ""
);

const spaces = computed(() => {
  if (Array.isArray(session.value?.spaces)) return session.value.spaces;
  if (Array.isArray(session.value?.spacesList)) return session.value.spacesList;
  return [];
});

const activeSpaceName = computed(() => {
  if (!activeSpaceId.value) return "";
  const hit = spaces.value.find((item) => item?.space_id === activeSpaceId.value);
  return hit?.name || activeSpaceId.value;
});

const pageHeading = computed(() =>
    isLoggedIn.value ? "Memory preservation workspace" : "Welcome to TimeMark"
);

const pageSubtitle = computed(() =>
    isLoggedIn.value
        ? "Capture, organise, search, and shape family memories in one place."
        : "Sign in to access your family memory space and collaboration tools."
);

const workspaceTitle = computed(() => {
  if (!isLoggedIn.value) return "Guest session";
  return activeSpaceName.value || "Family Memory Space";
});

const workspaceSubtitle = computed(() => {
  if (!isLoggedIn.value) {
    return "Sign in to open your memory space, collaboration tools, and search features.";
  }
  return activeSpaceId.value
      ? "Current active family space for capture, organisation, and memoir work."
      : "Logged in, but no active family space has been selected yet.";
});

const isElderModeRoute = computed(() => {
  return route.path.startsWith("/elder");
});

const modeSwitchLabel = computed(() => {
  return isElderModeRoute.value ? "Normal Mode" : "Elder Mode";
});

const modeSwitchTitle = computed(() => {
  return isElderModeRoute.value
      ? "Switch to the normal full-featured interface"
      : "Switch to the elder-friendly interface";
});

const currentUserRole = computed(() => {
  const space = spaces.value.find((s) => s.space_id === activeSpaceId.value);
  return (space?.role || "").toLowerCase();
});
const isViewer = computed(() => currentUserRole.value === "viewer");
const isEditor = computed(() => currentUserRole.value === "editor");
const isOwner = computed(() => currentUserRole.value === "owner");
const canEdit = computed(() => isEditor.value || isOwner.value);
const currentUserRoleLabel = computed(() => {
  if (!activeSpaceId.value) return "No space";
  if (!currentUserRole.value) return "Member";
  return currentUserRole.value.charAt(0).toUpperCase() + currentUserRole.value.slice(1);
});
const currentSessionEmail = computed(() => String(session.value?.email || "").trim().toLowerCase());

const canCreateSpace = computed(() => {
  return !!createSpaceName.value.trim();
});

function syncFromStorage() {
  const saved = loadAuthSession();
  session.value = saved && typeof saved === "object" ? saved : null;
}

function getAccessToken() {
  return String(
      session.value?.access_token ||
      session.value?.accessToken ||
      ""
  ).trim();
}

function getApiPrefix() {
  const testerState = loadTesterState() || {};
  const fromSession = String(session.value?.apiPrefixLocal || "").trim();
  const fromTester = String(testerState?.apiPrefix || "").trim();
  const fromEnv = String(import.meta.env.VITE_API_PREFIX || "/v1").trim();

  return fromSession || fromTester || fromEnv || "/v1";
}

function buildAuthCfg() {
  const accessToken = getAccessToken();
  return {
    apiPrefix: getApiPrefix(),
    apiKeyHeader: "Authorization",
    apiKey: accessToken ? `Bearer ${accessToken}` : "",
    spaceId: activeSpaceId.value || "",
  };
}

function normalizeSpaces(arr) {
  return (Array.isArray(arr) ? arr : [])
      .map((x) => ({
        space_id: String(x?.space_id || x?.id || "").trim(),
        name: String(x?.name || x?.title || x?.space_id || x?.id || "").trim(),
        role: x?.role || x?.member_role || null,
      }))
      .filter((x) => !!x.space_id);
}

function pickCreatedSpaceId(createResp, list) {
  const direct =
      String(createResp?.space_id || "").trim() ||
      String(createResp?.active_space_id || "").trim();

  if (direct) return direct;

  const byName = list.find(
      (item) => item?.name?.trim().toLowerCase() === createSpaceName.value.trim().toLowerCase()
  );
  if (byName?.space_id) return byName.space_id;

  return String(list?.[0]?.space_id || "").trim();
}

function persistNewActiveSpace({ activeSpaceId, spacesList }) {
  const previous = loadAuthSession() || {};
  const testerState = loadTesterState() || {};
  const accessToken = getAccessToken();
  const apiPrefix = getApiPrefix();

  const nextSession = {
    ...previous,
    apiPrefixLocal: apiPrefix,
    access_token: previous?.access_token || accessToken,
    active_space_id: activeSpaceId,
    pickedSpaceId: activeSpaceId,
    spaces: spacesList,
  };

  saveAuthSession(nextSession);

  saveTesterState({
    ...testerState,
    apiPrefix,
    apiKeyHeader: accessToken ? "Authorization" : "",
    apiKey: accessToken ? `Bearer ${accessToken}` : "",
    spaceId: activeSpaceId,
    spacesList,
  });

  session.value = nextSession;
}

const otherPersons = computed(() => {
  return familyPersons.value.filter((p) => p.id !== myPersonId.value);
});

function normalizeSpaceMembers(resp) {
  const arr = Array.isArray(resp) ? resp : (resp?.results || resp?.members || resp?.items || []);
  return arr
    .map((x) => ({
      user_id: String(x?.user_id || x?.id || "").trim(),
      email: String(x?.email || "").trim(),
      role: String(x?.role || "viewer").trim().toLowerCase(),
      joined_at: x?.joined_at || x?.created_at || null,
    }))
    .filter((x) => !!x.user_id);
}

function isCurrentSessionMember(member) {
  const email = String(member?.email || "").trim().toLowerCase();
  return !!email && !!currentSessionEmail.value && email === currentSessionEmail.value;
}

async function loadSpaceMembers() {
  const sid = activeSpaceId.value;
  if (!sid) return;
  spaceManageLoading.value = true;
  spaceManageError.value = "";
  try {
    const cfg = { ...buildAuthCfg(), spaceId: sid };
    const resp = await apiListSpaceMembers(cfg, sid);
    spaceMembers.value = normalizeSpaceMembers(resp);
  } catch (e) {
    spaceManageError.value = e?.message || String(e);
  } finally {
    spaceManageLoading.value = false;
  }
}

async function openSpaceManageModal() {
  if (!isOwner.value || !activeSpaceId.value) return;
  spaceManageModalOpen.value = true;
  spaceManageError.value = "";
  await loadSpaceMembers();
}

function closeSpaceManageModal() {
  spaceManageModalOpen.value = false;
}

async function updateMemberRole(member, role) {
  const sid = activeSpaceId.value;
  const uid = String(member?.user_id || "").trim();
  const nextRole = String(role || "").trim().toLowerCase();
  if (!sid || !uid || !nextRole || nextRole === member.role) return;

  const previousRole = member.role;
  member.role = nextRole;
  spaceManageBusy.value = true;
  spaceManageError.value = "";
  try {
    await apiUpdateSpaceMemberRole({ ...buildAuthCfg(), spaceId: sid }, sid, uid, { role: nextRole });
    await loadSpaceMembers();
    await refreshSpaces();
  } catch (e) {
    member.role = previousRole;
    spaceManageError.value = e?.message || String(e);
    await loadSpaceMembers().catch(() => {});
  } finally {
    spaceManageBusy.value = false;
  }
}

async function removeMember(member) {
  const sid = activeSpaceId.value;
  const uid = String(member?.user_id || "").trim();
  if (!sid || !uid || isCurrentSessionMember(member)) return;

  const label = member?.email || uid;
  if (!window.confirm(`Remove ${label} from ${activeSpaceName.value || "this space"}?`)) return;

  spaceManageBusy.value = true;
  spaceManageError.value = "";
  try {
    await apiRemoveSpaceMember({ ...buildAuthCfg(), spaceId: sid }, sid, uid);
    await loadSpaceMembers();
  } catch (e) {
    spaceManageError.value = e?.message || String(e);
  } finally {
    spaceManageBusy.value = false;
  }
}

async function deleteCurrentSpace() {
  const sid = activeSpaceId.value;
  if (!sid || !isOwner.value) return;

  const label = activeSpaceName.value || sid;
  if (!window.confirm(`Delete family space "${label}"? It will be hidden for all members. A global admin can restore it later.`)) {
    return;
  }

  spaceManageBusy.value = true;
  spaceManageError.value = "";
  try {
    await apiSoftDeleteSpace({ ...buildAuthCfg(), spaceId: sid }, sid);
    closeSpaceManageModal();
    await refreshSpaces();
  } catch (e) {
    spaceManageError.value = e?.message || String(e);
  } finally {
    spaceManageBusy.value = false;
  }
}

// --- Invite ---
function openInviteModal() {
  inviteCode.value = "";
  inviteError.value = "";
  inviteExpires.value = "";
  copied.value = false;
  inviteModalOpen.value = true;
}

async function doCreateInvite() {
  const sid = activeSpaceId.value;
  if (!sid) return;
  inviteLoading.value = true;
  inviteError.value = "";
  try {
    const cfg = buildAuthCfg();
    const resp = await apiCreateInvite({ ...cfg, spaceId: sid }, sid, {
      role: inviteRole.value,
      max_uses: 1,
      ttl_hours: 72,
    });
    if (resp?.code) {
      inviteCode.value = resp.code;
      if (resp.expires_at) {
        inviteExpires.value = new Date(resp.expires_at).toLocaleString();
      }
    } else {
      inviteError.value = "Failed to generate invite code.";
    }
  } catch (e) {
    inviteError.value = e?.message || String(e);
  } finally {
    inviteLoading.value = false;
  }
}

function fallbackCopyText(text) {
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.style.position = "fixed";
  ta.style.left = "-9999px";
  ta.style.top = "-9999px";
  document.body.appendChild(ta);
  ta.focus();
  ta.select();
  try { document.execCommand("copy"); } catch { /* ignore */ }
  document.body.removeChild(ta);
}

function copyInviteCode() {
  if (!inviteCode.value) return;
  const text = inviteCode.value;
  if (navigator.clipboard && window.isSecureContext) {
    navigator.clipboard.writeText(text).then(() => {
      copied.value = true;
      setTimeout(() => (copied.value = false), 2000);
    }).catch(() => {
      fallbackCopyText(text);
      copied.value = true;
      setTimeout(() => (copied.value = false), 2000);
    });
  } else {
    fallbackCopyText(text);
    copied.value = true;
    setTimeout(() => (copied.value = false), 2000);
  }
}

// --- Join ---
function openJoinModal() {
  joinCodeInput.value = "";
  joinError.value = "";
  joinSuccess.value = false;
  joinModalOpen.value = true;
}

async function doJoinSpace() {
  const code = joinCodeInput.value;
  if (!code) return;
  joinLoading.value = true;
  joinError.value = "";
  joinSuccess.value = false;
  try {
    const cfg = buildAuthCfg();
    const resp = await apiJoinSpace(cfg, { code });
    if (resp?.ok) {
      joinSuccess.value = true;
      // Refresh spaces list and persist
      const listResp = await apiListSpaces(cfg);
      const list = normalizeSpaces(listResp?.spaces || listResp?.items || listResp || []);
      const newSid = resp.space_id || activeSpaceId.value || list[0]?.space_id || "";
      persistNewActiveSpace({ activeSpaceId: newSid, spacesList: list });
      setTimeout(() => {
        joinModalOpen.value = false;
        window.location.reload();
      }, 1500);
    } else {
      joinError.value = "Invalid or expired invite code.";
    }
  } catch (e) {
    joinError.value = e?.message || String(e);
  } finally {
    joinLoading.value = false;
  }
}

// --- Family ---
async function openFamilyModal() {
  familyModalOpen.value = true;
  familyError.value = "";
  familyLoading.value = true;
  familyPersons.value = [];
  myPersonId.value = "";
  myRelations.value = [];
  try {
    const sid = activeSpaceId.value;
    if (!sid) return;
    const cfg = buildAuthCfg();
    const cfgWithSpace = { ...cfg, spaceId: sid };
    const [personsResp, myPersonResp, relationsResp] = await Promise.all([
      apiListPersons(cfgWithSpace),
      apiGetMyPerson(cfgWithSpace).catch(() => null),
      apiGetMyRelations(cfgWithSpace).catch(() => null),
    ]);
    familyPersons.value = Array.isArray(personsResp) ? personsResp : (personsResp?.results || personsResp?.items || personsResp?.persons || []);
    myPersonId.value = myPersonResp?.self_person_id || "";
    myRelations.value = relationsResp?.items || [];
  } catch (e) {
    familyError.value = e?.message || String(e);
  } finally {
    familyLoading.value = false;
  }
}

async function setMyPerson(personId) {
  familyError.value = "";
  try {
    const sid = activeSpaceId.value;
    const cfg = { ...buildAuthCfg(), spaceId: sid };
    const resp = await apiSetMyPerson(cfg, { person_id: personId });
    if (resp?.ok) {
      myPersonId.value = resp.self_person_id || personId;
    }
  } catch (e) {
    familyError.value = e?.message || String(e);
  }
}

function getRelationFor(personId) {
  const rel = visibleMyRelations.value.find((r) => r.dst_person_id === personId);
  return rel?.relation_type || "";
}
async function refreshMyRelations(cfgInput = null) {
  const sid = activeSpaceId.value;
  if (!sid) return;

  const cfg = cfgInput || { ...buildAuthCfg(), spaceId: sid };
  const relationsResp = await apiGetMyRelations(cfg);
  myRelations.value = relationsResp?.items || [];
}

async function setRelation(personId, relationType) {
  familyError.value = "";

  try {
    const sid = activeSpaceId.value;
    if (!sid || !personId) return;

    const cfg = { ...buildAuthCfg(), spaceId: sid };

    // 1. 找到这个人当前已经存在的所有关系
    const existingRelations = myRelations.value.filter(
        (r) => r.dst_person_id === personId
    );

    // 2. 先删除这个人与“我”的旧关系
    // 这样不会出现“张三是我的爸爸 / 爷爷 / 儿子”同时存在的问题
    for (const oldRelation of existingRelations) {
      if (!oldRelation?.relation_type) continue;

      await apiDeleteMyRelation(
          cfg,
          personId,
          oldRelation.relation_type
      );
    }

    // 3. 如果用户选择的是 -- None --，那就只删除旧关系，不创建新关系
    if (!relationType) {
      await refreshMyRelations(cfg);
      return;
    }

    // 4. 创建新的关系
    const resp = await apiSetMyRelation(cfg, {
      relation_type: relationType,
      dst_person_id: personId,
      create_reciprocal: true,
    });

    if (resp?.ok) {
      await refreshMyRelations(cfg);
    } else {
      familyError.value = "Failed to update relationship.";
      await refreshMyRelations(cfg);
    }
  } catch (e) {
    familyError.value = e?.message || String(e);
  }
}

async function deleteRelation(personId, relationType) {
  familyError.value = "";

  try {
    const sid = activeSpaceId.value;
    if (!sid || !personId || !relationType) return;

    const cfg = { ...buildAuthCfg(), spaceId: sid };

    const resp = await apiDeleteMyRelation(cfg, personId, relationType);

    if (resp?.ok) {
      await refreshMyRelations(cfg);
    } else {
      familyError.value = "Failed to remove relationship.";
      await refreshMyRelations(cfg);
    }
  } catch (e) {
    familyError.value = e?.message || String(e);
  }
}

function handleModeSwitch() {
  if (isElderModeRoute.value) {
    router.push(isLoggedIn.value ? "/app" : "/login");
    return;
  }

  router.push(isLoggedIn.value ? "/elder/home" : "/elder/login");
}

function switchSpace(id) {
  if (!id || id === activeSpaceId.value) {
    spacePickerOpen.value = false;
    return;
  }
  persistNewActiveSpace({ activeSpaceId: id, spacesList: spaces.value });
  const testerState = loadTesterState();
  if (testerState && typeof testerState === "object") {
    testerState.spaceId = id;
    saveTesterState(testerState);
  }
  window.dispatchEvent(new CustomEvent("rag-auth-updated"));
  spacePickerOpen.value = false;
}

async function refreshSpaces() {
  if (refreshingSpaces.value) return;
  refreshingSpaces.value = true;
  try {
    const cfg = buildAuthCfg();
    const listResp = await apiListSpaces(cfg);
    const list = normalizeSpaces(listResp?.results || listResp?.spaces || listResp?.items || []);
    let activeId = activeSpaceId.value;
    if (activeId && !list.some((s) => s.space_id === activeId)) {
      activeId = list[0]?.space_id || "";
    }
    persistNewActiveSpace({ activeSpaceId: activeId, spacesList: list });
    window.dispatchEvent(new CustomEvent("rag-auth-updated"));
  } catch {
    // ignore refresh errors
  } finally {
    refreshingSpaces.value = false;
  }
}

function onSpacePickerOutside(e) {
  if (spacePickerRef.value && !spacePickerRef.value.contains(e.target)) {
    spacePickerOpen.value = false;
  }
}

async function handleLogout() {
  // Best-effort revoke the refresh token on the backend.
  try {
    const s = loadAuthSession();
    if (s?.refresh_token) {
      const cfg = buildAuthCfg();
      await apiLogout(cfg, { refresh_token: s.refresh_token });
    }
  } catch {
    // Ignore network errors — we'll clear local state regardless.
  }

  clearAuthSession();

  const testerState = loadTesterState() || {};
  saveTesterState({
    ...testerState,
    apiKeyHeader: "Authorization",
    apiKey: "",
    spaceId: "",
    spacesList: [],
  });

  session.value = null;
  router.push("/login");
}

function handleStorageChange() {
  syncFromStorage();
}

function handleAuthUpdated() {
  syncFromStorage();
}

function openCreateSpaceModal() {
  createSpaceName.value = "";
  createSpaceError.value = "";
  createSpaceSuccess.value = "";
  showCreateSpaceModal.value = true;

  nextTick(() => {
    spaceNameInput.value?.focus?.();
  });
}

function closeCreateSpaceModal() {
  if (creatingSpace.value) return;
  showCreateSpaceModal.value = false;
  createSpaceError.value = "";
  createSpaceSuccess.value = "";
  createSpaceName.value = "";
}

function extractFriendlyError(err) {
  const fallback = err?.message || "Failed to create the family space.";
  if (typeof fallback !== "string") return "Failed to create the family space.";

  try {
    const parsed = JSON.parse(fallback);
    if (typeof parsed?.detail === "string") return parsed.detail;
    if (typeof parsed?.message === "string") return parsed.message;
    if (Array.isArray(parsed?.detail)) {
      return parsed.detail.map((x) => x?.msg).filter(Boolean).join("; ") || fallback;
    }
  } catch {
    // keep original string
  }

  return fallback;
}

async function handleCreateSpace() {
  if (!canCreateSpace.value || creatingSpace.value) return;

  const accessToken = getAccessToken();
  if (!accessToken) {
    createSpaceError.value = "You need to sign in before creating a family space.";
    return;
  }

  creatingSpace.value = true;
  createSpaceError.value = "";
  createSpaceSuccess.value = "";

  try {
    const cfg = buildAuthCfg();

    const createResp = await apiCreateSpace(cfg, {
      name: createSpaceName.value.trim(),
    });

    const listResp = await apiListSpaces(cfg);
    const spacesList = normalizeSpaces(
        listResp?.results || listResp?.spaces || listResp?.items || []
    );

    const newActiveSpaceId = pickCreatedSpaceId(createResp, spacesList);

    if (!newActiveSpaceId) {
      throw new Error("The space was created, but the new space ID could not be resolved.");
    }

    persistNewActiveSpace({
      activeSpaceId: newActiveSpaceId,
      spacesList,
    });

    createSpaceSuccess.value = "Family space created successfully.";

    setTimeout(() => {
      closeCreateSpaceModal();
    }, 500);
  } catch (err) {
    createSpaceError.value = extractFriendlyError(err);
  } finally {
    creatingSpace.value = false;
  }
}

onMounted(() => {
  syncFromStorage();
  window.addEventListener("storage", handleStorageChange);
  window.addEventListener("rag-auth-updated", handleAuthUpdated);
  window.addEventListener("rag-auth-cleared", handleAuthUpdated);
  document.addEventListener("click", onSpacePickerOutside, true);
});

onBeforeUnmount(() => {
  window.removeEventListener("storage", handleStorageChange);
  window.removeEventListener("rag-auth-updated", handleAuthUpdated);
  window.removeEventListener("rag-auth-cleared", handleAuthUpdated);
  document.removeEventListener("click", onSpacePickerOutside, true);
});
</script>

<style scoped>
.app-shell {
  min-height: 100vh;
  background: #f7f6f2;
  color: #1e293b;
}

.sidebar {
  position: fixed;
  top: 0;
  left: 0;
  width: 280px;
  height: 100vh;
  z-index: 1000;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 24px 20px;
  box-sizing: border-box;
  background: linear-gradient(180deg, #18322c 0%, #1a3a2e 100%);
  color: #f8fafc;
  overflow-y: auto;
}

.main-area {
  margin-left: 280px;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.brand {
  display: flex;
  gap: 14px;
  align-items: center;
}

.brand h1 {
  margin: 0;
  font-size: 1.4rem;
}

.brand p {
  margin: 4px 0 0;
  font-size: 0.88rem;
  color: #cbd5e1;
}

.brand-mark-img {
  width: 64px;
  height: 64px;
  border-radius: 14px;
  object-fit: cover;
  box-shadow: 0 10px 24px rgba(47, 143, 113, 0.28);
}

.nav-links {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 36px;
}

.nav-link {
  display: block;
  padding: 12px 14px;
  border-radius: 14px;
  color: #e2e8f0;
  text-decoration: none;
  font-weight: 600;
  transition: background 0.2s ease, color 0.2s ease, transform 0.2s ease;
}

.nav-link:hover {
  background: rgba(255, 255, 255, 0.08);
  color: #ffffff;
  transform: translateX(2px);
}

.nav-link.active {
  background: rgba(255, 255, 255, 0.14);
  color: #ffffff;
}

.nav-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  text-decoration: none;
}

.sidebar-footer {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 24px;
}

.footer-label {
  margin: 0;
  font-size: 0.78rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: #94a3b8;
}

.footer-links {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.workspace-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 14px;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.09);
  color: #e2e8f0;
}

.workspace-card strong {
  font-size: 0.95rem;
}

.workspace-card span {
  font-size: 0.84rem;
  line-height: 1.45;
  color: #cbd5e1;
}

.sidebar-space-picker {
  position: relative;
}

.workspace-tools {
  display: flex;
}

.workspace-tool {
  width: 100%;
  min-height: 38px;
  border: 1px solid rgba(255, 255, 255, 0.15);
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.08);
  color: #dbeafe;
  font-size: 0.82rem;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s, color 0.15s;
}

.workspace-tool.primary {
  background: rgba(78, 167, 133, 0.24);
  border-color: rgba(182, 226, 210, 0.38);
  color: #eafff7;
}

.workspace-tool:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.14);
  border-color: rgba(255, 255, 255, 0.28);
  color: #ffffff;
}

.workspace-tool.primary:hover:not(:disabled) {
  background: rgba(78, 167, 133, 0.34);
  border-color: rgba(182, 226, 210, 0.55);
}

.workspace-tool:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.space-trigger {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 12px 14px;
  border-radius: 14px;
  border: 1px solid rgba(255, 255, 255, 0.15);
  background: rgba(255, 255, 255, 0.09);
  color: #e2e8f0;
  font-size: 0.9rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s;
  text-align: left;
}

.space-trigger:hover {
  background: rgba(255, 255, 255, 0.14);
  border-color: rgba(255, 255, 255, 0.25);
}

.space-trigger-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
  min-width: 0;
}

.space-trigger-arrow {
  flex-shrink: 0;
  transition: transform 0.2s;
  color: #94a3b8;
}

.space-trigger-arrow.open {
  transform: rotate(180deg);
}

.space-dropdown {
  position: absolute;
  bottom: calc(100% + 6px);
  left: 0;
  right: 0;
  margin: 0;
  padding: 6px;
  list-style: none;
  background: #1e293b;
  border: 1px solid rgba(255, 255, 255, 0.15);
  border-radius: 14px;
  box-shadow: 0 -8px 24px rgba(0, 0, 0, 0.35);
  max-height: min(320px, calc(100vh - 220px));
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: none;
  -ms-overflow-style: none;
  z-index: 1100;
}

.space-dropdown::-webkit-scrollbar {
  width: 0;
  height: 0;
  display: none;
}

.space-option {
  padding: 10px 12px;
  border-radius: 10px;
  font-size: 0.86rem;
  color: #cbd5e1;
  cursor: pointer;
  transition: background 0.12s, color 0.12s;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.space-option:hover {
  background: rgba(255, 255, 255, 0.1);
  color: #ffffff;
}

.space-option.active {
  background: rgba(47, 143, 113, 0.18);
  color: #4ea785;
  font-weight: 600;
}

.space-option.empty {
  color: #64748b;
  cursor: default;
  font-style: italic;
}

.space-option.empty:hover {
  background: transparent;
  color: #64748b;
}

.space-option.refresh-option {
  color: #94a3b8;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
  margin-top: 4px;
  padding-top: 10px;
  font-size: 0.82rem;
}

.space-option.refresh-option:hover {
  color: #4ea785;
}

.debug-link,
.text-link-btn {
  color: #a7d7c5;
  text-decoration: none;
  font-size: 0.92rem;
  background: transparent;
  border: none;
  padding: 0;
  text-align: left;
  cursor: pointer;
}

.debug-link:hover,
.text-link-btn:hover {
  color: #b6e2d2;
}

.mode-switch-btn {
  min-height: 42px;
  padding: 0 18px;
  border: 1px solid #b6e2d2;
  border-radius: 14px;
  background: linear-gradient(135deg, #2f8f71, #4ea785);
  color: #ffffff;
  font-size: 14px;
  font-weight: 700;
  cursor: pointer;
  box-shadow: 0 8px 20px rgba(47, 143, 113, 0.18);
  transition: transform 0.15s ease, box-shadow 0.15s ease, opacity 0.15s ease;
}

.mode-switch-btn:hover {
  transform: translateY(-1px);
  box-shadow: 0 12px 26px rgba(47, 143, 113, 0.24);
}

.mode-switch-btn:active {
  transform: translateY(0);
  opacity: 0.92;
}

.topbar {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  padding: 24px 28px 18px;
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid #e2e8f0;
}

.topbar-copy {
  min-width: 0;
}

.topbar-kicker {
  margin: 0 0 6px;
  font-size: 0.78rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #1f6d56;
}

.topbar h2 {
  margin: 0;
  font-size: 1.5rem;
  line-height: 1.25;
}

.topbar-subtitle {
  margin: 8px 0 0;
  font-size: 0.95rem;
  color: #64748b;
  line-height: 1.5;
  max-width: 680px;
}

.topbar-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.space-action-group {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px;
  border: 1px solid #dbeafe;
  border-radius: 14px;
  background: #f8fbff;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.role-badge {
  min-height: 34px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0 12px;
  border-radius: 10px;
  background: #f1f5f9;
  color: #475569;
  font-size: 0.78rem;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  white-space: nowrap;
}

.role-owner {
  background: #dcfce7;
  color: #166534;
}

.role-editor {
  background: #e0f2fe;
  color: #075985;
}

.role-viewer {
  background: #f1f5f9;
  color: #475569;
}

.page-content {
  padding: 28px;
  flex: 1;
}

/* ---------- Current space actions ---------- */
.action-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 34px;
  padding: 0 12px;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  background: #ffffff;
  font-size: 0.84rem;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.15s, color 0.15s, border-color 0.15s;
  white-space: nowrap;
}

.action-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.invite-action-btn,
.join-action-btn {
  color: #1f6d56;
  border-color: #b6e2d2;
  background: #f0faf6;
}

.invite-action-btn:hover:not(:disabled),
.join-action-btn:hover:not(:disabled) {
  background: #dff1ea;
  border-color: #8fd4bc;
}

.manage-space-action-btn {
  color: #1d4ed8;
  border-color: #bfdbfe;
  background: #eff6ff;
}

.manage-space-action-btn:hover:not(:disabled) {
  background: #dbeafe;
  border-color: #93c5fd;
}

.family-action-btn {
  color: #7c3aed;
  border-color: #ddd6fe;
  background: #f5f3ff;
}

.family-action-btn:hover:not(:disabled) {
  background: #ede9fe;
  border-color: #c4b5fd;
}

.modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.48);
  display: grid;
  place-items: center;
  padding: 24px;
  z-index: 3000;
}

.modal-card {
  width: min(560px, 100%);
  background: #ffffff;
  border-radius: 24px;
  border: 1px solid #dbe5f4;
  box-shadow: 0 28px 60px rgba(15, 23, 42, 0.18);
  padding: 24px;
}

.modal-head {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: flex-start;
}

.modal-head h3 {
  margin: 0;
  font-size: 1.45rem;
  color: #18322c;
}

.modal-close {
  border: none;
  background: #f1f5f9;
  color: #334155;
  border-radius: 12px;
  width: 40px;
  height: 40px;
  font-size: 1.35rem;
  line-height: 1;
  cursor: pointer;
}

.modal-subtitle {
  margin: 12px 0 0;
  color: #64748b;
  line-height: 1.6;
}

.modal-form {
  margin-top: 18px;
  display: grid;
  gap: 16px;
}

.field input {
  min-height: 48px;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  flex-wrap: wrap;
}

.modal-btn {
  min-width: 140px;
}

@media (max-width: 960px) {
  .sidebar {
    position: static;
    width: 100%;
    height: auto;
  }

  .main-area {
    margin-left: 0;
  }

  .topbar {
    flex-direction: column;
    align-items: flex-start;
  }

  .topbar-actions {
    width: 100%;
    justify-content: flex-start;
  }
}

@media (max-width: 640px) {
  .page-content {
    padding: 20px;
  }

  .topbar {
    padding: 20px;
  }

  .topbar h2 {
    font-size: 1.3rem;
  }

  .btn-primary,
  .btn-ghost {
    width: 100%;
  }

  .topbar-actions {
    flex-direction: column;
    align-items: stretch;
  }

  .modal-card {
    padding: 18px;
  }

  .modal-actions {
    display: grid;
    grid-template-columns: 1fr;
  }

  .modal-btn {
    width: 100%;
  }
}
</style>

<style>
/* ---------- Teleported Modal Styles (unscoped) ---------- */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.45);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 3000;
  padding: 16px;
}

.modal-card-overlay {
  background: #ffffff;
  border-radius: 20px;
  padding: 32px;
  width: min(520px, 100%);
  max-height: 85vh;
  overflow-y: auto;
  box-shadow: 0 24px 64px rgba(15, 23, 42, 0.18);
  animation: modal-in 0.25s ease;
}

@keyframes modal-in {
  from { opacity: 0; transform: translateY(16px) scale(0.97); }
  to   { opacity: 1; transform: translateY(0) scale(1); }
}

.modal-title-overlay {
  margin: 0 0 8px;
  font-size: 22px;
  font-weight: 800;
  color: #18322c;
}

.modal-desc-overlay {
  margin: 0 0 20px;
  font-size: 15px;
  color: #64748b;
  line-height: 1.5;
}

.modal-form-overlay {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.modal-field-overlay {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.modal-field-overlay span {
  font-size: 14px;
  font-weight: 600;
  color: #475569;
}

.modal-input-overlay {
  min-height: 48px;
  padding: 0 14px;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  font-size: 16px;
  color: #1e293b;
  background-color: #f8fafc;
  transition: border-color 0.15s, box-shadow 0.15s;
  font-family: inherit;
}

select.modal-input-overlay {
  appearance: none;
  -webkit-appearance: none;
  -moz-appearance: none;
  background-color: #f8fafc;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'%3E%3Cpath fill='%23475569' d='M2 4l4 4 4-4'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 14px center;
  background-size: 12px;
  padding-right: 36px;
  cursor: pointer;
}

.modal-input-overlay:focus {
  outline: none;
  border-color: #2f8f71;
  box-shadow: 0 0 0 3px rgba(47, 143, 113, 0.12);
}

.modal-primary-btn-overlay {
  min-height: 48px;
  border: none;
  border-radius: 12px;
  background: linear-gradient(135deg, #2f8f71, #4ea785);
  color: #ffffff;
  font-size: 16px;
  font-weight: 700;
  cursor: pointer;
  transition: opacity 0.15s, transform 0.1s;
}

.modal-primary-btn-overlay:hover:not(:disabled) {
  opacity: 0.9;
}

.modal-primary-btn-overlay:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.modal-close-btn-overlay {
  margin-top: 16px;
  width: 100%;
  min-height: 44px;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  background: #ffffff;
  color: #64748b;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.12s, color 0.12s;
}

.modal-close-btn-overlay:hover {
  background: #f1f5f9;
  color: #1e293b;
}

/* Invite code display */
.invite-result {
  margin-bottom: 16px;
}

.invite-label {
  font-size: 14px;
  font-weight: 600;
  color: #475569;
  margin: 0 0 8px;
}

.invite-code-box {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 16px;
  background: #f0faf6;
  border: 1px solid #b6e2d2;
  border-radius: 12px;
}

.invite-code {
  flex: 1;
  font-size: 20px;
  font-weight: 700;
  color: #1f6d56;
  letter-spacing: 0.04em;
  word-break: break-all;
}

.copy-btn {
  flex-shrink: 0;
  width: 40px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  background: #ffffff;
  cursor: pointer;
  transition: background 0.12s;
}

.copy-btn:hover {
  background: #f1f5f9;
}

.invite-info {
  margin: 8px 0 0;
  font-size: 13px;
  color: #94a3b8;
}

/* Space management modal */
.space-manage-modal-card {
  width: min(720px, 100%);
}

.space-manage-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 18px;
}

.space-manage-refresh {
  min-height: 38px;
  border: 1px solid #bfdbfe;
  border-radius: 10px;
  background: #eff6ff;
  color: #1d4ed8;
  padding: 0 14px;
  font-weight: 700;
  cursor: pointer;
}

.space-manage-refresh:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.space-member-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.space-member-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 14px;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  background: #f8fafc;
}

.space-member-main {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.space-member-main strong {
  color: #1e293b;
  font-size: 0.95rem;
  overflow-wrap: anywhere;
}

.space-member-main span {
  color: #94a3b8;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 0.78rem;
  overflow-wrap: anywhere;
}

.space-member-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.member-role-select {
  width: 150px;
}

.member-remove-btn {
  min-height: 38px;
  border: 1px solid #fecaca;
  border-radius: 10px;
  background: #fef2f2;
  color: #b91c1c;
  padding: 0 12px;
  font-weight: 700;
  cursor: pointer;
}

.member-remove-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.space-delete-zone {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-top: 18px;
  padding: 16px;
  border: 1px solid #fecaca;
  border-radius: 14px;
  background: #fff7f7;
}

.space-delete-zone strong {
  display: block;
  color: #7f1d1d;
  font-size: 0.95rem;
}

.space-delete-zone p {
  margin: 4px 0 0;
  color: #991b1b;
  font-size: 0.85rem;
  line-height: 1.45;
}

.space-delete-btn {
  min-height: 40px;
  flex-shrink: 0;
  border: 1px solid #dc2626;
  border-radius: 10px;
  background: #dc2626;
  color: #ffffff;
  padding: 0 14px;
  font-weight: 800;
  cursor: pointer;
}

.space-delete-btn:hover:not(:disabled) {
  background: #b91c1c;
  border-color: #b91c1c;
}

.space-delete-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

@media (max-width: 640px) {
  .space-manage-header,
  .space-member-row,
  .space-member-controls,
  .space-delete-zone {
    align-items: stretch;
    flex-direction: column;
  }

  .member-role-select {
    width: 100%;
  }

  .space-delete-btn {
    width: 100%;
  }
}

/* Family modal */
.family-modal-card {
  width: min(560px, 100%);
  max-height: min(86vh, 760px);
  padding: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  background: #ffffff;
}

.family-modal-header {
  flex: 0 0 auto;
  padding: 28px 32px 18px;
  border-bottom: 1px solid #e0f0e9;
  background: linear-gradient(180deg, #ffffff 0%, #f7fcfa 100%);
}

.family-modal-header .modal-title-overlay {
  margin-bottom: 8px;
}

.family-modal-header .modal-desc-overlay {
  margin-bottom: 0;
}

.family-modal-body {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: 22px 32px 24px;
  scrollbar-width: thin;
  scrollbar-color: rgba(47, 143, 113, 0.52) #eef8f4;
}

.family-modal-body::-webkit-scrollbar {
  width: 10px;
}

.family-modal-body::-webkit-scrollbar-track {
  background: #eef8f4;
  border-radius: 999px;
}

.family-modal-body::-webkit-scrollbar-thumb {
  background: linear-gradient(180deg, #b6e2d2, #75bda3);
  border: 2px solid #eef8f4;
  border-radius: 999px;
}

.family-modal-body::-webkit-scrollbar-thumb:hover {
  background: linear-gradient(180deg, #8dcbb4, #4ea785);
}

.family-modal-footer {
  flex: 0 0 auto;
  padding: 16px 32px 24px;
  border-top: 1px solid #e0f0e9;
  background: #ffffff;
  box-shadow: 0 -10px 24px rgba(15, 23, 42, 0.05);
}

.family-close-btn {
  margin-top: 0;
}

.family-loading {
  text-align: center;
  padding: 24px;
  color: #64748b;
  font-size: 15px;
}

.family-content {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.family-section {
  padding: 16px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  overflow: visible;
}

.family-section-title {
  margin: 0 0 4px;
  font-size: 16px;
  font-weight: 700;
  color: #18322c;
}

.family-section-desc {
  margin: 0 0 12px;
  font-size: 13px;
  color: #94a3b8;
}

.family-empty {
  color: #94a3b8;
  font-size: 14px;
  font-style: italic;
  padding: 8px 0;
}

.family-self-hint {
  margin-bottom: 16px;
}

.family-self-hint > span {
  display: block;
  font-size: 13px;
  color: #64748b;
  margin-bottom: 8px;
}

.family-self-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  color: #475569;
  padding: 8px 12px;
  background: #f8fafc;
  border-radius: 8px;
  margin-bottom: 16px;
}

.family-self-change {
  margin-left: auto;
  background: none;
  border: none;
  color: #2f8f71;
  font-size: 13px;
  cursor: pointer;
  padding: 2px 6px;
}

.family-self-change:hover {
  text-decoration: underline;
}

.family-person-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.family-person-chip {
  padding: 8px 16px;
  border: 1px solid #e2e8f0;
  border-radius: 20px;
  background: #ffffff;
  font-size: 14px;
  font-weight: 500;
  color: #1e293b;
  cursor: pointer;
  transition: background 0.12s, border-color 0.12s, color 0.12s;
}

.family-person-chip:hover {
  background: #f1f5f9;
}

.family-person-chip.active {
  background: #f0faf6;
  border-color: #2f8f71;
  color: #1f6d56;
  font-weight: 700;
}

.family-rel-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding-right: 0;
}

.family-rel-row {
  position: relative;
  display: flex;
  align-items: center;
  gap: 12px;
  z-index: 1;
}

.family-rel-row:focus-within {
  z-index: 20;
}

.family-rel-name {
  flex: 1;
  font-size: 15px;
  font-weight: 600;
  color: #1e293b;
}

.family-rel-select-control {
  flex: 0 0 220px;
  max-width: 240px;
}

@media (max-width: 640px) {
  .family-modal-header,
  .family-modal-body,
  .family-modal-footer {
    padding-left: 20px;
    padding-right: 20px;
  }

  .family-rel-row {
    align-items: stretch;
    flex-direction: column;
    gap: 8px;
  }

  .family-rel-select-control {
    flex-basis: auto;
    max-width: none;
  }
}

.family-rel-summary {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.family-rel-tag {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  background: #f0faf6;
  border: 1px solid #b6e2d2;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 500;
  color: #1f6d56;
}

.family-rel-remove {
  background: none;
  border: none;
  color: #94a3b8;
  font-size: 16px;
  line-height: 1;
  cursor: pointer;
  padding: 0 2px;
  border-radius: 4px;
}

.family-rel-remove:hover {
  color: #ef4444;
  background: #fef2f2;
}
</style>
