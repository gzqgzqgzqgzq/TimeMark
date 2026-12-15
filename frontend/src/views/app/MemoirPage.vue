<template>
  <section class="story-page">
    <div v-if="isViewer" class="permission-banner">
      <p><strong>Insufficient Role</strong> — You are viewing this page as a Viewer. Creating and editing stories requires Editor or Owner permissions.</p>
    </div>
    <div class="page-intro">
      <p class="kicker">Stories</p>
      <h1>Build stories from the files already stored in this space</h1>
      <p>
        Create a story, edit its title and description, and connect it to the
        documents and media already available in the current family space.
      </p>
    </div>

    <div v-if="errorMessage" class="alert alert-error">
      {{ errorMessage }}
    </div>
    <div v-else-if="statusMessage" class="alert alert-success">
      {{ statusMessage }}
    </div>

    <div v-if="!activeSpaceId" class="alert alert-error">
      No active space was found. Please sign in again before using Stories.
    </div>

    <div class="story-grid">
      <!-- Left: story list -->
      <aside class="panel-card list-card">
        <div class="card-header">
          <div>
            <p class="kicker">Story list</p>
            <h2>Stories</h2>
          </div>
          <button class="btn-ghost" type="button" :disabled="busy" @click="reloadAll">
            Refresh
          </button>
        </div>

        <form class="create-form" @submit.prevent="createStory">
          <label class="field">
            <span>New story title</span>
            <input
                v-model.trim="newStoryTitle"
                type="text"
                placeholder="For example: Childhood memories"
                :disabled="busy"
            />
          </label>

          <label class="field">
            <span>Description</span>
            <textarea
                v-model.trim="newStoryDescription"
                rows="3"
                placeholder="Add a short description for this story"
                :disabled="busy"
            />
          </label>

          <button
              class="btn-primary full-width"
              type="submit"
              :disabled="busy || !newStoryTitle.trim()"
          >
            {{ creating ? "Creating..." : "Create story" }}
          </button>
        </form>

        <div class="story-list">
          <button
              v-for="item in stories"
              :key="item.id"
              class="story-item"
              :class="{ active: item.id === selectedStoryId }"
              type="button"
              :disabled="busy"
              @click="selectStory(item.id)"
          >
            <span class="story-item-title">{{ item.title || item.id }}</span>
            <span class="story-item-meta">
              {{ item.description || "No description yet." }}
            </span>
          </button>

          <div v-if="!stories.length" class="empty-box">
            No stories have been created yet.
          </div>
        </div>
      </aside>

      <!-- Center: story detail -->
      <article class="panel-card detail-card">
        <div class="card-header">
          <div>
            <p class="kicker">Story editor</p>
            <h2>{{ selectedStoryId ? "Story details" : "No story selected" }}</h2>
          </div>

          <div class="header-actions" v-if="selectedStoryId">
            <button
                class="btn-ghost"
                type="button"
                :disabled="busy"
                @click="loadStoryDetail(selectedStoryId)"
            >
              Reload
            </button>
            <button
                class="btn-danger"
                type="button"
                :disabled="busy"
                @click="deleteSelectedStory"
            >
              Delete story
            </button>
          </div>
        </div>

        <template v-if="selectedStoryId && storyDetail">
          <div class="meta-strip">
            <span class="meta-chip">Story ID: {{ storyDetail.id }}</span>
            <span class="meta-chip">Assets: {{ linkedAssets.length }}</span>
            <span class="meta-chip">Documents: {{ linkedDocuments.length }}</span>
          </div>

          <div class="editor-grid">
            <label class="field">
              <span>Title</span>
              <input
                  v-model.trim="editTitle"
                  type="text"
                  placeholder="Story title"
                  :disabled="busy"
              />
            </label>

            <label class="field">
              <span>Description</span>
              <textarea
                  v-model.trim="editDescription"
                  rows="5"
                  placeholder="Write a short story description"
                  :disabled="busy"
              />
            </label>
          </div>

          <div class="action-row">
            <button
                class="btn-primary"
                type="button"
                :disabled="busy || !editTitle.trim()"
                @click="saveSelectedStory"
            >
              {{ saving ? "Saving..." : "Save story" }}
            </button>
          </div>

          <div class="linked-sections">
            <section class="linked-block">
              <div class="sub-header">
                <h3>Linked assets</h3>
              </div>

              <div v-if="linkedAssets.length" class="linked-list">
                <div v-for="item in linkedAssets" :key="item.asset_id" class="linked-item" @click="openDetailModal('asset', item)">
                  <div class="linked-main linked-asset-main">
                    <div class="asset-preview-frame">
                      <img
                          v-if="getAssetPreviewUrl(item.asset_id) && isAssetPreviewImage(item.asset_id)"
                          :src="getAssetPreviewUrl(item.asset_id)"
                          :alt="`Linked asset ${item.asset_id}`"
                          class="asset-preview-image"
                      />
                      <div v-else-if="isAssetPreviewLoading(item.asset_id)" class="asset-preview-placeholder">
                        Loading preview...
                      </div>
                      <div v-else-if="isAssetPreviewAudio(item.asset_id)" class="asset-preview-placeholder audio-placeholder">
                        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>
                        Audio
                      </div>
                      <div v-else class="asset-preview-placeholder">
                        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2" ry="2"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/></svg>
                        Image / File
                      </div>
                    </div>

                    <div class="linked-asset-info">
                      <strong>{{ item.asset_id }}</strong>
                      <p>
                        Position: {{ item.position }}
                        <span v-if="item.note"> · Note: {{ item.note }}</span>
                      </p>
                    </div>
                  </div>

                  <button
                      class="story-action-btn story-remove-btn small-btn"
                      type="button"
                      :disabled="busy"
                      @click.stop="removeAsset(item.asset_id)"
                  >
                    Remove
                  </button>
                </div>
              </div>
              <div v-else class="empty-box">No assets linked to this story yet.</div>
            </section>

            <section class="linked-block">
              <div class="sub-header">
                <h3>Linked documents</h3>
              </div>

              <div v-if="linkedDocuments.length" class="linked-list">
                <div
                    v-for="item in linkedDocuments"
                    :key="item.document_id"
                    class="linked-item"
                    @click="openDetailModal('document', item)"
                >
                  <div class="linked-main">
                    <strong>{{ item.document_id }}</strong>
                    <p>
                      Position: {{ item.position }}
                      <span v-if="item.note"> · Note: {{ item.note }}</span>
                    </p>
                  </div>
                  <button
                      class="story-action-btn story-remove-btn small-btn"
                      type="button"
                      :disabled="busy"
                      @click.stop="removeDocument(item.document_id)"
                  >
                    Remove
                  </button>
                </div>
              </div>
              <div v-else class="empty-box">No documents linked to this story yet.</div>
            </section>
          </div>
        </template>

        <div v-else class="empty-editor">
          Select a story from the left panel, or create a new one.
        </div>
      </article>

      <!-- Right: available source items -->
      <aside class="panel-card source-card">
        <div class="card-header source-card-header">
          <div>
            <p class="kicker">Current space content</p>
            <h2>Available files</h2>
          </div>
        </div>

        <div class="source-toolbar">
          <input
              v-model.trim="sourceSearch"
              type="text"
              class="source-search-input"
              placeholder="Search by id, type, or date"
          />

          <div class="source-tabs">
            <button
                type="button"
                class="source-tab"
                :class="{ active: sourceTab === 'images' }"
                @click="sourceTab = 'images'"
            >
              Images
              <span>{{ availableImageAssets.length }}</span>
            </button>

            <button
                type="button"
                class="source-tab"
                :class="{ active: sourceTab === 'audio' }"
                @click="sourceTab = 'audio'"
            >
              Audio
              <span>{{ availableAudioAssets.length + availableAudioDocuments.length }}</span>
            </button>

            <button
                type="button"
                class="source-tab"
                :class="{ active: sourceTab === 'files' }"
                @click="sourceTab = 'files'"
            >
              Files
              <span>{{ availableFileDocuments.length + availableOtherAssets.length }}</span>
            </button>
          </div>
        </div>

        <div class="source-panel-scroll">
          <section v-if="sourceTab === 'images'" class="source-block">
            <div class="sub-header">
              <h3>Images</h3>
              <span>{{ filteredImageAssets.length }}</span>
            </div>

            <div v-if="filteredImageAssets.length" class="source-list asset-card-grid">
              <div
                  v-for="item in filteredImageAssets"
                  :key="item.asset_id"
                  class="asset-card"
                  @click="openDetailModal('asset', item)"
              >
                <button
                    class="asset-card-ribbon"
                    type="button"
                    :disabled="busy || !selectedStoryId"
                    :class="{ linked: isAssetLinked(item.asset_id) }"
                    :title="isAssetLinked(item.asset_id) ? 'Remove from story' : 'Add to story'"
                    @click.stop="toggleAsset(item.asset_id)"
                >
                  <svg v-if="!isAssetLinked(item.asset_id)" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
                  <svg v-else width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="5" y1="12" x2="19" y2="12"/></svg>
                </button>

                <strong class="asset-card-id">{{ item.asset_id }}</strong>

                <div class="asset-card-preview">
                  <img
                      v-if="getAssetPreviewUrl(item.asset_id) && isAssetPreviewImage(item.asset_id)"
                      :src="getAssetPreviewUrl(item.asset_id)"
                      :alt="`Asset ${item.asset_id}`"
                      class="asset-card-thumb"
                  />
                  <div v-else-if="isAssetPreviewLoading(item.asset_id)" class="asset-card-icon">
                    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
                  </div>
                  <div v-else-if="isAssetPreviewAudio(item.asset_id)" class="asset-card-icon audio-icon">
                    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#8b6914" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>
                  </div>
                  <div v-else class="asset-card-icon">
                    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2" ry="2"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/></svg>
                  </div>
                </div>

                <div class="asset-card-tooltip">
                  <span class="tooltip-mime">{{ item.mime || "Image" }}</span>
                  <span v-if="item.document_id" class="tooltip-doc">Doc: {{ item.document_id }}</span>
                  <span v-if="item.created_at" class="tooltip-date">{{ item.created_at }}</span>
                </div>
              </div>
            </div>

            <div v-else class="empty-box">No images match the current filter.</div>
          </section>

          <section v-else-if="sourceTab === 'audio'" class="source-block">
            <div class="sub-header">
              <h3>Audio</h3>
              <span>{{ filteredAudioAssets.length + filteredAudioDocuments.length }}</span>
            </div>

            <div v-if="filteredAudioAssets.length || filteredAudioDocuments.length" class="source-list">
              <div
                  v-for="item in filteredAudioAssets"
                  :key="`audio-asset-${item.asset_id}`"
                  class="source-item"
                  @click="openDetailModal('asset', item)"
              >
                <div class="source-main source-audio-main">
                  <span class="source-type-icon">🎧</span>
                  <div>
                    <strong>{{ item.asset_id }}</strong>
                    <p>{{ item.mime || "Audio asset" }}</p>
                  </div>
                </div>

                <button
                    class="story-action-btn small-btn source-add-btn"
                    :class="isAssetLinked(item.asset_id) ? 'story-remove-btn' : 'story-add-btn'"
                    type="button"
                    :disabled="busy || !selectedStoryId"
                    :title="isAssetLinked(item.asset_id) ? 'Remove from story' : 'Add to story'"
                    @click.stop="toggleAsset(item.asset_id)"
                >
                  {{ isAssetLinked(item.asset_id) ? "Remove" : "Add" }}
                </button>
              </div>

              <div
                  v-for="item in filteredAudioDocuments"
                  :key="`audio-doc-${item.document_id}`"
                  class="source-item"
                  @click="openDetailModal('document', item)"
              >
                <div class="source-main source-audio-main">
                  <span class="source-type-icon">🎙️</span>
                  <div>
                    <strong>{{ item.document_id }}</strong>
                    <p>{{ item.source_type || "Audio document" }}</p>
                  </div>
                </div>

                <button
                    class="story-action-btn small-btn source-add-btn"
                    :class="isDocumentLinked(item.document_id) ? 'story-remove-btn' : 'story-add-btn'"
                    type="button"
                    :disabled="busy || !selectedStoryId || !item.document_id"
                    :title="isDocumentLinked(item.document_id) ? 'Remove from story' : 'Add to story'"
                    @click.stop="toggleDocument(item.document_id)"
                >
                  {{ isDocumentLinked(item.document_id) ? "Remove" : "Add" }}
                </button>
              </div>
            </div>

            <div v-else class="empty-box">No audio files match the current filter.</div>
          </section>

          <section v-else class="source-block">
            <div class="sub-header">
              <h3>Files</h3>
              <span>{{ filteredFileDocuments.length + filteredOtherAssets.length }}</span>
            </div>

            <div v-if="filteredFileDocuments.length || filteredOtherAssets.length" class="source-list">
              <div
                  v-for="item in filteredFileDocuments"
                  :key="`file-doc-${item.document_id}`"
                  class="source-item"
                  @click="openDetailModal('document', item)"
              >
                <div class="source-main">
                  <strong>{{ item.document_id }}</strong>
                  <p>{{ item.source_type || "File" }}</p>
                </div>

                <button
                    class="story-action-btn small-btn source-add-btn"
                    :class="isDocumentLinked(item.document_id) ? 'story-remove-btn' : 'story-add-btn'"
                    type="button"
                    :disabled="busy || !selectedStoryId || !item.document_id"
                    :title="isDocumentLinked(item.document_id) ? 'Remove from story' : 'Add to story'"
                    @click.stop="toggleDocument(item.document_id)"
                >
                  {{ isDocumentLinked(item.document_id) ? "Remove" : "Add" }}
                </button>
              </div>

              <div
                  v-for="item in filteredOtherAssets"
                  :key="`other-asset-${item.asset_id}`"
                  class="source-item"
                  @click="openDetailModal('asset', item)"
              >
                <div class="source-main">
                  <strong>{{ item.asset_id }}</strong>
                  <p>{{ item.mime || "Other asset" }}</p>
                </div>

                <button
                    class="story-action-btn small-btn source-add-btn"
                    :class="isAssetLinked(item.asset_id) ? 'story-remove-btn' : 'story-add-btn'"
                    type="button"
                    :disabled="busy || !selectedStoryId"
                    :title="isAssetLinked(item.asset_id) ? 'Remove from story' : 'Add to story'"
                    @click.stop="toggleAsset(item.asset_id)"
                >
                  {{ isAssetLinked(item.asset_id) ? "Remove" : "Add" }}
                </button>
              </div>
            </div>

            <div v-else class="empty-box">No files match the current filter.</div>
          </section>
        </div>
      </aside>
    </div>

    <!-- Memory Detail Modal -->
    <Teleport to="body">
      <div
        v-if="detailModalOpen"
        class="modal-overlay"
        @keydown.esc="closeDetailModal"
        tabindex="0"
        ref="detailModalRef"
      >
        <div class="modal-card-overlay detail-modal-card">
          <div class="detail-modal-header">
            <h3>{{ detailTitle }}</h3>
            <button class="modal-close-btn-header" type="button" @click="closeDetailModal">&times;</button>
          </div>

          <div class="detail-modal-body">
            <div v-if="detailLoading" class="detail-loading">Loading...</div>

            <template v-else>
              <div v-if="detailType !== 'document'" class="detail-preview-area">
                <img
                  v-if="detailPreviewUrl && isDetailImage"
                  :src="detailPreviewUrl"
                  class="detail-preview-img"
                />
                <audio
                  v-else-if="detailPreviewUrl && isDetailAudio"
                  controls
                  :src="detailPreviewUrl"
                  class="detail-preview-audio"
                />
                <div v-else class="detail-preview-placeholder">
                  <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                    <rect x="3" y="3" width="18" height="18" rx="2" ry="2"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/>
                  </svg>
                  <p>No preview available</p>
                </div>
              </div>

              <div class="detail-meta-grid">
                <div class="meta-field">
                  <label>ID</label>
                  <input type="text" :value="detailItem?.asset_id || detailItem?.document_id || ''" readonly />
                </div>
                <div v-if="detailType === 'asset' && detailItem?.mime" class="meta-field">
                  <label>MIME type</label>
                  <input type="text" :value="detailItem.mime" readonly />
                </div>
                <div v-if="detailType === 'document' && detailItem?.source_type" class="meta-field">
                  <label>Source type</label>
                  <input type="text" :value="detailItem.source_type" readonly />
                </div>
                <div v-if="detailItem?.created_at" class="meta-field">
                  <label>Created at</label>
                  <input type="text" :value="detailItem.created_at" readonly />
                </div>
                <div v-if="detailType === 'asset' && detailItem?.document_id" class="meta-field">
                  <label>Linked document ID</label>
                  <input type="text" :value="detailItem.document_id" readonly />
                </div>
              </div>

              <div v-if="detailContent" class="detail-content-area">
                <label>{{ detailType === 'asset' ? 'Caption' : 'Content' }}</label>
                <pre class="detail-content-text">{{ detailContent }}</pre>
              </div>
            </template>
          </div>

          <div class="detail-modal-footer">
            <button
              class="modal-primary-btn-overlay detail-toggle-btn"
              :class="isDetailLinked ? 'detail-remove-btn' : 'detail-add-btn'"
              type="button"
              :disabled="busy || !selectedStoryId"
              @click="toggleDetailItem"
            >
              {{ isDetailLinked ? "Remove from story" : "Add to story" }}
            </button>
            <button class="modal-close-btn-overlay" type="button" @click="closeDetailModal">Close</button>
          </div>
        </div>
      </div>
    </Teleport>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { getBlob } from "../../api";
import { useTester } from "../../composables/useTester";
import { markOnboardingStep } from "../../utils/onboarding.js";
import {
  apiAddAssetToStory,
  apiAddDocumentToStory,
  apiCreateStory,
  apiDeleteStory,
  apiGetAssetUrl,
  apiGetDocumentChunks,
  apiGetStoryDetail,
  apiListAllSpaceAssets,
  apiListSpaceDocuments,
  apiListStories,
  apiRemoveAssetFromStory,
  apiRemoveDocumentFromStory,
  apiUpdateStory,
} from "../../apiContract";

const tester = useTester();

const isViewer = computed(() => {
  const list = tester.spacesList?.value || [];
  const sid = tester.spaceId?.value || "";
  const space = list.find((s) => s.space_id === sid);
  return (space?.role || "").toLowerCase() === "viewer";
});

const stories = ref([]);
const availableAssets = ref([]);
const availableDocuments = ref([]);

const selectedStoryId = ref("");
const storyDetail = ref(null);

const newStoryTitle = ref("");
const newStoryDescription = ref("");

const editTitle = ref("");
const editDescription = ref("");

const busy = ref(false);
const creating = ref(false);
const saving = ref(false);

const errorMessage = ref("");
const statusMessage = ref("");

const assetPreviewMap = ref({});

const sourceTab = ref("images");
const sourceSearch = ref("");

// Detail modal state
const detailModalOpen = ref(false);
const detailItem = ref(null);
const detailType = ref("asset");
const detailPreviewUrl = ref("");
const detailLoading = ref(false);
const detailContent = ref("");
const detailModalRef = ref(null);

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
    if (String(entry?.contentType || "").startsWith("image/")) return true;
  }
  return false;
});

const isDetailAudio = computed(() => {
  const mime = String(detailItem.value?.mime || "").toLowerCase();
  if (mime.startsWith("audio/")) return true;
  if (detailType.value === "asset" && detailItem.value?.asset_id) {
    const entry = getAssetPreviewEntry(detailItem.value.asset_id);
    if (String(entry?.contentType || "").startsWith("audio/")) return true;
  }
  return false;
});

const isDetailLinked = computed(() => {
  if (!detailItem.value) return false;
  if (detailType.value === "asset") {
    return isAssetLinked(detailItem.value.asset_id);
  }
  return isDocumentLinked(detailItem.value.document_id);
});

function getAssetMime(item) {
  return String(item?.mime || item?.raw?.mime || "").toLowerCase();
}

function getDocumentType(item) {
  return String(item?.source_type || item?.raw?.source_type || item?.type || "").toLowerCase();
}

function isImageAssetItem(item) {
  const mime = getAssetMime(item);
  const text = `${item?.asset_id || ""} ${item?.url || ""}`.toLowerCase();

  return (
      mime.startsWith("image/") ||
      /\.(png|jpe?g|webp|gif|bmp|svg)(\?|#|$)/i.test(text)
  );
}

function isAudioAssetItem(item) {
  const mime = getAssetMime(item);
  const text = `${item?.asset_id || ""} ${item?.url || ""} ${item?.document_id || ""}`.toLowerCase();

  return (
      mime.startsWith("audio/") ||
      /\.(mp3|wav|m4a|aac|ogg|flac|webm)(\?|#|$)/i.test(text)
  );
}

function isAudioDocumentItem(item) {
  const type = getDocumentType(item);
  const text = `${item?.document_id || ""} ${item?.canonical_document_id || ""}`.toLowerCase();

  return (
      type.includes("audio") ||
      /\.(mp3|wav|m4a|aac|ogg|flac|webm)(\?|#|$)/i.test(text)
  );
}

function matchesSourceSearch(values) {
  const q = sourceSearch.value.trim().toLowerCase();
  if (!q) return true;

  return values.some((value) =>
      String(value || "").toLowerCase().includes(q)
  );
}

const availableImageAssets = computed(() =>
    availableAssets.value.filter((item) => isImageAssetItem(item))
);

const availableAudioAssets = computed(() =>
    availableAssets.value.filter((item) => isAudioAssetItem(item))
);

const availableOtherAssets = computed(() =>
    availableAssets.value.filter(
        (item) => !isImageAssetItem(item) && !isAudioAssetItem(item)
    )
);

const availableAudioDocuments = computed(() =>
    availableDocuments.value.filter((item) => isAudioDocumentItem(item))
);

const availableFileDocuments = computed(() =>
    availableDocuments.value.filter((item) => !isAudioDocumentItem(item))
);

const filteredImageAssets = computed(() =>
    availableImageAssets.value.filter((item) =>
        matchesSourceSearch([item.asset_id, item.document_id, item.mime, item.created_at])
    )
);

const filteredAudioAssets = computed(() =>
    availableAudioAssets.value.filter((item) =>
        matchesSourceSearch([item.asset_id, item.document_id, item.mime, item.created_at])
    )
);

const filteredAudioDocuments = computed(() =>
    availableAudioDocuments.value.filter((item) =>
        matchesSourceSearch([item.document_id, item.source_type, item.created_at])
    )
);

const filteredFileDocuments = computed(() =>
    availableFileDocuments.value.filter((item) =>
        matchesSourceSearch([item.document_id, item.source_type, item.created_at])
    )
);

const filteredOtherAssets = computed(() =>
    availableOtherAssets.value.filter((item) =>
        matchesSourceSearch([item.asset_id, item.document_id, item.mime, item.created_at])
    )
);

const activeSpaceId = computed(() => tester.spaceId?.value || "");
const cfg = computed(() => ({
  ...(tester.cfg?.value || {}),
  spaceId: activeSpaceId.value,
}));

const linkedAssets = computed(() => {
  const arr = Array.isArray(storyDetail.value?.assets) ? storyDetail.value.assets : [];
  return arr
      .map((item) => ({
        asset_id: String(item?.asset_id || item?.id || "").trim(),
        position: Number(item?.position || 0),
        note: String(item?.note || ""),
        created_at: item?.created_at || "",
      }))
      .filter((item) => !!item.asset_id);
});

const linkedDocuments = computed(() => {
  const arr = Array.isArray(storyDetail.value?.documents) ? storyDetail.value.documents : [];
  return arr
      .map((item) => ({
        document_id: String(item?.document_id || item?.id || "").trim(),
        position: Number(item?.position || 0),
        note: String(item?.note || ""),
        created_at: item?.created_at || "",
      }))
      .filter((item) => !!item.document_id);
});

function clearFeedback() {
  errorMessage.value = "";
  statusMessage.value = "";
}

function setFriendlyError(err, fallback = "Something went wrong.") {
  const raw = err?.message || fallback;
  if (typeof raw !== "string") {
    errorMessage.value = fallback;
    return;
  }

  try {
    const parsed = JSON.parse(raw);
    errorMessage.value = parsed?.detail || parsed?.message || raw;
  } catch {
    errorMessage.value = raw;
  }
}

function normalizeAssetItems(items) {
  return (Array.isArray(items) ? items : [])
      .map((item) => ({
        asset_id: String(item?.asset_id || item?.id || "").trim(),
        document_id: String(item?.document_id || item?.documentId || "").trim(),
        mime: String(item?.mime || ""),
        url: String(item?.url || ""),
        created_at: item?.created_at || "",
        raw: item,
      }))
      .filter((item) => !!item.asset_id);
}

function normalizeDocumentRefId(value) {
  const text = String(value || "").trim();
  if (!text) return "";
  const marker = "::";
  const index = text.indexOf(marker);
  return index >= 0 ? text.slice(index + marker.length).trim() : text;
}

function normalizeDocumentItems(items) {
  return (Array.isArray(items) ? items : [])
      .map((item) => {
        const originalId = String(item?.document_id || item?.id || "").trim();
        const rawId = normalizeDocumentRefId(
            item?.document_id_raw || item?.raw_document_id || item?.raw_id || originalId
        );

        return {
          document_id: rawId,
          canonical_document_id: originalId,
          source_type: String(item?.source_type || item?.type || ""),
          created_at: item?.created_at || "",
          raw: item,
        };
      })
      .filter((item) => !!item.document_id);
}

function isAssetLinked(assetId) {
  return linkedAssets.value.some((item) => item.asset_id === assetId);
}

function isDocumentLinked(documentId) {
  const rawId = normalizeDocumentRefId(documentId);
  return linkedDocuments.value.some((item) => normalizeDocumentRefId(item.document_id) === rawId);
}

function getAvailableAssetById(assetId) {
  return availableAssets.value.find((item) => item.asset_id === assetId) || null;
}

function setAssetPreview(assetId, patch) {
  assetPreviewMap.value = {
    ...assetPreviewMap.value,
    [assetId]: {
      ...(assetPreviewMap.value[assetId] || {}),
      ...patch,
    },
  };
}

function revokePreviewEntry(entry) {
  if (!entry) return;
  if (entry.objectUrl && !entry.external && String(entry.objectUrl).startsWith("blob:")) {
    try {
      URL.revokeObjectURL(entry.objectUrl);
    } catch {
      // ignore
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

function isAssetPreviewLoading(assetId) {
  return !!getAssetPreviewEntry(assetId)?.loading;
}

function isAssetPreviewImage(assetId) {
  const entry = getAssetPreviewEntry(assetId);
  const knownMime =
      entry?.contentType ||
      getAvailableAssetById(assetId)?.mime ||
      "";
  const url = entry?.objectUrl || "";

  if (String(knownMime).startsWith("image/")) return true;
  return /\.(png|jpe?g|webp|gif|bmp|svg)(\?|#|$)/i.test(url);
}

function isAssetPreviewAudio(assetId) {
  const entry = getAssetPreviewEntry(assetId);
  const knownMime =
      entry?.contentType ||
      getAvailableAssetById(assetId)?.mime ||
      "";
  const url = entry?.objectUrl || "";

  if (String(knownMime).startsWith("audio/")) return true;
  return /\.(mp3|wav|ogg|m4a|aac|flac|wma)(\?|#|$)/i.test(url);
}

async function ensureAssetPreview(assetId) {
  const id = String(assetId || "").trim();
  if (!id) return;

  const existing = assetPreviewMap.value[id];
  if (existing?.objectUrl || existing?.loading) return;

  setAssetPreview(id, {
    loading: true,
    error: "",
  });

  try {
    const signed = await apiGetAssetUrl(cfg.value, id, { expires_s: 3600 });
    const rawUrl = String(signed?.url || "").trim();
    const fallbackMime = getAvailableAssetById(id)?.mime || "";

    if (!rawUrl) {
      throw new Error("Preview URL unavailable.");
    }

    if (/^https?:\/\//i.test(rawUrl)) {
      setAssetPreview(id, {
        objectUrl: rawUrl,
        external: true,
        loading: false,
        error: "",
        contentType: fallbackMime,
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
      contentType: fallbackMime || blobRes.contentType || "",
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
  const uniqueIds = [...new Set((assetIds || []).map((x) => String(x || "").trim()).filter(Boolean))];
  await Promise.all(uniqueIds.map((id) => ensureAssetPreview(id)));
}

async function loadStories(preserveSelection = true) {
  const resp = await apiListStories(cfg.value);
  stories.value = Array.isArray(resp?.items) ? resp.items : [];

  if (!stories.value.length) {
    selectedStoryId.value = "";
    storyDetail.value = null;
    editTitle.value = "";
    editDescription.value = "";
    return;
  }

  const stillExists =
      preserveSelection &&
      selectedStoryId.value &&
      stories.value.some((item) => item.id === selectedStoryId.value);

  if (!stillExists) {
    selectedStoryId.value = "";
    storyDetail.value = null;
    editTitle.value = "";
    editDescription.value = "";
  }
}

async function loadStoryDetail(storyId) {
  if (!storyId) return;

  const resp = await apiGetStoryDetail(cfg.value, storyId);
  storyDetail.value = resp;
  editTitle.value = resp?.title || "";
  editDescription.value = resp?.description || "";

  void preloadAssetPreviews(
      (Array.isArray(resp?.assets) ? resp.assets : []).map((item) => item?.asset_id || item?.id || "")
  );
}

async function loadSpaceContent() {
  const [assetsResp, documentsResp] = await Promise.all([
    apiListAllSpaceAssets(cfg.value, activeSpaceId.value),
    apiListSpaceDocuments(cfg.value, activeSpaceId.value),
  ]);

  availableAssets.value = normalizeAssetItems(assetsResp?.items);
  availableDocuments.value = normalizeDocumentItems(documentsResp?.items);

  void preloadAssetPreviews(
      availableImageAssets.value.slice(0, 60).map((item) => item.asset_id)
  );
}

async function reloadAll() {
  if (!activeSpaceId.value) return;

  clearFeedback();
  busy.value = true;

  try {
    await loadStories(true);
    if (selectedStoryId.value) {
      await loadStoryDetail(selectedStoryId.value);
    }
    await loadSpaceContent();
  } catch (err) {
    setFriendlyError(err, "Failed to load stories.");
  } finally {
    busy.value = false;
  }
}

async function selectStory(storyId) {
  if (!storyId || storyId === selectedStoryId.value) return;

  clearFeedback();
  busy.value = true;

  try {
    selectedStoryId.value = storyId;
    await loadStoryDetail(storyId);
  } catch (err) {
    setFriendlyError(err, "Failed to load the selected story.");
  } finally {
    busy.value = false;
  }
}

async function createStory() {
  if (!newStoryTitle.value.trim() || !activeSpaceId.value) return;

  clearFeedback();
  creating.value = true;
  busy.value = true;

  try {
    const created = await apiCreateStory(cfg.value, {
      title: newStoryTitle.value.trim(),
      description: newStoryDescription.value.trim(),
    });

    newStoryTitle.value = "";
    newStoryDescription.value = "";
    statusMessage.value = "Story created successfully.";
    markOnboardingStep(cfg.value, 4);

    await loadStories(false);
    selectedStoryId.value = created.id;
    await loadStoryDetail(created.id);
    await loadSpaceContent();
  } catch (err) {
    setFriendlyError(err, "Failed to create the story.");
  } finally {
    creating.value = false;
    busy.value = false;
  }
}

async function saveSelectedStory() {
  if (!selectedStoryId.value || !editTitle.value.trim()) return;

  clearFeedback();
  saving.value = true;
  busy.value = true;

  try {
    await apiUpdateStory(cfg.value, selectedStoryId.value, {
      title: editTitle.value.trim(),
      description: editDescription.value.trim(),
    });

    statusMessage.value = "Story updated successfully.";
    await loadStories(true);
    await loadStoryDetail(selectedStoryId.value);
  } catch (err) {
    setFriendlyError(err, "Failed to save the story.");
  } finally {
    saving.value = false;
    busy.value = false;
  }
}

async function deleteSelectedStory() {
  if (!selectedStoryId.value) return;

  const ok = window.confirm("Are you sure you want to delete this story?");
  if (!ok) return;

  clearFeedback();
  busy.value = true;

  try {
    await apiDeleteStory(cfg.value, selectedStoryId.value);
    statusMessage.value = "Story deleted successfully.";

    await loadStories(false);
  } catch (err) {
    setFriendlyError(err, "Failed to delete the story.");
  } finally {
    busy.value = false;
  }
}

async function toggleAsset(assetId) {
  if (!selectedStoryId.value || !assetId) return;
  if (isAssetLinked(assetId)) {
    await removeAsset(assetId);
  } else {
    await addAsset(assetId);
  }
}

async function addAsset(assetId) {
  if (!selectedStoryId.value || !assetId || isAssetLinked(assetId)) return;

  clearFeedback();
  busy.value = true;

  try {
    await apiAddAssetToStory(cfg.value, selectedStoryId.value, {
      asset_id: assetId,
      position: linkedAssets.value.length,
      note: "",
    });

    statusMessage.value = "Asset added to the story.";
    await loadStoryDetail(selectedStoryId.value);
  } catch (err) {
    setFriendlyError(err, "Failed to add the asset to the story.");
  } finally {
    busy.value = false;
  }
}

async function removeAsset(assetId) {
  if (!selectedStoryId.value || !assetId) return;

  clearFeedback();
  busy.value = true;

  try {
    await apiRemoveAssetFromStory(cfg.value, selectedStoryId.value, assetId);
    statusMessage.value = "Asset removed from the story.";
    await loadStoryDetail(selectedStoryId.value);
  } catch (err) {
    setFriendlyError(err, "Failed to remove the asset from the story.");
  } finally {
    busy.value = false;
  }
}

async function toggleDocument(documentId) {
  if (isDocumentLinked(documentId)) {
    await removeDocument(documentId);
  } else {
    await addDocument(documentId);
  }
}

async function addDocument(documentId) {
  if (!selectedStoryId.value || !documentId || isDocumentLinked(documentId)) return;

  clearFeedback();
  busy.value = true;

  try {
    await apiAddDocumentToStory(cfg.value, selectedStoryId.value, {
      document_id: documentId,
      position: linkedDocuments.value.length,
      note: "",
    });

    statusMessage.value = "Document added to the story.";
    await loadStoryDetail(selectedStoryId.value);
  } catch (err) {
    setFriendlyError(err, "Failed to add the document to the story.");
  } finally {
    busy.value = false;
  }
}

async function removeDocument(documentId) {
  if (!selectedStoryId.value || !documentId) return;

  clearFeedback();
  busy.value = true;

  try {
    await apiRemoveDocumentFromStory(cfg.value, selectedStoryId.value, documentId);
    statusMessage.value = "Document removed from the story.";
    await loadStoryDetail(selectedStoryId.value);
  } catch (err) {
    setFriendlyError(err, "Failed to remove the document from the story.");
  } finally {
    busy.value = false;
  }
}

watch(
    () => activeSpaceId.value,
    async (next, prev) => {
      if (!next || next === prev) return;
      clearAllPreviews();
      await reloadAll();
    }
);

watch(
    () => linkedAssets.value.map((item) => item.asset_id).join("|"),
    () => {
      void preloadAssetPreviews(linkedAssets.value.map((item) => item.asset_id));
    }
);

watch(
    () => availableImageAssets.value.map((item) => item.asset_id).join("|"),
    () => {
      void preloadAssetPreviews(
          availableImageAssets.value.slice(0, 60).map((item) => item.asset_id)
      );
    }
);

function escapeDetailModal(e) {
  if (e.key === "Escape" && detailModalOpen.value) {
    closeDetailModal();
  }
}

async function openDetailModal(type, item) {
  if (!item) return;

  // Try to find full item from available data for richer metadata
  let fullItem = item;
  if (type === "asset" && item.asset_id) {
    const available = getAvailableAssetById(item.asset_id);
    if (available) fullItem = { ...available, position: item.position, note: item.note };
  }

  detailType.value = type;
  detailItem.value = fullItem;
  detailPreviewUrl.value = "";
  detailContent.value = "";
  detailLoading.value = true;
  detailModalOpen.value = true;

  const id = type === "asset" ? fullItem.asset_id : fullItem.document_id;
  if (!id) {
    detailLoading.value = false;
    return;
  }

  try {
    if (type === "asset") {
      const mime = String(fullItem.mime || "").toLowerCase();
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
      detailContent.value = fullItem.raw?.caption || fullItem.raw?.note || "";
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

  document.addEventListener("keydown", escapeDetailModal);
}

function closeDetailModal() {
  detailModalOpen.value = false;
  detailItem.value = null;
  detailPreviewUrl.value = "";
  detailContent.value = "";
  document.removeEventListener("keydown", escapeDetailModal);
}

function toggleDetailItem() {
  if (!detailItem.value || !selectedStoryId.value) return;
  if (detailType.value === "asset") {
    toggleAsset(detailItem.value.asset_id);
  } else {
    toggleDocument(detailItem.value.document_id);
  }
}

onMounted(async () => {
  await reloadAll();
});

onBeforeUnmount(() => {
  clearAllPreviews();
  document.removeEventListener("keydown", escapeDetailModal);
});
</script>

<style scoped>
.story-page {
  display: flex;
  flex-direction: column;
  gap: 24px;
}


.story-grid {
  display: grid;
  grid-template-columns: 0.95fr 1.35fr 1.05fr;
  gap: 18px;
}

.sub-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}

.sub-header h3 {
  margin: 0;
}

.header-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.create-form,
.editor-grid,
.source-block,
.linked-block,
.story-list,
.source-list,
.linked-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.create-form {
  margin-top: 18px;
  margin-bottom: 24px;
  padding-bottom: 20px;
  border-bottom: 1px solid #e2e8f0;
}


.story-item,
.source-item,
.linked-item,
.empty-box,
.empty-editor,
.meta-chip {
  border-radius: 16px;
}

.story-item {
  text-align: left;
  border: 1px solid #e2e8f0;
  background: #f8fafc;
  padding: 14px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
}

.story-item.active {
  background: #f0faf6;
  border-color: #a7d7c5;
  color: #267a5e;
}

.story-item-title {
  display: block;
  max-width: 100%;
  font-weight: 800;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  overflow-wrap: anywhere;
}

.story-item-meta {
  display: -webkit-box;
  max-width: 100%;
  font-size: 0.92rem;
  color: #475569;
  line-height: 1.55;
  overflow: hidden;
  text-overflow: ellipsis;
  overflow-wrap: anywhere;
  word-break: break-word;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.meta-strip {
  margin-top: 16px;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.meta-chip {
  padding: 8px 12px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  font-size: 0.86rem;
  color: #334155;
  font-weight: 700;
}

.editor-grid {
  margin-top: 18px;
}

.action-row {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  flex-wrap: wrap;
}

.linked-sections {
  margin-top: 22px;
  display: grid;
  gap: 16px;
}

.linked-item,
.source-item {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 12px;
  align-items: center;
  padding: 14px;
  border: 1px solid #e2e8f0;
  background: #f8fafc;
}

.linked-main,
.source-main {
  min-width: 0;
}

.linked-main strong,
.source-main strong {
  display: block;
  margin-bottom: 4px;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.linked-main p,
.source-main p {
  margin: 0;
  color: #475569;
  line-height: 1.55;
  font-size: 0.92rem;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.linked-asset-main,
.source-asset-main {
  display: grid;
  grid-template-columns: 120px minmax(0, 1fr);
  gap: 12px;
  align-items: center;
}

.asset-preview-frame {
  width: 120px;
  height: 90px;
  border-radius: 14px;
  overflow: hidden;
  background: #e2e8f0;
  border: 1px solid #cbd5e1;
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.asset-preview-frame.small {
  width: 96px;
  height: 72px;
}

.asset-preview-image {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.asset-preview-placeholder {
  padding: 10px;
  text-align: center;
  font-size: 0.78rem;
  line-height: 1.45;
  color: #64748b;
}

.source-card {
  align-self: start;
  position: sticky;
  top: 88px;
  max-height: calc(100vh - 112px);
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.source-card-header {
  flex-shrink: 0;
}

.source-toolbar {
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 14px 0 12px;
}

.source-search-input {
  width: 100%;
  border: 1px solid #cbd5e1;
  border-radius: 999px;
  padding: 10px 14px;
  font-size: 0.92rem;
  background: #ffffff;
  color: #0f172a;
  outline: none;
}

.source-search-input:focus {
  border-color: #7bc8ad;
  box-shadow: 0 0 0 3px rgba(123, 200, 173, 0.18);
}

.source-tabs {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.source-tab {
  border: 1px solid #e2e8f0;
  background: #f8fafc;
  color: #475569;
  border-radius: 999px;
  padding: 8px 8px;
  font-size: 0.84rem;
  font-weight: 800;
  cursor: pointer;
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 6px;
  transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.source-tab span {
  min-width: 22px;
  height: 22px;
  border-radius: 999px;
  background: #e2e8f0;
  color: #334155;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.74rem;
}

.source-tab.active {
  background: #f0faf6;
  border-color: #7bc8ad;
  color: #267a5e;
}

.source-tab.active span {
  background: #2f8f71;
  color: #ffffff;
}

.source-panel-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding-right: 0;

  /* Firefox */
  scrollbar-width: none;

  /* IE / old Edge */
  -ms-overflow-style: none;
}

.source-panel-scroll::-webkit-scrollbar {
  width: 8px;
}

.source-panel-scroll::-webkit-scrollbar-thumb {
  background: #cbd5e1;
  border-radius: 999px;
}

.source-audio-main {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  align-items: center;
  gap: 10px;
}

.source-type-icon {
  width: 38px;
  height: 38px;
  border-radius: 12px;
  background: #eef6ff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 1.1rem;
}

.source-block + .source-block {
  margin-top: 20px;
}

.asset-card-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.asset-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 28px 10px 12px;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  background: #f8fafc;
  transition: border-color 0.15s, box-shadow 0.15s;
  overflow: hidden;
}

.asset-card:hover {
  border-color: #a7d7c5;
  box-shadow: 0 4px 14px rgba(15, 23, 42, 0.07);
}

.asset-card-ribbon {
  position: absolute;
  top: 0;
  right: 0;
  width: 42px;
  height: 42px;
  border: none;
  background: #2f8f71;
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  padding: 0;
  clip-path: polygon(100% 0, 0 0, 100% 100%);
  transition: background 0.15s;
  z-index: 2;
}

.asset-card-ribbon svg {
  position: absolute;
  top: 5px;
  right: 5px;
}

.asset-card-ribbon:hover:not(:disabled) {
  background: #227a60;
}

.asset-card-ribbon:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.asset-card-ribbon.linked {
  background: #dc2626;
}

.asset-card-ribbon.linked:hover:not(:disabled) {
  background: #b91c1c;
}

.asset-card-id {
  display: block;
  width: 100%;
  text-align: left;
  font-size: 0.72rem;
  font-weight: 700;
  color: #334155;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  padding: 0 28px 0 4px;
}

.asset-card-preview {
  width: 100%;
  aspect-ratio: 4 / 3;
  border-radius: 10px;
  overflow: hidden;
  background: #e2e8f0;
  border: 1px solid #cbd5e1;
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.asset-card-thumb {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.asset-card-icon {
  display: grid;
  place-items: center;
  width: 100%;
  height: 100%;
}

.asset-card-tooltip {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 8px 10px;
  background: rgba(15, 23, 42, 0.88);
  border-radius: 0 0 14px 14px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  opacity: 0;
  transform: translateY(4px);
  transition: opacity 0.18s, transform 0.18s;
  pointer-events: none;
  z-index: 3;
}

.asset-card:hover .asset-card-tooltip {
  opacity: 1;
  transform: translateY(0);
}

.tooltip-mime {
  font-size: 0.72rem;
  font-weight: 700;
  color: #e2e8f0;
}

.tooltip-doc {
  font-size: 0.68rem;
  color: #94a3b8;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tooltip-date {
  font-size: 0.66rem;
  color: #64748b;
}

.empty-box,
.empty-editor {
  padding: 16px;
  background: #f8fafc;
  border: 1px dashed #cbd5e1;
  color: #64748b;
  line-height: 1.6;
}

.empty-editor {
  margin-top: 18px;
}


.story-action-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  border-radius: 999px;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
  transition: transform 0.15s ease, box-shadow 0.15s ease, background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.story-add-btn {
  min-width: 76px;
  border: 1px solid #b6e2d2;
  background: linear-gradient(135deg, #f0faf6 0%, #ffffff 100%);
  color: #2f8f71;
  box-shadow: 0 8px 20px rgba(47, 143, 113, 0.1);
}

.story-add-btn:hover:not(:disabled) {
  background: #dff1ea;
  border-color: #7bc8ad;
  color: #1f7a5f;
  transform: translateY(-1px);
  box-shadow: 0 12px 24px rgba(47, 143, 113, 0.16);
}

.story-remove-btn {
  min-width: 82px;
  border: 1px solid #fecaca;
  background: linear-gradient(135deg, #fff7f7 0%, #ffffff 100%);
  color: #dc2626;
  box-shadow: 0 8px 20px rgba(220, 38, 38, 0.08);
}

.story-remove-btn:hover:not(:disabled) {
  background: #fee2e2;
  border-color: #fca5a5;
  color: #b91c1c;
  transform: translateY(-1px);
  box-shadow: 0 12px 24px rgba(220, 38, 38, 0.12);
}

.story-action-btn:active:not(:disabled) {
  transform: translateY(0);
  box-shadow: 0 6px 16px rgba(47, 143, 113, 0.1);
}

.story-action-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

.small-btn {
  padding: 8px 12px;
  font-size: 0.88rem;
}

.source-add-btn {
  min-width: 72px;
  justify-self: end;
  white-space: nowrap;
}

.full-width {
  width: 100%;
}


@media (max-width: 1180px) {
  .story-grid {
    grid-template-columns: 1fr;
  }

  .source-card {
    position: static;
    max-height: none;
  }

  .source-panel-scroll {
    max-height: 560px;
  }
}

@media (max-width: 640px) {
  .linked-asset-main,
  .source-asset-main {
    grid-template-columns: 1fr;
  }

  .asset-preview-frame,
  .asset-preview-frame.small {
    width: 100%;
    height: 180px;
  }
}
</style>

<style>
/* Memory Detail Modal (unscoped — teleported to body) */
.detail-modal-card {
  width: min(600px, 100%);
  max-height: 86vh;
  display: flex;
  flex-direction: column;
  padding: 0;
  overflow: hidden;
}

.detail-modal-header {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 24px 28px 16px;
  border-bottom: 1px solid #e2e8f0;
}

.detail-modal-header h3 {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: #18322c;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 480px;
}

.modal-close-btn-header {
  flex-shrink: 0;
  width: 36px;
  height: 36px;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  background: #f8fafc;
  color: #64748b;
  font-size: 20px;
  line-height: 1;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background 0.12s, color 0.12s;
}

.modal-close-btn-header:hover {
  background: #f1f5f9;
  color: #1e293b;
}

.detail-modal-body {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: 20px 28px;
  scrollbar-width: thin;
  scrollbar-color: rgba(47, 143, 113, 0.4) #f1f5f9;
}

.detail-loading {
  text-align: center;
  padding: 32px;
  color: #64748b;
  font-size: 15px;
}

.detail-preview-area {
  margin-bottom: 20px;
  border-radius: 12px;
  overflow: hidden;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  min-height: 120px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.detail-preview-img {
  width: 100%;
  max-height: 360px;
  object-fit: contain;
  display: block;
}

.detail-preview-audio {
  width: 100%;
  padding: 16px;
}

.detail-preview-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 32px;
  color: #94a3b8;
  font-size: 14px;
}

.detail-meta-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-bottom: 16px;
}

.meta-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.meta-field label {
  font-size: 12px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: #94a3b8;
}

.meta-field input {
  min-height: 40px;
  padding: 0 12px;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 13px;
  color: #475569;
  background: #f8fafc;
  font-family: inherit;
}

.detail-content-area {
  margin-bottom: 8px;
}

.detail-content-area label {
  display: block;
  font-size: 12px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: #94a3b8;
  margin-bottom: 6px;
}

.detail-content-text {
  padding: 14px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  font-size: 14px;
  line-height: 1.6;
  color: #334155;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 240px;
  overflow-y: auto;
  margin: 0;
  font-family: inherit;
}

.detail-modal-footer {
  flex: 0 0 auto;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 16px 28px 24px;
  border-top: 1px solid #e2e8f0;
}

.detail-toggle-btn.detail-add-btn {
  background: linear-gradient(135deg, #2f8f71, #4ea785);
  color: #ffffff;
}

.detail-toggle-btn.detail-remove-btn {
  background: #fef2f2;
  color: #991b1b;
  border: 1px solid #fecaca;
}

@media (max-width: 640px) {
  .detail-modal-card {
    width: 100%;
    max-height: 92vh;
    border-radius: 16px 16px 0 0;
  }

  .detail-meta-grid {
    grid-template-columns: 1fr;
  }

  .detail-modal-header,
  .detail-modal-body,
  .detail-modal-footer {
    padding-left: 20px;
    padding-right: 20px;
  }
}
</style>
