<template>
  <section class="dashboard-page">
    <div class="hero-card">
      <div>
        <p class="kicker">Family memory assistant</p>
        <h1>Capture stories, organise memories, and create a memoir with evidence.</h1>
        <p class="hero-text">
          TimeMark helps elders, family members, and volunteers turn recordings, photos,
          and documents into searchable life stories and structured memoir drafts.
        </p>
        <div class="hero-actions">
          <RouterLink to="/app/capture" class="btn-primary">Start a story</RouterLink>
          <RouterLink to="/app/search" class="btn-ghost">Search memories</RouterLink>
        </div>
      </div>
      <div class="hero-stats">
        <article>
          <strong>{{ assetsCount }}</strong>
          <span>assets processed</span>
        </article>
        <article>
          <strong>{{ peopleCount }}</strong>
          <span>people</span>
        </article>
        <article>
          <strong>{{ storiesCount }}</strong>
          <span>stories</span>
        </article>
      </div>
    </div>

    <div class="progress-section">
      <div class="section-header progress-header">
        <div>
          <p class="kicker">Workflow progress</p>
          <h2>Your memory journey</h2>
        </div>
        <button class="collapse-toggle" type="button" @click="toggleWorkflow"
                :aria-expanded="!workflowCollapsed" aria-label="Toggle workflow progress">
          <svg width="20" height="20" viewBox="0 0 20 20" fill="none"
               :class="{ collapsed: workflowCollapsed }">
            <path d="M5 8l5 5 5-5" stroke="currentColor" stroke-width="2"
                  stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </button>
      </div>

      <div v-if="workflowCollapsed" class="progress-compact" aria-label="Workflow progress summary">
        <div class="progress-bar-track progress-bar-track-compact" :class="{ shimmer: loading }">
          <div class="progress-bar-fill" :style="{ width: displayPercent + '%' }"></div>
        </div>
      </div>

      <div class="progress-collapse" :class="{ open: !workflowCollapsed }">
        <div class="progress-tracker">
          <div class="progress-bar-track" :class="{ shimmer: loading }">
            <div class="progress-bar-fill" :style="{ width: displayPercent + '%' }"></div>
            <span class="progress-percent-label">{{ displayPercent }}%</span>
          </div>

          <div class="progress-steps" :key="animateKey">
            <div v-for="(step, idx) in steps" :key="step.id" class="progress-step"
                 :class="{ done: step.done, active: step.active }"
                 :style="{ animationDelay: (idx * 80) + 'ms' }">
              <div class="step-icon" :class="{ pulse: step.active }">{{ step.done ? '✓' : step.id }}</div>
              <div class="step-label">{{ step.label }}</div>
              <div class="step-hint">{{ step.hint }}</div>
            </div>
          </div>

          <p class="progress-summary">{{ progressSummary }}</p>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { RouterLink } from 'vue-router'
import { useTester } from "../../composables/tester/useTester.js";
import {
  apiListStories,
  apiListPersons,
  apiGetOnboardingProgress,
  apiListSpaceAssets,
  apiListSpaceDocuments,
} from "../../apiContract.ts";
const COLLAPSED_KEY = "rag_wf_collapsed";

const tester = useTester();

const loading = ref(false);
const assetRecordsCount = ref(0);
const documentRecordsCount = ref(0);
const storiesCount = ref(0);
const peopleCount = ref(0);
const onboardingSteps = ref(null);

const assetsCount = computed(() => assetRecordsCount.value + documentRecordsCount.value);

const savedCollapsed = (() => {
  try { return localStorage.getItem(COLLAPSED_KEY); } catch { return null; }
})();

const workflowCollapsed = ref(
  savedCollapsed !== null ? savedCollapsed === "true" : false
);

function toggleWorkflow() {
  workflowCollapsed.value = !workflowCollapsed.value;
  try { localStorage.setItem(COLLAPSED_KEY, String(workflowCollapsed.value)); } catch {}
}

const stepDefs = [
  { id: 1, label: "Capture", hint: "Upload audio, photos and documents" },
  { id: 2, label: "Organize", hint: "Review your uploaded assets" },
  { id: 3, label: "Search", hint: "Ask questions across your content" },
  { id: 4, label: "Stories", hint: "Record life stories and memories" },
  { id: 5, label: "People", hint: "Cluster faces and create people" },
];

const steps = computed(() => {
  const remote = onboardingSteps.value;
  if (remote && remote.length === stepDefs.length) {
    const firstPending = remote.findIndex((s) => !s.done);
    return stepDefs.map((d, i) => ({
      ...d,
      done: remote[i].done,
      active: !remote[i].done && (firstPending === -1 || i === firstPending),
    }));
  }
  // Fallback: all pending while loading
  return stepDefs.map((d) => ({ ...d, done: false, active: false }));
});

const progressPercent = computed(() => {
  const doneCount = steps.value.filter((s) => s.done).length;
  return Math.round((doneCount / stepDefs.length) * 100);
});

const displayPercent = ref(0);
const animateKey = ref(0);

function animateProgress(target) {
  const from = displayPercent.value;
  if (from === target) return;
  animateKey.value++;
  const duration = 700;
  const startTime = performance.now();
  function tick(now) {
    const elapsed = now - startTime;
    const t = Math.min(elapsed / duration, 1);
    const ease = 1 - Math.pow(1 - t, 3);
    displayPercent.value = Math.round(from + (target - from) * ease);
    if (t < 1) requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
}

watch(progressPercent, (v) => {
  nextTick(() => animateProgress(v));
}, { immediate: true });

const progressSummary = computed(() => {
  if (progressPercent.value === 100) {
    return "You have completed the full memory workflow. Well done!";
  }
  const active = steps.value.find((s) => s.active);
  if (!active) return "Start by capturing your first story.";
  const tips = {
    1: "Start by uploading audio, photos, or scanned documents.",
    2: "Great start! Review your uploaded assets in Organize.",
    3: "Content is ready. Try searching to find answers across your memories.",
    4: "Record life stories to enrich your memory collection.",
    5: "Create people by clustering faces in your photos.",
  };
  return tips[active.id] || "Keep going!";
});

async function loadDashboardStats() {
  loading.value = true;
  try {
    const tasks = [];
    const sid = String(tester.spaceId?.value || tester.cfg.value?.spaceId || "").trim();

    assetRecordsCount.value = 0;
    documentRecordsCount.value = 0;

    // Count all processed memory items for the current space.
    if (sid) {
      tasks.push(
        apiListSpaceAssets(tester.cfg.value, sid, { include_total: true, limit: 1, offset: 0 })
          .then((resp) => {
            const total = Number(resp?.db_total);
            assetRecordsCount.value = Number.isFinite(total)
              ? total
              : (Array.isArray(resp?.items) ? resp.items.length : 0);
          })
          .catch(() => {})
      );

      tasks.push(
        apiListSpaceDocuments(tester.cfg.value, sid)
          .then((resp) => {
            const items = resp?.items;
            documentRecordsCount.value = Array.isArray(items) ? items.length : 0;
          })
          .catch(() => {})
      );
    }

    // Load stories (for hero stat card — current space)
    tasks.push(
      apiListStories(tester.cfg.value)
        .then((resp) => {
          const items = resp?.items;
          storiesCount.value = Array.isArray(items) ? items.length : 0;
        })
        .catch(() => {})
    );

    // Load people (for hero stat card — current space)
    tasks.push(
      apiListPersons(tester.cfg.value)
        .then((resp) => {
          const results = resp?.results;
          peopleCount.value = Array.isArray(results) ? results.length : 0;
        })
        .catch(() => {})
    );

    // Load onboarding progress (cross-space, per-user)
    tasks.push(
      apiGetOnboardingProgress(tester.cfg.value)
        .then((resp) => {
          onboardingSteps.value = resp?.steps || null;
        })
        .catch(() => {})
    );

    await Promise.allSettled(tasks);
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  loadDashboardStats();
});

watch(() => tester.spaceId?.value, (newId, oldId) => {
  if (newId && newId !== oldId) {
    loadDashboardStats();
  }
});
</script>

<style scoped>
.dashboard-page {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.hero-card {
  display: grid;
  grid-template-columns: 1.8fr 1fr;
  gap: 20px;
  padding: 28px;
  border-radius: 28px;
  background: linear-gradient(135deg, #f0faf6 0%, #e8f5f0 100%);
  border: 1px solid #dff1ea;
}

.hero-card h1 {
  margin: 0;
  font-size: 2rem;
  line-height: 1.2;
}

.hero-text {
  max-width: 760px;
  margin: 16px 0 0;
  color: #475569;
  line-height: 1.7;
}

.hero-actions {
  display: flex;
  gap: 12px;
  margin-top: 22px;
  flex-wrap: wrap;
}

.hero-stats {
  display: grid;
  gap: 14px;
}

.hero-stats article,
.action-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 22px;
  padding: 18px;
}

.hero-stats strong {
  display: block;
  font-size: 1.8rem;
  color: #267a5e;
}

.hero-stats span {
  color: #475569;
}

.section-header h2 {
  margin: 0;
}

.progress-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.collapse-toggle {
  flex-shrink: 0;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  border: 1px solid #e2e8f0;
  background: #f8fafc;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  color: #64748b;
  transition: all 0.2s ease;
}

.collapse-toggle:hover {
  background: #e2e8f0;
  color: #1e293b;
}

.collapse-toggle svg {
  transition: transform 0.3s ease;
}

.collapse-toggle svg.collapsed {
  transform: rotate(-90deg);
}

.progress-section {
  padding: 28px;
  border-radius: 28px;
  background: #fff;
  border: 1px solid #e2e8f0;
}

.progress-compact {
  margin-top: 18px;
  padding: 4px 0 2px;
}

.progress-bar-track-compact {
  height: 10px;
  border-radius: 999px;
}

.progress-bar-track-compact .progress-bar-fill {
  border-radius: 999px;
}

.progress-collapse {
  max-height: 0;
  overflow: hidden;
  transition: max-height 0.45s ease, opacity 0.35s ease, margin-top 0.35s ease;
  opacity: 0;
  margin-top: 0;
}

.progress-collapse.open {
  max-height: 400px;
  opacity: 1;
  margin-top: 24px;
}

.progress-bar-track {
  height: 8px;
  border-radius: 4px;
  background: #e2e8f0;
  overflow: visible;
  position: relative;
}

.progress-bar-fill {
  height: 100%;
  border-radius: 4px;
  background: linear-gradient(90deg, #4ea785, #1f6d56);
  position: relative;
}

.progress-percent-label {
  position: absolute;
  right: 0;
  top: -24px;
  font-size: 0.75rem;
  font-weight: 700;
  color: #1f6d56;
  letter-spacing: 0.02em;
}

.progress-bar-track.shimmer::before {
  content: "";
  position: absolute;
  inset: 0;
  border-radius: 4px;
  background: linear-gradient(90deg, transparent 0%, rgba(255,255,255,0.6) 50%, transparent 100%);
  animation: shimmer 1.5s ease-in-out infinite;
  z-index: 1;
}

@keyframes shimmer {
  0% { transform: translateX(-100%); }
  100% { transform: translateX(100%); }
}

.progress-steps {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 12px;
  margin-top: 20px;
}

.progress-step {
  text-align: center;
  padding: 16px 10px;
  border-radius: 16px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  opacity: 0;
  transform: translateY(12px);
  animation: step-enter 0.4s ease forwards;
}

@keyframes step-enter {
  to { opacity: 1; transform: translateY(0); }
}

.progress-step.done {
  background: #f0faf6;
  border-color: #b6e2d2;
  opacity: 1;
  transform: translateY(0);
}

.progress-step.active {
  background: linear-gradient(135deg, #f0faf6, #e8f5f0);
  border-color: #a7d7c5;
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.15);
  opacity: 1;
  transform: translateY(0);
}

.step-icon {
  width: 36px;
  height: 36px;
  margin: 0 auto 10px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 0.9rem;
  background: #e2e8f0;
  color: #64748b;
}

.step-icon.pulse {
  animation: icon-pulse 2s ease-in-out infinite;
}

@keyframes icon-pulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(59, 130, 246, 0.3); }
  50% { box-shadow: 0 0 0 8px rgba(59, 130, 246, 0); }
}

.progress-step.done .step-icon {
  background: #4ea785;
  color: #fff;
}

.progress-step.active .step-icon {
  background: #fff;
  color: #4ea785;
  box-shadow: 0 0 0 2px #a7d7c5;
}

.step-label {
  font-weight: 600;
  font-size: 0.9rem;
  color: #1e293b;
  margin-bottom: 4px;
}

.step-hint {
  font-size: 0.7rem;
  color: #94a3b8;
  line-height: 1.3;
}

.progress-step.active .step-hint {
  color: #475569;
}

.progress-summary {
  margin: 20px 0 0;
  padding: 14px 18px;
  border-radius: 12px;
  background: #f0f9ff;
  border: 1px solid #bae6fd;
  color: #0c4a6e;
  font-size: 0.9rem;
  line-height: 1.6;
  text-align: center;
}

@media (max-width: 960px) {
  .hero-card {
    grid-template-columns: 1fr;
  }

  .progress-steps {
    grid-template-columns: repeat(3, 1fr);
  }
}

@media (max-width: 640px) {
  .progress-steps {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
