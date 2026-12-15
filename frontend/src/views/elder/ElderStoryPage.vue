<template>
  <section class="elder-story-page">
    <div v-if="isViewer" class="permission-banner">
      <p><strong>Insufficient Role</strong> — You are viewing this page as a Viewer. Creating and editing stories requires Editor or Owner permissions.</p>
    </div>
    <!-- Status messages -->
    <div v-if="errorMessage" class="status-banner error">{{ errorMessage }}</div>

    <!-- No space warning -->
    <div v-if="!activeSpaceId" class="status-banner error">
      No active space found. Please sign in again to use stories.
    </div>

    <!-- No stories hint -->
    <div v-else-if="!busy && stories.length === 0 && !errorMessage" class="empty-hint">
      <p>No stories yet. Create a story on the web app first, then come back here to view it.</p>
    </div>

    <!-- Story cards list -->
    <div v-if="stories.length" class="story-cards">
      <button
          v-for="item in stories"
          :key="item.id"
          class="story-card"
          type="button"
          :disabled="busy"
          @click="$router.push(`/elder/story/${item.id}`)"
      >
        <div class="story-card-info">
          <h3 class="story-card-title">{{ item.title || "Untitled Story" }}</h3>
          <p class="story-card-desc" v-if="item.description">{{ item.description }}</p>
        </div>
        <svg class="story-card-arrow" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9 18l6-6-6-6"/></svg>
      </button>
    </div>

    <!-- Loading -->
    <div v-if="busy" class="loading-bar">
      <div class="loading-spinner"></div>
      <span>Loading...</span>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { useTester } from "../../composables/useTester";
import { apiListStories } from "../../apiContract";

const tester = useTester();

const isViewer = computed(() => {
  const list = tester.spacesList?.value || [];
  const sid = tester.spaceId?.value || "";
  const space = list.find((s) => s.space_id === sid);
  return (space?.role || "").toLowerCase() === "viewer";
});

const stories = ref([]);
const busy = ref(false);
const errorMessage = ref("");

const activeSpaceId = computed(() => tester.spaceId?.value || "");
const cfg = computed(() => ({
  ...(tester.cfg?.value || {}),
  spaceId: activeSpaceId.value,
}));

async function loadStories() {
  if (!activeSpaceId.value) return;
  busy.value = true;
  errorMessage.value = "";

  try {
    const resp = await apiListStories(cfg.value);
    stories.value = Array.isArray(resp?.items) ? resp.items : [];
  } catch (err) {
    const raw = err?.message || "Failed to load stories.";
    try {
      const parsed = JSON.parse(raw);
      errorMessage.value = parsed?.detail || parsed?.message || raw;
    } catch {
      errorMessage.value = raw;
    }
  } finally {
    busy.value = false;
  }
}

watch(
    () => activeSpaceId.value,
    async (next, prev) => {
      if (!next || next === prev) return;
      await loadStories();
    }
);

onMounted(async () => {
  await loadStories();
});
</script>

<style scoped>
.elder-story-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

/* ── Status banners ── */

.status-banner {
  border-radius: 18px;
  padding: 16px 20px;
  font-size: 18px;
  line-height: 1.6;
}

.status-banner.error {
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #b91c1c;
}

.empty-hint {
  background: rgba(223, 241, 234, 0.15);
  border: 1px dashed rgba(24, 50, 44, 0.12);
  border-radius: 22px;
  padding: 32px 24px;
  text-align: center;
}

.empty-hint p {
  margin: 0;
  font-size: 18px;
  color: #55746c;
  line-height: 1.7;
}

/* ── Story cards ── */

.story-cards {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.story-card {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 22px 24px;
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.82);
  box-shadow: 0 6px 20px rgba(20, 42, 35, 0.06);
  cursor: pointer;
  text-align: left;
  transition: box-shadow 0.2s, background 0.15s;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
}

.story-card:hover:not(:disabled) {
  background: rgba(223, 241, 234, 0.25);
  box-shadow: 0 10px 28px rgba(20, 42, 35, 0.1);
}

.story-card:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.story-card-info {
  flex: 1;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
}

.story-card-title {
  display: -webkit-box;
  margin: 0;
  max-width: 100%;
  font-size: 22px;
  font-weight: 800;
  color: #18322c;
  overflow: hidden;
  text-overflow: ellipsis;
  overflow-wrap: anywhere;
  word-break: break-word;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.story-card-desc {
  display: -webkit-box;
  margin: 6px 0 0;
  max-width: 100%;
  font-size: 16px;
  color: #55746c;
  line-height: 1.5;
  overflow: hidden;
  text-overflow: ellipsis;
  overflow-wrap: anywhere;
  word-break: break-word;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.story-card-arrow {
  flex-shrink: 0;
  color: #55746c;
}

/* ── Loading ── */

.loading-bar {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 20px;
  font-size: 18px;
  color: #55746c;
}

.loading-spinner {
  width: 24px;
  height: 24px;
  border: 3px solid rgba(24, 50, 44, 0.1);
  border-top-color: #2f8f71;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
