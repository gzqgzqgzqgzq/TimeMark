<template>
  <section class="elder-search-page" :class="{ 'search-active': hasResultsLayout }">
    <!-- Search card -->
    <div class="search-card">
      <div class="search-header">
        <h2>Search Memories</h2>
        <p>Ask a question about your memories, family, events, or places.</p>
      </div>

      <div class="search-form">
        <textarea
            v-model="searchText"
            class="search-textarea"
            rows="3"
            placeholder="Type your question here..."
            :disabled="isStreaming"
            @keydown.enter.exact.prevent="handleSearch"
        />

        <div class="search-actions">
          <button
              class="primary-btn"
              type="button"
              :class="{ stop: isStreaming }"
              :disabled="primaryDisabled"
              @click="handlePrimaryAction"
          >
            {{ isStreaming ? "Stop" : "Search" }}
          </button>

          <button
              class="secondary-btn"
              type="button"
              :disabled="isStreaming || (!searchText && !hasAudioInput)"
              @click="clearAllInputs"
          >
            Clear
          </button>
        </div>

        <!-- Audio recording -->
        <button
            v-if="capabilities.asr && !isRecording && !hasAudioInput"
            class="audio-record-btn"
            type="button"
            :disabled="isStreaming"
            @click="handleRecordClick"
        >
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 1a3 3 0 00-3 3v8a3 3 0 006 0V4a3 3 0 00-3-3z"/><path d="M19 10v2a7 7 0 01-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/><line x1="8" y1="23" x2="16" y2="23"/></svg>
          <span>{{ recordButtonText }}</span>
        </button>

        <input
            ref="audioInputEl"
            class="audio-capture-input"
            type="file"
            accept="audio/wav,.wav"
            capture="microphone"
            :disabled="isStreaming"
            @change="handleAudioSelected"
        />

        <button
            v-if="isRecording"
            class="audio-record-btn recording"
            type="button"
            @click="stopRecording"
        >
          <span class="recording-dot"></span>
          <span>Recording... Click to stop</span>
        </button>

        <div v-if="hasAudioInput && !isRecording" class="audio-ready-row">
          <span class="audio-ready-text">Voice recorded: {{ audioFileName }}</span>
          <button
              class="remove-audio-btn"
              type="button"
              :disabled="isStreaming"
              @click="removeAudio"
          >
            Remove audio
          </button>
        </div>

        <!-- Read aloud toggle -->
        <label v-if="capabilities.tts" class="read-aloud-toggle">
          <input v-model="voiceWithTts" type="checkbox" :disabled="isStreaming" />
          <span class="toggle-label">Read answer aloud</span>
        </label>

        <p v-if="capabilities.excerpts" class="hint-text">
          Type a word you remember to find a matching note or photo.
        </p>

        <p v-if="liveStatusText" class="live-status">{{ liveStatusText }}</p>
      </div>
    </div>

    <div v-if="hasResultsLayout" class="results-layout">
      <div class="results-main">
        <!-- Reasoning panel -->
        <div
            v-if="showThinkingPanel"
            class="thinking-card"
            role="button"
            tabindex="0"
            @click="thinkingExpanded = !thinkingExpanded"
            @keydown.enter.prevent="thinkingExpanded = !thinkingExpanded"
            @keydown.space.prevent="thinkingExpanded = !thinkingExpanded"
        >
          <div class="thinking-top">
            <div class="thinking-title-row">
              <span v-if="isStreaming" class="live-dot" aria-hidden="true" />
              <div>
                <strong>{{ isStreaming ? "Thinking in progress" : "Thinking process" }}</strong>
                <span v-if="!thinkingExpanded" class="thinking-summary">{{ reasoningSummary }}</span>
              </div>
            </div>
            <span class="thinking-toggle">{{ thinkingExpanded ? "Collapse" : "Expand" }}</span>
          </div>

          <div v-if="thinkingExpanded" class="thinking-body">
            <p v-if="thinkingText">{{ thinkingText }}</p>
            <p v-else class="thinking-placeholder">Waiting for reasoning to appear...</p>
          </div>
        </div>

        <!-- Error -->
        <div v-if="displayError" class="status-card error">{{ displayError }}</div>

        <!-- Answer -->
        <div v-if="displayAnswer" class="answer-card">
          <h3>Answer</h3>
          <p class="answer-text">
            <template v-for="(part, idx) in formattedAnswerParts" :key="idx">
              <span v-if="part.type === 'text'">{{ part.text }}</span>
              <span v-else-if="part.type === 'citation'" class="answer-citation" :title="`Source ${part.sourceIndex}`">[{{ part.sourceIndex }}]</span>
              <span v-else-if="part.type === 'imageCitation'" class="answer-citation image-citation" :title="`Picture ${part.imageIndex}`">[Picture {{ part.imageIndex }}]</span>
            </template>
          </p>
        </div>

        <!-- Streaming placeholder -->
        <div v-if="isStreaming && !hasAnswer && !displayError" class="streaming-card">
          <div class="streaming-spinner"></div>
          <span>Searching memories...</span>
        </div>

        <!-- Empty state -->
        <div v-if="!isStreaming && !hasAnswer && !displayError && hasSearched" class="empty-card">
          No results found. Try a different question.
        </div>
      </div>

      <aside class="results-side" aria-label="Related assets and evidence">
        <!-- Read aloud audio generated for the latest answer -->
        <div v-if="hasAudioOutput" class="audio-card evidence-card">
          <div class="audio-card-top">
            <h3>Read Aloud Audio</h3>
            <div class="audio-btns">
              <button class="mini-btn" type="button" :disabled="!hasTtsSegments" @click="handlePlayAll">
                {{ ttsAutoPlaying ? "Playing..." : "Play all" }}
              </button>
              <button class="mini-btn ghost" type="button" :disabled="!hasTtsSegments && !ttsAutoPlaying" @click="handleStopAudio">
                Stop
              </button>
            </div>
          </div>

          <span class="audio-status">{{ audioStatusText }}</span>

          <audio v-if="lastAudioUrl" ref="ttsAudioEl" controls :src="lastAudioUrl" />

          <div v-if="hasTtsSegments" class="segment-toggle-row">
            <button
                class="segment-toggle-btn"
                type="button"
                @click="readAloudSegmentsExpanded = !readAloudSegmentsExpanded"
            >
              {{ readAloudSegmentsExpanded ? "Hide segments" : `Show segments (${ttsSegmentCount})` }}
            </button>
          </div>

          <div v-if="hasTtsSegments && readAloudSegmentsExpanded" class="segment-list">
            <button
                v-for="seg in sortedTtsSegments"
                :key="seg.index"
                class="segment-btn"
                type="button"
                @click="handlePlaySegment(seg.index)"
            >
              Segment {{ Number(seg.index) + 1 }}
            </button>
          </div>
        </div>

        <!-- Sources -->
        <div class="sources-card evidence-card">
          <h3>Related Documents ({{ displaySources.length }})</h3>
          <div v-if="displaySources.length" class="source-list">
            <article
                v-for="source in displaySources"
                :key="source.key"
                class="source-item is-clickable"
                role="button"
                tabindex="0"
                @click="openDetailModal('document', source)"
                @keydown.enter.prevent="openDetailModal('document', source)"
                @keydown.space.prevent="openDetailModal('document', source)"
            >
              <div class="source-head">
                <span class="source-idx">Source {{ source.index }}</span>
                <span class="source-metrics">
                  <span>Chunks: {{ source.chunkCount }}</span>
                  <span>Score: {{ source.scoreTotalText || "—" }}</span>
                </span>
              </div>
              <strong class="source-title">{{ source.title }}</strong>
              <p
                  v-if="source.hasPreview"
                  class="source-preview collapsed"
              >{{ source.previewText }}</p>
              <button
                  class="source-toggle-btn"
                  type="button"
                  @click.stop="openDetailModal('document', source)"
              >
                View full document
              </button>
            </article>
          </div>
          <div v-else class="side-empty-card">
            {{ isStreaming ? "Looking for related documents..." : "No related documents returned." }}
          </div>
        </div>

        <!-- Related audio assets -->
        <div class="related-audio-card evidence-card">
          <h3>Related Audio ({{ displayAudioAssets.length }})</h3>
          <div v-if="displayAudioAssets.length" class="related-audio-list">
            <article
                v-for="audio in displayAudioAssets"
                :key="audio.key"
                class="related-audio-item is-clickable"
                role="button"
                tabindex="0"
                @click="openDetailModal('asset', audio)"
                @keydown.enter.prevent="openDetailModal('asset', audio)"
                @keydown.space.prevent="openDetailModal('asset', audio)"
            >
              <div class="related-audio-icon" aria-hidden="true">
                <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M9 18V5l12-2v13" />
                  <circle cx="6" cy="18" r="3" />
                  <circle cx="18" cy="16" r="3" />
                </svg>
              </div>
              <div class="related-audio-info">
                <strong>{{ audio.title }}</strong>
                <span>{{ audio.caption || audio.mime || "Audio evidence" }}</span>
              </div>
              <span class="related-audio-play">Play</span>
            </article>
          </div>
          <div v-else class="side-empty-card">
            <template v-if="audioAssetsLoading">Looking for related audio assets...</template>
            <template v-else-if="audioAssetsError">{{ audioAssetsError }}</template>
            <template v-else>No related audio assets returned.</template>
          </div>
        </div>

        <!-- Related images -->
        <div class="images-card evidence-card">
          <h3>Related Images ({{ displayImageSources.length }})</h3>
          <div v-if="displayImageSources.length" class="image-masonry">
            <div
                v-for="(column, columnIndex) in displayImageColumns"
                :key="`image-column-${columnIndex}`"
                class="image-column"
            >
              <article
                  v-for="image in column"
                  :key="image.key"
                  class="image-item is-clickable"
                  :title="image.assetId || ''"
                  role="button"
                  tabindex="0"
                  @click="openImageEvidence(image)"
                  @keydown.enter.prevent="openImageEvidence(image)"
                  @keydown.space.prevent="openImageEvidence(image)"
              >
                <div class="image-frame">
                  <img
                      v-if="imagePreviews[image.assetId]?.objectUrl"
                      :src="imagePreviews[image.assetId].objectUrl"
                      :alt="image.title"
                  />
                  <div v-else class="image-placeholder">
                    <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="#cbd5e1" stroke-width="1.5"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="M21 15l-5-5L5 21"/></svg>
                  </div>
                  <div class="image-open-mask">
                    <span>View</span>
                  </div>
                </div>
                <p class="image-caption"><strong>{{ image.label }}</strong><br />{{ image.caption || image.item.mime || "Image evidence" }}</p>
              </article>
            </div>
          </div>
          <div v-else class="side-empty-card">
            {{ isStreaming ? "Looking for related images..." : "No related images returned." }}
          </div>
        </div>
      </aside>
    </div>

    <transition name="fade">
      <div
          v-if="audioNoticeOpen"
          class="notice-modal-backdrop"
          role="dialog"
          aria-modal="true"
          @click.self="closeAudioNotice"
      >
        <div class="notice-modal-card">
          <div>
            <h3>{{ audioNoticeTitle }}</h3>
            <p>{{ audioNoticeMessage }}</p>
          </div>
          <button class="notice-modal-close" type="button" @click="closeAudioNotice">
            Close
          </button>
        </div>
      </div>
    </transition>

    <!-- Detail modal: reused visual behavior from elder story detail page -->
    <Teleport to="body">
      <div
          v-if="detailModalOpen"
          ref="detailModalRef"
          class="elder-modal-backdrop"
          tabindex="0"
          @click.self="closeDetailModal"
          @keydown.esc="closeDetailModal"
      >
        <div class="elder-modal-card" role="dialog" aria-modal="true" :aria-label="detailTitle">
          <button class="elder-modal-close" type="button" @click="closeDetailModal" aria-label="Close">
            <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>

          <div class="elder-modal-body">
            <p class="elder-modal-type">{{ detailTypeLabel }}</p>
            <h3 class="elder-modal-title">{{ detailTitle }}</h3>
            <p class="elder-modal-id">{{ detailDisplayId || "—" }}</p>

            <div v-if="detailLoading" class="elder-modal-loading">Loading…</div>

            <template v-else>
              <div v-if="detailType === 'asset' && detailPreviewUrl && isDetailImage" class="elder-preview">
                <img :src="detailPreviewUrl" class="elder-preview-img" :alt="detailTitle" />
              </div>

              <div v-else-if="detailType === 'asset' && detailPreviewUrl && isDetailAudio" class="elder-audio-area">
                <button
                    class="elder-audio-play-button"
                    type="button"
                    :aria-label="detailAudioPlaying ? 'Pause audio' : 'Play audio'"
                    @click="toggleDetailAudio"
                >
                  <svg
                      v-if="detailAudioPlaying"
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
                  <span>{{ detailAudioPlaying ? "Pause" : "Play" }}</span>
                </button>

                <audio
                    ref="detailAudioEl"
                    controls
                    :src="detailPreviewUrl"
                    class="elder-preview-audio"
                    @play="detailAudioPlaying = true"
                    @pause="detailAudioPlaying = false"
                    @ended="detailAudioPlaying = false"
                />
              </div>

              <div v-else-if="detailType === 'document' && detailContent" class="elder-content">
                <p class="elder-content-text">{{ detailContent }}</p>
              </div>

              <div v-else class="elder-content elder-content-empty">
                <p class="elder-content-text">No preview content is available for this item.</p>
              </div>
            </template>
          </div>
        </div>
      </div>
    </Teleport>
  </section>
</template>

<script setup>
import { useCapabilities } from "../../composables/useCapabilities";
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { getBlob } from "../../api";
import { useTester } from "../../composables/useTester";
import { canUseWavInlineRecorder, isWavAudioFile, startWavRecorder } from "../../utils/wavRecorder.js";
import {
  addIdVariantsToMap,
  buildImageCitationIndexMap,
  buildImageEvidenceItems,
  formatAnswerPartsWithEvidence,
} from "../../utils/evidenceDisplay.js";
import {
  apiGetAssetUrl,
  apiGetDocumentChunks,
  apiListAudioAssets,
} from "../../apiContract";

const tester = useTester();
const capabilities = useCapabilities(tester);

const activeSpaceId = computed(() => tester.spaceId?.value || "");
const cfg = computed(() => ({
  ...(tester.cfg?.value || {}),
  spaceId: activeSpaceId.value,
}));

const searchText = ref("");
const submittedQuery = ref("");
const audioInputEl = ref(null);
const ttsAudioEl = ref(null);
const hasSearched = ref(false);
const thinkingExpanded = ref(false);
const readAloudSegmentsExpanded = ref(false);
const expandedSourceKeys = ref(new Set());
const isRecording = ref(false);
const wavRecorder = ref(null);
const audioChunks = ref([]);
const audioNoticeOpen = ref(false);
const audioNoticeTitle = ref("");
const audioNoticeMessage = ref("");
const matchedAudioAssets = ref([]);
const audioAssetsLoading = ref(false);
const audioAssetsError = ref("");
const loadedAudioDocumentKey = ref("");

const detailModalOpen = ref(false);
const detailItem = ref(null);
const detailType = ref("asset");
const detailPreviewUrl = ref("");
const detailPreviewOwnedObjectUrl = ref("");
const detailLoading = ref(false);
const detailContent = ref("");
const detailModalRef = ref(null);
const detailAudioEl = ref(null);
const detailAudioPlaying = ref(false);

const {
  imagePreviews,
  globalError,

  voiceFile,
  voiceText,
  voiceTopK,
  voiceIncludeReasoning,
  voiceWithTts,
  voiceUseVlm,

  streamStatus,
  streamText,
  streamReasoning,
  streamMeta,
  streaming,
  streamDone,
  streamError,

  startVoiceStream,
  stopStream,

  lastAudioUrl,
  hasTtsSegments,
  ttsSegments,
  ttsSegmentCount,
  isTtsReady,
  ttsAutoPlaying,
  ttsAutoError,
  registerTtsAudioElement,
  startTtsAutoPlay,
  stopTtsAutoPlay,
  playTtsSegment,
} = tester;


watch(
    ttsAudioEl,
    (el) => {
      registerTtsAudioElement?.(el || null);
    },
    { immediate: true }
);

const trimmedQuery = computed(() => String(searchText.value || "").trim());
const isStreaming = computed(() => Boolean(streaming?.value));
const isDone = computed(() => Boolean(streamDone?.value));
const hasAudioInput = computed(() => Boolean(voiceFile?.value));
const audioFileName = computed(() => String(voiceFile?.value?.name || "").trim());
const canUseInlineRecorder = computed(() => canUseWavInlineRecorder());
const recordButtonText = computed(() => (canUseInlineRecorder.value ? "Record voice" : "Upload audio"));
const hasAudioOutput = computed(() => Boolean(lastAudioUrl?.value || hasTtsSegments?.value));

const displayAnswer = computed(() => String(streamText?.value || "").trim());
const hasAnswer = computed(() => Boolean(displayAnswer.value));

const displayMeta = computed(() => {
  const meta = streamMeta?.value;
  return meta && typeof meta === "object" ? meta : {};
});

const rawReasoning = computed(() => String(streamReasoning?.value || "").trim());

const reasoningLineCount = computed(() => {
  const text = rawReasoning.value;
  if (!text) return 0;
  return text.split("\n").map((x) => x.trim()).filter(Boolean).length;
});

const reasoningSummary = computed(() => {
  const count = reasoningLineCount.value;
  if (!count) return "Starting...";
  if (count === 1) return "1 step";
  return `${count} steps`;
});

const showThinkingPanel = computed(() => {
  return Boolean(isStreaming.value || rawReasoning.value);
});

const thinkingText = computed(() => rawReasoning.value);

const liveStatusText = computed(() => {
  if (displayError.value) return displayError.value;
  const statuses = Array.isArray(streamStatus?.value) ? streamStatus.value : [];
  const last = statuses[statuses.length - 1];
  if (last) return formatStatusItem(last);
  if (isStreaming.value) return "Searching through text, image, and voice pathways...";
  if (isDone.value && hasAnswer.value) return "Search complete.";
  return "";
});

const displayChunks = computed(() => {
  return Array.isArray(displayMeta.value?.chunks) ? displayMeta.value.chunks : [];
});

const displayImages = computed(() => {
  return Array.isArray(displayMeta.value?.images) ? displayMeta.value.images : [];
});

const displayImageSources = computed(() => buildImageEvidenceItems(displayImages.value));

const displayImageColumns = computed(() => {
  const columns = [[], []];
  displayImageSources.value.forEach((image, idx) => {
    columns[idx % 2].push(image);
  });
  return columns;
});

const displaySources = computed(() => buildGroupedTextSources(displayChunks.value));

const relatedDocumentIdKey = computed(() => {
  const ids = new Set();
  for (const source of displaySources.value) {
    const chunks = Array.isArray(source.rawChunks) && source.rawChunks.length
        ? source.rawChunks
        : [source.rawChunk].filter(Boolean);

    for (const value of [source.documentId, source.documentIdCanon]) {
      for (const variant of buildIdVariants(value)) ids.add(variant);
    }

    for (const chunk of chunks) {
      for (const value of [
        chunk?.document_id,
        chunk?.documentId,
        chunk?.document_id_canon,
        chunk?.documentIdCanon,
        chunk?.metadata?.document_id,
        chunk?.metadata?.document_id_canon,
      ]) {
        for (const variant of buildIdVariants(value)) ids.add(variant);
      }
    }
  }
  return Array.from(ids).filter(Boolean).sort().join("|");
});

const displayAudioAssets = computed(() => {
  const merged = [];
  const seen = new Set();

  for (const item of [
    ...extractAudioAssetsFromMeta(displayMeta.value),
    ...matchedAudioAssets.value,
  ]) {
    const normalized = normalizeAudioAssetItem(item, merged.length);
    if (!normalized.asset_id) continue;
    const key = normalized.asset_id_canon || normalized.asset_id || normalized.key;
    if (seen.has(key)) continue;
    seen.add(key);
    merged.push({ ...normalized, index: merged.length + 1 });
  }

  return merged;
});

const detailDisplayId = computed(() => {
  if (!detailItem.value) return "";
  if (detailType.value === "document") return getDocumentIdFromDetailItem(detailItem.value);
  return getAssetIdFromDetailItem(detailItem.value);
});

const detailTypeLabel = computed(() => {
  if (detailType.value === "document") return "Related document";
  if (isDetailAudio.value) return "Related audio";
  if (isDetailImage.value) return "Related image";
  return "Related asset";
});

const detailTitle = computed(() => {
  const item = detailItem.value || {};
  if (detailType.value === "document") {
    return String(item.title || item.document_title || item.note || "Related Document").trim();
  }
  return String(item.title || item.caption || item.note || item.label || "Related Asset").trim();
});

const isDetailImage = computed(() => {
  if (detailType.value !== "asset") return false;
  const item = detailItem.value || {};
  const mime = String(item.mime || item.contentType || "").toLowerCase();
  if (mime.startsWith("image/")) return true;
  const url = String(detailPreviewUrl.value || item.url || "");
  return /\.(png|jpe?g|webp|gif|bmp|svg)(\?|#|$)/i.test(url);
});

const isDetailAudio = computed(() => {
  if (detailType.value !== "asset") return false;
  const item = detailItem.value || {};
  const mime = String(item.mime || item.contentType || "").toLowerCase();
  if (mime.startsWith("audio/")) return true;
  const url = String(detailPreviewUrl.value || item.url || "");
  return /\.(mp3|wav|ogg|m4a|aac|flac|wma|webm)(\?|#|$)/i.test(url);
});

const citationIndexMap = computed(() => {
  const map = new Map();
  for (const source of displaySources.value) {
    const chunks = Array.isArray(source.rawChunks) && source.rawChunks.length
        ? source.rawChunks
        : [source.rawChunk].filter(Boolean);

    for (const chunk of chunks) {
      addChunkCitationTargetsToMap(map, chunk, source.index);
    }

    addIdVariantsToMap(map, source.documentId, source.index);
    addIdVariantsToMap(map, source.documentIdCanon, source.index);
  }
  return map;
});

const imageCitationIndexMap = computed(() => buildImageCitationIndexMap(displayImageSources.value));

const formattedAnswerParts = computed(() => {
  return formatAnswerPartsWithEvidence(
      displayAnswer.value || "",
      citationIndexMap.value,
      imageCitationIndexMap.value
  );
});

const displayError = computed(() => {
  return String(streamError?.value || globalError?.value || "").trim();
});

const hasResultsLayout = computed(() => {
  return Boolean(
      hasSearched.value ||
      isStreaming.value ||
      hasAnswer.value ||
      displaySources.value.length ||
      displayImageSources.value.length ||
      displayAudioAssets.value.length ||
      hasAudioOutput.value ||
      displayError.value
  );
});

const primaryDisabled = computed(() => {
  if (isStreaming.value) return false;
  return !(trimmedQuery.value || hasAudioInput.value);
});

const sortedTtsSegments = computed(() => {
  const arr = Array.isArray(ttsSegments?.value) ? ttsSegments.value : [];
  return arr.slice().sort((a, b) => Number(a?.index) - Number(b?.index));
});

const audioStatusText = computed(() => {
  if (ttsAutoError?.value) return ttsAutoError.value;
  if (ttsAutoPlaying?.value) return "Playing audio...";
  if (isTtsReady?.value) {
    return hasTtsSegments?.value
        ? `Audio ready · ${ttsSegmentCount.value} segment${ttsSegmentCount.value > 1 ? "s" : ""}`
        : "Audio ready.";
  }
  if (hasTtsSegments?.value) {
    return `${ttsSegmentCount.value} audio segment${ttsSegmentCount.value > 1 ? "s" : ""} ready.`;
  }
  if (isStreaming.value && voiceWithTts?.value) return "Preparing read-aloud audio...";
  if (voiceWithTts?.value) return "Read-aloud will appear after answer generation.";
  return "Read-aloud is off.";
});

watch(
    [relatedDocumentIdKey, activeSpaceId],
    () => {
      void refreshRelatedAudioAssets();
    },
    { immediate: true }
);

/* ── Actions ── */

function syncVoiceQuery() {
  const q = trimmedQuery.value;
  voiceText.value = q;
  submittedQuery.value = q || (hasAudioInput.value ? "Voice input question" : "");

  if (voiceTopK?.value === undefined || voiceTopK?.value === null || Number(voiceTopK.value) < 1) {
    voiceTopK.value = 5;
  }
  voiceWithTts.value = voiceWithTts.value ?? true;
  // Always keep enhanced mode on
  if (!capabilities.tts) voiceWithTts.value = false;
  voiceUseVlm.value = capabilities.vlm;
  voiceIncludeReasoning.value = !capabilities.excerpts;

  return q;
}

async function handleSearch() {
  if (isStreaming.value) return;
  const q = syncVoiceQuery();
  if (!q && !hasAudioInput.value) return;

  hasSearched.value = true;
  thinkingExpanded.value = false;
  readAloudSegmentsExpanded.value = false;
  expandedSourceKeys.value = new Set();
  await startVoiceStream();
}

function handlePrimaryAction() {
  if (isStreaming.value) {
    stopStream?.();
    return;
  }
  handleSearch();
}

function showAudioNotice(title, message) {
  audioNoticeTitle.value = title || "Audio input";
  audioNoticeMessage.value = message || "Please choose a WAV audio file.";
  audioNoticeOpen.value = true;
}

function closeAudioNotice() {
  audioNoticeOpen.value = false;
}

function openAudioCapturePicker() {
  const input = audioInputEl.value;
  if (!input) return;
  input.value = "";
  input.click();
}

function handleRecordClick() {
  if (isStreaming.value) return;

  if (!canUseInlineRecorder.value) {
    openAudioCapturePicker();
    return;
  }

  startRecording();
}

function handleAudioSelected(event) {
  const file = event?.target?.files?.[0] || null;

  if (file && !isWavAudioFile(file)) {
    voiceFile.value = null;
    showAudioNotice("Unsupported audio format", "Please choose a WAV file only. Other audio formats are blocked on the frontend to avoid upload errors.");
    if (event?.target) event.target.value = "";
    return;
  }

  if (file) {
    voiceFile.value = file;
  }

  if (event?.target) {
    event.target.value = "";
  }
}

async function startRecording() {
  if (isStreaming.value) return;

  if (!canUseInlineRecorder.value) {
    openAudioCapturePicker();
    return;
  }

  try {
    audioChunks.value = [];
    wavRecorder.value = await startWavRecorder();
    isRecording.value = true;
  } catch (err) {
    console.error("Microphone access denied:", err);
    openAudioCapturePicker();
  }
}

async function stopRecording() {
  const recorder = wavRecorder.value;
  wavRecorder.value = null;
  isRecording.value = false;

  if (!recorder) return;

  try {
    const file = await recorder.stop();
    if (file) {
      voiceFile.value = file;
    }
  } catch (err) {
    console.error("Failed to create WAV recording:", err);
    showAudioNotice("Recording failed", "The browser could not save the recording as WAV. Please upload a WAV audio file instead.");
  }
}

function removeAudio() {
  voiceFile.value = null;
  audioChunks.value = [];
  closeAudioNotice();
}

function clearAllInputs() {
  searchText.value = "";
  submittedQuery.value = "";
  hasSearched.value = false;
  thinkingExpanded.value = false;
  readAloudSegmentsExpanded.value = false;
  expandedSourceKeys.value = new Set();
  removeAudio();
}

function handlePlayAll() {
  startTtsAutoPlay?.(0);
}

function handleStopAudio() {
  stopTtsAutoPlay?.(false);
}

function handlePlaySegment(index) {
  playTtsSegment?.(index);
}

function isSourceExpanded(key) {
  return expandedSourceKeys.value.has(String(key || ""));
}

function toggleSource(key) {
  const normalizedKey = String(key || "");
  if (!normalizedKey) return;

  const next = new Set(expandedSourceKeys.value);
  if (next.has(normalizedKey)) {
    next.delete(normalizedKey);
  } else {
    next.add(normalizedKey);
  }
  expandedSourceKeys.value = next;
}

async function refreshRelatedAudioAssets() {
  const key = relatedDocumentIdKey.value;
  const scopedKey = `${activeSpaceId.value || ""}::${key}`;

  if (!activeSpaceId.value || !key) {
    matchedAudioAssets.value = [];
    audioAssetsError.value = "";
    loadedAudioDocumentKey.value = "";
    return;
  }

  if (loadedAudioDocumentKey.value === scopedKey) return;

  audioAssetsLoading.value = true;
  audioAssetsError.value = "";

  try {
    const resp = await apiListAudioAssets(cfg.value);
    const items = Array.isArray(resp?.items) ? resp.items : [];
    const docSet = new Set(key.split("|").filter(Boolean));
    matchedAudioAssets.value = items.filter((item) => audioAssetMatchesDocuments(item, docSet));
    loadedAudioDocumentKey.value = scopedKey;
  } catch (err) {
    matchedAudioAssets.value = [];
    audioAssetsError.value = err?.message || "Unable to load related audio assets.";
    loadedAudioDocumentKey.value = "";
  } finally {
    audioAssetsLoading.value = false;
  }
}

function openImageEvidence(image) {
  const item = image?.item || {};
  openDetailModal("asset", {
    ...item,
    asset_id: image?.assetId || item.asset_id || item.assetId || "",
    asset_id_canon: item.asset_id_canon || item.canonical_id || item.canonicalId || "",
    title: image?.label || image?.title || "Related image",
    caption: image?.caption || item.caption || "",
    mime: item.mime || "image/*",
    url: item.url || "",
    label: image?.label || "Related image",
  });
}

async function openDetailModal(type, item) {
  if (!item) return;

  resetDetailPreview();
  detailType.value = type;
  detailItem.value = item;
  detailContent.value = "";
  detailAudioPlaying.value = false;
  detailLoading.value = true;
  detailModalOpen.value = true;

  await nextTick();
  detailModalRef.value?.focus?.();

  try {
    if (type === "asset") {
      await loadAssetDetail(item);
    } else {
      await loadDocumentDetail(item);
    }
  } catch (err) {
    detailContent.value = err?.message || "Preview unavailable.";
  } finally {
    detailLoading.value = false;
  }
}

async function loadAssetDetail(item) {
  const assetId = getAssetIdFromDetailItem(item);
  const fallbackText = String(item?.caption || item?.note || item?.title || "").trim();
  detailContent.value = fallbackText;

  if (assetId) {
    const cached = imagePreviews?.value?.[assetId] || null;
    if (cached?.objectUrl && (isLikelyImage(item, cached.objectUrl) || isLikelyAudio(item, cached.objectUrl))) {
      detailPreviewUrl.value = cached.objectUrl;
      return;
    }
  }

  const directUrl = String(item?.url || item?.audio_url || item?.asset_url || "").trim();
  if (directUrl && /^https?:\/\//i.test(directUrl)) {
    detailPreviewUrl.value = directUrl;
    return;
  }

  let rawUrl = directUrl;
  if (assetId) {
    try {
      const signed = await apiGetAssetUrl(cfg.value, assetId, { expires_s: 3600 });
      rawUrl = String(signed?.url || rawUrl || "").trim();
    } catch {
      // English: Fall back to any URL that was already returned in the search/audio payload.
    }
  }

  if (!rawUrl) return;

  if (/^https?:\/\//i.test(rawUrl)) {
    detailPreviewUrl.value = rawUrl;
    return;
  }

  const normalized =
      typeof tester.normalizePathForClient === "function"
          ? tester.normalizePathForClient(rawUrl)
          : rawUrl;
  const blobRes = await getBlob(cfg.value, normalized);
  detailPreviewUrl.value = blobRes.objectUrl || "";
  detailPreviewOwnedObjectUrl.value = blobRes.objectUrl || "";
}

async function loadDocumentDetail(item) {
  const documentId = getDocumentIdFromDetailItem(item);
  const fallback = String(item?.previewText || item?.text || item?.snippet || item?.content || "").trim();

  if (!documentId) {
    detailContent.value = fallback;
    return;
  }

  try {
    const resp = await apiGetDocumentChunks(cfg.value, documentId);
    const chunks = Array.isArray(resp?.chunks) ? resp.chunks : [];
    const text = chunks
        .slice()
        .sort((a, b) => Number(a?.chunk_index || 0) - Number(b?.chunk_index || 0))
        .map((chunk) => String(chunk?.text || chunk?.content || chunk?.snippet || "").trim())
        .filter(Boolean)
        .join("\n\n");
    detailContent.value = text || fallback;
  } catch {
    detailContent.value = fallback;
  }
}

function resetDetailPreview() {
  if (detailAudioEl.value) {
    try {
      detailAudioEl.value.pause();
    } catch {
      // ignore
    }
  }

  if (detailPreviewOwnedObjectUrl.value && detailPreviewOwnedObjectUrl.value.startsWith("blob:")) {
    try {
      URL.revokeObjectURL(detailPreviewOwnedObjectUrl.value);
    } catch {
      // ignore
    }
  }

  detailPreviewOwnedObjectUrl.value = "";
  detailPreviewUrl.value = "";
  detailAudioPlaying.value = false;
}

function closeDetailModal() {
  resetDetailPreview();
  detailModalOpen.value = false;
  detailItem.value = null;
  detailContent.value = "";
  detailLoading.value = false;
}

async function toggleDetailAudio() {
  const audio = detailAudioEl.value;
  if (!audio) return;

  if (audio.paused) {
    try {
      await audio.play();
      detailAudioPlaying.value = true;
    } catch {
      detailAudioPlaying.value = false;
    }
    return;
  }

  audio.pause();
  detailAudioPlaying.value = false;
}

function handleGlobalEscape(event) {
  if (event.key === "Escape" && detailModalOpen.value) {
    closeDetailModal();
  }
}

onMounted(() => {
  document.addEventListener("keydown", handleGlobalEscape);
});

onBeforeUnmount(() => {
  closeDetailModal();
  document.removeEventListener("keydown", handleGlobalEscape);
});

/* ── Helpers ── */

function formatScore(v) {
  const n = Number(v);
  return Number.isFinite(n) ? n.toFixed(3) : String(v ?? "");
}

function formatStatusItem(item) {
  if (!item || typeof item !== "object") return "";
  const stage = String(item.stage || "").toLowerCase();
  if (item.recognized) return `Recognized question: ${item.recognized}`;
  if (stage === "tts_segment") return `Audio segment #${item.index ?? "?"} ready.`;
  if (stage === "final") return "Final answer ready.";
  if (stage === "done") return "Search complete.";
  if (stage === "cancelled") return "Search stopped.";
  if (stage === "eos") return "Stream closed.";
  if (item.message) return String(item.message);
  if (item.stage) return String(item.stage);
  return JSON.stringify(item);
}

function hasChunkPreview(chunk) {
  const text = chunk?.snippet || chunk?.text || chunk?.content || chunk?.excerpt || chunk?.passage || "";
  return typeof text === "string" && text.trim().length > 0;
}

function getChunkPreview(chunk) {
  const text = chunk?.snippet || chunk?.text || chunk?.content || chunk?.excerpt || chunk?.passage || "";
  return typeof text === "string" && text.trim() ? text.trim() : "";
}

function buildGroupedTextSources(chunks) {
  const groups = [];
  const byGroupKey = new Map();

  (Array.isArray(chunks) ? chunks : []).forEach((chunk, idx) => {
    const groupKey = getChunkDocumentGroupKey(chunk, idx);
    let source = byGroupKey.get(groupKey);
    const score = getChunkScore(chunk);

    if (!source) {
      source = {
        key: groupKey,
        index: groups.length + 1,
        title: getSourceTitle(chunk, idx),
        previewText: getChunkPreview(chunk),
        hasPreview: hasChunkPreview(chunk),
        chunkId: chunk?.chunk_id || chunk?.id || "",
        chunkIdRaw: chunk?.chunk_id_raw || "",
        chunkIdCanon: chunk?.chunk_id_canon || "",
        documentId: getChunkDocumentId(chunk),
        documentIdCanon: getChunkDocumentIdCanon(chunk),
        metadata: chunk?.metadata && typeof chunk.metadata === "object" ? chunk.metadata : {},
        rawChunk: chunk,
        rawChunks: [],
        chunkCount: 0,
        score,
        scoreText: score === null ? "" : formatScore(score),
        scoreTotal: null,
        scoreTotalText: "",
      };
      byGroupKey.set(groupKey, source);
      groups.push(source);
    }

    source.rawChunks.push(chunk);
    source.chunkCount = source.rawChunks.length;

    if (score !== null) {
      source.scoreTotal = source.scoreTotal === null ? score : source.scoreTotal + score;
      source.scoreTotalText = formatScore(source.scoreTotal);
    }

    const previewText = getChunkPreview(chunk);
    if (!source.previewText && previewText) {
      source.previewText = previewText;
      source.hasPreview = true;
    }

    if (score !== null && (source.score === null || score > source.score)) {
      source.score = score;
      source.scoreText = formatScore(score);
    }

    if (!source.documentId) source.documentId = getChunkDocumentId(chunk);
    if (!source.documentIdCanon) source.documentIdCanon = getChunkDocumentIdCanon(chunk);
  });

  return groups;
}

function getChunkDocumentGroupKey(chunk, idx) {
  const candidates = [
    chunk?.document_id_canon,
    chunk?.documentIdCanon,
    chunk?.document_id,
    chunk?.documentId,
    chunk?.metadata?.document_id_canon,
    chunk?.metadata?.document_id,
    chunk?.metadata?.source_document_id,
    chunk?.source_document_id,
    chunk?.doc_id,
  ];

  for (const value of candidates) {
    const key = normalizeEvidenceIdForGrouping(value);
    if (key) return `doc:${key}`;
  }

  const chunkKey = normalizeEvidenceIdForGrouping(chunk?.chunk_id_canon || chunk?.chunk_id || chunk?.id);
  return chunkKey ? `chunk:${chunkKey}` : `row:${idx}`;
}

function normalizeEvidenceIdForGrouping(value) {
  const raw = String(value || "").trim();
  if (!raw) return "";
  if (raw.includes("::")) {
    return raw.split("::").pop()?.trim() || raw;
  }
  return raw;
}

function getChunkDocumentId(chunk) {
  return String(
      chunk?.document_id ||
      chunk?.documentId ||
      chunk?.metadata?.document_id ||
      chunk?.source_document_id ||
      chunk?.doc_id ||
      ""
  ).trim();
}

function getChunkDocumentIdCanon(chunk) {
  return String(
      chunk?.document_id_canon ||
      chunk?.documentIdCanon ||
      chunk?.metadata?.document_id_canon ||
      ""
  ).trim();
}

function addChunkCitationTargetsToMap(map, chunk, index) {
  addIdVariantsToMap(map, chunk?.chunk_id, index);
  addIdVariantsToMap(map, chunk?.id, index);
  addIdVariantsToMap(map, chunk?.chunk_id_raw, index);
  addIdVariantsToMap(map, chunk?.chunk_id_canon, index);
  addIdVariantsToMap(map, chunk?.document_id, index);
  addIdVariantsToMap(map, chunk?.documentId, index);
  addIdVariantsToMap(map, chunk?.document_id_canon, index);
  addIdVariantsToMap(map, chunk?.documentIdCanon, index);
  addIdVariantsToMap(map, chunk?.metadata?.document_id, index);
  addIdVariantsToMap(map, chunk?.metadata?.document_id_canon, index);
}

function getSourceTitle(chunk, idx) {
  const title = chunk?.document_title || chunk?.title || chunk?.file_name || chunk?.filename || chunk?.name || "";
  if (typeof title === "string" && title.trim()) return title.trim();
  if (chunk?.document_id) return `Retrieved source from ${chunk.document_id}`;
  return `Retrieved source ${idx + 1}`;
}

function getChunkScore(chunk) {
  const score = Number(chunk?.score);
  return Number.isFinite(score) ? score : null;
}

function buildIdVariants(value) {
  const raw = String(value || "").trim();
  if (!raw) return [];

  const set = new Set([raw]);
  if (raw.includes("::")) {
    const tail = raw.split("::").pop()?.trim();
    if (tail) set.add(tail);
  } else if (activeSpaceId.value) {
    set.add(`${activeSpaceId.value}::${raw}`);
  }
  return Array.from(set).filter(Boolean);
}

function isPlainObject(value) {
  return Boolean(value && typeof value === "object" && !Array.isArray(value));
}

function asArray(value) {
  if (Array.isArray(value)) return value;
  if (value && typeof value === "object") return [value];
  return [];
}

function looksLikeAudioItem(item) {
  if (!isPlainObject(item)) return false;
  const mime = String(item.mime || item.content_type || item.contentType || "").toLowerCase();
  if (mime.startsWith("audio/")) return true;
  const id = String(item.asset_id || item.assetId || item.id || "");
  const url = String(item.url || item.audio_url || item.asset_url || item.path || "");
  return /\.(mp3|wav|ogg|m4a|aac|flac|wma|webm)(\?|#|$)/i.test(id) ||
      /\.(mp3|wav|ogg|m4a|aac|flac|wma|webm)(\?|#|$)/i.test(url);
}

function extractAudioAssetsFromMeta(meta) {
  if (!isPlainObject(meta)) return [];
  const candidates = [];
  const keys = ["audio_assets", "related_audio_assets", "audios", "audio", "assets"];

  for (const key of keys) {
    for (const item of asArray(meta[key])) {
      if (looksLikeAudioItem(item)) candidates.push(item);
    }
  }

  if (isPlainObject(meta.retrieval)) {
    for (const key of keys) {
      for (const item of asArray(meta.retrieval[key])) {
        if (looksLikeAudioItem(item)) candidates.push(item);
      }
    }
  }

  return candidates;
}

function normalizeAudioAssetItem(item, idx = 0) {
  const assetId = String(item?.asset_id || item?.assetId || item?.id || "").trim();
  const assetIdCanon = String(item?.asset_id_canon || item?.canonical_id || item?.canonicalId || "").trim();
  const documentId = String(item?.document_id || item?.documentId || item?.linked_document_id || "").trim();
  const mime = String(item?.mime || item?.content_type || item?.contentType || "audio/*").trim();
  const caption = String(item?.caption || item?.note || item?.description || "").trim();
  const path = String(item?.path || "").trim();
  const title = String(
      item?.title ||
      item?.name ||
      item?.filename ||
      filenameFromPath(path) ||
      (assetId ? `Audio ${idx + 1}` : "Related audio")
  ).trim();

  return {
    ...item,
    key: assetIdCanon || assetId || `audio-${idx}`,
    asset_id: assetId,
    asset_id_canon: assetIdCanon,
    document_id: documentId,
    mime,
    caption,
    title,
    url: String(item?.url || item?.audio_url || item?.asset_url || "").trim(),
  };
}

function filenameFromPath(path) {
  const raw = String(path || "").trim();
  if (!raw) return "";
  const clean = raw.split(/[?#]/)[0] || raw;
  return clean.split(/[\/]/).pop() || "";
}

function audioAssetMatchesDocuments(item, docSet) {
  const ids = [
    item?.document_id,
    item?.documentId,
    item?.document_id_canon,
    item?.linked_document_id,
    item?.metadata?.linked_document_id,
  ];

  for (const id of ids) {
    for (const variant of buildIdVariants(id)) {
      if (docSet.has(variant)) return true;
    }
  }
  return false;
}

function getAssetIdFromDetailItem(item) {
  return String(item?.asset_id || item?.assetId || item?.id || item?.asset_id_raw || "").trim();
}

function getDocumentIdFromDetailItem(item) {
  return String(
      item?.documentId ||
      item?.document_id ||
      item?.documentIdCanon ||
      item?.document_id_canon ||
      item?.rawChunk?.document_id ||
      item?.rawChunk?.document_id_canon ||
      ""
  ).trim();
}

function isLikelyImage(item, url = "") {
  const mime = String(item?.mime || item?.contentType || item?.content_type || "").toLowerCase();
  if (mime.startsWith("image/")) return true;
  return /\.(png|jpe?g|webp|gif|bmp|svg)(\?|#|$)/i.test(String(url || item?.url || ""));
}

function isLikelyAudio(item, url = "") {
  const mime = String(item?.mime || item?.contentType || item?.content_type || "").toLowerCase();
  if (mime.startsWith("audio/")) return true;
  return /\.(mp3|wav|ogg|m4a|aac|flac|wma|webm)(\?|#|$)/i.test(String(url || item?.url || ""));
}
</script>

<style scoped>
.elder-search-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

/* ── Search card ── */

.search-card {
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 28px;
  padding: 28px 24px;
  box-shadow: 0 14px 36px rgba(20, 42, 35, 0.08);
  backdrop-filter: blur(8px);
}

.search-header h2 {
  margin: 0 0 8px;
  font-size: 28px;
  font-weight: 800;
  color: #18322c;
  letter-spacing: -0.02em;
}

.search-header p {
  margin: 0;
  font-size: 17px;
  line-height: 1.7;
  color: #55746c;
}

.search-form {
  margin-top: 24px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.search-textarea {
  width: 100%;
  box-sizing: border-box;
  min-height: 90px;
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 18px;
  padding: 16px 18px;
  font-size: 18px;
  line-height: 1.6;
  resize: vertical;
  font-family: inherit;
  color: #18322c;
  background: rgba(223, 241, 234, 0.15);
  transition: border-color 0.15s, box-shadow 0.15s;
}

.search-textarea:focus {
  outline: none;
  border-color: #2f8f71;
  box-shadow: 0 0 0 4px rgba(47, 143, 113, 0.12);
  background: #fff;
}

.search-textarea:disabled {
  background: #f1f5f9;
  color: #55746c;
}

.search-actions {
  display: flex;
  gap: 12px;
}

/* ── Buttons ── */

.primary-btn,
.secondary-btn {
  min-height: 54px;
  padding: 0 28px;
  border-radius: 16px;
  font-size: 18px;
  font-weight: 700;
  cursor: pointer;
  border: none;
  transition: transform 0.15s, box-shadow 0.15s, background 0.15s;
}

.primary-btn {
  background: linear-gradient(135deg, #2f8f71, #4ea785);
  color: #ffffff;
  box-shadow: 0 4px 14px rgba(47, 143, 113, 0.23);
}

.primary-btn.stop {
  background: #dc2626;
  box-shadow: 0 4px 14px rgba(220, 38, 38, 0.2);
}

.primary-btn:hover:not(:disabled) {
  background: #1f6d56;
  transform: translateY(-1px);
}

.secondary-btn {
  background: rgba(223, 241, 234, 0.15);
  color: #55746c;
  border: 1px solid rgba(24, 50, 44, 0.08);
}

.secondary-btn:hover:not(:disabled) {
  background: #f1f5f9;
}

.primary-btn:disabled,
.secondary-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

/* ── Audio upload ── */

.audio-upload-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  min-height: 58px;
  padding: 0 20px;
  border-radius: 18px;
  background: rgba(223, 241, 234, 0.15);
  border: 2px dashed #cbd5e1;
  color: #55746c;
  font-size: 17px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s;
}

.audio-upload-btn:hover {
  background: #f1f5f9;
  border-color: #55746c;
}

.audio-upload-btn.active {
  background: #dff1ea;
  border-color: #2f8f71;
  color: #1f6d56;
}

.audio-upload-btn input {
  position: absolute;
  width: 0;
  height: 0;
  opacity: 0;
  pointer-events: none;
}

.audio-capture-input {
  position: fixed;
  left: -9999px;
  top: auto;
  width: 1px;
  height: 1px;
  opacity: 0;
}

.audio-record-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  min-height: 58px;
  padding: 0 20px;
  border-radius: 18px;
  background: rgba(223, 241, 234, 0.15);
  border: 2px dashed #cbd5e1;
  color: #55746c;
  font-size: 17px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s;
}

.audio-record-btn:hover:not(:disabled) {
  background: #f1f5f9;
  border-color: #55746c;
}

.audio-record-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.audio-record-btn.recording {
  background: #fef2f2;
  border-color: #dc2626;
  border-style: solid;
  color: #b91c1c;
}

.recording-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: #dc2626;
  animation: recordingPulse 1s infinite;
}

@keyframes recordingPulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}

.audio-ready-row {
  display: flex;
  align-items: center;
  gap: 12px;
}

.audio-ready-text {
  color: #18322c;
  font-weight: 600;
  font-size: 17px;
}

.remove-audio-btn {
  align-self: flex-start;
  min-height: 44px;
  padding: 0 18px;
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 12px;
  background: #fff;
  color: #55746c;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
}

.remove-audio-btn:hover:not(:disabled) {
  background: #fef2f2;
  color: #b91c1c;
  border-color: #fecaca;
}

/* ── Read aloud toggle ── */

.read-aloud-toggle {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 18px;
  border-radius: 16px;
  background: rgba(223, 241, 234, 0.15);
  border: 1px solid rgba(24, 50, 44, 0.08);
  cursor: pointer;
  font-size: 17px;
  font-weight: 600;
  color: #18322c;
}

.read-aloud-toggle input {
  width: 22px;
  height: 22px;
  accent-color: #2f8f71;
}

/* ── Hint / status ── */

.hint-text {
  margin: 0;
  font-size: 15px;
  color: #55746c;
  line-height: 1.5;
}

.live-status {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: #1f6d56;
}

/* ── Status card ── */

.status-card {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  border-radius: 18px;
  padding: 16px 20px;
  font-size: 17px;
  line-height: 1.6;
}

.status-card.error {
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #b91c1c;
}

/* ── Thinking / reasoning card ── */

.notice-modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: 80;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: rgba(15, 23, 42, 0.35);
}

.notice-modal-card {
  width: min(460px, 100%);
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 24px;
  border-radius: 28px;
  background: #ffffff;
  box-shadow: 0 24px 70px rgba(15, 23, 42, 0.22);
  color: #264139;
}

.notice-modal-card h3 {
  margin: 0 0 8px;
  font-size: 22px;
}

.notice-modal-card p {
  margin: 0;
  color: #64748b;
  font-size: 17px;
  line-height: 1.55;
}

.notice-modal-close {
  align-self: flex-end;
  border: none;
  border-radius: 999px;
  padding: 12px 22px;
  background: #1f6d56;
  color: #ffffff;
  font-size: 16px;
  font-weight: 700;
  cursor: pointer;
}

.notice-modal-close:hover {
  background: #185543;
}

.thinking-card {
  background: linear-gradient(180deg, #f8fbff 0%, #ffffff 100%);
  border: 1px solid #a7d7c5;
  border-radius: 20px;
  overflow: hidden;
  cursor: pointer;
  transition: box-shadow 0.18s, border-color 0.18s;
}

.thinking-card:hover {
  border-color: #a7d7c5;
  box-shadow: 0 8px 24px rgba(37, 99, 235, 0.08);
}

.thinking-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 18px 20px;
}

.thinking-title-row {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 18px;
  color: #18322c;
}

.live-dot {
  width: 10px;
  height: 10px;
  border-radius: 999px;
  background: linear-gradient(135deg, #2f8f71, #4ea785);
  animation: pulse 1.3s infinite;
  flex-shrink: 0;
}

@keyframes pulse {
  0% { box-shadow: 0 0 0 0 rgba(37, 99, 235, 0.45); }
  70% { box-shadow: 0 0 0 8px rgba(37, 99, 235, 0); }
  100% { box-shadow: 0 0 0 0 rgba(37, 99, 235, 0); }
}

.thinking-toggle {
  font-size: 16px;
  font-weight: 700;
  color: #1f6d56;
}

.thinking-body {
  max-height: 300px;
  overflow-y: auto;
  padding: 0 20px 20px;
  scroll-behavior: smooth;
}

.thinking-body p {
  margin: 0;
  font-size: 16px;
  color: #18322c;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
}

.thinking-placeholder {
  color: #94a3b8 !important;
}

/* ── Answer card ── */

.answer-card {
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 24px;
  padding: 24px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}

.answer-card h3 {
  margin: 0 0 14px;
  font-size: 22px;
  font-weight: 800;
  color: #18322c;
}

.answer-text {
  margin: 0;
  font-size: 18px;
  line-height: 1.8;
  color: #18322c;
  white-space: pre-wrap;
}

.answer-citation {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin: 0 3px;
  padding: 0 7px;
  min-width: 24px;
  height: 24px;
  border-radius: 999px;
  background: #dff1ea;
  color: #1f6d56;
  font-size: 14px;
  font-weight: 800;
  vertical-align: super;
  line-height: 1;
}

.answer-citation.image-citation {
  background: #e0f2fe;
  color: #0369a1;
  vertical-align: baseline;
}

/* ── Audio card ── */

.audio-card {
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 24px;
  padding: 24px;
}

.audio-card-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.audio-card-top h3 {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
  color: #18322c;
}

.audio-btns {
  display: flex;
  gap: 8px;
}

.mini-btn {
  min-height: 44px;
  padding: 0 16px;
  border: none;
  border-radius: 12px;
  background: linear-gradient(135deg, #2f8f71, #4ea785);
  color: white;
  font-size: 16px;
  font-weight: 700;
  cursor: pointer;
}

.mini-btn.ghost {
  background: rgba(223, 241, 234, 0.15);
  color: #55746c;
  border: 1px solid rgba(24, 50, 44, 0.08);
}

.mini-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.audio-status {
  display: block;
  margin-bottom: 10px;
  font-size: 16px;
  font-weight: 600;
  color: #55746c;
}

.audio-card audio {
  width: 100%;
  margin-top: 8px;
}

.segment-toggle-row {
  margin-top: 12px;
}

.segment-toggle-btn {
  width: 100%;
  min-height: 44px;
  padding: 0 16px;
  border: 1px solid #a7d7c5;
  border-radius: 14px;
  background: #ffffff;
  color: #1f6d56;
  font-size: 16px;
  font-weight: 800;
  cursor: pointer;
}

.segment-toggle-btn:hover {
  background: #dff1ea;
}

.segment-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.segment-btn {
  min-height: 44px;
  padding: 0 16px;
  border: 1px solid #cbd5e1;
  border-radius: 999px;
  background: rgba(223, 241, 234, 0.15);
  color: #18322c;
  font-size: 16px;
  font-weight: 700;
  cursor: pointer;
}

.segment-btn:hover {
  background: #dff1ea;
  border-color: #a7d7c5;
}

/* ── Sources card ── */

.sources-card {
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 24px;
  padding: 24px;
}

.sources-card h3 {
  margin: 0 0 16px;
  font-size: 20px;
  font-weight: 700;
  color: #18322c;
}

.source-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.source-item {
  padding: 16px;
  border-radius: 18px;
  background: rgba(223, 241, 234, 0.15);
  border: 1px solid rgba(24, 50, 44, 0.08);
  cursor: pointer;
  transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease, background 0.16s ease;
}

.source-item:hover,
.source-item:focus-visible {
  outline: none;
  background: #ffffff;
  border-color: #a7d7c5;
  box-shadow: 0 8px 22px rgba(20, 42, 35, 0.08);
  transform: translateY(-1px);
}

.source-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.source-idx {
  font-size: 14px;
  font-weight: 800;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: #1f6d56;
}

.source-metrics {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-size: 14px;
  font-weight: 700;
  color: #1f6d56;
  background: #dff1ea;
  padding: 4px 10px;
  border-radius: 999px;
  white-space: nowrap;
}

.source-title {
  display: block;
  font-size: 17px;
  color: #18322c;
  line-height: 1.5;
  word-break: break-word;
}

.source-preview {
  margin: 10px 0 0;
  font-size: 16px;
  color: #55746c;
  line-height: 1.65;
  white-space: pre-wrap;
}

/* ── Images card ── */

.images-card {
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 24px;
  padding: 24px;
}

.images-card h3 {
  margin: 0 0 16px;
  font-size: 20px;
  font-weight: 700;
  color: #18322c;
}

.image-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.image-item {
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 18px;
  overflow: hidden;
  background: #fff;
  cursor: pointer;
  transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease;
}

.image-item:hover,
.image-item:focus-visible {
  outline: none;
  border-color: #a7d7c5;
  box-shadow: 0 10px 26px rgba(20, 42, 35, 0.1);
  transform: translateY(-2px);
}

.image-frame {
  position: relative;
  aspect-ratio: 4 / 3;
  background: rgba(223, 241, 234, 0.15);
  display: grid;
  place-items: center;
}

.image-frame img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.image-placeholder {
  display: grid;
  place-items: center;
}

.image-caption {
  padding: 12px 14px;
  margin: 0;
  font-size: 15px;
  color: #55746c;
  line-height: 1.5;
}

/* ── Streaming card ── */

.streaming-card {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 14px;
  padding: 24px;
  background: rgba(223, 241, 234, 0.15);
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 20px;
  font-size: 18px;
  font-weight: 600;
  color: #55746c;
}

.streaming-spinner {
  width: 26px;
  height: 26px;
  border: 3px solid #e2e8f0;
  border-top-color: #2f8f71;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

/* ── Empty card ── */

.empty-card {
  padding: 28px;
  background: rgba(223, 241, 234, 0.15);
  border: 1px dashed #cbd5e1;
  border-radius: 20px;
  font-size: 17px;
  color: #55746c;
  text-align: center;
}

/* ── Responsive ── */

@media (max-width: 640px) {
  .search-card {
    padding: 20px 18px;
  }

  .search-actions {
    flex-direction: column;
  }

  .primary-btn,
  .secondary-btn {
    width: 100%;
  }

  .image-grid {
    grid-template-columns: 1fr;
  }
}
/* ── Search results layout: keep the initial page compact, expand only after search ── */
:global(.elder-main:has(.elder-search-page.search-active)) {
  width: min(1180px, calc(100% - 32px));
}

.elder-search-page.search-active {
  width: 100%;
}

.results-layout {
  --results-panel-min-height: clamp(680px, calc(100vh - 260px), 940px);
  display: grid;
  grid-template-columns: minmax(0, 1.18fr) minmax(340px, 0.82fr);
  align-items: stretch;
  gap: 22px;
}

.results-main,
.results-side {
  min-width: 0;
  min-height: var(--results-panel-min-height);
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.results-side {
  align-self: stretch;
  position: sticky;
  top: 20px;
  max-height: var(--results-panel-min-height);
  overflow-y: auto;
  padding-right: 0;
  scrollbar-width: none;
  -ms-overflow-style: none;
}

.results-side::-webkit-scrollbar {
  width: 0;
  height: 0;
  display: none;
}

.evidence-card {
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}

.thinking-summary {
  display: block;
  margin-top: 4px;
  color: #55746c;
  font-size: 15px;
  font-weight: 600;
}

.side-empty-card {
  padding: 16px;
  border: 1px dashed #cbd5e1;
  border-radius: 18px;
  background: rgba(223, 241, 234, 0.15);
  color: #55746c;
  font-size: 16px;
  line-height: 1.6;
}

.source-item.expanded {
  background: #ffffff;
  border-color: #a7d7c5;
}

.source-preview {
  cursor: pointer;
  transition: max-height 0.18s ease;
}

.source-preview.collapsed {
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.source-toggle-btn {
  margin-top: 12px;
  min-height: 40px;
  padding: 0 16px;
  border: 1px solid #a7d7c5;
  border-radius: 999px;
  background: #ffffff;
  color: #1f6d56;
  font-size: 15px;
  font-weight: 800;
  cursor: pointer;
}

.source-toggle-btn:hover {
  background: #dff1ea;
}

/* Masonry-like image layout with row-wise visual order: 1/2, 3/4, 5/6. */
.image-masonry {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  align-items: start;
}

.image-column {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.image-masonry .image-item {
  display: block;
  width: 100%;
  margin: 0;
}

.image-masonry .image-frame {
  display: block;
  min-height: 0;
  aspect-ratio: auto;
}

.image-masonry .image-frame img {
  display: block;
  width: 100%;
  height: auto;
  object-fit: contain;
}

.image-masonry .image-placeholder {
  min-height: 180px;
  background: rgba(223, 241, 234, 0.15);
}

.image-open-mask {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #ffffff;
  font-size: 15px;
  font-weight: 800;
  background: rgba(15, 23, 42, 0.18);
  opacity: 0;
  transition: opacity 0.16s ease;
  pointer-events: none;
}

.image-open-mask span {
  padding: 8px 14px;
  border-radius: 999px;
  background: rgba(24, 50, 44, 0.72);
}

.image-item:hover .image-open-mask,
.image-item:focus-visible .image-open-mask {
  opacity: 1;
}

@media (max-width: 980px) {
  :global(.elder-main:has(.elder-search-page.search-active)) {
    width: min(900px, calc(100% - 32px));
  }

  .results-layout {
    grid-template-columns: 1fr;
  }

  .results-side {
    position: static;
    min-height: auto;
    max-height: none;
    overflow: visible;
    padding-right: 0;
  }
}

@media (max-width: 640px) {
  .image-masonry {
    grid-template-columns: 1fr;
  }
}

/* ── Related audio assets ── */
.related-audio-card {
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 24px;
  padding: 24px;
}

.related-audio-card h3 {
  margin: 0 0 16px;
  font-size: 20px;
  font-weight: 700;
  color: #18322c;
}

.related-audio-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.related-audio-item {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 12px;
  padding: 14px;
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 18px;
  background: rgba(223, 241, 234, 0.15);
  cursor: pointer;
  transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease, background 0.16s ease;
}

.related-audio-item:hover,
.related-audio-item:focus-visible {
  outline: none;
  background: #ffffff;
  border-color: #a7d7c5;
  box-shadow: 0 8px 22px rgba(20, 42, 35, 0.08);
  transform: translateY(-1px);
}

.related-audio-icon {
  width: 48px;
  height: 48px;
  display: grid;
  place-items: center;
  border-radius: 16px;
  color: #1f6d56;
  background: #dff1ea;
  flex-shrink: 0;
}

.related-audio-info {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.related-audio-info strong {
  font-size: 17px;
  line-height: 1.4;
  color: #18322c;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.related-audio-info span {
  font-size: 15px;
  line-height: 1.45;
  color: #55746c;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.related-audio-play {
  min-height: 38px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0 14px;
  border-radius: 999px;
  color: #1f6d56;
  background: #ffffff;
  border: 1px solid #a7d7c5;
  font-size: 15px;
  font-weight: 800;
}

/* ── Unified elder detail modal ── */
.elder-modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: 90;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: rgba(15, 23, 42, 0.42);
  backdrop-filter: blur(4px);
}

.elder-modal-card {
  position: relative;
  width: min(920px, 100%);
  max-height: min(86vh, 860px);
  overflow: hidden;
  border-radius: 32px;
  background: #ffffff;
  box-shadow: 0 24px 70px rgba(15, 23, 42, 0.24);
  color: #18322c;
}

.elder-modal-close {
  position: absolute;
  top: 18px;
  right: 18px;
  z-index: 2;
  width: 54px;
  height: 54px;
  display: grid;
  place-items: center;
  border: none;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.92);
  color: #18322c;
  cursor: pointer;
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.16);
}

.elder-modal-close:hover {
  background: #fef2f2;
  color: #b91c1c;
}

.elder-modal-body {
  max-height: min(86vh, 860px);
  overflow-y: auto;
  padding: 32px;
  scrollbar-width: none;
  -ms-overflow-style: none;
}

.elder-modal-body::-webkit-scrollbar {
  display: none;
}

.elder-modal-type {
  margin: 0 64px 8px 0;
  font-size: 16px;
  font-weight: 800;
  letter-spacing: 0.05em;
  color: #1f6d56;
  text-transform: uppercase;
}

.elder-modal-title {
  margin: 0 64px 8px 0;
  font-size: 26px;
  line-height: 1.25;
  color: #18322c;
}

.elder-modal-id {
  margin: 0 64px 24px 0;
  font-size: 15px;
  color: #55746c;
  word-break: break-all;
}

.elder-modal-loading {
  min-height: 220px;
  display: grid;
  place-items: center;
  font-size: 20px;
  font-weight: 700;
  color: #55746c;
}

.elder-preview {
  display: flex;
  justify-content: center;
  align-items: center;
  border-radius: 24px;
  background: #f8fafc;
  overflow: hidden;
}

.elder-preview-img {
  display: block;
  max-width: 100%;
  max-height: 68vh;
  object-fit: contain;
}

.elder-audio-area {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 24px;
  min-height: 360px;
  padding: 36px 20px;
  border-radius: 28px;
  background: linear-gradient(180deg, #f0faf6 0%, #ffffff 100%);
  border: 1px solid rgba(24, 50, 44, 0.08);
}

.elder-audio-play-button {
  width: 156px;
  height: 156px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  border: none;
  border-radius: 50%;
  color: #ffffff;
  background: linear-gradient(135deg, #2f8f71, #4ea785);
  box-shadow: 0 18px 34px rgba(47, 143, 113, 0.24);
  cursor: pointer;
}

.elder-audio-play-button:hover,
.elder-audio-play-button:focus-visible {
  outline: none;
  transform: translateY(-2px);
  box-shadow: 0 24px 42px rgba(47, 143, 113, 0.3);
}

.elder-audio-play-button span {
  font-size: 21px;
  font-weight: 800;
}

.elder-preview-audio {
  width: min(640px, 100%);
}

.elder-content {
  border-radius: 24px;
  background: #f8fafc;
  border: 1px solid rgba(24, 50, 44, 0.08);
  padding: 26px;
}

.elder-content-text {
  margin: 0;
  color: #18322c;
  font-size: 19px;
  line-height: 1.85;
  white-space: pre-wrap;
  word-break: break-word;
}

.elder-content-empty .elder-content-text {
  color: #55746c;
}

</style>
