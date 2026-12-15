<template>
  <section class="elder-story-detail-page">
    <!-- Top action -->
    <button class="back-btn" type="button" @click="$router.push('/elder/story')">
      <svg
          width="24"
          height="24"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2.5"
          stroke-linecap="round"
          stroke-linejoin="round"
      >
        <path d="M19 12H5" />
        <polyline points="12 19 5 12 12 5" />
      </svg>
      <span>Back to Stories</span>
    </button>

    <!-- Error -->
    <div v-if="errorMessage" class="status-banner error">
      <strong>Something went wrong</strong>
      <span>{{ errorMessage }}</span>
    </div>

    <!-- Loading -->
    <div v-if="busy" class="loading-card">
      <div class="loading-spinner"></div>
      <div>
        <p class="loading-title">Loading story...</p>
        <p class="loading-text">Please wait while we prepare this memory.</p>
      </div>
    </div>

    <!-- Story content -->
    <div v-if="story && !busy" class="story-display">
      <!-- Header -->
      <header class="story-hero">
        <div class="story-hero-text">
          <p class="section-kicker">Family Story</p>
          <h1 class="story-title">{{ story.title || "Untitled Story" }}</h1>

          <p v-if="showHeaderDescription" class="story-desc">
            {{ storyDescription }}
          </p>

          <div class="story-meta-row">
            <span class="meta-chip">
              <svg
                  width="18"
                  height="18"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
              >
                <path d="M8 2v4" />
                <path d="M16 2v4" />
                <rect x="3" y="4" width="18" height="18" rx="2" />
                <path d="M3 10h18" />
              </svg>
              {{ storyDateLabel }}
            </span>

            <span class="meta-chip">
              <svg
                  width="18"
                  height="18"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
              >
                <path d="M21 15V6" />
                <path d="M18.5 18.5 21 15l-3.5-2.5" />
                <path d="M3 9v9" />
                <path d="M5.5 5.5 3 9l3.5 2.5" />
                <path d="M12 3v18" />
              </svg>
              {{ linkedAssets.length }} photos/files · {{ linkedDocuments.length }} documents
            </span>
          </div>
        </div>

        <div class="hero-icon" aria-hidden="true">
          <svg
              width="46"
              height="46"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="1.8"
              stroke-linecap="round"
              stroke-linejoin="round"
          >
            <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
            <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
            <path d="M9 7h7" />
            <path d="M9 11h7" />
          </svg>
        </div>
      </header>

      <!-- Main story text -->
      <section v-if="mainStoryText" class="story-section story-text-section">
        <div class="section-title-row">
          <span class="section-icon">
            <svg
                width="22"
                height="22"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
            >
              <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
              <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
            </svg>
          </span>
          <div>
            <h2>Story Content</h2>
            <p>Read the full memory with original line breaks preserved.</p>
          </div>
        </div>

        <article class="story-reading-card">
          <p class="story-text">{{ mainStoryText }}</p>
        </article>
      </section>

      <!-- Linked assets -->
      <section v-if="linkedAssets.length" class="story-section">
        <div class="section-title-row">
          <span class="section-icon">
            <svg
                width="22"
                height="22"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
            >
              <rect x="3" y="3" width="18" height="18" rx="2" />
              <circle cx="8.5" cy="8.5" r="1.5" />
              <path d="M21 15l-5-5L5 21" />
            </svg>
          </span>
          <div>
            <h2>Linked Assets</h2>
            <p>Photos, audio, and other materials connected to this story.</p>
          </div>
        </div>

        <div class="asset-grid">
          <article
              v-for="item in linkedAssets"
              :key="item.asset_id"
              class="asset-card is-clickable"
              role="button"
              :tabindex="0"
              @click="openAsset(item)"
              @keydown.enter.prevent="openAsset(item)"
              @keydown.space.prevent="openAsset(item)"
          >
            <div class="asset-preview">
              <template v-if="getAssetPreviewUrl(item.asset_id) && isAssetPreviewImage(item.asset_id)">
                <img
                    :src="getAssetPreviewUrl(item.asset_id)"
                    :alt="item.note || `Linked asset ${item.asset_id}`"
                />
                <div class="preview-mask">
                  <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                    <circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" /><path d="M11 8v6" /><path d="M8 11h6" />
                  </svg>
                  <span>View photo</span>
                </div>
              </template>

              <div v-else-if="getAssetPreviewEntry(item.asset_id)?.loading" class="asset-placeholder">
                <div class="mini-spinner"></div>
                <span>Loading</span>
              </div>

              <div v-else-if="isAssetPreviewAudio(item.asset_id)" class="asset-placeholder audio-placeholder">
                <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M9 18V5l12-2v13" /><circle cx="6" cy="18" r="3" /><circle cx="18" cy="16" r="3" />
                </svg>
                <span>Audio</span>
              </div>

              <div v-else class="asset-placeholder">
                <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><path d="M14 2v6h6" /><path d="M12 18v-6" /><path d="M9 15h6" />
                </svg>
                <span>File</span>
              </div>
            </div>

            <div class="asset-info">
              <p class="asset-name">{{ item.note || "Linked material" }}</p>
              <p class="asset-id">ID: {{ item.asset_id }}</p>
            </div>
          </article>
        </div>
      </section>

      <!-- Linked documents -->
      <section v-if="linkedDocuments.length" class="story-section">
        <div class="section-title-row">
          <span class="section-icon">
            <svg
                width="22"
                height="22"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
            >
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
              <path d="M14 2v6h6" />
              <path d="M16 13H8" />
              <path d="M16 17H8" />
              <path d="M10 9H8" />
            </svg>
          </span>
          <div>
            <h2>Linked Documents</h2>
            <p>Text documents, transcripts, or files used by this story.</p>
          </div>
        </div>

        <div class="doc-list">
          <article
            v-for="item in linkedDocuments"
            :key="item.document_id"
            class="doc-item is-clickable"
            role="button"
            :tabindex="0"
            @click="openDetailModal('document', item)"
            @keydown.enter.prevent="openDetailModal('document', item)"
            @keydown.space.prevent="openDetailModal('document', item)"
          >
            <div class="doc-icon">
              <svg
                  width="26"
                  height="26"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
              >
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                <path d="M14 2v6h6" />
                <path d="M16 13H8" />
                <path d="M16 17H8" />
              </svg>
            </div>

            <div class="doc-content">
              <p class="doc-title">{{ item.note || "Linked document" }}</p>
              <p class="doc-subtitle">{{ item.document_id }}</p>
            </div>
          </article>
        </div>
      </section>

      <!-- Empty state -->
      <section
          v-if="!mainStoryText && !linkedAssets.length && !linkedDocuments.length"
          class="story-section empty-content"
      >
        <div class="empty-icon">
          <svg
              width="42"
              height="42"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="1.8"
          >
            <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
            <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
          </svg>
        </div>
        <h2>This story is empty</h2>
        <p>This story has no text, linked photos, or documents yet.</p>
      </section>
    </div>
    <!-- Large image preview -->
    <Teleport to="body">
      <div
        v-if="imagePreview.open"
        class="image-preview-backdrop"
        @click.self="closeImagePreview"
      >
        <div class="image-preview-panel" role="dialog" aria-modal="true" aria-label="Image preview">
          <button
            class="image-preview-close"
            type="button"
            aria-label="Close image preview"
            @click="closeImagePreview"
          >
            <svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>

          <div class="image-preview-image-wrap">
            <img
              class="image-preview-image"
              :src="imagePreview.url"
              :alt="imagePreview.title || 'Photo preview'"
            />
          </div>

          <div class="image-preview-caption">
            <p class="image-preview-title">{{ imagePreview.title || "Family photo" }}</p>
            <p v-if="imagePreview.assetId" class="image-preview-id">ID: {{ imagePreview.assetId }}</p>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- Memory Detail Modal -->
    <Teleport to="body">
      <div
        v-if="detailModalOpen"
        class="elder-modal-backdrop"
        @keydown.esc="closeDetailModal"
        tabindex="0"
        ref="detailModalRef"
      >
        <div class="elder-modal-card">
          <button class="elder-modal-close" type="button" @click="closeDetailModal" aria-label="Close">
            <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>

          <div class="elder-modal-body">
            <p class="elder-modal-id">{{ detailItem?.asset_id || detailItem?.document_id || '—' }}</p>

            <div v-if="detailLoading" class="elder-modal-loading">Loading…</div>

            <template v-else>
              <!-- Image: large preview only -->
              <div v-if="detailType === 'asset' && detailPreviewUrl && isDetailImage" class="elder-preview">
                <img :src="detailPreviewUrl" class="elder-preview-img" />
              </div>

              <!-- Audio: play button only -->
              <div v-else-if="detailType === 'asset' && detailPreviewUrl && isDetailAudio" class="elder-audio-area">
                <button
                  class="elder-audio-play-button"
                  type="button"
                  :aria-label="audioPlaying ? 'Pause audio' : 'Play audio'"
                  @click="toggleAudioPreview"
                >
                  <svg
                    v-if="audioPlaying"
                    width="58"
                    height="58"
                    viewBox="0 0 24 24"
                    fill="currentColor"
                    aria-hidden="true"
                  >
                    <rect x="6" y="5" width="4.5" height="14" rx="1.2" />
                    <rect x="13.5" y="5" width="4.5" height="14" rx="1.2" />
                  </svg>
                  <svg
                    v-else
                    width="62"
                    height="62"
                    viewBox="0 0 24 24"
                    fill="currentColor"
                    aria-hidden="true"
                  >
                    <path d="M8 5.8v12.4c0 1.1 1.2 1.8 2.1 1.2l9.2-6.2c0.8-0.5 0.8-1.8 0-2.3L10.1 4.6C9.2 4 8 4.7 8 5.8z" />
                  </svg>
                  <span>{{ audioPlaying ? "Pause" : "Play" }}</span>
                </button>

                <audio
                  ref="audioPreviewRef"
                  controls
                  :src="detailPreviewUrl"
                  class="elder-preview-audio"
                  @play="audioPlaying = true"
                  @pause="audioPlaying = false"
                  @ended="audioPlaying = false"
                />
              </div>

              <!-- Document: content text only -->
              <div v-if="detailType === 'document' && detailContent" class="elder-content">
                <p class="elder-content-text">{{ detailContent }}</p>
              </div>
            </template>
          </div>
        </div>
      </div>
    </Teleport>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { getBlob } from "../../api";
import { useTester } from "../../composables/useTester";
import {
  apiGetAssetUrl,
  apiGetDocumentChunks,
  apiGetStoryDetail,
} from "../../apiContract";

const route = useRoute();
const tester = useTester();

const story = ref(null);
const busy = ref(false);
const errorMessage = ref("");
const assetPreviewMap = ref({});
const imagePreview = ref({
  open: false,
  url: "",
  title: "",
  assetId: "",
});

// Detail modal state
const detailModalOpen = ref(false);
const detailItem = ref(null);
const detailType = ref("asset");
const detailPreviewUrl = ref("");
const detailLoading = ref(false);
const detailContent = ref("");
const detailModalRef = ref(null);
const audioPreviewRef = ref(null);
const audioPlaying = ref(false);

const detailTitle = computed(() => {
  if (!detailItem.value) return "Memory Detail";
  const id = detailItem.value?.asset_id || detailItem.value?.document_id || "";
  return detailType.value === "asset" ? `Asset: ${id}` : `Document: ${id}`;
});

const isDetailImage = computed(() => {
  const mime = String(detailItem.value?.mime || "").toLowerCase();
  if (mime.startsWith("image/")) return true;
  if (detailType.value === "asset" && detailItem.value?.asset_id) {
    const entry = getAssetPreviewEntry(detailItem.value.asset_id);
    const ct = String(entry?.contentType || "").toLowerCase();
    if (ct.startsWith("image/")) return true;
    const url = entry?.objectUrl || "";
    if (/\.(png|jpe?g|webp|gif|bmp|svg)(\?|#|$)/i.test(url)) return true;
  }
  return false;
});

const isDetailAudio = computed(() => {
  const mime = String(detailItem.value?.mime || "").toLowerCase();
  if (mime.startsWith("audio/")) return true;
  if (detailType.value === "asset" && detailItem.value?.asset_id) {
    const entry = getAssetPreviewEntry(detailItem.value.asset_id);
    const ct = String(entry?.contentType || "").toLowerCase();
    if (ct.startsWith("audio/")) return true;
    const url = entry?.objectUrl || "";
    if (/\.(mp3|wav|ogg|m4a|aac|flac|wma)(\?|#|$)/i.test(url)) return true;
  }
  return false;
});

const activeSpaceId = computed(() => tester.spaceId?.value || "");
const cfg = computed(() => ({
  ...(tester.cfg?.value || {}),
  spaceId: activeSpaceId.value,
}));

const storyId = computed(() => String(route.params?.id || "").trim());

const storyDescription = computed(() => normalizeText(story.value?.description));

const mainStoryText = computed(() => {
  const candidates = [
    story.value?.content,
    story.value?.body,
    story.value?.text,
    story.value?.story_text,
    story.value?.storyText,
    story.value?.narrative,
    story.value?.transcript,
  ];

  const bodyText = candidates
      .map((value) => normalizeText(value))
      .find((value) => !!value);

  return bodyText || storyDescription.value || "";
});

const showHeaderDescription = computed(() => {
  const desc = storyDescription.value;
  if (!desc) return false;
  return desc !== mainStoryText.value;
});

const storyDateLabel = computed(() => {
  const raw =
      story.value?.updated_at ||
      story.value?.updatedAt ||
      story.value?.created_at ||
      story.value?.createdAt ||
      story.value?.date ||
      "";

  return formatStoryDate(raw) || "No date";
});

const linkedAssets = computed(() => {
  const arr = Array.isArray(story.value?.assets) ? story.value.assets : [];
  return arr
      .map((item) => ({
        asset_id: String(item?.asset_id || item?.id || "").trim(),
        position: Number(item?.position || 0),
        note: String(item?.note || item?.title || item?.name || "").trim(),
      }))
      .filter((item) => !!item.asset_id)
      .sort((a, b) => a.position - b.position);
});

const linkedDocuments = computed(() => {
  const arr = Array.isArray(story.value?.documents) ? story.value.documents : [];
  return arr
      .map((item) => ({
        document_id: String(item?.document_id || item?.id || "").trim(),
        position: Number(item?.position || 0),
        note: String(item?.note || item?.title || item?.filename || item?.name || "").trim(),
      }))
      .filter((item) => !!item.document_id)
      .sort((a, b) => a.position - b.position);
});

function normalizeText(value) {
  if (value === null || value === undefined) return "";
  if (typeof value === "string") return value.trim();
  if (typeof value === "number") return String(value);
  return "";
}

function formatStoryDate(value) {
  const raw = String(value || "").trim();
  if (!raw) return "";

  const date = new Date(raw);
  if (Number.isNaN(date.getTime())) return raw;

  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

/* ── Asset preview helpers ── */

function setAssetPreview(assetId, patch) {
  assetPreviewMap.value = {
    ...assetPreviewMap.value,
    [assetId]: { ...(assetPreviewMap.value[assetId] || {}), ...patch },
  };
}

function revokePreviewEntry(entry) {
  if (!entry) return;
  if (entry.objectUrl && !entry.external && String(entry.objectUrl).startsWith("blob:")) {
    try {
      URL.revokeObjectURL(entry.objectUrl);
    } catch {
      /* ignore */
    }
  }
}

function clearAllPreviews() {
  for (const entry of Object.values(assetPreviewMap.value || {})) {
    revokePreviewEntry(entry);
  }
  assetPreviewMap.value = {};
}

function getAssetPreviewEntry(assetId) {
  return assetPreviewMap.value?.[assetId] || {};
}

function getAssetPreviewUrl(assetId) {
  return getAssetPreviewEntry(assetId)?.objectUrl || "";
}

function isAssetPreviewImage(assetId) {
  const entry = getAssetPreviewEntry(assetId);
  const knownMime = entry?.contentType || "";
  const url = entry?.objectUrl || "";
  if (String(knownMime).startsWith("image/")) return true;
  return /\.(png|jpe?g|webp|gif|bmp|svg)(\?|#|$)/i.test(url);
}

function isAssetPreviewAudio(assetId) {
  const entry = getAssetPreviewEntry(assetId);
  const knownMime = entry?.contentType || "";
  if (String(knownMime).startsWith("audio/")) return true;
  const url = entry?.objectUrl || "";
  return /\.(mp3|wav|ogg|m4a|aac|flac|wma)(\?|#|$)/i.test(url);
}

function canPreviewAsset(assetId) {
  return !!getAssetPreviewUrl(assetId) && isAssetPreviewImage(assetId);
}

function openAsset(item) {
  if (canPreviewAsset(item?.asset_id)) {
    openImagePreview(item);
    return;
  }

  openDetailModal("asset", item);
}

function openImagePreview(item) {
  const assetId = String(item?.asset_id || "").trim();
  if (!canPreviewAsset(assetId)) return;

  imagePreview.value = {
    open: true,
    url: getAssetPreviewUrl(assetId),
    title: String(item?.note || "Family photo").trim(),
    assetId,
  };

  if (typeof document !== "undefined") {
    document.body.classList.add("image-preview-open");
  }
}

function closeImagePreview() {
  imagePreview.value = {
    open: false,
    url: "",
    title: "",
    assetId: "",
  };

  if (typeof document !== "undefined") {
    document.body.classList.remove("image-preview-open");
  }
}

async function toggleAudioPreview() {
  const audio = audioPreviewRef.value;
  if (!audio) return;

  if (audio.paused) {
    try {
      await audio.play();
      audioPlaying.value = true;
    } catch {
      audioPlaying.value = false;
    }
    return;
  }

  audio.pause();
  audioPlaying.value = false;
}

function escapeDetailModal(e) {
  if (e.key === "Escape" && imagePreview.value.open) {
    closeImagePreview();
    return;
  }

  if (e.key === "Escape" && detailModalOpen.value) {
    closeDetailModal();
  }
}

async function openDetailModal(type, item) {
  if (!item) return;

  detailType.value = type;
  detailItem.value = item;
  detailPreviewUrl.value = "";
  detailContent.value = "";
  audioPlaying.value = false;
  detailLoading.value = true;
  detailModalOpen.value = true;

  const id = type === "asset" ? item.asset_id : item.document_id;
  if (!id) {
    detailLoading.value = false;
    return;
  }

  try {
    if (type === "asset") {
      const entry = getAssetPreviewEntry(id);
      const mime = String(entry?.contentType || "").toLowerCase();
      if (mime.startsWith("image/") || mime.startsWith("audio/") || mime.startsWith("video/")) {
        const signed = await apiGetAssetUrl(cfg.value, id, { expires_s: 3600 });
        const rawUrl = String(signed?.url || "").trim();
        if (rawUrl && /^https?:\/\//i.test(rawUrl)) {
          detailPreviewUrl.value = rawUrl;
        } else if (rawUrl) {
          const normalized =
            typeof tester.normalizePathForClient === "function"
              ? tester.normalizePathForClient(rawUrl)
              : rawUrl;
          const blobRes = await getBlob(cfg.value, normalized);
          detailPreviewUrl.value = blobRes.objectUrl || "";
        }
      }
      detailContent.value = item.note || "";
    } else {
      try {
        const resp = await apiGetDocumentChunks(cfg.value, id);
        const chunks = resp?.chunks || [];
        detailContent.value = chunks
          .sort((a, b) => (a.chunk_index || 0) - (b.chunk_index || 0))
          .map((c) => c.text || "")
          .join("\n\n");
      } catch {
        detailContent.value = "";
      }
    }
  } catch {
    // preview failed, modal still shows metadata
  } finally {
    detailLoading.value = false;
  }

}

function closeDetailModal() {
  if (audioPreviewRef.value) {
    audioPreviewRef.value.pause();
  }

  detailModalOpen.value = false;
  detailItem.value = null;
  detailPreviewUrl.value = "";
  detailContent.value = "";
  audioPlaying.value = false;
}

async function ensureAssetPreview(assetId) {
  const id = String(assetId || "").trim();
  if (!id) return;

  const existing = assetPreviewMap.value[id];
  if (existing?.objectUrl || existing?.loading) return;

  setAssetPreview(id, { loading: true, error: "" });

  try {
    const signed = await apiGetAssetUrl(cfg.value, id, { expires_s: 3600 });
    const rawUrl = String(signed?.url || "").trim();
    if (!rawUrl) throw new Error("Preview URL unavailable.");

    if (/^https?:\/\//i.test(rawUrl)) {
      const urlMime = /\.(mp3|wav|ogg|m4a|aac|flac|wma)(\?|#|$)/i.test(rawUrl) ? "audio/"
        : /\.(png|jpe?g|webp|gif|bmp|svg)(\?|#|$)/i.test(rawUrl) ? "image/"
        : "";
      setAssetPreview(id, {
        objectUrl: rawUrl,
        external: true,
        loading: false,
        error: "",
        contentType: urlMime,
      });
      return;
    }

    const normalized =
        typeof tester.normalizePathForClient === "function"
            ? tester.normalizePathForClient(rawUrl)
            : rawUrl;

    const blobRes = await getBlob(cfg.value, normalized);
    setAssetPreview(id, {
      objectUrl: blobRes.objectUrl,
      external: false,
      loading: false,
      error: "",
      contentType: blobRes.contentType || "",
    });
  } catch (err) {
    setAssetPreview(id, {
      objectUrl: "",
      external: true,
      loading: false,
      error: err?.message || "Preview unavailable.",
      contentType: "",
    });
  }
}

async function preloadAssetPreviews(assetIds) {
  const uniqueIds = [
    ...new Set(
        (assetIds || [])
            .map((x) => String(x || "").trim())
            .filter(Boolean)
    ),
  ];

  await Promise.all(uniqueIds.map((id) => ensureAssetPreview(id)));
}

/* ── Data loading ── */

async function loadStory() {
  if (!storyId.value || !activeSpaceId.value) return;

  busy.value = true;
  errorMessage.value = "";
  closeImagePreview();
  closeDetailModal();
  clearAllPreviews();

  try {
    const resp = await apiGetStoryDetail(cfg.value, storyId.value);
    story.value = resp;

    void preloadAssetPreviews(
        (Array.isArray(resp?.assets) ? resp.assets : []).map(
            (item) => item?.asset_id || item?.id || ""
        )
    );
  } catch (err) {
    const raw = err?.message || "Failed to load the story.";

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

/* ── Lifecycle ── */

watch(
    () => activeSpaceId.value,
    (next, prev) => {
      if (!next || next === prev) return;
      loadStory();
    }
);

watch(
    () => linkedAssets.value.map((item) => item.asset_id).join("|"),
    () => {
      void preloadAssetPreviews(linkedAssets.value.map((item) => item.asset_id));
    }
);

onMounted(() => {
  loadStory();
  document.addEventListener("keydown", escapeDetailModal);
});

onBeforeUnmount(() => {
  closeImagePreview();
  closeDetailModal();
  clearAllPreviews();
  document.removeEventListener("keydown", escapeDetailModal);
});
</script>

<style scoped>
.elder-story-detail-page {
  display: flex;
  flex-direction: column;
  gap: 22px;
  width: 100%;
  color: #18322c;
}

/* ── Back button ── */

.back-btn {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  align-self: flex-start;
  padding: 15px 22px;
  border: 1px solid rgba(31, 109, 86, 0.16);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.78);
  color: #1f6d56;
  box-shadow: 0 10px 26px rgba(24, 50, 44, 0.08);
  font-size: 19px;
  font-weight: 800;
  cursor: pointer;
  transition:
      transform 0.16s ease,
      background 0.16s ease,
      box-shadow 0.16s ease;
}

.back-btn:hover {
  transform: translateY(-1px);
  background: #ffffff;
  box-shadow: 0 14px 34px rgba(24, 50, 44, 0.12);
}

.back-btn:active {
  transform: translateY(0);
}

/* ── Status ── */

.status-banner {
  display: flex;
  flex-direction: column;
  gap: 6px;
  border-radius: 22px;
  padding: 18px 22px;
  font-size: 18px;
  line-height: 1.6;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.status-banner.error {
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #991b1b;
}

/* ── Loading ── */

.loading-card {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 18px;
  min-height: 180px;
  padding: 28px;
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 30px;
  background:
      radial-gradient(circle at top left, rgba(223, 241, 234, 0.8), transparent 42%),
      rgba(255, 255, 255, 0.86);
  box-shadow: 0 18px 44px rgba(20, 42, 35, 0.08);
}

.loading-title {
  margin: 0 0 4px;
  font-size: 22px;
  font-weight: 850;
  color: #18322c;
}

.loading-text {
  margin: 0;
  font-size: 17px;
  color: #5d776f;
}

.loading-spinner,
.mini-spinner {
  border-radius: 50%;
  border-style: solid;
  animation: spin 0.8s linear infinite;
}

.loading-spinner {
  width: 34px;
  height: 34px;
  border-width: 4px;
  border-color: rgba(47, 143, 113, 0.18);
  border-top-color: #2f8f71;
}

.mini-spinner {
  width: 24px;
  height: 24px;
  border-width: 3px;
  border-color: rgba(47, 143, 113, 0.18);
  border-top-color: #2f8f71;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

/* ── Main display ── */

.story-display {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.story-hero {
  display: flex;
  justify-content: space-between;
  gap: 26px;
  padding: 32px;
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 34px;
  background:
      radial-gradient(circle at 8% 0%, rgba(242, 181, 112, 0.18), transparent 34%),
      radial-gradient(circle at 100% 20%, rgba(113, 183, 158, 0.22), transparent 34%),
      linear-gradient(135deg, rgba(255, 255, 255, 0.96), rgba(248, 253, 250, 0.92));
  box-shadow: 0 18px 46px rgba(20, 42, 35, 0.1);
  overflow: hidden;
}

.story-hero-text {
  min-width: 0;
  flex: 1;
}

.section-kicker {
  margin: 0 0 10px;
  color: #2f8f71;
  font-size: 15px;
  font-weight: 900;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.story-title {
  margin: 0;
  max-width: 920px;
  color: #18322c;
  font-size: clamp(32px, 5vw, 48px);
  line-height: 1.08;
  font-weight: 900;
  letter-spacing: -0.04em;
  overflow-wrap: anywhere;
}

.story-desc {
  max-width: 880px;
  margin: 18px 0 0;
  color: #4e6d64;
  font-size: 21px;
  line-height: 1.75;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.story-meta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 22px;
}

.meta-chip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border: 1px solid rgba(47, 143, 113, 0.14);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.72);
  color: #315e52;
  font-size: 15px;
  font-weight: 800;
  box-shadow: 0 8px 22px rgba(24, 50, 44, 0.06);
}

.hero-icon {
  display: grid;
  place-items: center;
  flex: 0 0 auto;
  width: 96px;
  height: 96px;
  border-radius: 30px;
  background: rgba(223, 241, 234, 0.72);
  color: #1f6d56;
  box-shadow: inset 0 0 0 1px rgba(31, 109, 86, 0.12);
}

/* ── Sections ── */

.story-section {
  padding: 28px;
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 30px;
  background: rgba(255, 255, 255, 0.86);
  box-shadow: 0 16px 38px rgba(20, 42, 35, 0.08);
  backdrop-filter: blur(10px);
}

.section-title-row {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  margin-bottom: 20px;
}

.section-icon {
  display: grid;
  place-items: center;
  flex: 0 0 auto;
  width: 46px;
  height: 46px;
  border-radius: 16px;
  background: rgba(223, 241, 234, 0.72);
  color: #1f6d56;
}

.section-title-row h2 {
  margin: 0;
  color: #18322c;
  font-size: 25px;
  line-height: 1.2;
  font-weight: 900;
  letter-spacing: -0.02em;
}

.section-title-row p {
  margin: 5px 0 0;
  color: #667c75;
  font-size: 16px;
  line-height: 1.5;
}

/* ── Story text ── */

.story-text-section {
  padding: 30px;
}

.story-reading-card {
  padding: clamp(22px, 4vw, 36px);
  border-radius: 26px;
  background:
      linear-gradient(180deg, rgba(255, 253, 247, 0.98), rgba(255, 255, 255, 0.96));
  border: 1px solid rgba(184, 136, 67, 0.14);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.72);
}

.story-text {
  margin: 0;
  color: #243f39;
  font-size: clamp(21px, 2.3vw, 26px);
  line-height: 1.9;

  /*
    关键：保留用户输入或后端返回文本中的换行和空格。
    pre-wrap 会显示 \n 换行，同时正常自动换行。
  */
  white-space: pre-wrap;

  /*
    防止很长的英文、URL、ID 把卡片撑爆。
  */
  overflow-wrap: anywhere;
}

/* ── Asset grid ── */

.asset-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
  gap: 18px;
}

.asset-card {
  overflow: hidden;
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 24px;
  background: rgba(248, 253, 250, 0.96);
  box-shadow: 0 12px 28px rgba(20, 42, 35, 0.07);
  transition:
      transform 0.16s ease,
      box-shadow 0.16s ease;
}

.asset-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 18px 38px rgba(20, 42, 35, 0.11);
}

.asset-preview {
  position: relative;
  width: 100%;
  aspect-ratio: 4 / 3;
  overflow: hidden;
  background: rgba(24, 50, 44, 0.05);
}

.asset-preview img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  transition: transform 0.18s ease;
}

.asset-placeholder {
  width: 100%;
  height: 100%;
  display: grid;
  place-items: center;
  align-content: center;
  gap: 10px;
  color: #55746c;
  background:
      radial-gradient(circle at center, rgba(223, 241, 234, 0.85), rgba(223, 241, 234, 0.28));
  font-size: 15px;
  font-weight: 800;
}

.asset-info {
  padding: 15px 16px 17px;
}

.asset-name {
  margin: 0;
  color: #18322c;
  font-size: 17px;
  line-height: 1.45;
  font-weight: 850;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.asset-id {
  margin: 7px 0 0;
  color: #738982;
  font-size: 13px;
  line-height: 1.4;
  overflow-wrap: anywhere;
}

/* ── Document list ── */

.doc-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 14px;
}

.doc-item {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: 18px;
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 22px;
  background: rgba(248, 253, 250, 0.96);
  box-shadow: 0 10px 24px rgba(20, 42, 35, 0.06);
}

.doc-icon {
  display: grid;
  place-items: center;
  flex: 0 0 auto;
  width: 48px;
  height: 48px;
  border-radius: 16px;
  background: rgba(223, 241, 234, 0.72);
  color: #1f6d56;
}

.doc-content {
  min-width: 0;
}

.doc-title {
  margin: 0;
  color: #18322c;
  font-size: 18px;
  line-height: 1.45;
  font-weight: 850;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.doc-subtitle {
  margin: 7px 0 0;
  color: #738982;
  font-size: 14px;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

/* ── Empty state ── */

.empty-content {
  display: grid;
  place-items: center;
  text-align: center;
  padding: 48px 28px;
}

.empty-icon {
  display: grid;
  place-items: center;
  width: 86px;
  height: 86px;
  margin-bottom: 16px;
  border-radius: 28px;
  background: rgba(223, 241, 234, 0.72);
  color: #1f6d56;
}

.empty-content h2 {
  margin: 0;
  color: #18322c;
  font-size: 26px;
  font-weight: 900;
}

.empty-content p {
  margin: 8px 0 0;
  color: #667c75;
  font-size: 18px;
  line-height: 1.6;
}

/* ── Responsive ── */

@media (max-width: 760px) {
  .story-hero {
    flex-direction: column;
    padding: 24px;
  }

  .hero-icon {
    width: 78px;
    height: 78px;
    border-radius: 24px;
  }

  .story-section {
    padding: 22px;
    border-radius: 26px;
  }

  .section-title-row {
    gap: 12px;
  }

  .asset-grid,
  .doc-list {
    grid-template-columns: 1fr;
  }
}
/* ── Clickable image preview ── */

.asset-card.is-clickable {
  cursor: pointer;
}

.asset-card.is-clickable .asset-preview::after {
  content: "";
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, transparent 45%, rgba(15, 35, 30, 0.42));
  opacity: 0;
  transition: opacity 0.18s ease;
  pointer-events: none;
}

.asset-card.is-clickable:hover .asset-preview::after,
.asset-card.is-clickable:focus-visible .asset-preview::after {
  opacity: 1;
}

.asset-card.is-clickable:hover .asset-preview img,
.asset-card.is-clickable:focus-visible .asset-preview img {
  transform: scale(1.035);
}

.asset-card.is-clickable:focus-visible {
  outline: 4px solid rgba(47, 143, 113, 0.35);
  outline-offset: 4px;
}

.preview-mask {
  position: absolute;
  left: 14px;
  right: 14px;
  bottom: 14px;
  z-index: 2;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 11px 14px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.92);
  color: #1f6d56;
  font-size: 15px;
  font-weight: 900;
  box-shadow: 0 10px 24px rgba(15, 35, 30, 0.16);
  opacity: 0;
  transform: translateY(8px);
  transition: opacity 0.18s ease, transform 0.18s ease;
  pointer-events: none;
}

.asset-card.is-clickable:hover .preview-mask,
.asset-card.is-clickable:focus-visible .preview-mask {
  opacity: 1;
  transform: translateY(0);
}

.audio-placeholder {
  background: radial-gradient(circle at center, rgba(242, 181, 112, 0.18), rgba(223, 241, 234, 0.28));
  color: #8b6914;
}

/* ── Large image preview modal ── */

:global(body.image-preview-open) {
  overflow: hidden;
}

.image-preview-backdrop {
  position: fixed;
  inset: 0;
  z-index: 10000;
  display: grid;
  place-items: center;
  padding: 28px;
  background: rgba(12, 25, 22, 0.76);
  backdrop-filter: blur(8px);
}

.image-preview-panel {
  position: relative;
  width: min(1100px, 96vw);
  max-height: 92vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-radius: 34px;
  background: #ffffff;
  box-shadow: 0 28px 90px rgba(0, 0, 0, 0.36);
}

.image-preview-close {
  position: absolute;
  top: 18px;
  right: 18px;
  z-index: 3;
  display: grid;
  place-items: center;
  width: 58px;
  height: 58px;
  border: none;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.94);
  color: #18322c;
  box-shadow: 0 12px 30px rgba(0, 0, 0, 0.2);
  cursor: pointer;
  transition:
      transform 0.16s ease,
      background 0.16s ease;
}

.image-preview-close:hover {
  transform: scale(1.04);
  background: #ffffff;
}

.image-preview-image-wrap {
  display: grid;
  place-items: center;
  min-height: 280px;
  max-height: calc(92vh - 112px);
  background:
      radial-gradient(circle at center, rgba(223, 241, 234, 0.28), transparent 58%),
      #10231f;
}

.image-preview-image {
  display: block;
  max-width: 100%;
  max-height: calc(92vh - 112px);
  object-fit: contain;
}

.image-preview-caption {
  padding: 20px 28px 24px;
  background: #ffffff;
}

.image-preview-title {
  margin: 0;
  color: #18322c;
  font-size: 22px;
  line-height: 1.45;
  font-weight: 900;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.image-preview-id {
  margin: 6px 0 0;
  color: #738982;
  font-size: 14px;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

@media (max-width: 760px) {
  .image-preview-backdrop {
    padding: 14px;
  }

  .image-preview-panel {
    width: 100%;
    max-height: 94vh;
    border-radius: 24px;
  }

  .image-preview-close {
    top: 12px;
    right: 12px;
    width: 52px;
    height: 52px;
  }

  .image-preview-image-wrap,
  .image-preview-image {
    max-height: calc(94vh - 110px);
  }

  .image-preview-caption {
    padding: 18px 20px 22px;
  }
}
</style>

<style>
/* Elder Detail Modal — Minimal, large, matching the Elder green palette */

.elder-modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: 9999;
  display: grid;
  place-items: center;
  padding: 24px;
  background: rgba(15, 35, 30, 0.64);
  backdrop-filter: blur(6px);
}

.elder-modal-card {
  position: relative;
  width: min(720px, 100%);
  max-height: 90vh;
  overflow-y: auto;
  border-radius: 34px;
  background: #ffffff;
  box-shadow:
    0 28px 70px rgba(20, 42, 35, 0.18),
    0 0 0 1px rgba(47, 143, 113, 0.08);
  scrollbar-width: thin;
  scrollbar-color: rgba(47, 143, 113, 0.28) #f1f5f9;
}

.elder-modal-close {
  position: absolute;
  top: 22px;
  right: 22px;
  z-index: 2;
  width: 64px;
  height: 64px;
  border: 2px solid rgba(47, 143, 113, 0.14);
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.92);
  color: #1f6d56;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background 0.16s, border-color 0.16s, transform 0.12s;
}

.elder-modal-close:hover {
  background: #f0faf6;
  border-color: rgba(47, 143, 113, 0.32);
  transform: scale(1.06);
}

.elder-modal-close:active {
  transform: scale(0.96);
}

.elder-modal-body {
  padding: 44px 44px 40px;
}

.elder-modal-id {
  margin: 0 0 28px;
  font-size: 17px;
  font-weight: 700;
  color: #557b6e;
  padding-right: 64px;
  word-break: break-all;
}

.elder-modal-loading {
  text-align: center;
  padding: 48px 0;
  font-size: 22px;
  color: #738982;
}

/* ── Image preview ── */

.elder-preview {
  border-radius: 24px;
  overflow: hidden;
  background:
    radial-gradient(circle at center, rgba(223, 241, 234, 0.28), transparent 58%),
    #f8fafc;
  border: 2px solid rgba(47, 143, 113, 0.1);
  display: flex;
  align-items: center;
  justify-content: center;
}

.elder-preview-img {
  width: 100%;
  max-height: 520px;
  object-fit: contain;
  display: block;
}

/* ── Audio ── */

.elder-audio-area {
  display: grid;
  justify-items: center;
  gap: 26px;
  padding: clamp(34px, 6vw, 58px) clamp(22px, 5vw, 44px);
  background:
    radial-gradient(circle at 50% 18%, rgba(223, 241, 234, 0.95), transparent 46%),
    linear-gradient(180deg, #f7fcfa, #eef8f4);
  border: 2px solid rgba(47, 143, 113, 0.14);
  border-radius: 30px;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.78);
}

.elder-audio-play-button {
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  width: clamp(170px, 34vw, 230px);
  height: clamp(170px, 34vw, 230px);
  border: 6px solid rgba(255, 255, 255, 0.96);
  border-radius: 50%;
  background: linear-gradient(180deg, #2f8f71, #1f6d56);
  color: #ffffff;
  box-shadow:
    0 22px 46px rgba(31, 109, 86, 0.28),
    0 0 0 12px rgba(47, 143, 113, 0.12);
  cursor: pointer;
  transition:
    transform 0.16s ease,
    box-shadow 0.16s ease,
    background 0.16s ease;
}

.elder-audio-play-button:hover,
.elder-audio-play-button:focus-visible {
  transform: translateY(-2px) scale(1.02);
  background: linear-gradient(180deg, #36a17f, #1f6d56);
  box-shadow:
    0 28px 54px rgba(31, 109, 86, 0.34),
    0 0 0 14px rgba(47, 143, 113, 0.16);
}

.elder-audio-play-button:focus-visible {
  outline: 5px solid rgba(242, 181, 112, 0.55);
  outline-offset: 8px;
}

.elder-audio-play-button:active {
  transform: scale(0.98);
}

.elder-audio-play-button span {
  font-size: clamp(28px, 5vw, 38px);
  line-height: 1;
  font-weight: 900;
}

.elder-preview-audio {
  width: min(100%, 560px);
  min-height: 72px;
  border-radius: 999px;
  color-scheme: light;
}

/* ── Document content ── */

.elder-content {
  margin-top: 0;
}

.elder-content-text {
  margin: 0;
  padding: 28px;
  background:
    linear-gradient(180deg, rgba(255, 253, 247, 0.98), rgba(255, 255, 255, 0.96));
  border: 2px solid rgba(47, 143, 113, 0.1);
  border-radius: 22px;
  font-size: 22px;
  line-height: 1.9;
  color: #243f39;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 440px;
  overflow-y: auto;
}

/* ── Responsive ── */

@media (max-width: 640px) {
  .elder-modal-backdrop {
    padding: 0;
    align-items: flex-end;
  }

  .elder-modal-card {
    width: 100%;
    max-height: 92vh;
    border-radius: 28px 28px 0 0;
  }

  .elder-modal-body {
    padding: 36px 28px 32px;
  }

  .elder-modal-id {
    font-size: 15px;
    padding-right: 0;
  }

  .elder-modal-close {
    top: 18px;
    right: 18px;
    width: 56px;
    height: 56px;
  }

  .elder-content-text {
    font-size: 20px;
    padding: 22px;
    max-height: 360px;
  }

  .elder-audio-area {
    gap: 22px;
    padding: 34px 18px 28px;
    border-radius: 26px;
  }

  .elder-audio-play-button {
    width: min(68vw, 190px);
    height: min(68vw, 190px);
  }

  .elder-audio-play-button span {
    font-size: 30px;
  }
}
</style>
