<template>
  <section class="capture-page">
    <div v-if="isViewer" class="permission-banner">
      <p><strong>Insufficient Role</strong> — You are viewing this page as a Viewer. Capture and upload features require Editor or Owner permissions.</p>
    </div>
    <div class="page-intro">
      <div>
        <p class="kicker">Story capture</p>
        <h1>Add a memory to your family space</h1>
      </div>

      <div class="top-actions">
        <button class="btn-ghost" type="button" @click="refreshQueues" :disabled="queueRefreshing">
          {{ queueRefreshing ? "Refreshing..." : "Refresh queues" }}
        </button>
      </div>
    </div>

    <article class="panel-card status-strip-card">
      <div class="card-head compact strip-head">
        <div class="title-with-tip">
          <h2>Processing status</h2>
          <button
              class="tooltip-trigger"
              type="button"
              aria-label="About processing status"
              data-tip="Shows a compact overview of the current space and the number of uploaded images, files, and audio items."
          >
            i
          </button>
        </div>
      </div>

      <div class="status-strip">
        <div class="summary-tile">
          <span class="summary-label">Space</span>
          <strong>{{ currentSpaceName }}</strong>
        </div>
        <div class="summary-tile">
          <span class="summary-label">Image</span>
          <strong>{{ imageCount }}</strong>
        </div>
        <div class="summary-tile">
          <span class="summary-label">File</span>
          <strong>{{ fileCount }}</strong>
        </div>
        <div class="summary-tile">
          <span class="summary-label">Audio</span>
          <strong>{{ audioCount }}</strong>
        </div>
      </div>
    </article>

    <div class="capture-main-grid">
      <article class="panel-card prompts-card">
        <div class="card-head compact">
          <div class="title-with-tip">
            <h2>Guided prompts</h2>
            <button
                class="tooltip-trigger"
                type="button"
                aria-label="About guided prompts"
                data-tip="Use a prompt to start a text entry, then attach related media."
            >
              i
            </button>
          </div>
        </div>

        <div class="prompt-launch-box">
          <div class="title-with-tip">
            <h3>Text starter prompts</h3>
            <button
                class="tooltip-trigger mini"
                type="button"
                aria-label="About text starter prompts"
                data-tip="Open a small prompt picker, choose one topic, and the page will place it into Text automatically."
            >
              i
            </button>
          </div>

          <button class="btn-primary" type="button" @click="showPromptModal = true">
            Choose a prompt
          </button>
        </div>

        <div class="tips-box">
          <div class="title-with-tip">
            <h3>Capture tips</h3>
            <button
                class="tooltip-trigger mini"
                type="button"
                aria-label="About capture tips"
                data-tip="Start with a short text entry, then attach files that support the story. Photos can include EXIF time and camera details. Audio files are uploaded directly."
            >
              i
            </button>
          </div>

          <ul>
            <li>Start with a short text entry first.</li>
            <li>Add supporting media after that.</li>
            <li>Upload a photo or document to add context.</li>
          </ul>
        </div>
      </article>

      <article class="panel-card focus-card">
        <div class="card-head compact">
          <div class="title-with-tip">
            <h2>Recording and upload area</h2>
            <button
                class="tooltip-trigger"
                type="button"
                aria-label="About recording and upload area"
                data-tip="Directly connected to the existing ingest methods."
            >
              i
            </button>
          </div>
        </div>

        <div class="mode-switcher">
          <button
              v-for="mode in modes.filter(item => item.key !== 'audio' || capabilities.asr)"
              :key="mode.key"
              type="button"
              class="mode-chip"
              :class="{ active: activeMode === mode.key }"
              @click="activeMode = mode.key"
          >
            {{ mode.label }}
          </button>
        </div>

        <section v-if="activeMode === 'audio'" class="capture-panel">
          <div class="panel-header-row">
            <div class="title-with-tip">
              <h3>Audio upload</h3>
              <button
                  class="tooltip-trigger mini"
                  type="button"
                  aria-label="About audio upload"
                  data-tip="Upload an audio file directly into the current space."
              >
                i
              </button>
            </div>
            <span class="mini-badge">Audio</span>
          </div>

          <div class="field-grid">
            <label class="field field-span-2">
              <span class="field-label">Audio file</span>
              <input
                  class="input"
                  type="file"
                  accept="audio/wav,.wav"
                  @change="handleAudioFileChange"
              />
            </label>

            <label class="field field-span-2">
              <span class="field-label">Audio ID (optional)</span>
              <input
                  v-model="audioUploadId"
                  class="input"
                  type="text"
                  placeholder="Leave blank to auto-generate"
              />
            </label>
          </div>

          <div class="selected-file" v-if="audioUploadFile">
            Selected audio: {{ audioUploadFile.name }}
          </div>

          <div class="action-row">
            <button
                class="btn-primary"
                type="button"
                @click="submitAudioIngest"
                :disabled="busyKey === 'audio-upload'"
            >
              {{ busyKey === "audio-upload" ? "Uploading audio..." : "Upload audio" }}
            </button>
          </div>
        </section>

        <section v-else-if="activeMode === 'photo'" class="capture-panel">
          <div class="panel-header-row">
            <div class="title-with-tip">
              <h3>Photo ingest</h3>
              <button
                  class="tooltip-trigger mini"
                  type="button"
                  aria-label="About photo ingest"
                  data-tip="Upload an image, add context, and optionally extract EXIF before ingest."
              >
                i
              </button>
            </div>
            <span class="mini-badge">Image</span>
          </div>

          <div class="field-grid">
            <label class="field field-span-2">
              <span class="field-label">Image file</span>
              <input
                  class="input"
                  type="file"
                  accept="image/*"
                  @change="handleImageFileChange"
              />
            </label>

            <label class="field">
              <span class="field-label">Asset ID (optional)</span>
              <input
                  v-model="iiAssetId"
                  class="input"
                  type="text"
                  placeholder="Leave blank to auto-generate"
              />
            </label>

            <label class="field">
              <span class="field-label">Captured at</span>
              <input v-model="iiCapturedAt" class="input" type="datetime-local" />
            </label>

            <div class="field field-span-2">
              <span class="field-label">Caption and story context</span>
              <textarea
                  v-model="iiCaption"
                  class="textarea"
                  rows="6"
                  placeholder="Describe who, where, when, or why this photo matters."
              />
            </div>
          </div>

          <div class="selected-file" v-if="iiFile">
            Selected image: {{ iiFile.name }}
          </div>

          <div class="action-row wrap">
            <button
                class="btn-ghost"
                type="button"
                @click="runExtractExif"
                :disabled="busyKey === 'photo-exif' || !iiFile"
            >
              {{ busyKey === "photo-exif" ? "Reading EXIF..." : "Auto-fill from EXIF" }}
            </button>
            <button
                class="btn-primary"
                type="button"
                @click="submitImageIngest"
                :disabled="busyKey === 'photo'"
            >
              {{ busyKey === "photo" ? "Uploading image..." : "Ingest photo" }}
            </button>
          </div>
        </section>

        <section v-else-if="activeMode === 'file'" class="capture-panel">
          <div class="panel-header-row">
            <div class="title-with-tip">
              <h3>File upload</h3>
              <button
                  class="tooltip-trigger mini"
                  type="button"
                  aria-label="About file upload"
                  data-tip="Upload PDFs, scans, text files, spreadsheets, slides, or other common file formats into the space. Images are not allowed in this tab."
              >
                i
              </button>
            </div>
            <span class="mini-badge">File</span>
          </div>

          <div class="field-grid">
            <label class="field field-span-2">
              <span class="field-label">File</span>
              <input
                  class="input"
                  type="file"
                  accept=".pdf,.txt,.doc,.docx,.md,.rtf,.csv,.xls,.xlsx,.ppt,.pptx,.json"
                  @change="handleFileChange"
              />
            </label>

            <label class="field field-span-2">
              <span class="field-label">File ID (optional)</span>
              <input
                  v-model="fileUploadId"
                  class="input"
                  type="text"
                  placeholder="Leave blank to auto-generate"
              />
            </label>
          </div>

          <div class="selected-file" v-if="fileUploadFile">
            Selected file: {{ fileUploadFile.name }}
          </div>

          <div class="action-row">
            <button
                class="btn-primary"
                type="button"
                @click="submitFileUpload"
                :disabled="busyKey === 'file'"
            >
              {{ busyKey === "file" ? "Uploading file..." : "Upload file" }}
            </button>
          </div>
        </section>

        <section v-else class="capture-panel">
          <div class="panel-header-row">
            <div class="title-with-tip">
              <h3>Text</h3>
              <button
                  class="tooltip-trigger mini"
                  type="button"
                  aria-label="About text"
                  data-tip="Save typed text directly as searchable content."
              >
                i
              </button>
            </div>
            <span class="mini-badge">Text</span>
          </div>

          <div class="field-grid">
            <label class="field field-span-2">
              <span class="field-label">Text ID (optional)</span>
              <input
                  v-model="itDocId"
                  class="input"
                  type="text"
                  placeholder="Leave blank to auto-generate"
              />
            </label>

            <div class="field field-span-2">
              <span class="field-label">Text content</span>
              <textarea
                  v-model="itText"
                  class="textarea large"
                  rows="10"
                  placeholder="Write the memory, context, or interview notes here."
              />
            </div>
          </div>

          <div class="action-row">
            <button
                class="btn-primary"
                type="button"
                @click="submitTextIngest"
                :disabled="busyKey === 'text'"
            >
              {{ busyKey === "text" ? "Saving text..." : "Save text" }}
            </button>
          </div>
        </section>
      </article>
    </div>

    <div v-if="showPromptModal" class="modal-backdrop" @click.self="showPromptModal = false">
      <div class="prompt-modal">
        <div class="prompt-modal-head">
          <div>
            <h3>Choose a text prompt</h3>
            <p>Select one prompt to prefill the Text area.</p>
          </div>
          <button class="modal-close-button" type="button" @click="showPromptModal = false">
            ×
          </button>
        </div>

        <div class="prompt-modal-list">
          <button
              v-for="prompt in guidedPrompts"
              :key="prompt.title"
              type="button"
              class="prompt-modal-item"
              @click="choosePrompt(prompt)"
          >
            <strong>{{ prompt.title }}</strong>
            <span>{{ prompt.text }}</span>
          </button>
        </div>
      </div>
    </div>

    <transition name="notice-fade">
      <div v-if="noticeVisible" class="notice-popup" :class="noticeType">
        <div class="notice-content">
          <strong>{{ noticeTitle }}</strong>
          <p>{{ noticeMessage }}</p>
        </div>
        <button class="notice-close" type="button" @click="closeNotice">×</button>
      </div>
    </transition>
  </section>
</template>

<script setup>
import { useCapabilities } from "../../composables/useCapabilities";
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useTester } from "../../composables/tester/useTester.js";
import { markOnboardingStep } from "../../utils/onboarding.js";
import { getUploadSizeError } from "../../utils/uploadLimits.js";

const guidedPrompts = [
  {
    title: "Childhood home",
    text: "Tell the story of the place where you grew up, what it looked like, and what daily life felt like.",
  },
  {
    title: "First job",
    text: "Describe your first job or the first time you felt proud of your work.",
  },
  {
    title: "Family celebration",
    text: "Recall a family wedding, holiday, reunion, or festival that still feels vivid today.",
  },
  {
    title: "Advice to future generations",
    text: "What life lessons or values would you like younger family members to remember?",
  },
];

const modes = [
  { key: "audio", label: "Audio" },
  { key: "photo", label: "Photo" },
  { key: "file", label: "File" },
  { key: "text", label: "Text" },
];

const COMMON_FILE_EXTENSIONS = [
  "pdf",
  "txt",
  "doc",
  "docx",
  "md",
  "rtf",
  "csv",
  "xls",
  "xlsx",
  "ppt",
  "pptx",
  "json",
];

const activeMode = ref("text");
const busyKey = ref("");
const queueRefreshing = ref(false);
const showPromptModal = ref(false);

const audioUploadFile = ref(null);
const audioUploadId = ref("");

const fileUploadFile = ref(null);
const fileUploadId = ref("");

const noticeVisible = ref(false);
const noticeType = ref("success");
const noticeTitle = ref("");
const noticeMessage = ref("");
let noticeTimer = null;

const tester = useTester();
const capabilities = useCapabilities(tester);

const isViewer = computed(() => {
  const list = tester.spacesList?.value || [];
  const sid = tester.spaceId?.value || "";
  const space = list.find((s) => s.space_id === sid);
  return (space?.role || "").toLowerCase() === "viewer";
});

const {
  spaceId,
  spacesList,
  spacesLoading,
  doListSpaces,

  iiFile,
  iiAssetId,
  iiCaption,
  iiCapturedAt,
  iiAllowOverwrite,
  itDocId,
  itText,
  itMetaJson,
  itAllowOverwrite,
  ifFile,
  ifDocId,
  ifAllowOverwrite,

  assetsItems,
  documentsItems,
  audioAssets,
  globalError,

  setIngestImageFile,
  extractExifForIngestImage,
  doIngestImage,
  doIngestFile,
  doIngestText,

  doListSpaceAssets,
  doListSpaceDocuments,
  doListAudioAssets,
} = tester;

/* -----------------------------
   Normalize list payloads
------------------------------ */
function toRecordArray(value) {
  if (Array.isArray(value)) return value;
  if (Array.isArray(value?.items)) return value.items;
  if (Array.isArray(value?.results)) return value.results;
  if (Array.isArray(value?.rows)) return value.rows;
  if (Array.isArray(value?.data)) return value.data;
  return [];
}

const assetRecords = computed(() => toRecordArray(assetsItems.value));
const documentRecords = computed(() => toRecordArray(documentsItems.value));
const audioRecords = computed(() => toRecordArray(audioAssets.value));

/* -----------------------------
   Page computed values
------------------------------ */
const currentSpaceName = computed(() => {
  if (!spaceId.value) return "Not selected";
  const found = (spacesList.value || []).find((item) => item.space_id === spaceId.value);
  return found?.name || spaceId.value;
});

const imageCount = computed(() => {
  const assets = assetRecords.value;
  if (!assets.length) return 0;

  const tagged = dedupeRecords(assets.filter(isImageRecord));
  return tagged.length > 0 ? tagged.length : assets.length;
});

const fileCount = computed(() => {
  const docs = documentRecords.value;
  if (!docs.length) return 0;

  const explicitFiles = dedupeRecords(
      docs.filter((item) => isCommonFileRecord(item) && !isAudioRecord(item) && !isImageRecord(item) && !isTextOnlyRecord(item))
  );

  if (explicitFiles.length > 0) return explicitFiles.length;

  return dedupeRecords(
      docs.filter((item) => !isAudioRecord(item) && !isImageRecord(item) && !isTextOnlyRecord(item))
  ).length;
});

const audioCount = computed(() => {
  const merged = dedupeRecords([
    ...audioRecords.value.filter(isAudioRecord),
    ...documentRecords.value.filter(isAudioRecord),
    ...assetRecords.value.filter(isAudioRecord),
  ]);
  return merged.length;
});

/* -----------------------------
   Prompt helpers
------------------------------ */
function applyPrompt(prompt) {
  activeMode.value = "text";

  const currentText = String(itText.value || "").trim();
  const nextText = `${prompt.text}\n\n`;
  itText.value = currentText ? `${currentText}\n\n${nextText}` : nextText;

}

function choosePrompt(prompt) {
  applyPrompt(prompt);
  showPromptModal.value = false;
}

/* -----------------------------
   Popup notice
------------------------------ */
function closeNotice() {
  noticeVisible.value = false;
  if (noticeTimer) {
    window.clearTimeout(noticeTimer);
    noticeTimer = null;
  }
}

function showNotice(type, title, message) {
  closeNotice();
  noticeType.value = type;
  noticeTitle.value = title;
  noticeMessage.value = message;
  noticeVisible.value = true;
  noticeTimer = window.setTimeout(() => {
    noticeVisible.value = false;
    noticeTimer = null;
  }, 2600);
}

function showInvalidUpload(message) {
  showNotice("error", "Cannot upload", message);
}

/* -----------------------------
   Type helpers
------------------------------ */
function getFileExtension(name) {
  const fileName = String(name || "");
  const idx = fileName.lastIndexOf(".");
  if (idx < 0) return "";
  return fileName.slice(idx + 1).toLowerCase();
}

function getRecordKey(item) {
  return (
      item?.asset_id ||
      item?.document_id ||
      item?.id ||
      item?.raw_id ||
      item?.uuid ||
      item?.name ||
      item?.filename ||
      JSON.stringify(item)
  );
}

function dedupeRecords(records) {
  const map = new Map();
  for (const item of records || []) {
    map.set(getRecordKey(item), item);
  }
  return Array.from(map.values());
}

function extractRecordHint(item) {
  return [
    item?.mime_type,
    item?.content_type,
    item?.kind,
    item?.type,
    item?.filename,
    item?.file_name,
    item?.name,
    item?.title,
    item?.source,
    item?.path,
    item?.url,
  ]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();
}

function isImageFile(file) {
  if (!file) return false;
  const type = String(file.type || "").toLowerCase();
  const ext = getFileExtension(file.name);
  return type.startsWith("image/") || ["jpg", "jpeg", "png", "gif", "bmp", "webp", "svg"].includes(ext);
}

function isAudioFile(file) {
  if (!file) return false;
  const type = String(file.type || "").toLowerCase();
  const ext = getFileExtension(file.name);
  return (
      ext === "wav" &&
      (!type ||
          type === "audio/wav" ||
          type === "audio/x-wav" ||
          type === "audio/wave" ||
          type === "audio/vnd.wave" ||
          type === "application/octet-stream")
  );
}

function isAllowedCommonFile(file) {
  if (!file) return false;
  if (isImageFile(file) || isAudioFile(file)) return false;
  const ext = getFileExtension(file.name);
  return COMMON_FILE_EXTENSIONS.includes(ext);
}

function isImageRecord(item) {
  const hint = extractRecordHint(item);
  return (
      hint.includes("image/") ||
      /\.(jpg|jpeg|png|gif|bmp|webp|svg)\b/.test(hint) ||
      hint.includes(" photo") ||
      hint.startsWith("photo ")
  );
}

function isAudioRecord(item) {
  const hint = extractRecordHint(item);
  return (
      hint.includes("audio/") ||
      /\.(mp3|wav|m4a|aac|ogg|flac|webm)\b/.test(hint) ||
      hint.includes(" audio") ||
      hint.startsWith("audio ")
  );
}

function isCommonFileRecord(item) {
  const hint = extractRecordHint(item);
  return (
      /\.(pdf|txt|doc|docx|md|rtf|csv|xls|xlsx|ppt|pptx|json)\b/.test(hint) ||
      hint.includes("application/pdf") ||
      hint.includes("application/msword") ||
      hint.includes("officedocument") ||
      hint.includes("spreadsheet") ||
      hint.includes("presentation") ||
      hint.includes("text/plain") ||
      hint.includes("text/csv") ||
      hint.includes("application/json")
  );
}

function isTextOnlyRecord(item) {
  const hint = extractRecordHint(item);
  const hasRealFileSignal = isCommonFileRecord(item) || isImageRecord(item) || isAudioRecord(item);
  if (hasRealFileSignal) return false;

  return (
      hint.includes("text ingest") ||
      hint.includes("story") ||
      hint.includes("note") ||
      hint.includes("typed text") ||
      hint.includes("manual text")
  );
}

/* -----------------------------
   File handlers
------------------------------ */
function resetInputValue(event) {
  if (event?.target) {
    event.target.value = "";
  }
}

function handleAudioFileChange(event) {
  const file = event?.target?.files?.[0] || null;

  const sizeError = getUploadSizeError(file);
  if (sizeError) {
    audioUploadFile.value = null;
    audioUploadId.value = "";
    resetInputValue(event);
    showInvalidUpload(sizeError);
    return;
  }

  if (file && !isAudioFile(file)) {
    audioUploadFile.value = null;
    audioUploadId.value = "";
    resetInputValue(event);
    showInvalidUpload("This tab only accepts WAV audio files. Please choose a .wav file here.");
    return;
  }

  audioUploadFile.value = file;
}

function handleImageFileChange(event) {
  const file = event?.target?.files?.[0] || null;

  const sizeError = getUploadSizeError(file);
  if (sizeError) {
    setIngestImageFile(null);
    resetInputValue(event);
    showInvalidUpload(sizeError);
    return;
  }

  if (file && !isImageFile(file)) {
    setIngestImageFile(null);
    resetInputValue(event);
    showInvalidUpload("This tab only accepts image files. Please use the File tab for documents and the Audio tab for audio.");
    return;
  }

  setIngestImageFile(file);

}

function handleFileChange(event) {
  const file = event?.target?.files?.[0] || null;

  const sizeError = getUploadSizeError(file);
  if (sizeError) {
    fileUploadFile.value = null;
    fileUploadId.value = "";
    resetInputValue(event);
    showInvalidUpload(sizeError);
    return;
  }

  if (file && !isAllowedCommonFile(file)) {
    fileUploadFile.value = null;
    fileUploadId.value = "";
    resetInputValue(event);

    if (isImageFile(file)) {
      showInvalidUpload("Images cannot be uploaded in the File tab. Please use the Photo tab instead.");
    } else if (isAudioFile(file)) {
      showInvalidUpload("Audio files cannot be uploaded in the File tab. Please use the Audio tab instead.");
    } else {
      showInvalidUpload("This tab only accepts common file formats such as PDF, DOCX, TXT, XLSX, PPTX, CSV, MD, or JSON.");
    }
    return;
  }

  fileUploadFile.value = file;

}

function rawIdFromAnyId(value) {
  const id = String(value || "").trim();
  if (!id) return "";
  const sep = "::";
  const idx = id.indexOf(sep);
  return idx >= 0 ? id.slice(idx + sep.length).trim() : id;
}

function comparableIdSet(value) {
  const id = String(value || "").trim();
  const raw = rawIdFromAnyId(id);
  const set = new Set([id, raw].filter(Boolean));
  if (spaceId.value && raw) {
    set.add(`${spaceId.value}::${raw}`);
  }
  return set;
}

function recordIdSet(item, keys) {
  const set = new Set();
  for (const key of keys) {
    const value = String(item?.[key] || "").trim();
    if (!value) continue;
    set.add(value);
    const raw = rawIdFromAnyId(value);
    if (raw) set.add(raw);
  }
  return set;
}

function idSetsIntersect(a, b) {
  for (const value of a) {
    if (b.has(value)) return true;
  }
  return false;
}

function hasDuplicateDocumentId(documentId) {
  const target = comparableIdSet(documentId);
  if (!target.size) return false;

  return documentRecords.value.some((doc) => {
    const ids = recordIdSet(doc, ["id", "document_id", "document_id_canon", "document_id_raw", "raw_id"]);
    return idSetsIntersect(target, ids);
  });
}

function hasDuplicateAssetId(assetId) {
  const target = comparableIdSet(assetId);
  if (!target.size) return false;

  return assetRecords.value.some((asset) => {
    const ids = recordIdSet(asset, ["id", "asset_id", "asset_id_canon", "asset_id_raw", "raw_id"]);
    return idSetsIntersect(target, ids);
  });
}

function documentHasLinkedSourceAudio(documentId) {
  const target = comparableIdSet(documentId);
  if (!target.size) return false;

  const candidates = dedupeRecords([
    ...assetRecords.value,
    ...audioRecords.value,
  ]);

  return candidates.some((asset) => {
    if (!isAudioRecord(asset)) return false;
    const linkedDocIds = recordIdSet(asset, [
      "document_id",
      "document_id_canon",
      "document_id_raw",
      "linked_document_id",
      "linked_document_id_canon",
      "linked_document_id_raw",
      "audio_asset_document_id",
    ]);
    return idSetsIntersect(target, linkedDocIds);
  });
}

function describeDocumentIdConflictForAudio(id) {
  return (
      `Audio ID "${id}" is already used as an existing Document ID.\n\n` +
      "If that document still has a linked source audio file, continuing will replace the audio and regenerate the ASR transcript.\n" +
      "If the source audio was already deleted, the remaining transcript is now treated as a normal document, so you must delete or rename that document first, or choose a different Audio ID."
  );
}

function showDetachedAudioIdConflict(id) {
  showNotice(
      "error",
      "Audio ID is already used",
      `Audio ID "${id}" is already used by an existing document/transcript. Delete or rename that document first, or choose a different Audio ID.`
  );
}

function showAsrDocumentIngestConflict(id) {
  showNotice(
      "error",
      "Document ID belongs to ASR",
      `Document ID "${id}" belongs to an audio transcript. Edit the transcript directly, or re-upload audio with the same Audio ID.`
  );
}

function confirmDuplicateOverwrite(kind, id, options = {}) {
  const cleanId = String(id || "").trim();
  if (!cleanId) return true;

  const exists = kind === "asset" ? hasDuplicateAssetId(cleanId) : hasDuplicateDocumentId(cleanId);
  if (!exists) return true;

  const label = options.label || (kind === "asset" ? "Asset" : "Document");
  const message = options.message || (
      `${label} ID "${cleanId}" already exists in this space.\n\n` +
      "Continuing will overwrite the existing content with the same ID. Do you want to continue?"
  );

  return window.confirm(message);
}

/* -----------------------------
   Actions
------------------------------ */
async function runWithBusy(key, task, options = {}) {
  const { refreshAfter = false, successTitle = "Success", successMessage = "Saved successfully." } = options;

  if (busyKey.value) return;
  busyKey.value = key;
  globalError.value = "";

  try {
    await task();

    const taskError = String(globalError.value || "").trim();
    if (taskError) {
      showNotice("error", "Upload failed", taskError);
      return;
    }

    if (refreshAfter) {
      await refreshQueues();
    }

    showNotice("success", successTitle, successMessage);
    markOnboardingStep(tester.cfg.value, 1);
  } catch (error) {
    showNotice("error", "Upload failed", error?.message || "Please try again.");
  } finally {
    busyKey.value = "";
  }
}

async function submitAudioIngest() {
  if (!audioUploadFile.value) {
    showInvalidUpload("Please choose a WAV audio file before uploading.");
    return;
  }

  const sizeError = getUploadSizeError(audioUploadFile.value);
  if (sizeError) {
    showInvalidUpload(sizeError);
    return;
  }

  if (!isAudioFile(audioUploadFile.value)) {
    showInvalidUpload("This tab only accepts WAV audio files.");
    return;
  }

  const manualDocumentId = String(audioUploadId.value || "").trim();
  if (manualDocumentId && hasDuplicateDocumentId(manualDocumentId)) {
    if (!documentHasLinkedSourceAudio(manualDocumentId)) {
      showDetachedAudioIdConflict(manualDocumentId);
      return;
    }

    if (!confirmDuplicateOverwrite("document", manualDocumentId, {
      label: "Document",
      message: describeDocumentIdConflictForAudio(manualDocumentId),
    })) {
      showNotice("error", "Upload cancelled", "Please choose a different Audio ID or confirm overwrite.");
      return;
    }
  }

  ifAllowOverwrite.value = !!manualDocumentId && hasDuplicateDocumentId(manualDocumentId);
  try {
    await runWithBusy(
        "audio-upload",
        async () => {
          ifFile.value = audioUploadFile.value;
          ifDocId.value = manualDocumentId;
          await doIngestFile();
        },
        {
          refreshAfter: true,
          successTitle: "Audio uploaded",
          successMessage: "The audio file was added to the current space.",
        }
    );
  } finally {
    ifAllowOverwrite.value = false;
  }
}

async function runExtractExif() {
  if (!iiFile.value) {
    showInvalidUpload("Please choose an image file first.");
    return;
  }

  await runWithBusy(
      "photo-exif",
      async () => {
        await extractExifForIngestImage();
      },
      {
        successTitle: "EXIF loaded",
        successMessage: "Photo details were updated from EXIF data.",
      }
  );
}

async function submitImageIngest() {
  if (!iiFile.value) {
    showInvalidUpload("Please choose an image file before uploading.");
    return;
  }

  const sizeError = getUploadSizeError(iiFile.value);
  if (sizeError) {
    showInvalidUpload(sizeError);
    return;
  }

  const manualAssetId = String(iiAssetId.value || "").trim();
  if (manualAssetId && !confirmDuplicateOverwrite("asset", manualAssetId)) {
    showNotice("error", "Upload cancelled", "Please choose a different Asset ID or confirm overwrite.");
    return;
  }

  iiAllowOverwrite.value = !!manualAssetId && hasDuplicateAssetId(manualAssetId);
  try {
    await runWithBusy(
        "photo",
        async () => {
          await doIngestImage();
        },
        {
          refreshAfter: true,
          successTitle: "Photo uploaded",
          successMessage: "The photo was added to the current space.",
        }
    );
  } finally {
    iiAllowOverwrite.value = false;
  }
}

async function submitFileUpload() {
  if (!fileUploadFile.value) {
    showInvalidUpload("Please choose a file before uploading.");
    return;
  }

  const sizeError = getUploadSizeError(fileUploadFile.value);
  if (sizeError) {
    showInvalidUpload(sizeError);
    return;
  }

  if (!isAllowedCommonFile(fileUploadFile.value)) {
    if (isImageFile(fileUploadFile.value)) {
      showInvalidUpload("Images cannot be uploaded in the File tab. Please use the Photo tab instead.");
    } else if (isAudioFile(fileUploadFile.value)) {
      showInvalidUpload("Audio files cannot be uploaded in the File tab. Please use the Audio tab instead.");
    } else {
      showInvalidUpload("This tab only accepts common file formats such as PDF, DOCX, TXT, XLSX, PPTX, CSV, MD, or JSON.");
    }
    return;
  }

  const manualDocumentId = String(fileUploadId.value || "").trim();
  if (manualDocumentId && documentHasLinkedSourceAudio(manualDocumentId)) {
    showAsrDocumentIngestConflict(manualDocumentId);
    return;
  }

  if (manualDocumentId && !confirmDuplicateOverwrite("document", manualDocumentId)) {
    showNotice("error", "Upload cancelled", "Please choose a different File ID or confirm overwrite.");
    return;
  }

  ifAllowOverwrite.value = !!manualDocumentId && hasDuplicateDocumentId(manualDocumentId);
  try {
    await runWithBusy(
        "file",
        async () => {
          ifFile.value = fileUploadFile.value;
          ifDocId.value = manualDocumentId;
          await doIngestFile();
        },
        {
          refreshAfter: true,
          successTitle: "File uploaded",
          successMessage: "The file was added to the current space.",
        }
    );
  } finally {
    ifAllowOverwrite.value = false;
  }
}

async function submitTextIngest() {
  if (!String(itText.value || "").trim()) {
    showInvalidUpload("Please enter some text before saving.");
    return;
  }

  const manualDocumentId = String(itDocId.value || "").trim();
  if (manualDocumentId && documentHasLinkedSourceAudio(manualDocumentId)) {
    showAsrDocumentIngestConflict(manualDocumentId);
    return;
  }

  if (manualDocumentId && !confirmDuplicateOverwrite("document", manualDocumentId)) {
    showNotice("error", "Save cancelled", "Please choose a different Text ID or confirm overwrite.");
    return;
  }

  itAllowOverwrite.value = !!manualDocumentId && hasDuplicateDocumentId(manualDocumentId);
  try {
    await runWithBusy(
        "text",
        async () => {
          itDocId.value = manualDocumentId;
          itMetaJson.value = "{}";
          await doIngestText();
        },
        {
          refreshAfter: true,
          successTitle: "Text saved",
          successMessage: "The text entry was added to the current space.",
        }
    );
  } finally {
    itAllowOverwrite.value = false;
  }
}

async function loadSpaces() {
  await doListSpaces();
}

async function refreshQueues() {
  if (queueRefreshing.value) return;
  queueRefreshing.value = true;

  try {
    const tasks = [];

    if (spaceId.value) {
      tasks.push(doListSpaceAssets());
      tasks.push(doListSpaceDocuments());
    }

    tasks.push(doListAudioAssets());

    await Promise.allSettled(tasks);
  } finally {
    queueRefreshing.value = false;
  }
}

/* -----------------------------
   Lifecycle
------------------------------ */
watch(
    () => spaceId.value,
    async (newValue, oldValue) => {
      if (!newValue || newValue === oldValue) return;
      await refreshQueues();
    }
);

onMounted(async () => {
  // Capture page treats IDs as optional. Clear the tester default so blank text ingest uses backend auto-id.
  if (itDocId.value === "doc-001") {
    itDocId.value = "";
  }

  if (!spacesList.value?.length) {
    await loadSpaces();
  }

  await refreshQueues();
});

onBeforeUnmount(() => {
  closeNotice();
});
</script>

<style scoped>
.capture-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.page-intro {
  display: flex;
  justify-content: space-between;
  gap: 18px;
  align-items: flex-start;
}

.page-intro h1 {
  margin: 0;
  font-size: 2rem;
  line-height: 1.2;
}

.top-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.status-strip-card {
  padding: 16px 20px;
}

.strip-head {
  margin-bottom: 12px;
}

.status-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.capture-main-grid {
  display: grid;
  grid-template-columns: 0.92fr 1.48fr;
  gap: 18px;
}

.panel-card {
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.04);
}

.card-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}

.card-head.compact {
  margin-bottom: 14px;
}

.panel-card h2,
.panel-card h3,
.panel-card h4 {
  margin: 0;
}

.tips-box,
.capture-panel,
.prompt-launch-box,
.summary-tile {
  background: #f8fbff;
  border: 1px solid #dff1ea;
  border-radius: 18px;
}

.tips-box,
.capture-panel,
.prompt-launch-box {
  padding: 14px;
}

.summary-tile {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.summary-tile strong {
  font-size: 1.05rem;
  color: #18322c;
}

.title-with-tip,
.label-with-tip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  position: relative;
}

.tooltip-trigger {
  width: 26px;
  height: 26px;
  border-radius: 999px;
  border: 1px solid #b6e2d2;
  background: #f0faf6;
  color: #2f8f71;
  font-size: 0.86rem;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  position: relative;
  cursor: help;
  padding: 0;
}

.tooltip-trigger.mini {
  width: 22px;
  height: 22px;
  font-size: 0.76rem;
}

.tooltip-trigger::after {
  content: attr(data-tip);
  position: absolute;
  left: 50%;
  bottom: calc(100% + 10px);
  transform: translateX(-50%);
  min-width: 220px;
  max-width: 320px;
  padding: 10px 12px;
  border-radius: 12px;
  background: #18322c;
  color: #ffffff;
  font-size: 0.8rem;
  line-height: 1.5;
  text-align: left;
  white-space: normal;
  opacity: 0;
  visibility: hidden;
  pointer-events: none;
  box-shadow: 0 16px 36px rgba(15, 23, 42, 0.18);
  z-index: 20;
}

.tooltip-trigger::before {
  content: "";
  position: absolute;
  left: 50%;
  bottom: calc(100% + 4px);
  transform: translateX(-50%);
  border-width: 6px;
  border-style: solid;
  border-color: #18322c transparent transparent transparent;
  opacity: 0;
  visibility: hidden;
  pointer-events: none;
  z-index: 21;
}

.tooltip-trigger:hover::after,
.tooltip-trigger:hover::before,
.tooltip-trigger:focus-visible::after,
.tooltip-trigger:focus-visible::before {
  opacity: 1;
  visibility: visible;
}

.prompt-launch-box {
  display: flex;
  flex-direction: column;
  gap: 14px;
  margin: 16px 0;
}

.tips-box ul {
  margin: 10px 0 0;
  padding-left: 18px;
  color: #334155;
  line-height: 1.7;
}

.mode-switcher {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.mode-chip {
  border: 1px solid #b6e2d2;
  background: #f0faf6;
  color: #267a5e;
  border-radius: 999px;
  padding: 9px 14px;
  font-size: 0.92rem;
  font-weight: 600;
  cursor: pointer;
  transition: 0.18s ease;
}

.mode-chip:hover {
  background: #dff1ea;
}

.mode-chip.active {
  background: #2f8f71;
  border-color: #2f8f71;
  color: #ffffff;
  box-shadow: 0 10px 24px rgba(47, 143, 113, 0.22);
}

.capture-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.panel-header-row {
  display: flex;
  justify-content: space-between;
  gap: 14px;
  align-items: flex-start;
}

.mini-badge {
  flex: 0 0 auto;
  background: #dff1ea;
  color: #267a5e;
  border-radius: 999px;
  padding: 7px 10px;
  font-size: 0.74rem;
  font-weight: 800;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.field-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.field-span-2 {
  grid-column: span 2;
}

.field-label,
.summary-label {
  font-size: 0.88rem;
  font-weight: 700;
  color: #334155;
}

.input,
.textarea,
select {
  width: 100%;
  border: 1px solid #b6e2d2;
  border-radius: 14px;
  padding: 11px 12px;
  font: inherit;
  background-color: #ffffff;
  color: #18322c;
  box-sizing: border-box;
}

select.input,
select {
  appearance: none;
  -webkit-appearance: none;
  -moz-appearance: none;
  background-color: #ffffff;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'%3E%3Cpath fill='%23475569' d='M2 4l4 4 4-4'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 12px center;
  background-size: 12px;
  padding-right: 32px;
  cursor: pointer;
}

.textarea {
  resize: vertical;
  min-height: 110px;
}

.textarea.large {
  min-height: 220px;
}

.input:focus,
.textarea:focus,
select:focus {
  outline: none;
  border-color: #4ea785;
  box-shadow: 0 0 0 4px rgba(59, 130, 246, 0.14);
}

.selected-file {
  font-size: 0.9rem;
  color: #1e3a8a;
  background: #f0faf6;
  border: 1px solid #b6e2d2;
  border-radius: 14px;
  padding: 10px 12px;
}

.action-row {
  display: flex;
  gap: 10px;
  align-items: center;
}

.action-row.wrap {
  flex-wrap: wrap;
}

.text-button,
.modal-close-button,
.prompt-modal-item,
.notice-close {
  border: none;
  cursor: pointer;
  font: inherit;
}

.btn-ghost {
  background: #f0faf6;
  color: #2f8f71;
  border: 1px solid #b6e2d2;
}

.btn-ghost:hover {
  background: #dff1ea;
}

.text-button {
  background: transparent;
  color: #2f8f71;
  padding: 0;
  font-weight: 600;
}

.modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.42);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  z-index: 40;
}

.prompt-modal {
  width: 100%;
  max-width: 620px;
  background: #ffffff;
  border-radius: 24px;
  border: 1px solid #dff1ea;
  box-shadow: 0 24px 60px rgba(15, 23, 42, 0.18);
  padding: 20px;
}

.prompt-modal-head {
  display: flex;
  justify-content: space-between;
  gap: 14px;
  align-items: flex-start;
  margin-bottom: 16px;
}

.prompt-modal-head h3 {
  margin: 0;
}

.prompt-modal-head p {
  margin: 8px 0 0;
  color: #475569;
  line-height: 1.6;
}

.modal-close-button {
  width: 40px;
  height: 40px;
  border-radius: 999px;
  background: #f0faf6;
  color: #2f8f71;
  font-size: 1.4rem;
  line-height: 1;
}

.prompt-modal-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.prompt-modal-item {
  width: 100%;
  text-align: left;
  background: #f8fbff;
  border: 1px solid #dff1ea;
  border-radius: 18px;
  padding: 14px;
  transition: 0.18s ease;
}

.prompt-modal-item:hover {
  transform: translateY(-1px);
  border-color: #a7d7c5;
  box-shadow: 0 10px 24px rgba(47, 143, 113, 0.08);
}

.prompt-modal-item strong {
  display: block;
  margin-bottom: 6px;
  color: #18322c;
}

.prompt-modal-item span {
  display: block;
  color: #475569;
  line-height: 1.6;
}

.notice-popup {
  position: fixed;
  right: 20px;
  bottom: 20px;
  z-index: 50;
  min-width: 280px;
  max-width: 380px;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 18px;
  box-shadow: 0 16px 40px rgba(15, 23, 42, 0.16);
  border: 1px solid transparent;
}

.notice-popup.success {
  background: #f0faf6;
  border-color: #b6e2d2;
}

.notice-popup.error {
  background: #fef2f2;
  border-color: #fecaca;
}

.notice-content strong {
  display: block;
  margin-bottom: 4px;
  color: #18322c;
}

.notice-content p {
  margin: 0;
  color: #475569;
  line-height: 1.5;
}

.notice-close {
  background: transparent;
  color: #475569;
  font-size: 1.1rem;
  line-height: 1;
  padding: 0;
}

.notice-fade-enter-active,
.notice-fade-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.notice-fade-enter-from,
.notice-fade-leave-to {
  opacity: 0;
  transform: translateY(8px);
}

@media (max-width: 1240px) {
  .capture-main-grid {
    grid-template-columns: 1fr;
  }

  .page-intro {
    flex-direction: column;
  }
}

@media (max-width: 900px) {
  .status-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .field-grid,
  .status-strip {
    grid-template-columns: 1fr;
  }

  .field-span-2 {
    grid-column: span 1;
  }

  .prompt-modal {
    padding: 16px;
  }

  .tooltip-trigger::after {
    min-width: 180px;
    max-width: 240px;
  }

  .notice-popup {
    left: 16px;
    right: 16px;
    bottom: 16px;
    min-width: 0;
    max-width: none;
  }
}
</style>
