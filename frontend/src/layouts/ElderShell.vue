<template>
  <div class="elder-shell">
    <header class="elder-header">
      <div class="elder-header-left">
        <img :src="timeMarkIcon" alt="TimeMark" class="header-logo" />
        <div>
          <p class="elder-kicker">TimeMark</p>
          <h1>Elder Mode</h1>
        </div>
      </div>

      <div class="elder-header-right">
        <button
            class="elder-mode-switch-btn"
            type="button"
            title="Switch to the normal full-featured interface"
            @click="switchToNormalMode"
        >
          Normal Mode
        </button>
        <button v-if="canEdit" class="elder-action-btn invite-btn" type="button" :disabled="!isOwner || !tester.spaceId?.value" :title="!isOwner ? 'Only the space owner can invite members' : 'Invite a new member to this space'" @click="openInviteModal">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 00-4-4H6a4 4 0 00-4-4v2"/><circle cx="9" cy="7" r="4"/><line x1="19" y1="8" x2="19" y2="14"/><line x1="22" y1="11" x2="16" y2="11"/></svg>
          Invite
        </button>
        <button class="elder-action-btn join-btn" type="button" @click="openJoinModal">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13a5 5 0 007.54.54l3-3a5 5 0 00-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 00-7.54-.54l-3 3a5 5 0 007.07 7.07l1.71-1.71"/></svg>
          Join
        </button>
        <button v-if="canEdit" class="elder-action-btn family-btn" type="button" :disabled="!tester.spaceId?.value" @click="openFamilyModal">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4-4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 00-3-3.87"/><path d="M16 3.13a4 4 0 010 7.75"/></svg>
          Family
        </button>
        <div class="space-picker" ref="pickerRef">
          <button class="space-trigger" type="button" @click="pickerOpen = !pickerOpen">
            <span class="space-trigger-label">{{ currentSpaceName }}</span>
            <svg class="space-trigger-arrow" :class="{ open: pickerOpen }" width="18" height="18" viewBox="0 0 20 20" fill="none">
              <path d="M5 8l5 5 5-5" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </button>
          <ul v-if="pickerOpen" class="space-dropdown">
            <li
              v-for="space in tester.spacesList.value"
              :key="space.space_id"
              class="space-option"
              :class="{ active: space.space_id === tester.spaceId.value }"
              @click="pickSpace(space.space_id)"
            >
              {{ space.name || space.space_id }}
            </li>
            <li v-if="!tester.spacesList.value.length" class="space-option empty">No spaces available</li>
          </ul>
        </div>
        <button class="elder-logout" type="button" @click="goLogin">
          Sign out
        </button>
      </div>

      <!-- Invite Modal -->
      <Teleport to="body">
        <div v-if="inviteModalOpen" class="modal-overlay" @click.self="inviteModalOpen = false">
          <div class="modal-card">
            <h3 class="modal-title">Invite Member</h3>
            <p class="modal-desc">Generate an invite code for <strong>{{ currentSpaceName }}</strong>. Share this code with the person you want to invite.</p>

            <div v-if="!inviteCode" class="modal-form">
              <label class="modal-field">
                <span>Role</span>
                <StyledSelect
                  v-model="inviteRole"
                  :options="inviteRoleOptions"
                  variant="modal"
                />
              </label>
              <button class="modal-primary-btn" :disabled="inviteLoading" @click="doCreateInvite">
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
            <button class="modal-close-btn" @click="inviteModalOpen = false">Close</button>
          </div>
        </div>
      </Teleport>

      <!-- Join Space Modal -->
      <Teleport to="body">
        <div v-if="joinModalOpen" class="modal-overlay" @click.self="joinModalOpen = false">
          <div class="modal-card">
            <h3 class="modal-title">Join Space</h3>
            <p class="modal-desc">Enter an invite code to join a family space.</p>

            <div class="modal-form">
              <label class="modal-field">
                <span>Invite Code</span>
                <input
                  v-model.trim="joinCodeInput"
                  type="text"
                  class="modal-input"
                  placeholder="Paste invite code here"
                  @keydown.enter="doJoinSpace"
                />
              </label>
              <button class="modal-primary-btn" :disabled="joinLoading || !joinCodeInput" @click="doJoinSpace">
                {{ joinLoading ? "Joining..." : "Join Space" }}
              </button>
            </div>

            <div v-if="joinError" class="alert alert-error">{{ joinError }}</div>
            <div v-if="joinSuccess" class="alert alert-success">
              Successfully joined! Switching to the new space...
            </div>
            <button class="modal-close-btn" @click="joinModalOpen = false">Close</button>
          </div>
        </div>
      </Teleport>

      <!-- Family Relationships Modal -->
      <Teleport to="body">
        <div v-if="familyModalOpen" class="modal-overlay" @click.self="familyModalOpen = false">
          <div class="modal-card family-modal-card">
            <div class="family-modal-header">
              <h3 class="modal-title">Family Relationships</h3>
              <p class="modal-desc">Define family relationships for people in this space. This helps search understand queries like "my dad's photos".</p>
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
                  <div v-if="myRelations.length" class="family-section">
                    <h4 class="family-section-title">Current Relations</h4>
                    <div class="family-rel-summary">
                      <span v-for="r in myRelations" :key="r.id" class="family-rel-tag">
                        {{ r.dst_display_name }} is my {{ r.relation_type }}
                        <button class="family-rel-remove" @click="deleteRelation(r.dst_person_id, r.relation_type)" title="Remove">×</button>
                      </span>
                    </div>
                  </div>
                </template>
              </div>
            </div>

            <div class="family-modal-footer">
              <button class="modal-close-btn family-close-btn" @click="familyModalOpen = false">Close</button>
            </div>
          </div>
        </div>
      </Teleport>
    </header>

    <main class="elder-main">
      <router-view v-slot="{ Component, route }">
        <transition :name="route.meta.transition || 'page-fade'" mode="out-in">
          <component :is="Component" :key="route.path" />
        </transition>
      </router-view>
    </main>

    <nav class="elder-nav">
      <RouterLink class="elder-nav-link" to="/elder/home">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9l9-7 9 7v11a2 2 0 01-2 2H5a2 2 0 01-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg>
        Home
      </RouterLink>
      <RouterLink class="elder-nav-link" to="/elder/upload">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
        Upload
      </RouterLink>
      <RouterLink class="elder-nav-link" to="/elder/search">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
        Search
      </RouterLink>
      <RouterLink class="elder-nav-link" to="/elder/story">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 3h6a4 4 0 014 4v14a3 3 0 00-3-3H2z"/><path d="M22 3h-6a4 4 0 00-4 4v14a3 3 0 013-3h7z"/></svg>
        Story
      </RouterLink>
    </nav>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from "vue";
import { useRouter } from "vue-router";
import { useTester } from "../composables/useTester";
import { loadAuthSession, clearAuthSession } from "../utils/authPersist";
import { clearTesterState } from "../utils/persist";
import {
  apiCreateInvite,
  apiJoinSpace,
  apiListSpaceMembers,
  apiListPersons,
  apiGetMyPerson,
  apiSetMyPerson,
  apiGetMyRelations,
  apiSetMyRelation,
  apiDeleteMyRelation,
  apiLogout,
} from "../apiContract";
import timeMarkIcon from "../assets/TimeMark.png";
import StyledSelect from "../components/common/StyledSelect.vue";

const router = useRouter();
const tester = useTester();
const pickerOpen = ref(false);
const pickerRef = ref(null);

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

    // 同一个人只保留最后一条关系，避免 Current Relations 重复显示
    byPerson.set(relation.dst_person_id, relation);
  }

  return Array.from(byPerson.values());
});

const otherPersons = computed(() => {
  return familyPersons.value.filter((p) => p.id !== myPersonId.value);
});

const currentSpaceName = computed(() => {
  const list = tester.spacesList?.value || [];
  const currentId = tester.spaceId?.value || "";
  const found = list.find((item) => item.space_id === currentId);
  return found?.name || currentId || "Select a space";
});

const currentUserRole = computed(() => {
  const list = tester.spacesList?.value || [];
  const currentId = tester.spaceId?.value || "";
  const space = list.find((s) => s.space_id === currentId);
  return (space?.role || "").toLowerCase();
});
const isViewer = computed(() => currentUserRole.value === "viewer");
const isEditor = computed(() => currentUserRole.value === "editor");
const isOwner = computed(() => currentUserRole.value === "owner");
const canEdit = computed(() => isEditor.value || isOwner.value);

function pickSpace(id) {
  tester.spaceId.value = id;
  pickerOpen.value = false;
}

function onDocClick(e) {
  if (pickerRef.value && !pickerRef.value.contains(e.target)) {
    pickerOpen.value = false;
  }
}

onMounted(async () => {
  if (!tester.spacesList?.value?.length) {
    await tester.doListSpaces();
  }
  document.addEventListener("click", onDocClick);
});

onUnmounted(() => {
  document.removeEventListener("click", onDocClick);
});
function hasAuthSession() {
  const session = loadAuthSession();

  return Boolean(
      session?.access_token ||
      session?.accessToken ||
      tester.cfg?.value?.apiKey
  );
}

function switchToNormalMode() {
  router.push(hasAuthSession() ? "/app" : "/login");
}

async function goLogin() {
  // Best-effort revoke the refresh token on the backend.
  try {
    const s = loadAuthSession();
    if (s?.refresh_token) {
      await apiLogout(tester.cfg.value, { refresh_token: s.refresh_token });
    }
  } catch {
    // Ignore — clear local state regardless.
  }

  clearAuthSession();
  clearTesterState();
  router.push("/elder/login");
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
  const sid = tester.spaceId?.value;
  if (!sid) return;
  inviteLoading.value = true;
  inviteError.value = "";
  try {
    const resp = await apiCreateInvite(tester.cfg.value, sid, {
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
    const resp = await apiJoinSpace(tester.cfg.value, { code });
    if (resp?.ok) {
      joinSuccess.value = true;
      await tester.doListSpaces();
      if (resp.space_id) {
        tester.spaceId.value = resp.space_id;
      }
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
    const sid = tester.spaceId?.value;
    if (!sid) return;
    const cfg = tester.cfg.value;
    const [personsResp, myPersonResp, relationsResp] = await Promise.all([
      apiListPersons(cfg),
      apiGetMyPerson(cfg).catch(() => null),
      apiGetMyRelations(cfg).catch(() => null),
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
    const resp = await apiSetMyPerson(tester.cfg.value, { person_id: personId });
    if (resp?.ok) {
      myPersonId.value = resp.self_person_id || personId;
    }
  } catch (e) {
    familyError.value = e?.message || String(e);
  }
}
async function refreshMyRelations(cfgInput = null) {
  const sid = tester.spaceId?.value;
  if (!sid) return;

  const cfg = cfgInput || tester.cfg.value;
  const relationsResp = await apiGetMyRelations(cfg);
  myRelations.value = relationsResp?.items || [];
}

function getRelationFor(personId) {
  const rel = visibleMyRelations.value.find(
      (r) => r.dst_person_id === personId
  );

  return rel?.relation_type || "";
}

async function setRelation(personId, relationType) {
  familyError.value = "";

  try {
    const sid = tester.spaceId?.value;
    if (!sid || !personId) return;

    const cfg = tester.cfg.value;

    // 1. 找到这个人当前已有的所有关系
    const existingRelations = myRelations.value.filter(
        (r) => r.dst_person_id === personId
    );

    // 2. 先删除这个人与“我”的旧关系
    // 这样不会出现“张三是我的爸爸 / 爷爷 / 儿子”同时存在
    for (const oldRelation of existingRelations) {
      if (!oldRelation?.relation_type) continue;

      await apiDeleteMyRelation(
          cfg,
          personId,
          oldRelation.relation_type
      );
    }

    // 3. 如果用户选择 -- None --，只删除旧关系，不创建新关系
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
    const sid = tester.spaceId?.value;
    if (!sid || !personId || !relationType) return;

    const cfg = tester.cfg.value;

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
</script>

<style scoped>
.elder-shell {
  min-height: 100vh;
  background:
      radial-gradient(circle at top left, rgba(245, 212, 183, 0.22), transparent 28%),
      radial-gradient(circle at 85% 12%, rgba(182, 226, 210, 0.3), transparent 24%),
      linear-gradient(180deg, #f7f6f2 0%, #f4f6f2 100%);
  padding-bottom: 100px;
}

/* ---------- Header ---------- */
.elder-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 20px;
  padding: 18px 28px 16px;
  background: rgba(255, 255, 255, 0.82);
  backdrop-filter: blur(16px) saturate(1.6);
  -webkit-backdrop-filter: blur(16px) saturate(1.6);
  border-bottom: 1px solid rgba(226, 232, 240, 0.7);
  position: sticky;
  top: 0;
  z-index: 20;
}

.elder-kicker {
  margin: 0;
  font-size: 12px;
  font-weight: 700;
  color: #1f6d56;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.elder-header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.header-logo {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  object-fit: cover;
  flex-shrink: 0;
}

.elder-header h1 {
  margin: 2px 0 0;
  font-size: 26px;
  font-weight: 800;
  color: #18322c;
  letter-spacing: -0.02em;
}

.elder-header-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

/* ---------- Space Picker ---------- */
.space-picker {
  position: relative;
}

.space-trigger {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  min-height: 46px;
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  font-size: 16px;
  font-weight: 600;
  color: #1e293b;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s, box-shadow 0.15s;
}

.space-trigger:hover {
  background: #e8edf5;
  border-color: #cbd5e1;
}

.space-trigger-arrow {
  color: #64748b;
  transition: transform 0.2s;
  flex-shrink: 0;
}

.space-trigger-arrow.open {
  transform: rotate(180deg);
}

.space-dropdown {
  position: absolute;
  top: calc(100% + 6px);
  right: 0;
  min-width: 200px;
  max-height: 260px;
  overflow-y: auto;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 16px;
  padding: 6px;
  margin: 0;
  list-style: none;
  box-shadow: 0 12px 40px rgba(15, 23, 42, 0.1), 0 2px 8px rgba(15, 23, 42, 0.06);
  z-index: 30;
}

.space-option {
  padding: 12px 14px;
  font-size: 16px;
  font-weight: 500;
  color: #18322c;
  border-radius: 10px;
  cursor: pointer;
  transition: background 0.12s;
}

.space-option:hover {
  background: #f1f5f9;
}

.space-option.active {
  background: #dff1ea;
  color: #1f6d56;
  font-weight: 700;
}

.space-option.empty {
  color: #94a3b8;
  cursor: default;
  font-style: italic;
}

.elder-mode-switch-btn {
  min-height: 46px;
  padding: 0 18px;
  border: 1px solid #b6e2d2;
  border-radius: 14px;
  background: linear-gradient(135deg, #2f8f71, #4ea785);
  color: #ffffff;
  font-size: 15px;
  font-weight: 700;
  cursor: pointer;
  box-shadow: 0 8px 20px rgba(47, 143, 113, 0.18);
  transition: transform 0.15s ease, box-shadow 0.15s ease, opacity 0.15s ease;
}

.elder-mode-switch-btn:hover {
  transform: translateY(-1px);
  box-shadow: 0 12px 26px rgba(47, 143, 113, 0.24);
}

.elder-mode-switch-btn:active {
  transform: translateY(0);
  opacity: 0.92;
}
/* ---------- Action Buttons (Invite / Join) ---------- */
.elder-action-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  min-height: 46px;
  padding: 0 16px;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  background: #ffffff;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s, color 0.15s, border-color 0.15s;
}

.elder-action-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.invite-btn {
  color: #1f6d56;
  border-color: #b6e2d2;
  background: #f0faf6;
}

.invite-btn:hover:not(:disabled) {
  background: #dff1ea;
  border-color: #8fd4bc;
}

.join-btn {
  color: #2563eb;
  border-color: #bfdbfe;
  background: #eff6ff;
}

.join-btn:hover:not(:disabled) {
  background: #dbeafe;
  border-color: #93c5fd;
}

.family-btn {
  color: #7c3aed;
  border-color: #ddd6fe;
  background: #f5f3ff;
}

.family-btn:hover:not(:disabled) {
  background: #ede9fe;
  border-color: #c4b5fd;
}

/* ---------- Logout ---------- */
.elder-logout {
  min-height: 46px;
  padding: 0 18px;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  background: #ffffff;
  color: #64748b;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s, color 0.15s, border-color 0.15s;
}

.elder-logout:hover {
  background: #fef2f2;
  color: #b91c1c;
  border-color: #fecaca;
}

/* ---------- Main ---------- */
.elder-main {
  width: min(900px, calc(100% - 32px));
  margin: 0 auto;
  padding: 28px 0;
}

/* ---------- Bottom Nav ---------- */
.elder-nav {
  position: fixed;
  left: 50%;
  bottom: 16px;
  transform: translateX(-50%);
  display: flex;
  gap: 6px;
  padding: 8px;
  background: rgba(255, 255, 255, 0.92);
  border: 1px solid rgba(226, 232, 240, 0.6);
  border-radius: 20px;
  box-shadow: 0 8px 32px rgba(15, 23, 42, 0.08), 0 1px 4px rgba(15, 23, 42, 0.04);
  backdrop-filter: blur(16px) saturate(1.4);
  -webkit-backdrop-filter: blur(16px) saturate(1.4);
  z-index: 20;
}

.elder-nav-link {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  min-width: 72px;
  min-height: 52px;
  justify-content: center;
  border-radius: 14px;
  font-size: 13px;
  font-weight: 600;
  color: #94a3b8;
  text-decoration: none;
  transition: color 0.2s, background 0.2s;
}

.elder-nav-link svg {
  opacity: 0.6;
  transition: opacity 0.2s;
}

.elder-nav-link.router-link-active {
  background: linear-gradient(135deg, #2f8f71, #4ea785);
  color: #ffffff;
  box-shadow: 0 6px 18px rgba(47, 143, 113, 0.25);
}

.elder-nav-link.router-link-active svg {
  opacity: 1;
}

.elder-nav-link:not(.router-link-active):hover {
  color: #18322c;
  background: rgba(24, 50, 44, 0.06);
}

.elder-nav-link:not(.router-link-active):hover svg {
  opacity: 0.8;
}

@media (max-width: 760px) {
  .elder-header {
    padding: 16px 18px 14px;
  }

  .elder-header-right {
    flex-wrap: wrap;
    gap: 8px;
  }

  .elder-action-btn {
    min-height: 40px;
    padding: 0 12px;
    font-size: 14px;
  }

  .elder-nav {
    left: 12px;
    right: 12px;
    transform: none;
    gap: 4px;
    padding: 6px;
  }

  .elder-nav-link {
    min-width: 0;
    flex: 1;
  }
}
</style>

<style>
/* Page transitions (unscoped — affects child route components) */
.page-fade-enter-active,
.page-fade-leave-active {
  transition: opacity 0.3s ease, transform 0.3s ease;
}

.page-fade-enter-from {
  opacity: 0;
  transform: translateY(12px);
}

.page-fade-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}

/* ---------- Modal (unscoped — Teleported to body) ---------- */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.45);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 100;
  padding: 16px;
}

.modal-card {
  background: #ffffff;
  border-radius: 24px;
  padding: 32px;
  width: min(440px, 100%);
  box-shadow: 0 24px 64px rgba(15, 23, 42, 0.18);
  animation: modal-in 0.25s ease;
}

@keyframes modal-in {
  from { opacity: 0; transform: translateY(16px) scale(0.97); }
  to   { opacity: 1; transform: translateY(0) scale(1); }
}

.modal-title {
  margin: 0 0 8px;
  font-size: 22px;
  font-weight: 800;
  color: #18322c;
}

.modal-desc {
  margin: 0 0 20px;
  font-size: 15px;
  color: #64748b;
  line-height: 1.5;
}

.modal-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.modal-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.modal-field span {
  font-size: 14px;
  font-weight: 600;
  color: #475569;
}

.modal-input {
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

select.modal-input {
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

.modal-input:focus {
  outline: none;
  border-color: #2f8f71;
  box-shadow: 0 0 0 3px rgba(47, 143, 113, 0.15);
}

.modal-primary-btn {
  min-height: 50px;
  border: none;
  border-radius: 14px;
  background: linear-gradient(135deg, #2f8f71, #4ea785);
  color: #ffffff;
  font-size: 17px;
  font-weight: 700;
  cursor: pointer;
  transition: opacity 0.15s, transform 0.1s;
}

.modal-primary-btn:hover:not(:disabled) {
  opacity: 0.9;
}

.modal-primary-btn:active:not(:disabled) {
  transform: scale(0.98);
}

.modal-primary-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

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


.modal-close-btn {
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

.modal-close-btn:hover {
  background: #f1f5f9;
  color: #1e293b;
}

/* ---------- Family Modal ---------- */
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

.family-modal-header .modal-title {
  margin-bottom: 8px;
}

.family-modal-header .modal-desc {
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
  color: #2563eb;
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
