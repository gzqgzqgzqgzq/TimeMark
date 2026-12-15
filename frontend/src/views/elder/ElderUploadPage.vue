<template>
  <section class="elder-upload-page">
    <div v-if="isViewer" class="permission-banner">
      <p><strong>Insufficient Role</strong> — You are viewing this page as a Viewer. Upload features require Editor or Owner permissions.</p>
    </div>
    <div class="upload-card">
      <div class="upload-header">
        <h2>Upload</h2>
        <p>
          Drag a file here, or click the box to choose a file.
          Images and documents will be uploaded automatically.
        </p>
      </div>

      <label
          class="upload-dropzone"
          :class="{
          dragging: isDragging,
          busy: uploading,
        }"
          @dragenter.prevent="onDragEnter"
          @dragover.prevent="onDragOver"
          @dragleave.prevent="onDragLeave"
          @drop.prevent="onDrop"
      >
        <input
            ref="fileInput"
            class="file-input"
            type="file"
            :disabled="uploading"
            @change="onFileChange"
        />

        <div class="dropzone-content">
          <div class="dropzone-icon">
            <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
          </div>

          <h3>
            {{ uploading ? "Uploading..." : "Click to choose a file" }}
          </h3>

          <p v-if="selectedFileName && !uploading" class="selected-file">
            Selected: <strong>{{ selectedFileName }}</strong>
          </p>
          <p v-else class="dropzone-text">
            You can also drag and drop a file here.
          </p>

          <span class="dropzone-hint">
            Images, PDF, DOCX, TXT, and other common formats
          </span>
        </div>
      </label>

      <div class="upload-actions">
        <button
            class="primary-btn"
            type="button"
            :disabled="uploading || !pendingFile"
            @click="uploadSelectedFile"
        >
          {{ uploading ? "Uploading..." : "Upload file" }}
        </button>

        <button
            class="secondary-btn"
            type="button"
            :disabled="uploading || !pendingFile"
            @click="clearSelectedFile"
        >
          Clear
        </button>
      </div>

      <div v-if="statusMessage" class="status-card success">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 11.08V12a10 10 0 11-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
        {{ statusMessage }}
      </div>

      <div v-if="friendlyError" class="status-card error">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>
        {{ friendlyError }}
      </div>

      <div v-if="uploadSummary.length" class="summary-card">
        <h3>Latest upload result</h3>
        <ul>
          <li v-for="item in uploadSummary" :key="item.label">
            <span class="summary-label">{{ item.label }}</span>
            <span class="summary-value">{{ item.value }}</span>
          </li>
        </ul>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useTester } from "../../composables/useTester";
import { getUploadSizeError } from "../../utils/uploadLimits.js";

const tester = useTester();

const isViewer = computed(() => {
  const list = tester.spacesList?.value || [];
  const sid = tester.spaceId?.value || "";
  const space = list.find((s) => s.space_id === sid);
  return (space?.role || "").toLowerCase() === "viewer";
});

const fileInput = ref(null);
const pendingFile = ref(null);
const uploading = ref(false);
const isDragging = ref(false);
const statusMessage = ref("");

const selectedFileName = computed(() => pendingFile.value?.name || "");

const friendlyError = computed(() => {
  return tester.globalError?.value || "";
});

const uploadSummary = computed(() => {
  const data = tester.lastJson?.value;
  if (!data || typeof data !== "object") return [];

  const candidates = [
    ["Status", data.status || data.result || (data.ok ? "success" : "")],
    ["Document ID", data.document_id || data.documentId || ""],
    ["Asset ID", data.asset_id || data.assetId || ""],
    ["Message", data.message || data.detail || ""],
    ["File name", data.filename || data.name || ""],
  ];

  return candidates
      .filter(([, value]) => value !== undefined && value !== null && String(value).trim() !== "")
      .map(([label, value]) => ({
        label,
        value: String(value),
      }));
});

watch(
    () => tester.lastJson?.value,
    (value) => {
      if (!value || typeof value !== "object") return;

      const hasUsefulResult =
          value.ok ||
          value.document_id ||
          value.asset_id ||
          value.message ||
          value.detail;

      if (hasUsefulResult) {
        statusMessage.value = "Upload completed successfully.";
      }
    }
);

function clearMessages() {
  statusMessage.value = "";
  if (typeof tester.clearLast === "function") {
    tester.clearLast();
  } else {
    if (tester.globalError) tester.globalError.value = "";
    if (tester.lastJson) tester.lastJson.value = null;
  }
}

function setPendingFile(file) {
  if (!file) return;
  const sizeError = getUploadSizeError(file);
  if (sizeError) {
    pendingFile.value = null;
    clearMessages();
    if (tester.globalError) tester.globalError.value = sizeError;
    if (fileInput.value) fileInput.value.value = "";
    return;
  }
  pendingFile.value = file;
  clearMessages();
}

function clearSelectedFile() {
  pendingFile.value = null;
  statusMessage.value = "";
  if (fileInput.value) {
    fileInput.value.value = "";
  }
  if (typeof tester.clearLast === "function") {
    tester.clearLast();
  }
}

function onFileChange(event) {
  const file = event.target.files?.[0];
  if (!file) return;
  setPendingFile(file);
}

function onDragEnter() {
  if (uploading.value) return;
  isDragging.value = true;
}

function onDragOver() {
  if (uploading.value) return;
  isDragging.value = true;
}

function onDragLeave(event) {
  if (uploading.value) return;

  const current = event.currentTarget;
  const related = event.relatedTarget;

  if (current && related && current.contains(related)) return;
  isDragging.value = false;
}

function onDrop(event) {
  if (uploading.value) return;
  isDragging.value = false;

  const file = event.dataTransfer?.files?.[0];
  if (!file) return;

  setPendingFile(file);
}



function isImageFile(file) {
  if (!file) return false;

  const mime = String(file.type || "").toLowerCase();
  if (mime.startsWith("image/")) return true;

  const name = String(file.name || "").toLowerCase();
  return /\.(png|jpg|jpeg|gif|webp|bmp|svg|heic|heif)$/i.test(name);
}


function makeDocumentId(file, prefix = "doc") {
  const rawName = String(file?.name || "file")
      .toLowerCase()
      .replace(/\.[^.]+$/, "")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 24);

  const safeName = rawName || "file";
  const stamp = Date.now();
  const rand = Math.random().toString(36).slice(2, 8);

  return `${prefix}-${safeName}-${stamp}-${rand}`;
}
async function uploadSelectedFile() {
  if (!pendingFile.value || uploading.value) return;

  if (!tester.spaceId?.value) {
    if (tester.globalError) {
      tester.globalError.value =
          "No active space was found. Please sign in again before uploading.";
    }
    return;
  }

  uploading.value = true;
  clearMessages();

  try {
    const file = pendingFile.value;
    const sizeError = getUploadSizeError(file);
    if (sizeError) {
      if (tester.globalError) tester.globalError.value = sizeError;
      return;
    }

    if (isImageFile(file)) {
      if (typeof tester.setIngestImageFile === "function") {
        tester.setIngestImageFile(file);
      } else if (tester.iiFile) {
        tester.iiFile.value = file;
      }

      if (tester.iiCaption) tester.iiCaption.value = "";
      if (tester.iiDocId) tester.iiDocId.value = "";
      if (tester.iiAssetId) tester.iiAssetId.value = "";
      if (tester.iiCapturedAt) tester.iiCapturedAt.value = "";

      await tester.doIngestImage();
    } else {
      const generatedDocId = makeDocumentId(file, "file-doc");
      if (tester.ifFile) tester.ifFile.value = file;
      if (tester.ifDocId) tester.ifDocId.value = generatedDocId;

      await tester.doIngestFile();
    }

    if (!tester.globalError?.value) {
      statusMessage.value = "Upload completed successfully.";
      pendingFile.value = null;

      if (fileInput.value) {
        fileInput.value.value = "";
      }
    }
  } finally {
    uploading.value = false;
  }
}
</script>

<style scoped>
.elder-upload-page {
  display: flex;
  flex-direction: column;
  gap: 0;
}

.upload-card {
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 28px;
  padding: 32px;
  box-shadow: 0 14px 36px rgba(20, 42, 35, 0.08);
  backdrop-filter: blur(8px);
}

.upload-header h2 {
  margin: 0 0 8px;
  font-size: 28px;
  font-weight: 800;
  color: #18322c;
  letter-spacing: -0.02em;
}

.upload-header p {
  margin: 0;
  font-size: 17px;
  line-height: 1.7;
  color: #55746c;
}

/* ---------- Dropzone ---------- */
.upload-dropzone {
  margin-top: 24px;
  display: block;
  border: 2px dashed rgba(24, 50, 44, 0.15);
  border-radius: 22px;
  background: rgba(223, 241, 234, 0.15);
  min-height: 260px;
  cursor: pointer;
  transition: border-color 0.2s ease, background 0.2s ease, box-shadow 0.2s ease;
}

.upload-dropzone:hover {
  border-color: #2f8f71;
  background: rgba(223, 241, 234, 0.28);
}

.upload-dropzone.dragging {
  border-color: #2f8f71;
  background: #dff1ea;
  box-shadow: 0 0 0 4px rgba(47, 143, 113, 0.12);
}

.upload-dropzone.busy {
  opacity: 0.7;
  cursor: progress;
}

.file-input {
  display: none;
}

.dropzone-content {
  min-height: 260px;
  padding: 32px 20px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 8px;
}

.dropzone-icon {
  width: 64px;
  height: 64px;
  border-radius: 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #dff1ea;
  color: #2f8f71;
  margin-bottom: 6px;
}

.dropzone-content h3 {
  margin: 0;
  font-size: 22px;
  font-weight: 700;
  color: #18322c;
}

.dropzone-text,
.selected-file {
  margin: 0;
  font-size: 16px;
  line-height: 1.6;
  color: #55746c;
}

.dropzone-hint {
  display: inline-block;
  margin-top: 6px;
  font-size: 14px;
  color: #94a3b8;
}

/* ---------- Actions ---------- */
.upload-actions {
  margin-top: 20px;
  display: flex;
  gap: 10px;
}

.primary-btn,
.secondary-btn {
  min-height: 50px;
  padding: 0 28px;
  border-radius: 14px;
  font-size: 17px;
  font-weight: 700;
  cursor: pointer;
  transition: transform 0.15s ease, box-shadow 0.15s ease, background 0.15s ease, border-color 0.15s ease;
}

.primary-btn {
  border: none;
  background: linear-gradient(135deg, #2f8f71, #4ea785);
  color: #ffffff;
  box-shadow: 0 4px 14px rgba(47, 143, 113, 0.23);
}

.primary-btn:hover:not(:disabled) {
  box-shadow: 0 6px 20px rgba(47, 143, 113, 0.28);
  transform: translateY(-1px);
}

.secondary-btn {
  border: 1px solid rgba(24, 50, 44, 0.1);
  background: rgba(255, 255, 255, 0.88);
  color: #55746c;
}

.secondary-btn:hover:not(:disabled) {
  border-color: rgba(24, 50, 44, 0.18);
  color: #18322c;
}

.primary-btn:disabled,
.secondary-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

/* ---------- Status ---------- */
.status-card,
.summary-card {
  margin-top: 20px;
  border-radius: 16px;
  padding: 16px 18px;
}

.status-card {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  font-size: 16px;
  line-height: 1.6;
}

.status-card svg {
  flex-shrink: 0;
  margin-top: 1px;
}

.status-card.success {
  background: #dff1ea;
  border: 1px solid #a7d7c5;
  color: #1f6d56;
}

.status-card.error {
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #b91c1c;
}

/* ---------- Summary ---------- */
.summary-card {
  background: rgba(223, 241, 234, 0.15);
  border: 1px solid rgba(24, 50, 44, 0.08);
}

.summary-card h3 {
  margin: 0 0 12px;
  font-size: 18px;
  font-weight: 700;
  color: #18322c;
}

.summary-card ul {
  list-style: none;
  padding: 0;
  margin: 0;
  display: grid;
  gap: 8px;
}

.summary-card li {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 15px;
  line-height: 1.6;
}

.summary-label {
  font-weight: 700;
  color: #18322c;
  min-width: 100px;
}

.summary-value {
  color: #55746c;
  word-break: break-word;
}

@media (max-width: 640px) {
  .upload-card {
    padding: 24px 20px;
  }

  .upload-actions {
    flex-direction: column;
  }
}
</style>
