<template>
  <section class="search-page">
    <div class="page-intro">
      <div>
        <p class="kicker">Memory search</p>
        <h1>Ask one question, then review the answer and evidence</h1>
        <p v-if="capabilities.excerpts">Offline preview. Search by keyword, photo caption or color to see the original material.</p>
        <p v-else>Ask about the current family space and review the sources behind each answer.</p>
      </div>
    </div>

    <article class="search-bar-card">
      <div class="search-card-top">
        <div class="search-copy">
          <h2>Ask a memory question</h2>
        </div>

        <div v-if="!capabilities.excerpts" class="meta-help">
          <button
              class="meta-help-trigger"
              type="button"
              aria-label="About this search"
          >
            ?
          </button>
          <div class="meta-tooltip">
            <strong>About this search</strong>
            <p>Streaming answer generation with evidence-backed retrieval.</p>
            <p>Optional reasoning trace and optional read-aloud audio.</p>
            <p>Typed text is used first. If the text box is empty, attached audio will be transcribed.</p>
          </div>
        </div>
      </div>

      <div class="search-main">
        <textarea
            v-model="searchText"
            class="search-input"
            rows="3"
            :placeholder="capabilities.asr ? 'Type a question or attach audio below...' : 'Search your family memories...'"
            :disabled="isStreaming"
            @keydown.enter.exact.prevent="handleSearch"
        />

        <div class="search-actions">
          <button
              class="btn-primary"
              type="button"
              :class="{ stop: isStreaming }"
              :disabled="primaryDisabled"
              @click="handlePrimaryAction"
          >
            {{ primaryButtonText }}
          </button>

          <button
              class="btn-ghost"
              type="button"
              :disabled="isStreaming || (!searchText && !hasAudioInput)"
              @click="clearAllInputs"
          >
            Clear
          </button>
        </div>
      </div>

      <div class="search-compact-tools">
        <div v-if="capabilities.tts" class="search-toggle-group">
          <label class="option-chip">
            <input v-model="voiceWithTts" type="checkbox" :disabled="isStreaming" />
            <span>Read answer aloud</span>
          </label>
        </div>

        <div class="audio-input-row">
          <button
              v-if="capabilities.asr && !isRecording && !hasAudioInput"
              class="record-btn"
              type="button"
              :disabled="isStreaming"
              @click="handleRecordClick"
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 1a3 3 0 00-3 3v8a3 3 0 006 0V4a3 3 0 00-3-3z"/><path d="M19 10v2a7 7 0 01-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/><line x1="8" y1="23" x2="16" y2="23"/></svg>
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
              class="record-btn recording"
              type="button"
              @click="stopRecording"
          >
            <span class="recording-dot"></span>
            <span>Recording... Stop</span>
          </button>

          <div v-if="hasAudioInput && !isRecording" class="audio-ready-row">
            <span class="audio-ready-text">Voice: {{ audioFileName }}</span>
            <button
                class="btn-ghost small"
                type="button"
                :disabled="isStreaming"
                @click="removeAudio"
            >
              Remove
            </button>
          </div>
        </div>
        <div class="compact-helper-stack">
          <p class="helper-text">
            Enter to search · Shift + Enter for a new line
          </p>
        </div>

        <div class="search-footer-actions">
          <button
              class="secondary-btn"
              type="button"
              :class="{ loading: isExportingPdf }"
              :disabled="!canExport || isExportingPdf"
              @click="handleExportPdf"
          >
            <span v-if="isExportingPdf" class="button-spinner" aria-hidden="true"></span>
            <span>{{ isExportingPdf ? "Exporting PDF..." : "Export PDF" }}</span>
          </button>
        </div>
      </div>
    </article>

    <div class="results-grid">
      <article class="panel-card overview-card">
        <div class="card-header">
          <h2>Search summary</h2>
          <span class="badge" :class="statusBadgeClass">{{ statusBadgeText }}</span>
        </div>

        <div class="summary-group">
          <label>Current question</label>
          <div class="info-box">
            {{ currentQuestion || "No question asked yet." }}
          </div>
        </div>

        <div class="summary-group">
          <label>Search scope</label>
          <div class="chip-row">
            <span class="chip">Current space</span>
            <span class="chip">Top K: {{ voiceTopK }}</span>
            <span class="chip" v-if="capabilities.tts && voiceWithTts">Read aloud enabled</span>
            <span class="chip debug" v-if="capabilities.vlm && enhancedAnswerMode">Enhanced visual answer</span>
          </div>
        </div>

        <div class="summary-group">
          <label>Returned content</label>
          <div class="metric-list metric-list-4">
            <div class="metric-item">
              <strong>{{ hasAnswer ? 1 : 0 }}</strong>
              <span>Answer</span>
            </div>
            <div class="metric-item">
              <strong>{{ displaySources.length }}</strong>
              <span>Sources</span>
            </div>
            <div class="metric-item">
              <strong>{{ displayImageSources.length }}</strong>
              <span>Images</span>
            </div>
            <div class="metric-item">
              <strong>{{ hasTtsSegments ? ttsSegmentCount : 0 }}</strong>
              <span>Audio</span>
            </div>
          </div>
        </div>

        <div class="summary-group">
          <label>Progress</label>
          <div v-if="displayStatuses.length" class="status-feed">
            <div
                v-for="(item, idx) in displayStatuses"
                :key="`${item.stage || 'status'}-${idx}`"
                class="status-item"
            >
              <span class="status-stage">{{ item.stage || "status" }}</span>
              <span class="status-message">{{ formatStatusItem(item) }}</span>
            </div>
          </div>
          <div v-else class="info-box">
            {{ isStreaming ? "Searching through text, image, and optional voice pathways..." : "No active search progress yet." }}
          </div>
        </div>
      </article>

      <article class="panel-card answer-card">
        <div class="card-header">
          <h2>Answer</h2>
          <span class="badge" :class="statusBadgeClass">{{ statusBadgeText }}</span>
        </div>

        <div
            v-if="showThinkingMiniPanel"
            class="thinking-mini-card"
            role="button"
            tabindex="0"
            @click="openThinkingModal"
            @keydown.enter.prevent="openThinkingModal"
            @keydown.space.prevent="openThinkingModal"
        >
          <div class="thinking-mini-top">
            <div class="thinking-mini-title-wrap">
              <div class="thinking-mini-title-row">
                <span
                    v-if="isStreaming"
                    class="live-dot"
                    aria-hidden="true"
                />
                <strong class="thinking-mini-title">
                  {{ isStreaming ? "Thinking in progress" : "Thinking process" }}
                </strong>
              </div>
              <span class="thinking-mini-subtitle">
                {{ thinkingStatusText }}
              </span>
            </div>

            <div class="thinking-mini-actions">
              <span class="thinking-mini-open">Open</span>
              <span class="thinking-mini-expand-icon">↗</span>
            </div>
          </div>

          <div ref="miniThinkingBodyEl" class="thinking-mini-body">
            <p v-if="thinkingPreviewText">{{ thinkingPreviewText }}</p>
            <p v-else class="thinking-placeholder">
              Waiting for the reasoning trace to appear...
            </p>
          </div>
        </div>

        <div v-if="displayError" class="error-box">
          {{ displayError }}
        </div>

        <div v-else-if="!hasResults && !isStreaming" class="empty-state">
          Ask one question to see the generated answer, supporting sources, and optional read-aloud audio here.
        </div>

        <div v-else-if="isStreaming && !hasResults" class="empty-state">
          <strong>Searching memories...</strong>
          <p class="empty-detail">
            Looking through text and image evidence in this space. The answer will appear progressively.
          </p>
        </div>

        <template v-else>
          <div v-if="displayAnswer" class="answer-block">
            <p class="answer-rich">
              <template v-for="(part, idx) in formattedAnswerParts" :key="idx">
                <span v-if="part.type === 'text'">{{ part.text }}</span>
                <span
                    v-else-if="part.type === 'citation'"
                    class="answer-citation"
                    :title="`Source ${part.sourceIndex}`"
                >
                  [{{ part.sourceIndex }}]
                </span>
                <span
                    v-else-if="part.type === 'imageCitation'"
                    class="answer-citation image-citation"
                    :title="`Picture ${part.imageIndex}`"
                >
                  [Picture {{ part.imageIndex }}]
                </span>
              </template>
            </p>
          </div>

          <div v-if="displaySources.length" class="evidence-section">
            <h3>Sources used for this answer</h3>
            <p class="section-subtext">
              These are the retrieved text sources used to support the answer.
            </p>

            <div class="source-list">
              <div
                  v-for="source in displaySources"
                  :key="source.key"
                  class="source-card"
              >
                <div class="source-top">
                  <div class="source-title-wrap">
                    <span class="source-index">Source {{ source.index }}</span>
                    <strong class="source-title">{{ source.title }}</strong>
                  </div>
                  <span class="source-metrics-badge" :class="source.relevanceClass">
                    <span>Chunks: {{ source.chunkCount }}</span>
                    <span>Score: {{ source.scoreTotalText || "—" }}</span>
                  </span>
                </div>

                <div class="source-meta-row">
                  <span v-if="source.documentId">Document ID: {{ source.documentId }}</span>
                  <span v-if="source.chunkId">Primary Chunk: {{ source.chunkId }}</span>
                </div>

                <div v-if="source.hasPreview" class="source-preview">
                  <p>{{ source.previewText }}</p>
                </div>
              </div>
            </div>
          </div>
        </template>
      </article>

      <article class="panel-card assets-card">
        <div class="card-header">
          <h2>{{ capabilities.tts ? "Read aloud & related assets" : "Photos" }}</h2>
          <span class="badge">{{ displayImageSources.length }} {{ displayImageSources.length === 1 ? "item" : "items" }}</span>
        </div>

        <div v-if="capabilities.tts" class="audio-section">
          <div class="audio-top">
            <div>
              <h3>Read aloud</h3>
              <p class="section-subtext">
                The latest answer can be played as audio once synthesis is ready.
              </p>
            </div>

            <div class="audio-actions">
              <button
                  class="mini-btn"
                  type="button"
                  :disabled="!hasTtsSegments"
                  @click="handlePlayAll"
              >
                {{ ttsAutoPlaying ? "Playing..." : "Play all" }}
              </button>

              <button
                  class="mini-btn ghost"
                  type="button"
                  :disabled="!hasTtsSegments && !ttsAutoPlaying"
                  @click="handleStopAudio"
              >
                Stop audio
              </button>
            </div>
          </div>

          <div class="audio-status-row">
            <span class="audio-status">{{ audioStatusText }}</span>
          </div>

          <audio
              v-if="lastAudioUrl"
              ref="ttsAudioEl"
              class="audio-player"
              controls
              :src="lastAudioUrl"
          />

          <div v-else class="empty-state small">
            {{ voiceWithTts ? "No audio segment is ready yet." : "Read aloud is turned off for this search." }}
          </div>

          <div v-if="hasTtsSegments" class="segment-list">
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

          <p v-if="ttsAutoError" class="audio-error">
            {{ ttsAutoError }}
          </p>
        </div>

        <div class="related-assets-section">
          <h3 v-if="capabilities.tts">Related assets</h3>

          <div v-if="!displayImageSources.length && !isStreaming" class="empty-state small">
            Related images will appear here when the search returns image evidence.
          </div>

          <div v-else-if="!displayImageSources.length && isStreaming" class="empty-state small">
            Looking for related image evidence...
          </div>

          <div v-else class="asset-grid">
            <div
                v-for="image in displayImageSources"
                :key="image.key"
                class="asset-card"
                :title="image.assetId || ''"
            >
              <div class="asset-preview">
                <img
                    v-if="imagePreviews[image.assetId] && imagePreviews[image.assetId].objectUrl"
                    :src="imagePreviews[image.assetId].objectUrl"
                    :alt="image.title"
                />
                <div v-else class="asset-preview-fallback">
                  {{ (imagePreviews[image.assetId] && imagePreviews[image.assetId].error) || "Loading preview..." }}
                </div>
              </div>

              <div class="asset-meta">
                <strong>{{ image.label }}</strong>
                <p v-if="image.caption">{{ image.caption }}</p>
                <p v-else-if="image.item.captured_at">{{ image.item.captured_at }}</p>
                <p v-else>{{ image.item.mime || "Image evidence" }}</p>

                <div class="score-row">
                  <span v-if="image.item.score !== undefined">score: {{ formatScore(image.item.score) }}</span>
                  <span v-if="image.item.face_score !== undefined">face: {{ formatScore(image.item.face_score) }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </article>
    </div>

    <transition name="thinking-modal-fade">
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

    <transition name="thinking-modal-fade">
      <div
          v-if="thinkingModalOpen"
          class="thinking-overlay"
          @click="closeThinkingModal"
      >
        <div class="thinking-modal" @click.stop>
          <div class="thinking-modal-header">
            <div class="thinking-modal-header-copy">
              <div class="thinking-modal-title-row">
                <span
                    v-if="isStreaming"
                    class="live-dot"
                    aria-hidden="true"
                />
                <h3>{{ isStreaming ? "Thinking in progress" : "Thinking process" }}</h3>
              </div>
              <p class="thinking-modal-subtitle">
                {{ thinkingStatusText }}
              </p>
            </div>

            <button
                class="thinking-close-btn"
                type="button"
                @click="closeThinkingModal"
            >
              Close
            </button>
          </div>

          <div ref="modalThinkingBodyEl" class="thinking-modal-body">
            <p v-if="thinkingPreviewText">{{ thinkingPreviewText }}</p>
            <p v-else class="thinking-placeholder">
              Waiting for the reasoning trace to appear...
            </p>
          </div>
        </div>
      </div>
    </transition>
  </section>
</template>

<script setup>
import { useCapabilities } from "../../composables/useCapabilities";
import { computed, inject, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useTester } from "../../composables/useTester";
import { markOnboardingStep } from "../../utils/onboarding.js";
import { canUseWavInlineRecorder, isWavAudioFile, startWavRecorder } from "../../utils/wavRecorder.js";
import {
  addIdVariantsToMap,
  buildImageCitationIndexMap,
  buildImageEvidenceItems,
  formatAnswerPartsWithEvidence,
} from "../../utils/evidenceDisplay.js";

const injectedTester = inject("tester", null);
const tester = injectedTester || useTester();
const capabilities = useCapabilities(tester);

const searchText = ref("");
const submittedQuery = ref("");
const audioInputEl = ref(null);
const ttsAudioEl = ref(null);
const isRecording = ref(false);
const wavRecorder = ref(null);
const audioChunks = ref([]);
const audioNoticeOpen = ref(false);
const audioNoticeTitle = ref("");
const audioNoticeMessage = ref("");
const isExportingPdf = ref(false);

const thinkingModalOpen = ref(false);
const miniThinkingBodyEl = ref(null);
const modalThinkingBodyEl = ref(null);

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
  exportLastAnswerPdf,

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
const canUseInlineRecorder = computed(() => hasInlineRecorderSupport());
const recordButtonText = computed(() => (canUseInlineRecorder.value ? "Record voice" : "Upload audio"));
const hasAudioOutput = computed(() => Boolean(lastAudioUrl?.value || hasTtsSegments?.value));
const enhancedAnswerMode = computed({
  get() {
    return Boolean(voiceUseVlm?.value && voiceIncludeReasoning?.value);
  },
  set(value) {
    const enabled = Boolean(value);
    voiceUseVlm.value = enabled;
    voiceIncludeReasoning.value = enabled;

    if (!enabled) {
      thinkingModalOpen.value = false;
    }
  },
});

const displayAnswer = computed(() => {
  return String(streamText?.value || "").trim();
});

const displayMeta = computed(() => {
  const meta = streamMeta?.value;
  return meta && typeof meta === "object" ? meta : {};
});

const rawReasoning = computed(() => {
  return String(streamReasoning?.value || "").trim();
});

const displayReasoning = computed(() => {
  return voiceIncludeReasoning?.value ? rawReasoning.value : "";
});

const reasoningLineCount = computed(() => {
  const text = displayReasoning.value;
  if (!text) return 0;

  return text
      .split("\n")
      .map((x) => x.trim())
      .filter(Boolean).length;
});

const reasoningSummaryText = computed(() => {
  const count = reasoningLineCount.value;
  if (!count) return "Starting...";
  if (count === 1) return "1 step";
  return `${count} steps`;
});
const showThinkingMiniPanel = computed(() => {
  return Boolean(
      enhancedAnswerMode.value &&
      (isStreaming.value || displayReasoning.value)
  );
});

const thinkingStatusText = computed(() => {
  if (isStreaming.value) {
    return displayReasoning.value
        ? `Live · ${reasoningSummaryText.value}`
        : "Live · starting...";
  }
  return displayReasoning.value ? reasoningSummaryText.value : "No thinking trace";
});

const thinkingPreviewText = computed(() => {
  if (displayReasoning.value) return displayReasoning.value;
  if (showThinkingMiniPanel.value) {
    return "Thinking process will appear here as it is generated...";
  }
  return "";
});

const displayChunks = computed(() => {
  return Array.isArray(displayMeta.value?.chunks) ? displayMeta.value.chunks : [];
});

const displayImages = computed(() => {
  return Array.isArray(displayMeta.value?.images) ? displayMeta.value.images : [];
});

const displayImageSources = computed(() => buildImageEvidenceItems(displayImages.value));

const displaySources = computed(() => buildGroupedTextSources(displayChunks.value));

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

const rawStatuses = computed(() => {
  return Array.isArray(streamStatus?.value) ? streamStatus.value : [];
});

const displayStatuses = computed(() => {
  return rawStatuses.value
      .filter((item) => {
        const stage = String(item?.stage || "").toLowerCase();
        return stage !== "generation";
      })
      .slice(-6);
});

const recognizedQuestion = computed(() => {
  const arr = rawStatuses.value.slice().reverse();
  const found = arr.find((item) => item && typeof item === "object" && item.recognized);
  return typeof found?.recognized === "string" ? found.recognized.trim() : "";
});

const displayError = computed(() => {
  return String(streamError?.value || globalError?.value || "").trim();
});

const currentQuestion = computed(() => {
  return (
      recognizedQuestion.value ||
      submittedQuery.value ||
      trimmedQuery.value ||
      (hasAudioInput.value ? "Voice input question" : "")
  );
});

const hasAnswer = computed(() => Boolean(displayAnswer.value));
const hasResults = computed(() => {
  return Boolean(
      displayAnswer.value ||
      displaySources.value.length ||
      displayImageSources.value.length ||
      hasAudioOutput.value
  );
});

const primaryButtonText = computed(() => {
  return isStreaming.value ? "Stop" : "Search memories";
});

const primaryDisabled = computed(() => {
  if (isStreaming.value) return false;
  return !(trimmedQuery.value || hasAudioInput.value);
});

const canExport = computed(() => {
  return Boolean(!isStreaming.value && hasResults.value && exportLastAnswerPdf);
});

const statusBadgeText = computed(() => {
  if (displayError.value) return "Error";
  if (isStreaming.value) return "Streaming";
  if (hasResults.value && isDone.value) return "Complete";
  if (hasResults.value) return "Ready";
  return "Idle";
});

const statusBadgeClass = computed(() => {
  if (displayError.value) return "danger";
  if (isStreaming.value) return "warning";
  if (hasResults.value) return "success";
  return "";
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
  return "Read-aloud is off for this search.";
});

watch(
    () => displayReasoning.value,
    async () => {
      await nextTick();
      syncThinkingScroll();
    }
);

watch(
    () => thinkingModalOpen.value,
    async (open) => {
      if (!open) return;
      await nextTick();
      syncThinkingScroll();
    }
);

watch(isDone, (done) => {
  if (done && hasResults.value) {
    markOnboardingStep(tester.cfg.value, 3);
  }
});

function syncVoiceQuery() {
  const q = trimmedQuery.value;
  voiceText.value = q;
  submittedQuery.value = q || (hasAudioInput.value ? "Voice input question" : "");

  if (
      voiceTopK?.value === undefined ||
      voiceTopK?.value === null ||
      Number(voiceTopK.value) < 1
  ) {
    voiceTopK.value = 5;
  }

  if (voiceWithTts?.value === undefined) {
    voiceWithTts.value = true;
  }

  if (!capabilities.tts) voiceWithTts.value = false;
  voiceUseVlm.value = capabilities.vlm;
  voiceIncludeReasoning.value = !capabilities.excerpts;

  return q;
}

async function handleSearch() {
  if (isStreaming.value) return;

  const q = syncVoiceQuery();
  if (!q && !hasAudioInput.value) return;

  thinkingModalOpen.value = false;
  await startVoiceStream();
}

function handlePrimaryAction() {
  if (isStreaming.value) {
    stopStream?.();
    return;
  }
  handleSearch();
}

function hasInlineRecorderSupport() {
  return canUseWavInlineRecorder();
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

  if (!hasInlineRecorderSupport()) {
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

  if (!hasInlineRecorderSupport()) {
    openAudioCapturePicker();
    return;
  }

  try {
    audioChunks.value = [];
    wavRecorder.value = await startWavRecorder();
    isRecording.value = true;
  } catch (err) {
    console.error("Microphone access failed:", err);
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
  closeThinkingModal();
  removeAudio();
}

async function handleExportPdf() {
  if (!canExport.value || isExportingPdf.value || !exportLastAnswerPdf) return;

  isExportingPdf.value = true;
  try {
    await Promise.resolve(exportLastAnswerPdf());
  } finally {
    isExportingPdf.value = false;
  }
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

function openThinkingModal() {
  if (!showThinkingMiniPanel.value) return;
  thinkingModalOpen.value = true;
}

function closeThinkingModal() {
  thinkingModalOpen.value = false;
}

function syncThinkingScroll() {
  const targets = [miniThinkingBodyEl.value, modalThinkingBodyEl.value];
  for (const el of targets) {
    if (el) {
      el.scrollTop = el.scrollHeight;
    }
  }
}

function handleWindowKeydown(event) {
  if (event.key === "Escape" && thinkingModalOpen.value) {
    closeThinkingModal();
  }
}

onMounted(() => {
  window.addEventListener("keydown", handleWindowKeydown);
});

onBeforeUnmount(() => {
  if (wavRecorder.value) {
    wavRecorder.value.stop?.();
    wavRecorder.value = null;
  }
  window.removeEventListener("keydown", handleWindowKeydown);
});

watch(() => tester.spaceId?.value, (newId, oldId) => {
  if (newId && newId !== oldId) {
    if (isStreaming.value) {
      stopStream?.();
    }
    clearAllInputs();
  }
});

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
  const text =
      chunk?.snippet ||
      chunk?.text ||
      chunk?.content ||
      chunk?.excerpt ||
      chunk?.passage ||
      "";
  return typeof text === "string" && text.trim().length > 0;
}

function getChunkPreview(chunk) {
  const text =
      chunk?.snippet ||
      chunk?.text ||
      chunk?.content ||
      chunk?.excerpt ||
      chunk?.passage ||
      "";

  if (typeof text === "string" && text.trim()) {
    return text.trim();
  }

  return "";
}

function buildGroupedTextSources(chunks) {
  const groups = [];
  const byGroupKey = new Map();

  (Array.isArray(chunks) ? chunks : []).forEach((chunk, idx) => {
    const groupKey = getChunkDocumentGroupKey(chunk, idx);
    let source = byGroupKey.get(groupKey);
    const score = getChunkScore(chunk);

    if (!source) {
      const relevance = getRelevanceMeta(score);
      source = {
        key: groupKey,
        index: groups.length + 1,
        title: getSourceTitle(chunk, idx),
        previewText: getChunkPreview(chunk),
        hasPreview: hasChunkPreview(chunk),
        documentId: getChunkDocumentId(chunk),
        documentIdCanon: getChunkDocumentIdCanon(chunk),
        chunkId: chunk?.chunk_id || chunk?.id || "",
        chunkIdRaw: chunk?.chunk_id_raw || "",
        chunkIdCanon: chunk?.chunk_id_canon || "",
        chunkCount: 0,
        rawChunk: chunk,
        rawChunks: [],
        score,
        scoreText: score === null ? "" : formatScore(score),
        scoreTotal: null,
        scoreTotalText: "",
        relevanceLabel: relevance.label,
        relevanceClass: relevance.className,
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
      const relevance = getRelevanceMeta(score);
      source.score = score;
      source.scoreText = formatScore(score);
      source.relevanceLabel = relevance.label;
      source.relevanceClass = relevance.className;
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
  const title =
      chunk?.document_title ||
      chunk?.title ||
      chunk?.file_name ||
      chunk?.filename ||
      chunk?.name ||
      "";

  if (typeof title === "string" && title.trim()) {
    return title.trim();
  }

  if (chunk?.document_id) {
    return `Retrieved source from ${chunk.document_id}`;
  }

  return `Retrieved source ${idx + 1}`;
}

function getChunkScore(chunk) {
  const score = Number(chunk?.score);
  return Number.isFinite(score) ? score : null;
}

function getRelevanceMeta(score) {
  if (score === null) {
    return {
      label: "Retrieved source",
      className: "",
    };
  }

  if (score >= 0.75) {
    return {
      label: "High relevance",
      className: "high",
    };
  }

  if (score >= 0.5) {
    return {
      label: "Relevant source",
      className: "medium",
    };
  }

  return {
    label: "Supporting source",
    className: "low",
  };
}
</script>

<style scoped>
.search-page {
  display: flex;
  flex-direction: column;
  gap: 18px;
}


.search-bar-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 24px;
  padding: 16px;
  box-shadow: 0 14px 34px rgba(15, 23, 42, 0.045);
}

.search-card-top {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: center;
  margin-bottom: 8px;
}

.search-copy h2 {
  margin: 0;
  font-size: 1.5rem;
  line-height: 1.2;
  font-weight: 800;
  letter-spacing: -0.01em;
  color: #18322c;
}

.meta-help {
  position: relative;
  flex-shrink: 0;
}

.meta-help-trigger {
  width: 30px;
  height: 30px;
  border-radius: 999px;
  border: 1px solid #cbd5e1;
  background: #f8fafc;
  color: #334155;
  font-weight: 800;
  cursor: help;
}

.meta-tooltip {
  position: absolute;
  top: 42px;
  right: 0;
  width: 280px;
  padding: 12px 14px;
  border-radius: 14px;
  background: #18322c;
  color: white;
  box-shadow: 0 16px 30px rgba(15, 23, 42, 0.2);
  opacity: 0;
  pointer-events: none;
  transform: translateY(4px);
  transition: opacity 0.18s ease, transform 0.18s ease;
  z-index: 10;
}

.meta-tooltip strong {
  display: block;
  margin-bottom: 8px;
  font-size: 0.92rem;
}

.meta-tooltip p {
  margin: 6px 0 0;
  font-size: 0.88rem;
  line-height: 1.55;
  color: rgba(255, 255, 255, 0.9);
}

.meta-help:hover .meta-tooltip,
.meta-help:focus-within .meta-tooltip {
  opacity: 1;
  pointer-events: auto;
  transform: translateY(0);
}

.search-main {
  display: flex;
  gap: 10px;
  align-items: stretch;
}

.search-input {
  flex: 1;
  min-height: 68px;
  max-height: 140px;
  border: 1px solid #cbd5e1;
  border-radius: 16px;
  padding: 10px 13px;
  font-size: 0.96rem;
  line-height: 1.45;
  resize: vertical;
  font-family: inherit;
}

.search-input:focus {
  outline: 2px solid #b6e2d2;
  border-color: #60a5fa;
}

.search-input:disabled {
  background: #f8fafc;
  color: #64748b;
}

.search-actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 150px;
}

.search-options {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 14px;
}

.option-chip {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-height: 36px;
  padding: 7px 11px;
  border-radius: 999px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  color: #334155;
  font-size: 0.88rem;
  white-space: nowrap;
}

.option-chip.debug {
  background: #fff7ed;
  border-color: #fed7aa;
  color: #9a3412;
}

.option-chip input {
  margin: 0;
}

.audio-input-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.upload-chip {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 44px;
  padding: 0 14px;
  border-radius: 14px;
  background: #f8fafc;
  border: 1px dashed #cbd5e1;
  color: #334155;
  font-weight: 600;
  cursor: pointer;
}

.upload-chip.active {
  background: #e8f5f0;
  border-color: #1f6d56;
  color: #4338ca;
}

.upload-chip input {
  position: absolute;
  inset: 0;
  opacity: 0;
  cursor: pointer;
}

.audio-capture-input {
  position: fixed;
  left: -9999px;
  top: auto;
  width: 1px;
  height: 1px;
  opacity: 0;
}

.record-btn {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-height: 36px;
  padding: 0 16px;
  border-radius: 14px;
  background: #f8fafc;
  border: 1px dashed #cbd5e1;
  color: #334155;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s;
}

.record-btn:hover:not(:disabled) {
  background: #e8f5f0;
  border-color: #1f6d56;
}

.record-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.record-btn.recording {
  background: #fef2f2;
  border-color: #dc2626;
  border-style: solid;
  color: #b91c1c;
}

.recording-dot {
  width: 10px;
  height: 10px;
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
  gap: 8px;
  min-width: 0;
}

.audio-ready-text {
  max-width: 220px;
  overflow: hidden;
  color: #334155;
  font-size: 0.88rem;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.secondary-btn,
.mini-btn,
.thinking-close-btn {
  border: none;
  border-radius: 14px;
  padding: 10px 15px;
  font-weight: 700;
  cursor: pointer;
}

.btn-primary,
.btn-ghost {
  min-height: 36px;
  border-radius: 14px;
  padding: 9px 14px;
  font-weight: 700;
  cursor: pointer;
  transition: transform 0.15s ease, box-shadow 0.15s ease, background 0.15s ease, border-color 0.15s ease;
}

.btn-primary {
  border: 1px solid #2f8f71;
  background: #2f8f71;
  color: white;
}

.btn-primary:hover:not(:disabled),
.btn-ghost:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 10px 22px rgba(47, 143, 113, 0.14);
}

.btn-primary.stop {
  background: #dc2626;
}

.btn-primary:disabled {
  background: #a7d7c5;
  cursor: not-allowed;
}

.btn-ghost {
  background: #f8fafc;
  color: #334155;
  border: 1px solid #cbd5e1;
}

.btn-ghost.small {
  padding: 7px 11px;
}

.btn-ghost:disabled {
  color: #94a3b8;
  border-color: #e2e8f0;
  cursor: not-allowed;
}

.secondary-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  background: #18322c;
  color: white;
}

.secondary-btn.loading {
  background: #94a3b8;
}

.button-spinner {
  width: 13px;
  height: 13px;
  border: 2px solid rgba(255, 255, 255, 0.55);
  border-top-color: white;
  border-radius: 999px;
  animation: spin 0.75s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.secondary-btn:disabled {
  background: #cbd5e1;
  color: white;
  cursor: not-allowed;
}

.mini-btn {
  padding: 10px 14px;
  background: #2f8f71;
  color: white;
  font-size: 0.9rem;
}

.mini-btn.ghost {
  background: #f8fafc;
  color: #334155;
  border: 1px solid #cbd5e1;
}

.mini-btn:disabled {
  background: #cbd5e1;
  color: white;
  border-color: #cbd5e1;
  cursor: not-allowed;
}

.search-footer {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: center;
  margin-top: 14px;
  flex-wrap: wrap;
}

.helper-stack {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.search-compact-tools {
  display: grid;
  grid-template-columns: auto minmax(180px, auto) minmax(240px, 1fr) auto;
  gap: 10px;
  align-items: center;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid #edf2f7;
}

.search-toggle-group {
  display: flex;
  align-items: center;
  min-width: 0;
}

.compact-helper-stack {
  display: flex;
  align-items: center;
  min-width: 0;
}

.helper-text {
  margin: 0;
  color: #64748b;
  font-size: 0.82rem;
  line-height: 1.25;
}

.helper-text.subtle {
  color: #94a3b8;
}

.search-footer-actions {
  display: flex;
  gap: 10px;
}

.results-grid {
  display: grid;
  grid-template-columns: 0.95fr 1.45fr 1fr;
  gap: 18px;
}

.card-header {
  align-items: center;
  margin-bottom: 14px;
}

.card-header h2,
.answer-card h3,
.audio-section h3,
.related-assets-section h3 {
  margin: 0;
}

.badge {
  border-radius: 999px;
  padding: 7px 11px;
  background: #f0faf6;
  color: #267a5e;
  font-size: 0.78rem;
  font-weight: 800;
}

.badge.success {
  background: #dcfce7;
  color: #166534;
}

.badge.warning {
  background: #fef3c7;
  color: #92400e;
}

.badge.danger {
  background: #fee2e2;
  color: #b91c1c;
}

.summary-group + .summary-group {
  margin-top: 18px;
}

.summary-group label {
  display: block;
  font-weight: 700;
  color: #334155;
}

.info-box {
  margin-top: 10px;
  border-radius: 16px;
  background: #f8fafc;
  padding: 12px 14px;
  color: #334155;
  line-height: 1.65;
  word-break: break-word;
}

.chip-row {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 10px;
}

.chip {
  padding: 8px 12px;
  border-radius: 999px;
  background: #f0faf6;
  color: #267a5e;
  font-weight: 700;
  font-size: 0.9rem;
}

.chip.debug {
  background: #fff7ed;
  color: #c2410c;
}
.option-chip.enhanced {
  background: #f0faf6;
  border-color: #b6e2d2;
  color: #267a5e;
  font-weight: 700;
}

.metric-list {
  display: grid;
  gap: 10px;
  margin-top: 10px;
}

.metric-list-4 {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.metric-item {
  padding: 14px 12px;
  border-radius: 16px;
  background: #f8fafc;
  text-align: center;
}

.metric-item strong {
  display: block;
  font-size: 1.2rem;
  color: #18322c;
}

.metric-item span {
  display: block;
  margin-top: 6px;
  color: #64748b;
  font-size: 0.9rem;
}

.status-feed {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 10px;
}

.status-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 12px 14px;
  border-radius: 14px;
  background: #f8fafc;
}

.status-stage {
  font-size: 0.78rem;
  font-weight: 800;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: #1f6d56;
}

.status-message {
  color: #334155;
  line-height: 1.6;
}

.error-box {
  border-radius: 18px;
  padding: 14px 16px;
  background: #fef2f2;
  color: #b91c1c;
  line-height: 1.6;
}

.empty-state {
  border-radius: 18px;
  padding: 18px;
  background: #f8fafc;
  color: #64748b;
  line-height: 1.7;
}

.empty-state.small {
  padding: 14px;
}

.empty-detail {
  margin: 8px 0 0;
}

.answer-block {
  border-radius: 18px;
  background: #f8fafc;
  padding: 16px 18px;
}

.answer-rich {
  margin: 0;
  color: #334155;
  line-height: 1.8;
  white-space: pre-wrap;
}

.answer-citation {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-left: 4px;
  margin-right: 2px;
  padding: 0 6px;
  min-width: 22px;
  height: 22px;
  border-radius: 999px;
  background: #dff1ea;
  color: #267a5e;
  font-size: 0.8rem;
  font-weight: 800;
  vertical-align: super;
  line-height: 1;
}

.answer-citation.image-citation {
  background: #e0f2fe;
  color: #0369a1;
  vertical-align: baseline;
}

.thinking-mini-card {
  margin-bottom: 16px;
  border: 1px solid #dff1ea;
  border-radius: 18px;
  background: linear-gradient(180deg, #f8fbff 0%, #f8fafc 100%);
  overflow: hidden;
  cursor: pointer;
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}

.thinking-mini-card:hover {
  transform: translateY(-1px);
  border-color: #b6e2d2;
  box-shadow: 0 14px 28px rgba(47, 143, 113, 0.08);
}

.thinking-mini-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  padding: 14px 16px 12px;
  border-bottom: 1px solid #e2e8f0;
  background: rgba(255, 255, 255, 0.78);
}

.thinking-mini-title-wrap {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.thinking-mini-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.thinking-mini-title {
  color: #18322c;
  font-size: 0.95rem;
  line-height: 1.2;
}

.thinking-mini-subtitle {
  font-size: 0.82rem;
  font-weight: 600;
  color: #64748b;
}

.thinking-mini-actions {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.thinking-mini-open {
  font-size: 0.82rem;
  font-weight: 700;
  color: #267a5e;
}

.thinking-mini-expand-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border-radius: 999px;
  background: #e2e8f0;
  color: #334155;
  font-size: 0.88rem;
  line-height: 1;
}

.thinking-mini-body {
  height: 128px;
  overflow-y: auto;
  padding: 14px 16px 16px;
  scroll-behavior: smooth;
}

.thinking-mini-body p {
  margin: 0;
  color: #334155;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
}

.thinking-placeholder {
  color: #94a3b8;
}

.live-dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: #2f8f71;
  box-shadow: 0 0 0 rgba(47, 143, 113, 0.45);
  animation: thinkingPulse 1.3s infinite;
  flex-shrink: 0;
}

@keyframes thinkingPulse {
  0% {
    box-shadow: 0 0 0 0 rgba(47, 143, 113, 0.45);
    opacity: 1;
  }
  70% {
    box-shadow: 0 0 0 8px rgba(47, 143, 113, 0);
    opacity: 0.9;
  }
  100% {
    box-shadow: 0 0 0 0 rgba(47, 143, 113, 0);
    opacity: 1;
  }
}

.evidence-section {
  margin-top: 18px;
}

.evidence-section h3 {
  margin: 0;
}

.section-subtext {
  margin: 8px 0 14px;
  color: #64748b;
  line-height: 1.6;
  font-size: 0.95rem;
}

.source-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.source-card {
  padding: 16px;
  border-radius: 18px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
}

.source-top {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start;
}

.source-title-wrap {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.source-index {
  font-size: 0.76rem;
  font-weight: 800;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: #1f6d56;
}

.source-title {
  color: #18322c;
  line-height: 1.5;
  word-break: break-word;
}

.source-metrics-badge {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  border-radius: 999px;
  padding: 7px 10px;
  background: #e2e8f0;
  color: #334155;
  font-size: 0.78rem;
  font-weight: 800;
  white-space: nowrap;
}

.source-metrics-badge.high {
  background: #dcfce7;
  color: #166534;
}

.source-metrics-badge.medium {
  background: #dff1ea;
  color: #267a5e;
}

.source-metrics-badge.low {
  background: #fef3c7;
  color: #92400e;
}

.source-meta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 10px;
  color: #64748b;
  font-size: 0.88rem;
  line-height: 1.5;
}

.source-preview {
  margin-top: 12px;
  padding: 12px 14px;
  border-radius: 14px;
  background: white;
  border: 1px solid #e2e8f0;
}

.source-preview p {
  margin: 0;
  color: #334155;
  line-height: 1.7;
  white-space: pre-wrap;
}

.audio-section {
  margin-bottom: 20px;
  padding-bottom: 18px;
  border-bottom: 1px solid #e2e8f0;
}

.audio-top {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start;
}

.audio-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.audio-actions .mini-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 112px;
  text-align: center;
}

.audio-status-row {
  margin-top: 10px;
}

.audio-status {
  color: #475569;
  font-size: 0.92rem;
  font-weight: 600;
}

.audio-player {
  width: 100%;
  margin-top: 12px;
}

.segment-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.segment-btn {
  border: 1px solid #cbd5e1;
  background: #f8fafc;
  color: #334155;
  padding: 8px 12px;
  border-radius: 999px;
  font-weight: 700;
  cursor: pointer;
}

.audio-error {
  margin: 10px 0 0;
  color: #b91c1c;
  font-size: 0.92rem;
}

.related-assets-section h3 {
  margin-bottom: 12px;
}

.asset-grid {
  display: grid;
  gap: 14px;
}

.asset-card {
  border-radius: 18px;
  border: 1px solid #e2e8f0;
  overflow: hidden;
  background: #fff;
}

.asset-preview {
  aspect-ratio: 16 / 10;
  background: linear-gradient(135deg, #e0f2fe 0%, #ede9fe 100%);
  display: grid;
  place-items: center;
}

.asset-preview img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.asset-preview-fallback {
  padding: 14px;
  color: #64748b;
  text-align: center;
  line-height: 1.5;
}

.asset-meta {
  padding: 12px 14px 14px;
}

.asset-meta strong {
  display: block;
  color: #18322c;
}

.asset-meta p {
  margin: 6px 0 0;
  color: #64748b;
  line-height: 1.5;
}

.score-row {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 8px;
  color: #475569;
  font-size: 0.88rem;
}

.notice-modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: 125;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: rgba(15, 23, 42, 0.35);
  backdrop-filter: blur(3px);
}

.notice-modal-card {
  width: min(440px, 100%);
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 22px;
  border-radius: 24px;
  background: #ffffff;
  box-shadow: 0 24px 70px rgba(15, 23, 42, 0.22);
  color: #1f2937;
}

.notice-modal-card h3 {
  margin: 0 0 8px;
  color: #264139;
  font-size: 1.05rem;
}

.notice-modal-card p {
  margin: 0;
  color: #64748b;
  line-height: 1.55;
}

.notice-modal-close {
  align-self: flex-end;
  border: none;
  border-radius: 999px;
  padding: 9px 18px;
  background: #1f6d56;
  color: #ffffff;
  font-weight: 700;
  cursor: pointer;
}

.notice-modal-close:hover {
  background: #185543;
}

.thinking-overlay {
  position: fixed;
  inset: 0;
  z-index: 120;
  background: rgba(15, 23, 42, 0.5);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.thinking-modal {
  width: min(920px, calc(100vw - 32px));
  max-height: min(82vh, 820px);
  border-radius: 24px;
  background: white;
  border: 1px solid #dff1ea;
  box-shadow: 0 28px 60px rgba(15, 23, 42, 0.24);
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.thinking-modal-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 18px 20px;
  border-bottom: 1px solid #e2e8f0;
  background: linear-gradient(180deg, #f8fbff 0%, #ffffff 100%);
}

.thinking-modal-header-copy {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.thinking-modal-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.thinking-modal-title-row h3 {
  margin: 0;
  color: #18322c;
  font-size: 1.05rem;
}

.thinking-modal-subtitle {
  margin: 0;
  color: #64748b;
  font-size: 0.92rem;
  line-height: 1.5;
}

.thinking-close-btn {
  background: #18322c;
  color: white;
  padding: 10px 14px;
  flex-shrink: 0;
}

.thinking-modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 20px 22px 24px;
  background: #f8fafc;
  scroll-behavior: smooth;
}

.thinking-modal-body p {
  margin: 0;
  color: #334155;
  line-height: 1.8;
  white-space: pre-wrap;
  word-break: break-word;
}

.thinking-modal-fade-enter-active,
.thinking-modal-fade-leave-active {
  transition: opacity 0.18s ease, transform 0.18s ease;
}

.thinking-modal-fade-enter-from,
.thinking-modal-fade-leave-to {
  opacity: 0;
}

.thinking-modal-fade-enter-from .thinking-modal,
.thinking-modal-fade-leave-to .thinking-modal {
  transform: translateY(8px) scale(0.985);
}

@media (max-width: 1180px) {
  .results-grid {
    grid-template-columns: 1fr;
  }

  .search-compact-tools {
    grid-template-columns: auto minmax(180px, 1fr) auto;
  }

  .compact-helper-stack {
    grid-column: 1 / -1;
  }
}

@media (max-width: 960px) {
  .search-card-top,
  .search-main,
  .search-footer,
  .source-top,
  .audio-top {
    flex-direction: column;
  }

  .search-actions {
    width: 100%;
  }

  .search-actions > button,
  .search-footer-actions > button {
    width: 100%;
  }

  .search-footer-actions {
    width: 100%;
  }

  .search-compact-tools {
    grid-template-columns: 1fr;
    align-items: stretch;
  }

  .compact-helper-stack {
    grid-column: auto;
  }

  .search-footer-actions > button {
    width: 100%;
  }

  .audio-input-row,
  .audio-ready-row {
    width: 100%;
  }

  .record-btn {
    justify-content: center;
    width: 100%;
  }

  .metric-list-4 {
    grid-template-columns: 1fr 1fr;
  }

  .source-metrics-badge {
    align-self: flex-start;
  }

  .meta-tooltip {
    right: auto;
    left: 0;
    width: min(280px, 85vw);
  }

  .thinking-mini-top,
  .thinking-modal-header {
    flex-direction: column;
  }

  .thinking-mini-actions {
    width: 100%;
    justify-content: space-between;
  }

  .thinking-close-btn {
    width: 100%;
  }
}

@media (max-width: 640px) {
  .metric-list-4 {
    grid-template-columns: 1fr;
  }

  .thinking-overlay {
    padding: 14px;
  }

  .thinking-modal {
    width: 100%;
    max-height: 86vh;
    border-radius: 20px;
  }

  .thinking-mini-body {
    height: 110px;
  }
}
</style>