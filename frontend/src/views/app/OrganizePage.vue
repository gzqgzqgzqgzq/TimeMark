<template>
  <section class="organize-page">
    <div class="page-intro">
      <p class="kicker">Organize</p>
      <h1>Browse and manage your uploaded memories</h1>
      <p>
        View everything stored in the current space, inspect details, and clean up items you no
        longer need.
      </p>
    </div>

    <div class="summary-grid">
      <article
          class="summary-card"
          :class="{ active: activeFilter === 'image' }"
          role="button"
          tabindex="0"
          @click="toggleFilter('image')"
          @keydown.enter.prevent="toggleFilter('image')"
      >
        <strong>{{ imageAssets.length }}</strong>
        <span>images</span>
      </article>
      <article
          class="summary-card"
          :class="{ active: activeFilter === 'file' }"
          role="button"
          tabindex="0"
          @click="toggleFilter('file')"
          @keydown.enter.prevent="toggleFilter('file')"
      >
        <strong>{{ fileAssets.length }}</strong>
        <span>files</span>
      </article>
      <article
          class="summary-card"
          :class="{ active: activeFilter === 'audio' }"
          role="button"
          tabindex="0"
          @click="toggleFilter('audio')"
          @keydown.enter.prevent="toggleFilter('audio')"
      >
        <strong>{{ audioAssets.length }}</strong>
        <span>audio</span>
      </article>
      <article
          class="summary-card"
          :class="{ active: activeFilter === 'all' }"
          role="button"
          tabindex="0"
          @click="toggleFilter('all')"
          @keydown.enter.prevent="toggleFilter('all')"
      >
        <strong>{{ totalCount }}</strong>
        <span>total items</span>
      </article>
    </div>

    <div class="organize-grid">
      <!-- Left: memory list -->
      <aside class="panel-card list-card">
        <div class="card-header">
          <div>
            <p class="kicker">Memory list</p>
            <h2>Uploaded memories</h2>
          </div>
          <button
              class="refresh-btn"
              type="button"
              :disabled="loading"
              @click="loadAll"
          >
            {{ loading ? "Loading..." : "Refresh" }}
          </button>
        </div>

        <div class="filter-row">
          <button
              v-for="f in filters"
              :key="f.key"
              class="filter-chip"
              :class="{ active: activeFilter === f.key }"
              type="button"
              @click="activeFilter = f.key"
          >
            {{ f.label }}
          </button>
        </div>

        <div class="search-row">
          <input
              v-model="searchQuery"
              type="text"
              placeholder="Filter by ID, path, or type..."
              class="search-input"
          />
        </div>

        <div v-if="errorMsg" class="error-box">
          {{ errorMsg }}
        </div>

        <div v-else-if="loading" class="empty-state">
          Loading memories from this space...
        </div>

        <div v-else-if="allItems.length === 0" class="empty-state">
          No memories found in this space. Upload some files to get started.
        </div>

        <div v-else-if="filteredItems.length === 0" class="empty-state">
          No {{ activeFilter === 'all' ? '' : activeFilter + ' ' }}items match your filter.
        </div>

        <div v-else ref="queueListEl" class="queue-list">
          <button
              v-for="item in filteredItems"
              :key="item._id"
              class="queue-item"
              :class="{ active: selectedId === item._id }"
              type="button"
              @click="selectItem(item)"
          >
            <div
                class="queue-thumb"
                v-if="item._kind === 'image'"
                :data-preview-asset-id="item._id"
            >
              <img
                  v-if="imagePreviews[item._id] && imagePreviews[item._id].objectUrl"
                  :src="imagePreviews[item._id].objectUrl"
                  :alt="displayLabel(item)"
              />
              <span v-else class="thumb-placeholder">IMG</span>
            </div>
            <div class="queue-thumb audio" v-else-if="item._kind === 'audio'">
              <span>AUD</span>
            </div>
            <div class="queue-thumb file" v-else>
              <span>{{ item._ext || "FILE" }}</span>
            </div>

            <div class="queue-info">
              <span class="queue-title">{{ item._id }}</span>
              <span class="queue-meta">
                <template v-if="item._caption">{{ item._caption }}</template>
              </span>
            </div>
          </button>
        </div>

        <p v-if="filteredItems.length > 0" class="list-footer-text">
          Showing {{ filteredItems.length }} of {{ allItems.length }} items
        </p>
      </aside>

      <!-- Center: detail panel -->
      <article class="panel-card detail-card">
        <div v-if="!selectedItem" class="empty-state large">
          <strong>No memory selected</strong>
          <p>Click an item on the left to view and edit its details.</p>
        </div>

        <template v-else>
          <div class="card-header">
            <div>
              <p class="kicker">{{ selectedItem._kind }} detail</p>
            </div>
            <span class="status-badge" :class="selectedItem._kind">
              {{ selectedItem._kind }}
            </span>
          </div>

          <!-- Image preview -->
          <div v-if="selectedItem._kind === 'image'" class="detail-preview">
            <img
                v-if="selectedPreviewUrl"
                :src="selectedPreviewUrl"
                :alt="displayLabel(selectedItem)"
            />
            <div v-else class="preview-fallback">
              {{ selectedPreviewError || "Loading preview..." }}
            </div>
          </div>

          <!-- Audio player -->
          <div v-if="selectedItem._kind === 'audio' && selectedPreviewUrl" class="audio-preview">
            <audio controls :src="selectedPreviewUrl" class="audio-player" />
          </div>

          <div class="detail-sections">
            <!-- Editable fields -->
            <section v-if="canEdit" class="detail-block">
              <div class="block-header">
                <h3>Edit</h3>
                <span class="soft-pill editable">Editable</span>
              </div>

              <div class="field">
                <label>ID</label>
                <input
                    type="text"
                    :value="selectedItem._id"
                    readonly
                />
              </div>

              <div class="field">
                <label>{{ selectedItem._source === 'document' ? 'Original Text' : 'Caption' }}</label>
                <textarea
                    v-model="editNote"
                    :rows="selectedItem._source === 'document' ? 8 : 3"
                    :placeholder="selectedItem._source === 'document' ? 'Loading original text...' : 'Caption and story context from upload...'"
                />
              </div>

              <p class="edit-hint">
                {{ selectedItem._source === 'document'
                  ? 'This is the full text content of the document. Edits will re-chunk and re-embed the text.'
                  : 'Caption is pre-filled from the upload caption. Edits are saved to the server.'
                }}
              </p>

              <div class="edit-actions">
                <button
                    class="save-btn"
                    type="button"
                    :disabled="!hasEditChanges || savingEdit"
                    @click="saveEdit"
                >
                  {{ savingEdit ? "Saving..." : (savedMsg || "Save changes") }}
                </button>
              </div>
            </section>

            <!-- Read-only metadata -->
            <section class="detail-block">
              <div class="block-header">
                <h3>Metadata</h3>
                <span class="soft-pill">{{ selectedItem._kind }}</span>
              </div>

              <div class="field-grid">
                <div class="field">
                  <label>ID</label>
                  <input type="text" :value="selectedItem._id" readonly />
                </div>

                <div v-if="selectedItem.mime || selectedItem.mime_type" class="field">
                  <label>MIME type</label>
                  <input type="text" :value="selectedItem.mime || selectedItem.mime_type" readonly />
                </div>

                <div v-if="selectedItem.path" class="field">
                  <label>Path</label>
                  <input type="text" :value="selectedItem.path" readonly />
                </div>

                <div v-if="selectedItem.storage_backend" class="field">
                  <label>Storage backend</label>
                  <input type="text" :value="selectedItem.storage_backend" readonly />
                </div>

                <div v-if="selectedItem.captured_at" class="field">
                  <label>Captured at</label>
                  <input type="text" :value="formatDate(selectedItem.captured_at)" readonly />
                </div>

                <div v-if="selectedItem.created_at" class="field">
                  <label>Created at</label>
                  <input type="text" :value="formatDate(selectedItem.created_at)" readonly />
                </div>

                <div v-if="selectedItem.source_type" class="field">
                  <label>Source type</label>
                  <input type="text" :value="selectedItem.source_type" readonly />
                </div>

                <div v-if="selectedItem.content_hash" class="field">
                  <label>Content hash</label>
                  <input type="text" :value="selectedItem.content_hash" readonly class="mono" />
                </div>

                <div v-if="selectedItem.document_id" class="field">
                  <label>Linked document ID</label>
                  <input type="text" :value="selectedItem.document_id" readonly />
                </div>
              </div>
            </section>

            <section v-if="selectedItem.metadata_json" class="detail-block">
              <div class="block-header">
                <h3>Document metadata</h3>
                <span class="soft-pill">JSON</span>
              </div>
              <pre class="json-block">{{ formatJson(selectedItem.metadata_json) }}</pre>
            </section>

            <section v-if="canEdit" class="detail-block">
              <div class="block-header">
                <h3>Actions</h3>
                <span class="soft-pill warning">Manage</span>
              </div>

              <div class="action-info">
                <p>
                  You can remove this item from the space. This action cannot be undone.
                </p>
              </div>
            </section>
          </div>

          <div v-if="canEdit" class="action-row">
            <button
                v-if="selectedItem.url"
                class="btn-ghost"
                type="button"
                @click="openExternal(selectedItem.url)"
            >
              Open original
            </button>
            <button
                class="btn-danger"
                type="button"
                :disabled="deleting"
                @click="handleDelete"
            >
              {{ deleting ? "Deleting..." : "Delete this item" }}
            </button>
          </div>
        </template>
      </article>


    </div>
  </section>
</template>

<script setup>
import { computed, inject, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { RouterLink } from "vue-router";
import { useTester } from "../../composables/useTester";
import { markOnboardingStep } from "../../utils/onboarding.js";
import {
  apiListAllSpaceAssets,
  apiListSpaceDocuments,
  apiListAudioAssets,
  apiDeleteAsset,
  apiDeleteDocument,
  apiGetAssetUrl,
  apiGetDocumentChunks,
  apiUpdateAssetCaption,
  apiUpdateDocumentText,
} from "../../apiContract";
import { getBlob } from "../../api";

const injectedTester = inject("tester", null);
const tester = injectedTester || useTester();
const LIST_PAGE_SIZE = 500;

const cfg = computed(() => tester.cfg.value);
const currentSpaceId = computed(() => {
  const sid = tester.spaceId?.value || cfg.value?.spaceId || "";
  return String(sid || "").trim();
});
const canEdit = computed(() => {
  const list = tester.spacesList?.value || [];
  const sid = tester.spaceId?.value || "";
  const space = list.find((s) => s.space_id === sid);
  const role = (space?.role || "").toLowerCase();
  return role === "editor" || role === "owner";
});

// State
const loading = ref(false);
const deleting = ref(false);
const errorMsg = ref("");
const rawAssets = ref([]);
const rawDocuments = ref([]);
const rawAudioAssets = ref([]);
const activeFilter = ref("all");
const searchQuery = ref("");
const selectedId = ref(null);
const selectedPreviewUrl = ref("");
const selectedPreviewError = ref("");
const queueListEl = ref(null);
let selectedPreviewCleanup = null;

// Edit state — backed by API (caption for assets, text for documents)
const editLabel = ref("");
const editNote = ref("");
const savedMsg = ref("");
const savingEdit = ref(false);
const docOriginalText = ref(""); // fetched chunk text for documents

function displayLabel(item) {
  if (!item) return "";
  return item._label;
}

// Filters
const filters = [
  { key: "all", label: "All" },
  { key: "image", label: "Images" },
  { key: "file", label: "Files" },
  { key: "audio", label: "Audio" },
];

function toggleFilter(key) {
  activeFilter.value = activeFilter.value === key ? "all" : key;
}

/* -----------------------------
   Type detection (same as CapturePage)
------------------------------ */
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
    item?.mime,
  ]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();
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

/* -----------------------------
   Normalize all sources into unified items
------------------------------ */
const allItems = computed(() => {
  const items = [];
  const seenIds = new Set();

  // 1) Assets list (images + some audio)
  for (const a of rawAssets.value) {
    const id = a.asset_id || a.id || "";
    if (!id || seenIds.has(id)) continue;
    seenIds.add(id);

    const isAudio = isAudioRecord(a);
    const kind = isAudio ? "audio" : "image";

    items.push({
      ...a,
      _id: id,
      _kind: kind,
      _source: "asset",
      _label: a.caption || a.title || a.file_name || a.filename || a.name || a.path || id,
      _caption: a.caption || "",
      _date: formatDate(a.captured_at || a.created_at),
      _ext: getExtension(a.path || a.filename || a.file_name || ""),
    });
  }

  // 2) Documents list (files, text, some audio/image docs)
  for (const d of rawDocuments.value) {
    const id = d.id || d.document_id || "";
    if (!id || seenIds.has(id)) continue;
    seenIds.add(id);

    let kind = "file";
    if (isImageRecord(d)) kind = "image";
    else if (isAudioRecord(d)) kind = "audio";

    let label = "";
    let caption = "";
    try {
      if (d.metadata_json) {
        const meta = JSON.parse(d.metadata_json);
        label = meta.title || meta.file_name || meta.filename || meta.name || "";
        caption = meta.caption || meta.story_context || "";
      }
    } catch {
      // ignore
    }

    items.push({
      ...d,
      _id: id,
      _kind: kind,
      _source: "document",
      _label: label || d.source_type || id,
      _caption: caption || d.caption || "",
      _date: formatDate(d.created_at),
    });
  }

  // 3) Audio assets (dedicated audio endpoint)
  for (const a of rawAudioAssets.value) {
    const id = a.asset_id || a.id || "";
    if (!id || seenIds.has(id)) continue;
    seenIds.add(id);

    items.push({
      ...a,
      _id: id,
      _kind: "audio",
      _source: "asset",
      _label: a.caption || a.title || a.file_name || a.filename || a.name || a.path || id,
      _caption: a.caption || "",
      _date: formatDate(a.captured_at || a.created_at),
      _ext: getExtension(a.path || a.filename || a.file_name || ""),
    });
  }

  return items;
});

const filteredItems = computed(() => {
  let items = allItems.value;

  if (activeFilter.value !== "all") {
    items = items.filter((it) => it._kind === activeFilter.value);
  }

  const q = searchQuery.value.trim().toLowerCase();
  if (q) {
    items = items.filter((it) => {
      return (
        it._id.toLowerCase().includes(q) ||
        it._label.toLowerCase().includes(q) ||
        String(it.mime || it.mime_type || "").toLowerCase().includes(q) ||
        String(it.path || "").toLowerCase().includes(q)
      );
    });
  }

  return items;
});

watch(filteredItems, () => {
  observeVisibleImagePreviews();
}, { flush: "post" });

const imageAssets = computed(() => allItems.value.filter((it) => it._kind === "image"));
const fileAssets = computed(() => allItems.value.filter((it) => it._kind === "file"));
const audioAssets = computed(() => allItems.value.filter((it) => it._kind === "audio"));
const totalCount = computed(() => allItems.value.length);

const selectedItem = computed(() => {
  if (!selectedId.value) return null;
  return allItems.value.find((it) => it._id === selectedId.value) || null;
});

// When selection changes, sync edit fields and fetch document text
watch(selectedItem, async (item) => {
  loadSelectedPreview(item);
  savedMsg.value = "";
  docOriginalText.value = "";

  if (!item) {
    editLabel.value = "";
    editNote.value = "";
    return;
  }

  editLabel.value = item._label ?? "";

  if (item._source === "document") {
    // Fetch chunks to get the original text
    try {
      const resp = await apiGetDocumentChunks(cfg.value, item._id);
      const fullText = (resp.chunks || [])
          .sort((a, b) => a.chunk_index - b.chunk_index)
          .map((c) => c.text)
          .join("\n\n");
      docOriginalText.value = fullText;
      editNote.value = fullText;
    } catch {
      docOriginalText.value = "";
      editNote.value = item._caption ?? "";
    }
  } else {
    // Asset — caption comes from the item
    editNote.value = item._caption ?? "";
  }
});

const hasEditChanges = computed(() => {
  if (!selectedItem.value) return false;
  const item = selectedItem.value;
  if (item._source === "document") {
    return editNote.value !== docOriginalText.value;
  }
  // Asset: compare caption
  return editNote.value !== (item._caption ?? "");
});

async function saveEdit() {
  const item = selectedItem.value;
  if (!item || savingEdit.value) return;

  savingEdit.value = true;
  savedMsg.value = "";
  try {
    if (item._source === "document") {
      await apiUpdateDocumentText(cfg.value, item._id, editNote.value);
      docOriginalText.value = editNote.value;
    } else {
      await apiUpdateAssetCaption(cfg.value, item._id, editNote.value);
      // Update the local item so re-selecting shows the new caption
      item._caption = editNote.value;
    }
    savedMsg.value = "Saved!";
  } catch (e) {
    savedMsg.value = `Error: ${e?.message || String(e)}`;
  } finally {
    savingEdit.value = false;
    setTimeout(() => { savedMsg.value = ""; }, 3000);
  }
}

// Image previews for the list thumbnails
const imagePreviews = ref({});
const loadingPreviewIds = new Set();
let thumbnailObserver = null;
let previewGeneration = 0;

function setImagePreview(aid, preview) {
  imagePreviews.value = {
    ...imagePreviews.value,
    [aid]: preview,
  };
}

function revokeImagePreview(aid) {
  const current = imagePreviews.value?.[aid];
  const url = current?.objectUrl;
  if (url && url.startsWith("blob:")) {
    try {
      URL.revokeObjectURL(url);
    } catch {
      // ignore
    }
  }
}

function clearImagePreviews() {
  previewGeneration++;
  for (const aid of Object.keys(imagePreviews.value || {})) {
    revokeImagePreview(aid);
  }
  imagePreviews.value = {};
  loadingPreviewIds.clear();
}

async function loadImagePreview(aid) {
  if (!aid || imagePreviews.value?.[aid]?.objectUrl || loadingPreviewIds.has(aid)) return;

  const item = allItems.value.find((it) => it._id === aid && it._kind === "image");
  if (!item) return;

  const generation = previewGeneration;
  loadingPreviewIds.add(aid);
  setImagePreview(aid, { objectUrl: "", error: "", loading: true });

  try {
    const candidateUrl = String(item.url || "").trim();
    if (candidateUrl && /^https?:\/\//i.test(candidateUrl)) {
      if (generation !== previewGeneration) return;
      setImagePreview(aid, { objectUrl: candidateUrl, error: "", loading: false });
      return;
    }

    const signed = await apiGetAssetUrl(cfg.value, String(aid), { expires_s: 3600 });
    const url = String(signed?.url || "").trim();
    if (url && /^https?:\/\//i.test(url)) {
      if (generation !== previewGeneration) return;
      setImagePreview(aid, { objectUrl: url, error: "", loading: false });
      return;
    }

    const rel = url || candidateUrl || `/assets/${encodeURIComponent(aid)}`;
    const { objectUrl } = await getBlob(cfg.value, rel);
    if (generation !== previewGeneration) {
      if (objectUrl && objectUrl.startsWith("blob:")) {
        try {
          URL.revokeObjectURL(objectUrl);
        } catch {
          // ignore
        }
      }
      return;
    }
    setImagePreview(aid, { objectUrl, error: "", loading: false });
  } catch (e) {
    if (generation !== previewGeneration) return;
    setImagePreview(aid, { objectUrl: "", error: e?.message || String(e), loading: false });
  } finally {
    loadingPreviewIds.delete(aid);
  }
}

function resetThumbnailObserver() {
  if (thumbnailObserver) {
    thumbnailObserver.disconnect();
    thumbnailObserver = null;
  }
}

function observeVisibleImagePreviews() {
  if (typeof window === "undefined") return;

  nextTick(() => {
    const root = queueListEl.value;
    const thumbEls = root
        ? Array.from(root.querySelectorAll("[data-preview-asset-id]"))
        : [];

    resetThumbnailObserver();

    if (!("IntersectionObserver" in window)) {
      thumbEls.slice(0, 12).forEach((el) => loadImagePreview(el.dataset.previewAssetId));
      return;
    }

    thumbnailObserver = new IntersectionObserver(
        (entries) => {
          for (const entry of entries) {
            if (!entry.isIntersecting) continue;
            const aid = entry.target.dataset.previewAssetId;
            thumbnailObserver?.unobserve(entry.target);
            loadImagePreview(aid);
          }
        },
        {
          root,
          rootMargin: "160px 0px",
          threshold: 0.01,
        }
    );

    for (const el of thumbEls) {
      const aid = el.dataset.previewAssetId;
      if (!aid || imagePreviews.value?.[aid]?.objectUrl) continue;
      thumbnailObserver.observe(el);
    }
  });
}

// Selected item preview (larger, for image and audio)
async function loadSelectedPreview(item) {
  cleanupSelectedPreview();
  selectedPreviewUrl.value = "";
  selectedPreviewError.value = "";

  if (!item || (item._kind !== "image" && item._kind !== "audio")) return;

  const aid = item._id;
  try {
    const candidateUrl = String(item.url || "").trim();
    if (candidateUrl && /^https?:\/\//i.test(candidateUrl)) {
      selectedPreviewUrl.value = candidateUrl;
      return;
    }

    const signed = await apiGetAssetUrl(cfg.value, String(aid), { expires_s: 3600 });
    const url = String(signed?.url || "").trim();
    if (url && /^https?:\/\//i.test(url)) {
      selectedPreviewUrl.value = url;
      return;
    }

    const rel = url || candidateUrl || `/assets/${encodeURIComponent(aid)}`;
    const { objectUrl } = await getBlob(cfg.value, rel);
    selectedPreviewUrl.value = objectUrl;
    selectedPreviewCleanup = objectUrl;
  } catch (e) {
    selectedPreviewError.value = e?.message || String(e);
  }
}

function cleanupSelectedPreview() {
  if (selectedPreviewCleanup && selectedPreviewCleanup.startsWith("blob:")) {
    try {
      URL.revokeObjectURL(selectedPreviewCleanup);
    } catch {
      // ignore
    }
  }
  selectedPreviewCleanup = null;
}

// Selection
function selectItem(item) {
  selectedId.value = item._id;
}

async function listAllSpaceAssets(sid, extraParams = {}) {
  const items = [];
  const resp = await apiListAllSpaceAssets(cfg.value, sid, extraParams);
  items.push(...(Array.isArray(resp?.items) ? resp.items : []));
  return { items, dbTotal: resp?.db_total ?? null };
}

async function listAllAudioAssets() {
  const items = [];
  let offset = 0;

  while (true) {
    const resp = await apiListAudioAssets(cfg.value, {
      include_url: true,
      limit: LIST_PAGE_SIZE,
      offset,
    });
    const pageItems = Array.isArray(resp?.items) ? resp.items : [];
    items.push(...pageItems);

    offset += pageItems.length;
    if (pageItems.length === 0 || pageItems.length < LIST_PAGE_SIZE) break;
  }

  return { items };
}

// Data loading — same 3 sources as CapturePage
async function loadAll() {
  errorMsg.value = "";
  loading.value = true;

  const sid = currentSpaceId.value;
  if (!sid) {
    errorMsg.value = "No space selected. Please select a space first.";
    loading.value = false;
    return;
  }

  try {
    const results = await Promise.allSettled([
      listAllSpaceAssets(sid),
      apiListSpaceDocuments(cfg.value, sid),
      listAllAudioAssets(),
    ]);

    const assetResp = results[0].status === "fulfilled" ? results[0].value : null;
    const docResp = results[1].status === "fulfilled" ? results[1].value : null;
    const audioResp = results[2].status === "fulfilled" ? results[2].value : null;

    rawAssets.value = Array.isArray(assetResp?.items) ? assetResp.items : [];
    rawDocuments.value = Array.isArray(docResp?.items) ? docResp.items : [];
    rawAudioAssets.value = Array.isArray(audioResp?.items) ? audioResp.items : [];

    const errors = results
        .filter((r) => r.status === "rejected")
        .map((r) => r.reason?.message || String(r.reason));
    if (errors.length > 0 && allItems.value.length === 0) {
      errorMsg.value = errors.join("; ");
    }

    clearImagePreviews();
    observeVisibleImagePreviews();
    if (allItems.value.length > 0) {
      markOnboardingStep(cfg.value, 2);
    }
  } catch (e) {
    errorMsg.value = e?.message || String(e);
  } finally {
    loading.value = false;
  }
}

let externalRefreshTimer = null;

function scheduleExternalRefresh() {
  if (externalRefreshTimer) {
    clearTimeout(externalRefreshTimer);
  }
  externalRefreshTimer = setTimeout(async () => {
    externalRefreshTimer = null;
    if (currentSpaceId.value) {
      await loadAll();
    }
  }, 0);
}

// Auto-load on mount and when space changes
onMounted(async () => {
  if (typeof window !== "undefined") {
    window.addEventListener("rag-data-changed", scheduleExternalRefresh);
  }
  if (currentSpaceId.value) {
    await loadAll();
  }
});

watch(currentSpaceId, async (sid) => {
  if (sid) {
    selectedId.value = null;
    await loadAll();
  }
});

// Delete
async function handleDelete() {
  const item = selectedItem.value;
  if (!item) return;

  const label = editLabel.value || item._label || item._id;

  let deleteAssets = false;
  if (item._source === "document") {
    // Ask user whether to also delete associated media assets.
    // For ASR transcripts, the backend always deletes the linked source audio asset.
    const choice = window.confirm(
      `Delete document "${label}"?\n\n` +
      `Click OK to also delete associated image/audio assets.\n` +
      `Click Cancel to keep associated media assets when allowed.\n\n` +
      `Note: if this is an ASR transcript, its linked source audio will always be deleted.`
    );
    // confirm() returns true for OK, false for Cancel
    deleteAssets = choice;
    // Still need a second confirm for safety
    if (!window.confirm(
      deleteAssets
        ? `Delete "${label}" AND associated image/audio assets? This cannot be undone.`
        : `Delete "${label}" only? Associated media assets will be kept when allowed. This cannot be undone.`
    )) return;
  } else {
    const assetType = item._kind === "audio" ? "audio asset" : item._kind === "image" ? "image asset" : "asset";
    const extraNote = item._kind === "audio"
      ? "\n\nIf this is a source audio asset for an ASR transcript, the transcript will be kept and converted to a normal document."
      : "";
    if (!window.confirm(`Delete ${assetType} "${label}"? This cannot be undone.${extraNote}`)) return;
  }

  deleting.value = true;
  try {
    let response = null;
    let nextSelectedId = null;

    if (item._source === "document") {
      response = await apiDeleteDocument(cfg.value, item._id, { delete_assets: deleteAssets });
    } else {
      response = await apiDeleteAsset(cfg.value, item._id);
      // Deleting a source-audio asset can convert its ASR transcript into a normal document.
      // After the reload, keep that converted document selected when possible.
      nextSelectedId = response?.detached_document_id || response?.linked_document_id || null;
    }

    // Clean up preview for the deleted item before reloading fresh lists.
    const previews = { ...imagePreviews.value };
    if (previews[item._id]) {
      revokeImagePreview(item._id);
      delete previews[item._id];
      imagePreviews.value = previews;
    }
    cleanupSelectedPreview();

    // Reload from the backend instead of local filtering because ASR deletes have side effects:
    // - deleting an ASR document also deletes the linked source audio asset;
    // - deleting a source audio asset converts the transcript document to normal text.
    selectedId.value = null;
    await loadAll();

    if (nextSelectedId) {
      const exists = allItems.value.some((it) => it._id === nextSelectedId);
      if (exists) selectedId.value = nextSelectedId;
    }
  } catch (e) {
    errorMsg.value = `Delete failed: ${e?.message || String(e)}`;
  } finally {
    deleting.value = false;
  }
}

// Helpers
function formatDate(d) {
  if (!d) return "";
  const s = String(d).trim();
  if (!s) return "";
  try {
    const dt = new Date(s);
    if (Number.isNaN(dt.getTime())) return s;
    return dt.toLocaleString();
  } catch {
    return s;
  }
}

function getExtension(path) {
  const s = String(path || "");
  const dot = s.lastIndexOf(".");
  if (dot < 0) return "";
  return s.slice(dot + 1).toUpperCase();
}

function formatJson(raw) {
  try {
    return JSON.stringify(JSON.parse(raw), null, 2);
  } catch {
    return String(raw || "");
  }
}

function openExternal(url) {
  if (url) window.open(url, "_blank", "noopener");
}

onBeforeUnmount(() => {
  if (typeof window !== "undefined") {
    window.removeEventListener("rag-data-changed", scheduleExternalRefresh);
  }
  if (externalRefreshTimer) {
    clearTimeout(externalRefreshTimer);
    externalRefreshTimer = null;
  }
  resetThumbnailObserver();
  cleanupSelectedPreview();
  clearImagePreviews();
});
</script>

<style scoped>
.organize-page {
  display: flex;
  flex-direction: column;
  gap: 24px;
}


.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.summary-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 22px;
  padding: 18px;
  cursor: pointer;
  transition: border-color 0.15s, transform 0.15s, box-shadow 0.15s;
  user-select: none;
}

.summary-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 20px rgba(47, 143, 113, 0.08);
  border-color: #a7d7c5;
}

.summary-card.active {
  background: #f0faf6;
  border-color: #60a5fa;
  box-shadow: 0 8px 20px rgba(47, 143, 113, 0.12);
}

.summary-card strong {
  display: block;
  font-size: 1.9rem;
  color: #267a5e;
}

.summary-card span {
  display: block;
  margin-top: 6px;
  color: #475569;
  line-height: 1.5;
}

.organize-grid {
  display: grid;
  grid-template-columns: 0.92fr 1.45fr;
  gap: 18px;
  align-items: start;
  min-width: 0;
}

.panel-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 24px;
  padding: 20px;
  min-width: 0;
  overflow: hidden;
}

.list-card,
.detail-card,
.side-card,
.sub-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.card-header,
.sub-panel-header,
.block-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.card-header > div,
.sub-panel-header > div,
.block-header > div {
  min-width: 0;
  flex: 1;
}

.card-header h2,
.sub-panel-header h2,
.block-header h3 {
  margin: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
}

.refresh-btn {
  border: 1px solid #cbd5e1;
  background: #f8fafc;
  color: #334155;
  border-radius: 12px;
  padding: 8px 14px;
  font-weight: 700;
  font-size: 0.85rem;
  cursor: pointer;
  white-space: nowrap;
}

.refresh-btn:disabled {
  color: #94a3b8;
  cursor: not-allowed;
}

/* Filters */
.filter-row {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.filter-chip {
  border: 1px solid #e2e8f0;
  background: #f8fafc;
  color: #475569;
  border-radius: 999px;
  padding: 8px 14px;
  font-weight: 700;
  font-size: 0.85rem;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s, color 0.15s;
}

.filter-chip.active {
  background: #f0faf6;
  border-color: #a7d7c5;
  color: #267a5e;
}

/* Search */
.search-input {
  width: 100%;
  border: 1px solid #cbd5e1;
  border-radius: 14px;
  padding: 10px 14px;
  font-size: 0.92rem;
  background: #f8fafc;
  color: #18322c;
}

.search-input:focus {
  outline: 2px solid #b6e2d2;
  border-color: #60a5fa;
}

/* Queue list */
.queue-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 600px;
  overflow-y: auto;
}

.queue-item {
  width: 100%;
  text-align: left;
  border: 1px solid #e2e8f0;
  background: #f8fafc;
  border-radius: 18px;
  padding: 12px;
  cursor: pointer;
  display: flex;
  gap: 12px;
  align-items: center;
  transition: border-color 0.2s, transform 0.2s, background 0.2s;
}

.queue-item:hover {
  transform: translateY(-1px);
  border-color: #a7d7c5;
}

.queue-item.active {
  background: #f0faf6;
  border-color: #a7d7c5;
}

.queue-thumb {
  width: 52px;
  height: 52px;
  border-radius: 14px;
  overflow: hidden;
  flex-shrink: 0;
  background: linear-gradient(135deg, #dff1ea 0%, #e8f5f0 100%);
  display: grid;
  place-items: center;
  color: #267a5e;
  font-weight: 800;
  font-size: 0.72rem;
  letter-spacing: 0.04em;
}

.queue-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.queue-thumb.audio {
  background: linear-gradient(135deg, #fef3c7 0%, #fde68a 100%);
  color: #92400e;
}

.queue-thumb.file {
  background: linear-gradient(135deg, #e2e8f0 0%, #cbd5e1 100%);
  color: #334155;
}

.thumb-placeholder {
  font-size: 0.7rem;
}

.queue-info {
  min-width: 0;
  flex: 1;
}

.queue-title {
  display: block;
  font-weight: 700;
  color: #18322c;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.queue-meta {
  display: block;
  margin-top: 4px;
  color: #475569;
  font-size: 0.85rem;
  line-height: 1.4;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.list-footer-text {
  margin: 0;
  color: #94a3b8;
  font-size: 0.85rem;
  text-align: center;
}

/* Detail panel */
.detail-preview {
  border-radius: 18px;
  overflow: hidden;
  background: linear-gradient(135deg, #e0f2fe 0%, #ede9fe 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  max-height: 360px;
}

.detail-preview img {
  max-width: 100%;
  max-height: 360px;
  width: auto;
  height: auto;
  object-fit: contain;
  display: block;
}

.preview-fallback {
  padding: 20px;
  color: #64748b;
  text-align: center;
  line-height: 1.5;
}

.audio-preview {
  border-radius: 18px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  padding: 16px;
}

.audio-player {
  width: 100%;
}

.detail-sections {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.detail-block {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.status-badge,
.soft-pill,
.mini-badge {
  padding: 8px 12px;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 800;
  white-space: nowrap;
}

.status-badge {
  background: #ede9fe;
  color: #6d28d9;
}

.status-badge.image {
  background: #dcfce7;
  color: #166534;
}

.status-badge.file {
  background: #e2e8f0;
  color: #334155;
}

.status-badge.audio {
  background: #fef3c7;
  color: #92400e;
}

.soft-pill {
  background: #f0faf6;
  color: #267a5e;
}

.soft-pill.editable {
  background: #dcfce7;
  color: #166534;
}

.soft-pill.warning {
  background: #fef3c7;
  color: #92400e;
}

.mini-badge {
  background: #e2e8f0;
  color: #334155;
}

/* Editable fields */
.field {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.field label {
  font-size: 0.82rem;
  font-weight: 700;
  color: #334155;
}

.field input,
.field textarea {
  width: 100%;
  border: 1px solid #cbd5e1;
  border-radius: 14px;
  padding: 12px 14px;
  background: #f8fafc;
  color: #18322c;
  font-size: 0.92rem;
  font-family: inherit;
  box-sizing: border-box;
}

.field textarea {
  resize: vertical;
  min-height: 80px;
  line-height: 1.6;
}

.field input:focus,
.field textarea:focus {
  outline: 2px solid #b6e2d2;
  border-color: #60a5fa;
}

.field input[readonly] {
  color: #475569;
  cursor: default;
  overflow: hidden;
  text-overflow: ellipsis;
}

.field input[readonly]:focus {
  outline: none;
  border-color: #cbd5e1;
}

.field input.mono {
  font-family: "Courier New", Courier, monospace;
  font-size: 0.82rem;
}

.field-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.edit-hint {
  margin: 0;
  color: #94a3b8;
  font-size: 0.82rem;
  line-height: 1.5;
}

.edit-actions {
  display: flex;
  justify-content: flex-end;
}

.save-btn {
  border: none;
  border-radius: 12px;
  padding: 10px 20px;
  font-weight: 700;
  font-size: 0.88rem;
  cursor: pointer;
  background: #2f8f71;
  color: white;
  transition: background 0.15s;
}

.save-btn:hover:not(:disabled) {
  background: #267a5e;
}

.save-btn:disabled {
  background: #a7d7c5;
  cursor: default;
}

.json-block {
  margin: 0;
  padding: 14px 16px;
  border-radius: 14px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  color: #334155;
  font-size: 0.85rem;
  line-height: 1.6;
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-word;
}

.action-info p {
  margin: 0;
  color: #475569;
  line-height: 1.65;
}

.action-row {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: auto;
}

.ghost-btn,
.danger-btn {
  border: none;
  border-radius: 12px;
  padding: 11px 16px;
  font-weight: 700;
  cursor: pointer;
}

.ghost-btn {
  background: white;
  color: #1e293b;
  border: 1px solid #cbd5e1;
}

.danger-btn {
  background: #dc2626;
  color: white;
}

.danger-btn:disabled {
  background: #fca5a5;
  cursor: not-allowed;
}

/* Side panel */
.stat-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.stat-item {
  padding: 14px;
  border-radius: 18px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
}

.stat-item strong {
  display: block;
  font-size: 0.82rem;
  font-weight: 700;
  color: #334155;
}

.stat-item p {
  margin: 6px 0 0;
  color: #475569;
  line-height: 1.5;
  word-break: break-all;
}

.type-breakdown {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.type-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 14px;
  border-radius: 12px;
  background: #f8fafc;
}

.type-label {
  font-weight: 700;
  color: #334155;
  text-transform: capitalize;
}

.type-count {
  font-weight: 800;
  color: #267a5e;
}

.tool-stack {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.tool-card {
  padding: 14px;
  border-radius: 18px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  display: block;
  text-decoration: none;
  color: inherit;
  cursor: pointer;
  text-align: left;
}

.tool-card strong {
  display: block;
  color: #18322c;
}

.tool-card p {
  margin: 6px 0 0;
  color: #475569;
  line-height: 1.5;
}

.link-card {
  transition: border-color 0.15s, background 0.15s;
}

.link-card:hover {
  border-color: #a7d7c5;
  background: #f0faf6;
}

/* Shared states */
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

.empty-state.large {
  padding: 60px 20px;
  text-align: center;
}

.empty-state.large strong {
  display: block;
  font-size: 1.1rem;
  color: #334155;
  margin-bottom: 8px;
}

.empty-state.small {
  padding: 14px;
}

/* Responsive */
@media (max-width: 1200px) {
  .summary-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .organize-grid {
    grid-template-columns: 1fr;
  }

  .field-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 720px) {
  .summary-grid {
    grid-template-columns: 1fr;
  }

  .action-row {
    justify-content: stretch;
  }

  .action-row button {
    width: 100%;
  }

  .queue-list {
    max-height: 400px;
  }
}
</style>
