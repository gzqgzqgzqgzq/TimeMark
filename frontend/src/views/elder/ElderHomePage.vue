<template>
  <section class="elder-page">
    <!-- Image carousel -->
    <div class="carousel-card">
      <div v-if="loading" class="carousel-placeholder">
        <div class="carousel-spinner"></div>
        <span class="carousel-hint">Loading photos...</span>
      </div>
      <div v-else-if="images.length === 0" class="carousel-placeholder">
        <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="3" width="18" height="18" rx="2" ry="2"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/>
        </svg>
        <span class="carousel-hint">No photos in this space yet</span>
      </div>
      <div v-else class="carousel-viewport" @touchstart.stop @touchmove.stop>
        <transition :name="slideDir" mode="out-in">
          <div :key="currentIndex" class="carousel-slide">
            <img
              :src="images[currentIndex].src"
              :alt="'Photo ' + (currentIndex + 1)"
              class="carousel-blur"
              draggable="false"
            />
            <img
              :src="images[currentIndex].src"
              :alt="'Photo ' + (currentIndex + 1)"
              class="carousel-img"
              draggable="false"
            />
          </div>
        </transition>
        <div class="carousel-dots">
          <span
            v-for="(_, i) in images"
            :key="i"
            class="dot"
            :class="{ active: i === currentIndex }"
          />
        </div>
        <button class="carousel-btn prev" @click="prev" :disabled="images.length <= 1">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="15 18 9 12 15 6"/></svg>
        </button>
        <button class="carousel-btn next" @click="next" :disabled="images.length <= 1">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>
        </button>
      </div>
    </div>

    <!-- Action cards — horizontal row -->
    <div class="action-row">
      <RouterLink class="action-card" to="/elder/upload">
        <div class="action-icon upload">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
        </div>
        <span class="action-title">Upload</span>
      </RouterLink>

      <RouterLink class="action-card" to="/elder/search">
        <div class="action-icon search">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
        </div>
        <span class="action-title">Search</span>
      </RouterLink>

      <RouterLink class="action-card" to="/elder/story">
        <div class="action-icon story">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 3h6a4 4 0 014 4v14a3 3 0 00-3-3H2z"/><path d="M22 3h-6a4 4 0 00-4 4v14a3 3 0 013-3h7z"/></svg>
        </div>
        <span class="action-title">Story</span>
      </RouterLink>
    </div>
  </section>
</template>

<script setup>
import { ref, watch, onMounted, onUnmounted } from "vue";
import { useTester } from "../../composables/useTester";
import { apiListSpaceAssets, apiGetAssetUrl } from "../../apiContract";
import { getBlob } from "../../api";

const tester = useTester();

const images = ref([]);
const loading = ref(true);
const currentIndex = ref(0);
const slideDir = ref("slide-next");
let timer = null;

async function loadImages() {
  const cfg = tester.cfg.value;
  const sid = tester.spaceId?.value || cfg.spaceId;
  if (!sid) { loading.value = false; return; }

  loading.value = true;
  try {
    const resp = await apiListSpaceAssets(cfg, sid);
    const items = Array.isArray(resp?.items) ? resp.items : [];
    const assetObjs = items
      .filter((a) => String(a?.mime || "").startsWith("image/"))
      .map((a) => ({
        assetId: String(a?.asset_id || a?.id || "").trim(),
        mime: String(a?.mime || ""),
      }))
      .filter((a) => a.assetId);

    const resolved = await Promise.all(
      assetObjs.map(async (a) => {
        try {
          const signed = await apiGetAssetUrl(cfg, a.assetId, { expires_s: 3600 });
          const rawUrl = String(signed?.url || "").trim();
          if (!rawUrl) return null;

          if (/^https?:\/\//i.test(rawUrl)) {
            return { src: rawUrl };
          }

          const normalized =
            typeof tester.normalizePathForClient === "function"
              ? tester.normalizePathForClient(rawUrl)
              : rawUrl;

          const blobRes = await getBlob(cfg, normalized);
          return { src: blobRes.objectUrl };
        } catch {
          return null;
        }
      })
    );

    images.value = resolved.filter(Boolean);
  } catch {
    images.value = [];
  } finally {
    loading.value = false;
  }
}

function next() {
  if (images.value.length <= 1) return;
  slideDir.value = "slide-next";
  currentIndex.value = (currentIndex.value + 1) % images.value.length;
  restartTimer();
}

function prev() {
  if (images.value.length <= 1) return;
  slideDir.value = "slide-prev";
  currentIndex.value = (currentIndex.value - 1 + images.value.length) % images.value.length;
  restartTimer();
}

function startTimer() {
  stopTimer();
  timer = setInterval(() => {
    if (images.value.length > 1) {
      slideDir.value = "slide-next";
      currentIndex.value = (currentIndex.value + 1) % images.value.length;
    }
  }, 4000);
}

function stopTimer() {
  if (timer) { clearInterval(timer); timer = null; }
}

function restartTimer() {
  stopTimer();
  startTimer();
}

watch(
  () => tester.spaceId?.value,
  (newId, oldId) => {
    if (newId && newId !== oldId) {
      currentIndex.value = 0;
      loadImages();
      restartTimer();
    }
  }
);

onMounted(() => {
  loadImages();
  startTimer();
});

onUnmounted(() => stopTimer());
</script>

<style scoped>
.elder-page {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

/* ---------- Carousel ---------- */
.carousel-card {
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 28px;
  overflow: hidden;
  position: relative;
  box-shadow: 0 14px 36px rgba(20, 42, 35, 0.08);
  backdrop-filter: blur(8px);
}

.carousel-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 14px;
  min-height: 300px;
  background: rgba(223, 241, 234, 0.2);
}

.carousel-spinner {
  width: 36px;
  height: 36px;
  border: 3px solid rgba(24, 50, 44, 0.1);
  border-top-color: #2f8f71;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.carousel-hint {
  font-size: 17px;
  font-weight: 500;
  color: #94a3b8;
}

.carousel-viewport {
  position: relative;
  width: 100%;
  height: 360px;
  overflow: hidden;
  background: #0f172a;
}

.carousel-slide {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}

.carousel-blur {
  position: absolute;
  inset: -20px;
  width: calc(100% + 40px);
  height: calc(100% + 40px);
  object-fit: cover;
  filter: blur(24px) brightness(0.6);
  transform: scale(1.1);
  opacity: 0.9;
}

.carousel-img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: contain;
}

/* Slide transitions */
.slide-next-enter-active,
.slide-next-leave-active,
.slide-prev-enter-active,
.slide-prev-leave-active {
  transition: transform 0.5s cubic-bezier(0.4, 0, 0.2, 1), opacity 0.5s cubic-bezier(0.4, 0, 0.2, 1);
}

.slide-next-enter-from {
  transform: translateX(40px);
  opacity: 0;
}
.slide-next-leave-to {
  transform: translateX(-40px);
  opacity: 0;
}
.slide-prev-enter-from {
  transform: translateX(-40px);
  opacity: 0;
}
.slide-prev-leave-to {
  transform: translateX(40px);
  opacity: 0;
}

/* Dots */
.carousel-dots {
  position: absolute;
  bottom: 16px;
  left: 50%;
  transform: translateX(-50%);
  display: flex;
  gap: 8px;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.4);
  transition: background 0.3s, width 0.3s;
}

.dot.active {
  width: 24px;
  background: #2f8f71;
}

/* Nav buttons */
.carousel-btn {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  width: 44px;
  height: 44px;
  border: none;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.85);
  color: #18322c;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background 0.15s, box-shadow 0.15s, color 0.15s;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  backdrop-filter: blur(8px);
}

.carousel-btn:hover {
  background: #ffffff;
  color: #0f172a;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.1);
}

.carousel-btn:disabled {
  opacity: 0.25;
  cursor: default;
}

.carousel-btn.prev { left: 16px; }
.carousel-btn.next { right: 16px; }

/* ---------- Action row ---------- */
.action-row {
  display: flex;
  gap: 16px;
}

.action-card {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 14px;
  min-height: 120px;
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 24px;
  padding: 24px 16px;
  text-decoration: none;
  transition: box-shadow 0.2s, transform 0.18s, border-color 0.2s;
  box-shadow: 0 14px 36px rgba(20, 42, 35, 0.08);
}

.action-card:hover {
  border-color: rgba(47, 143, 113, 0.25);
  box-shadow: 0 18px 42px rgba(20, 42, 35, 0.12);
  transform: translateY(-2px);
}

.action-icon {
  width: 56px;
  height: 56px;
  border-radius: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background 0.2s;
}

.action-icon.upload {
  background: #dff1ea;
  color: #1f6d56;
}

.action-icon.search {
  background: #f8e3d2;
  color: #c27740;
}

.action-icon.story {
  background: #dff1ea;
  color: #2f8f71;
}

.action-title {
  font-size: 18px;
  font-weight: 700;
  color: #18322c;
  letter-spacing: -0.01em;
}

@media (max-width: 520px) {
  .action-row {
    flex-direction: column;
  }

  .carousel-viewport {
    height: 260px;
  }
}
</style>
