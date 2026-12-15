<template>
  <section class="people-page">
    <div v-if="isViewer" class="permission-banner">
      <p><strong>Insufficient Role</strong> — You are viewing this page as a Viewer. Managing people and faces requires Editor or Owner permissions.</p>
    </div>
    <div class="page-intro">
      <p class="kicker">People</p>
      <h1>People &amp; Face Management</h1>
      <p>Browse identified people, name face clusters, and link clusters to canonical persons.</p>
    </div>

    <!-- Summary cards -->
    <div class="summary-grid">
      <article class="summary-card">
        <strong>{{ persons.length }}</strong>
        <span>Canonical Persons</span>
      </article>
      <article class="summary-card">
        <strong>{{ clusters.length }}</strong>
        <span>Total Clusters</span>
      </article>
      <article class="summary-card">
        <strong>{{ linkedClusterCount }}</strong>
        <span>Linked Clusters</span>
      </article>
      <article class="summary-card">
        <strong>{{ unlinkedClusterCount }}</strong>
        <span>Unlinked Clusters</span>
      </article>
    </div>

    <!-- Status banners -->
    <div v-if="error" class="alert alert-error">{{ error }}</div>
    <div v-if="success" class="alert alert-success">{{ success }}</div>

    <!-- Main 3-column grid -->
    <div class="people-grid">
      <!-- LEFT: list panel -->
      <aside class="panel-card list-card">
        <div class="card-header">
          <div>
            <p class="kicker">Browse</p>
            <h2>{{ activeTab === 'persons' ? 'Canonical Persons' : 'Face Clusters' }}</h2>
          </div>
          <button class="btn-primary small-btn" @click="showCreatePerson = true" v-if="activeTab === 'persons'">+ New</button>
        </div>

        <!-- Tabs -->
        <div class="tab-row">
          <button class="tab-btn" :class="{ active: activeTab === 'persons' }" @click="activeTab = 'persons'">Canonical Persons</button>
          <button class="tab-btn" :class="{ active: activeTab === 'clusters' }" @click="activeTab = 'clusters'">Face Clusters</button>
        </div>

        <!-- Search (persons tab only) -->
        <div v-if="activeTab === 'persons'" class="search-row person-search-tools">
          <input class="search-input" v-model="personSearch" @input="debouncedSearchPersons" placeholder="Search people..." />
          <label class="show-merged-toggle">
            <input type="checkbox" v-model="showMergedPersons" />
            <span>Show merged</span>
          </label>
        </div>

        <!-- Person list -->
        <div v-if="activeTab === 'persons'" class="queue-list">
          <div v-if="!persons.length" class="empty-box">No canonical persons yet</div>
          <div
            v-for="p in persons"
            :key="p.id"
            class="queue-item"
            :class="{ selected: selectedType === 'person' && selectedId === p.id }"
            @click="selectPerson(p)"
          >
            <div class="item-thumb person-thumb">
              <span>{{ (p.display_name || '?').charAt(0) }}</span>
            </div>
            <div class="item-info">
              <strong>{{ p.display_name || '(unnamed)' }}</strong>
              <small v-if="p.aliases && p.aliases.length">{{ p.aliases.join(', ') }}</small>
              <small v-if="p.merged_into_person_id" class="merged-tag">Merged → {{ displayPersonName(p.merged_into_person_id) }}</small>
            </div>
          </div>
        </div>

        <!-- Cluster list -->
        <div v-if="activeTab === 'clusters'" class="queue-list">
          <div v-if="!clusters.length" class="empty-box">No face clusters yet</div>
          <div
            v-for="c in clusters"
            :key="c.cluster_id"
            class="queue-item"
            :class="{ selected: selectedType === 'cluster' && selectedId === c.cluster_id }"
            @click="selectCluster(c)"
          >
            <div class="item-thumb cluster-thumb">
              <img v-if="coverUrls[c.cluster_id]" :src="coverUrls[c.cluster_id]" :alt="c.label || c.cluster_id" />
              <span v-else>?</span>
            </div>
            <div class="item-info">
              <strong>{{ c.label || c.cluster_id }}</strong>
              <small>{{ c.face_count || 0 }} faces</small>
              <small v-if="c.person_display_name" class="linked-tag">→ {{ c.person_display_name }}</small>
              <small v-else class="unlinked-tag">Unlinked</small>
            </div>
          </div>
        </div>
      </aside>

      <!-- CENTER: photo grid -->
      <article class="panel-card detail-card">
        <div class="card-header">
          <div>
            <p class="kicker">{{ selectedType === 'person' ? 'Person' : selectedType === 'cluster' ? 'Cluster' : 'Detail' }}</p>
            <h2>{{ selectedItemName }}</h2>
          </div>
          <button v-if="selectedId" class="refresh-photos-btn small-btn" @click="reloadPhotos" title="Refresh photos">
            <svg class="refresh-icon" viewBox="0 0 20 20" aria-hidden="true" focusable="false">
              <path d="M16.25 5.4a7 7 0 1 0 1.05 5.76" />
              <path d="M16.25 5.4V2.75" />
              <path d="M16.25 5.4h-2.65" />
            </svg>
            <span>Refresh</span>
          </button>
        </div>

        <div v-if="!selectedId" class="empty-state">
          <p>Select a person or cluster from the left to view photos</p>
        </div>

        <div v-else-if="photoLoading" class="empty-state">
          <p>Loading photos...</p>
        </div>

        <div v-else-if="!photos.length && selectedType !== 'person'" class="empty-state">
          <p>No photos yet</p>
        </div>

        <div class="photo-grid">
          <div
            v-for="photo in photos"
            :key="photo.asset_id"
            class="photo-cell"
            @click="openFaceCorrectionModal(photo)"
            title="Open face-level corrections"
          >
            <img
              v-if="photo.objectUrl"
              :src="photo.objectUrl"
              :alt="photo.caption || photo.asset_id"
              loading="lazy"
            />
            <div v-else class="photo-placeholder">IMG</div>
            <span v-if="photo.best_source" class="source-badge" :class="photo.best_source">{{ sourceLabel(photo.best_source) }}</span>
            <button
              class="face-correction-btn"
              @click.stop="openFaceCorrectionModal(photo)"
              title="Face-level corrections"
            >Faces</button>
            <!-- Remove manual tag button -->
            <button
              v-if="photo.best_source === 'manual'"
              class="remove-tag-btn"
              @click.stop="removeManualTag(photo.asset_id)"
              title="Remove manual tag"
            >&times;</button>
          </div>

          <!-- Add photo cell (+) -->
          <div
            v-if="selectedType === 'person' && selectedId"
            class="photo-cell add-photo-cell"
            @click="openAddPhotoModal"
            title="Add photos from space"
          >
            <div class="add-photo-inner">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round">
                <line x1="12" y1="5" x2="12" y2="19"/>
                <line x1="5" y1="12" x2="19" y2="12"/>
              </svg>
            </div>
          </div>
        </div>
      </article>

      <!-- RIGHT: operations panel -->
      <aside class="panel-card side-card">
        <div class="card-header">
          <div>
            <p class="kicker">Operations</p>
            <h2>Operations</h2>
          </div>
        </div>

        <!-- Always available recovery entry for hidden/excluded faces -->
        <div class="ops-section recovery-section">
          <div class="op-block recovery-block">
            <p class="op-label">Face Corrections</p>
            <p class="op-hint">Review and undo face-level overrides or excluded faces, even if a photo disappeared from the current list.</p>
            <button class="btn-primary small-btn" @click="openOverridesModal">View Corrections</button>
          </div>
        </div>

        <!-- No selection -->
        <div v-if="!selectedId" class="empty-box">Select an item to view operations</div>

        <!-- Person operations -->
        <div v-if="selectedType === 'person'" class="ops-section">
          <div v-if="selectedPerson?.merged_into_person_id" class="op-block merged-warning">
            <p class="op-label">Merged Person</p>
            <p class="op-hint">This person currently redirects to {{ displayPersonName(selectedPerson.merged_into_person_id) }}. Use Undo Merge to restore it as an active person.</p>
          </div>

          <!-- Edit name -->
          <div class="op-block">
            <p class="op-label">Edit Name</p>
            <div class="op-row">
              <input class="field-input" v-model="editPersonName" placeholder="Display name" />
              <button class="btn-primary small-btn" @click="savePersonName" :disabled="!editPersonName.trim() || selectedPerson?.merged_into_person_id">Save</button>
            </div>
          </div>

          <!-- Edit aliases -->
          <div class="op-block">
            <p class="op-label">Aliases (comma-separated)</p>
            <div class="op-row">
              <input class="field-input" v-model="editPersonAliases" placeholder="alias1, alias2" />
              <button class="btn-primary small-btn" @click="savePersonAliases" :disabled="selectedPerson?.merged_into_person_id">Save</button>
            </div>
          </div>

          <!-- Merge -->
          <div class="op-block">
            <p class="op-label">Merge Person</p>
            <p class="op-hint">Merge this person into a target person (reversible)</p>
            <button class="merge-into-btn small-btn" @click="showMergeModal = true" :disabled="selectedPerson?.merged_into_person_id">Merge into...</button>
          </div>

          <!-- Undo merge -->
          <div v-if="selectedPerson?.merged_into_person_id" class="op-block">
            <p class="op-label">Undo Merge</p>
            <button class="btn-primary small-btn" @click="undoMerge">Undo Merge</button>
          </div>

          <!-- Delete -->
          <div class="op-block danger-zone">
            <p class="op-label">Delete Person</p>
            <p class="op-hint">Irreversible — removes all associated links</p>
            <button class="btn-danger small-btn" @click="deletePerson">Delete</button>
          </div>

        </div>

        <!-- Cluster operations -->
        <div v-if="selectedType === 'cluster'" class="ops-section">
          <!-- Assign to person -->
          <div class="op-block">
            <p class="op-label">Assign to Canonical Person</p>
            <p class="op-hint">Review cluster photos to verify identity, then select a target person</p>
            <button class="btn-primary small-btn" @click="openAssignModal">Assign to Person</button>
          </div>

          <!-- Unassign -->
          <div v-if="selectedCluster?.person_id" class="op-block">
            <p class="op-label">Unassign</p>
            <button class="merge-into-btn small-btn" @click="unassignCluster">Unlink Cluster</button>
          </div>

          <!-- Rename label -->
          <div class="op-block">
            <p class="op-label">Rename Cluster Label</p>
            <div class="op-row">
              <input class="field-input" v-model="editClusterLabel" placeholder="Label name" />
              <button class="btn-primary small-btn" @click="saveClusterLabel" :disabled="!editClusterLabel.trim()">Save</button>
            </div>
          </div>

          <!-- View linked person -->
          <div v-if="selectedCluster?.person_display_name" class="op-block">
            <p class="op-label">Linked Person</p>
            <p class="op-value">{{ selectedCluster.person_display_name }}</p>
          </div>

        </div>

        <!-- Pipeline actions -->
        <div v-if="capabilities.faces" class="pipeline-section">
          <div class="pipeline-buttons">
            <button class="btn-primary small-btn" @click="runClustering" :disabled="immLoading">Run Face Clustering</button>
            <button class="btn-primary small-btn" @click="syncFaces" :disabled="immLoading">Sync Clusters to Local</button>
            <button class="btn-primary small-btn" @click="pruneFaces" :disabled="immLoading">Prune Ghost Clusters</button>
          </div>
          <p v-if="immStatus" class="imm-status">{{ immStatus }}</p>
        </div>
      </aside>
    </div>

    <!-- Create Person Modal -->
    <Teleport to="body">
      <div v-if="showCreatePerson" class="modal-overlay" @click.self="showCreatePerson = false">
        <div class="modal-card">
          <h3>Create Canonical Person</h3>
          <div class="modal-field">
            <label>Display Name</label>
            <input class="field-input" v-model="newPersonName" placeholder="Name" />
          </div>
          <div class="modal-field">
            <label>Aliases (comma-separated)</label>
            <input class="field-input" v-model="newPersonAliases" placeholder="alias1, alias2" />
          </div>
          <div class="modal-actions">
            <button class="btn-ghost" @click="showCreatePerson = false">Cancel</button>
            <button class="btn-primary" @click="createPerson" :disabled="!newPersonName.trim()">Create</button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- Merge Person Modal -->
    <Teleport to="body">
      <div v-if="showMergeModal" class="modal-overlay" @click.self="showMergeModal = false">
        <div class="modal-card">
          <h3>Merge Person</h3>
          <p class="modal-desc">Merge <strong>{{ selectedPerson?.display_name }}</strong> into the following target person:</p>
          <div class="merge-search">
            <input class="field-input" v-model="mergeSearch" placeholder="Search target person..." />
          </div>
          <div class="merge-list">
            <div
              v-for="p in mergeTargets"
              :key="p.id"
              class="merge-item"
              :class="{ picked: mergeTargetId === p.id }"
              @click="mergeTargetId = p.id"
            >
              <span class="merge-radio">{{ mergeTargetId === p.id ? '●' : '○' }}</span>
              <span>{{ p.display_name || '(unnamed)' }}</span>
              <small v-if="p.aliases?.length">({{ p.aliases.join(', ') }})</small>
            </div>
            <div v-if="!mergeTargets.length" class="empty-box">No matching persons</div>
          </div>
          <div class="modal-actions">
            <button class="btn-ghost" @click="showMergeModal = false">Cancel</button>
            <button class="btn-primary" @click="mergePerson" :disabled="!mergeTargetId">Confirm Merge</button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- Assign Cluster to Person Modal -->
    <Teleport to="body">
      <div v-if="showAssignModal" class="modal-overlay" @click.self="showAssignModal = false">
        <div class="modal-card assign-modal">
          <h3>Assign Cluster to Canonical Person</h3>

          <!-- Cluster photos for verification -->
          <div class="assign-photos-section">
            <p class="assign-section-label">Confirm these photos are of the same person:</p>
            <div v-if="assignClusterPhotosLoading" class="assign-loading">Loading cluster photos...</div>
            <div v-else-if="!assignClusterPhotos.length" class="assign-loading">No photos</div>
            <div v-else class="assign-photo-grid">
              <div v-for="photo in assignClusterPhotos" :key="photo.asset_id" class="assign-photo-cell">
                <img v-if="photo.objectUrl" :src="photo.objectUrl" :alt="photo.asset_id" loading="lazy" />
                <div v-else class="photo-placeholder">IMG</div>
              </div>
            </div>
          </div>

          <!-- Person picker -->
          <div class="assign-person-section">
            <p class="assign-section-label">Select a target person:</p>
            <div class="merge-search">
              <input class="field-input" v-model="assignSearch" placeholder="Search person..." />
            </div>
            <div class="merge-list">
              <div
                v-for="p in assignTargets"
                :key="p.id"
                class="merge-item"
                :class="{ picked: assignTargetId === p.id }"
                @click="assignTargetId = p.id"
              >
                <span class="merge-radio">{{ assignTargetId === p.id ? '●' : '○' }}</span>
                <span>{{ p.display_name || '(unnamed)' }}</span>
                <small v-if="p.aliases?.length">({{ p.aliases.join(', ') }})</small>
              </div>
              <div v-if="!assignTargets.length" class="empty-box">No matching persons — create a new one below</div>
            </div>

            <!-- Inline create new person -->
            <div class="assign-new-person">
              <input class="field-input" v-model="assignNewName" placeholder="Or enter a new name to create..." />
            </div>
          </div>

          <div class="modal-actions">
            <button class="btn-ghost" @click="showAssignModal = false">Cancel</button>
            <button class="btn-primary" @click="confirmAssign" :disabled="!assignTargetId && !assignNewName.trim()">Confirm Assignment</button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- Face Corrections Recovery Modal -->
    <Teleport to="body">
      <div v-if="showOverridesModal" class="modal-overlay" @click.self="closeOverridesModal">
        <div class="modal-card overrides-modal">
          <div class="modal-title-row">
            <div>
              <h3>Face Corrections</h3>
              <p class="modal-desc">Undo excluded faces or forced face assignments without needing the photo to appear in a person list.</p>
            </div>
            <button class="btn-ghost small-btn" @click="loadOverrideRows" :disabled="overridesLoading">Refresh</button>
          </div>

          <div v-if="overridesLoading" class="add-photo-status">Loading corrections...</div>
          <div v-else-if="!overrideRows.length" class="add-photo-status">No face-level corrections in this space</div>
          <div v-else class="override-row-list">
            <div v-for="item in overrideRows" :key="overrideKey(item)" class="override-row-card">
              <div class="override-thumb" @click="openFaceCorrectionFromOverride(item)">
                <img v-if="item.objectUrl" :src="item.objectUrl" :alt="item.asset_id" loading="lazy" />
                <div v-else class="photo-placeholder">IMG</div>
              </div>

              <div class="override-main">
                <div class="override-head">
                  <strong>{{ item.override_excluded ? 'Excluded face' : 'Forced face assignment' }}</strong>
                  <span class="override-badge">{{ item.override_excluded ? 'Excluded' : 'Override' }}</span>
                </div>
                <div class="face-row-meta">
                  <span>Asset: <code>{{ item.asset_id }}</code></span>
                  <span>Cluster: <code>{{ item.cluster_id }}</code></span>
                  <span>Face: <code>{{ item.figure_id }}</code></span>
                  <span v-if="item.override_excluded" class="excluded-text">Status: excluded from people results</span>
                  <span v-else>Forced to: {{ item.override_person_display_name || displayPersonName(item.override_person_id) }}</span>
                  <span v-if="item.face_person_id">Current face person: {{ item.face_person_display_name || displayPersonName(item.face_person_id) }}</span>
                  <span v-if="item.override_note">Note: {{ item.override_note }}</span>
                </div>
              </div>

              <div class="override-actions">
                <button class="btn-primary tiny-btn" @click="openFaceCorrectionFromOverride(item)">Open</button>
                <button class="btn-ghost tiny-btn" @click="undoOverrideFromList(item)" :disabled="faceActionLoading">Undo</button>
              </div>
            </div>
          </div>

          <div class="modal-actions">
            <button class="btn-ghost" @click="closeOverridesModal">Close</button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- Face-level Correction Modal -->
    <Teleport to="body">
      <div v-if="showFaceCorrectionModal" class="modal-overlay" @click.self="closeFaceCorrectionModal">
        <div class="modal-card face-correction-modal">
          <h3>Face-level Corrections</h3>
          <p class="modal-desc">Correct or exclude individual detected faces for this photo. This does not change the cloud cluster.</p>

          <div class="face-modal-layout">
            <div class="face-preview">
              <div v-if="faceCorrectionPhoto?.objectUrl" class="face-image-stage">
                <img
                  :src="faceCorrectionPhoto.objectUrl"
                  :alt="faceCorrectionPhoto.asset_id"
                  @load="onFacePreviewImageLoad"
                />
                <button
                  v-if="selectedFaceBox"
                  type="button"
                  class="face-box-highlight"
                  :style="faceBoxStyle(selectedFaceBox)"
                  :title="selectedFaceBoxLabel"
                >
                  <span>{{ selectedFaceLabel }}</span>
                </button>
              </div>
              <div v-else class="photo-placeholder">IMG</div>
              <small>{{ faceCorrectionPhoto?.asset_id }}</small>
              <small v-if="selectedFaceKey" class="face-preview-hint">Selected: {{ selectedFaceLabel }}</small>
              <small v-else class="face-preview-hint">Click a face row to highlight its box.</small>
            </div>

            <div class="face-list-panel">
              <div v-if="faceRowsLoading" class="add-photo-status">Loading faces...</div>
              <div v-else-if="!faceRows.length" class="add-photo-status">No local face rows found for this photo</div>
              <div v-else class="face-row-list">
                <div
                  v-for="face in faceRows"
                  :key="faceKey(face)"
                  class="face-row-card"
                  :class="{ selected: selectedFaceKey === faceKey(face), noBox: !getFaceBox(face) }"
                  @click="selectFaceRow(face)"
                >
                  <div class="face-row-head">
                    <strong>Face {{ face.figure_id || '?' }}</strong>
                    <span v-if="faceHasOverride(face)" class="override-badge">Override</span>
                  </div>
                  <div class="face-row-meta">
                    <span>Cluster: <code>{{ face.cluster_id }}</code></span>
                    <span>Current person: {{ displayPersonName(face.person_id) }}</span>
                    <span v-if="face.override_excluded" class="excluded-text">Status: excluded</span>
                    <span v-else-if="face.override_person_id">Forced to: {{ displayPersonName(face.override_person_id) }}</span>
                    <span v-if="face.override_note">Note: {{ face.override_note }}</span>
                    <span v-if="!getFaceBox(face)" class="muted-text">No usable face box in boundary_json</span>
                  </div>

                  <div class="face-action-row">
                    <select class="field-input" v-model="faceTargetByKey[faceKey(face)]">
                      <option value="">Select target person...</option>
                      <option v-for="p in faceTargetPersons" :key="p.id" :value="p.id">
                        {{ p.display_name || p.id }}
                      </option>
                    </select>
                    <button class="btn-primary tiny-btn" @click="applyFaceOverride(face)" :disabled="!faceTargetByKey[faceKey(face)] || faceActionLoading">Apply</button>
                    <button class="merge-into-btn tiny-btn" @click="excludeFace(face)" :disabled="faceActionLoading">Exclude</button>
                    <button class="btn-ghost tiny-btn" @click="undoFaceOverride(face)" :disabled="!faceHasOverride(face) || faceActionLoading">Undo</button>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div class="modal-actions">
            <button class="btn-ghost" @click="closeFaceCorrectionModal">Close</button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- Add Photo Modal -->
    <Teleport to="body">
      <div v-if="showAddPhotoModal" class="modal-overlay" @click.self="showAddPhotoModal = false">
        <div class="modal-card add-photo-modal">
          <h3>Add Photos to {{ selectedPerson?.display_name || 'Person' }}</h3>
          <p class="modal-desc">Select photos from this space to link to this person.</p>

          <div v-if="addPhotoLoading" class="add-photo-status">Loading space photos...</div>
          <div v-else-if="!addPhotoItems.length" class="add-photo-status">No photos in this space</div>
          <template v-else>
            <!-- Selection bar -->
            <div class="add-photo-toolbar">
              <span v-if="addPhotoSelected.size" class="selection-count">{{ addPhotoSelected.size }} selected</span>
              <span v-else class="selection-hint">Click photos to select</span>
              <div class="selection-actions">
                <button class="btn-primary tiny-btn" @click="addPhotoSelectAll" v-if="!addPhotoSelected.size">Select All</button>
                <button class="btn-primary tiny-btn" @click="addPhotoClear" v-if="addPhotoSelected.size">Clear</button>
              </div>
            </div>

            <div class="add-photo-grid">
              <div
                v-for="item in addPhotoItems"
                :key="item.asset_id"
                class="add-photo-thumb"
                :class="{ picked: addPhotoSelected.has(item.asset_id) }"
                @click="addPhotoToggle(item.asset_id)"
              >
                <img v-if="item.objectUrl" :src="item.objectUrl" :alt="item.asset_id" loading="lazy" />
                <div v-else class="photo-placeholder">IMG</div>
                <div class="select-overlay" :class="{ checked: addPhotoSelected.has(item.asset_id) }">
                  <svg v-if="addPhotoSelected.has(item.asset_id)" viewBox="0 0 16 16" fill="white"><path d="M6.5 12L2 7.5l1.4-1.4L6.5 9.2l6.1-6.1L14 4.5z"/></svg>
                </div>
              </div>
            </div>
          </template>

          <div class="modal-actions">
            <button class="btn-ghost" @click="showAddPhotoModal = false">Cancel</button>
            <button class="btn-primary" @click="confirmAddPhotos" :disabled="!addPhotoSelected.size || addPhotoConfirming">
              {{ addPhotoConfirming ? 'Adding...' : `Add ${addPhotoSelected.size || ''} Photo(s)` }}
            </button>
          </div>
        </div>
      </div>
    </Teleport>
  </section>
</template>

<script setup>
import { useCapabilities } from "../../composables/useCapabilities";
import { ref, computed, onMounted, watch, inject } from "vue";
import { useTester } from "../../composables/useTester";
import { markOnboardingStep } from "../../utils/onboarding.js";
import {
  apiListPersons,
  apiCreatePerson,
  apiUpdatePerson,
  apiDeletePerson,
  apiListPersonAssets,
  apiMergePerson,
  apiUndoMergePerson,
  apiListPeopleClusters,
  apiUpdatePeopleLabel,
  apiListAssetsForPeopleCluster,
  apiAssignClusterPerson,
  apiUnassignClusterPerson,
  apiImmRunFaceClustering,
  apiImmSyncFaces,
  apiImmPruneFaceClusters,
  apiGetAssetUrl,
  apiListAssetFaces,
  apiListAssetFaceOverrides,
  apiOverrideAssetFace,
  apiDeleteAssetFaceOverride,
  apiGetAssetPeople,
  apiAddManualAssetPerson,
  apiRemoveManualAssetPerson,
  apiListAllSpaceAssets,
} from "../../apiContract";
import { getBlob } from "../../api";

const injectedTester = inject("tester", null);
const tester = injectedTester || useTester();
const capabilities = useCapabilities(tester);
const isViewer = computed(() => {
  const list = tester.spacesList?.value || [];
  const sid = tester.spaceId?.value || "";
  const space = list.find((s) => s.space_id === sid);
  return (space?.role || "").toLowerCase() === "viewer";
});
const cfg = computed(() => tester.cfg.value);
const currentSpaceId = computed(() => tester.spaceId?.value || cfg.value?.spaceId || "");

// --- State ---
const activeTab = ref("persons");
const personSearch = ref("");
const showMergedPersons = ref(false);
const selectedType = ref(null); // "person" | "cluster"
const selectedId = ref(null);
const error = ref("");
const success = ref("");
const loading = ref(false);
const photoLoading = ref(false);

// Persons
const persons = ref([]);
// Clusters
const clusters = ref([]);
const coverUrls = ref({});
// Photos for center panel
const photos = ref([]);

// Person edit
const editPersonName = ref("");
const editPersonAliases = ref("");
const showCreatePerson = ref(false);
const newPersonName = ref("");
const newPersonAliases = ref("");

// Merge
const showMergeModal = ref(false);
const mergeSearch = ref("");
const mergeTargetId = ref(null);

// Cluster edit
const editClusterLabel = ref("");

// Assign modal
const showAssignModal = ref(false);
const assignClusterPhotos = ref([]);
const assignClusterPhotosLoading = ref(false);
const assignSearch = ref("");
const assignTargetId = ref(null);
const assignNewName = ref("");
const allPersonsForAssign = ref([]);

// Manual tag (photo selection — for remove-tag on existing photos)
const selectedPhotoIds = ref(new Set());

// Add photo modal
const showAddPhotoModal = ref(false);
const addPhotoItems = ref([]);
const addPhotoSelected = ref(new Set());
const addPhotoLoading = ref(false);
const addPhotoConfirming = ref(false);

// Face-level correction modal
const showFaceCorrectionModal = ref(false);
const faceCorrectionPhoto = ref(null);
const faceRows = ref([]);
const faceRowsLoading = ref(false);
const faceActionLoading = ref(false);
const faceTargetByKey = ref({});
const faceTargetPersons = ref([]);
const selectedFaceKey = ref("");
const facePreviewNaturalSize = ref({ width: 0, height: 0 });

// Face-level correction recovery list
const showOverridesModal = ref(false);
const overrideRows = ref([]);
const overridesLoading = ref(false);

// Pipeline actions
const immLoading = ref(false);
const immStatus = ref("");

// --- Computed ---
const linkedClusterCount = computed(() => clusters.value.filter(c => c.person_id).length);
const unlinkedClusterCount = computed(() => clusters.value.filter(c => !c.person_id).length);

const selectedPerson = computed(() => {
  if (selectedType.value !== "person") return null;
  return persons.value.find(p => p.id === selectedId.value) || null;
});

const selectedCluster = computed(() => {
  if (selectedType.value !== "cluster") return null;
  return clusters.value.find(c => c.cluster_id === selectedId.value) || null;
});

const personNameById = computed(() => {
  const map = new Map();
  for (const p of [...persons.value, ...faceTargetPersons.value, ...allPersonsForAssign.value]) {
    if (p?.id) map.set(p.id, p.display_name || p.id);
  }
  return map;
});

const selectedItemName = computed(() => {
  if (selectedType.value === "person") return selectedPerson.value?.display_name || "(unnamed)";
  if (selectedType.value === "cluster") {
    const c = selectedCluster.value;
    return c?.label || c?.cluster_id || "";
  }
  return "";
});

const selectedFace = computed(() => {
  if (!selectedFaceKey.value) return null;
  return faceRows.value.find(face => faceKey(face) === selectedFaceKey.value) || null;
});

const selectedFaceBox = computed(() => selectedFace.value ? getFaceBox(selectedFace.value) : null);

const selectedFaceLabel = computed(() => {
  const face = selectedFace.value;
  if (!face) return "Face";
  return `Face ${face.figure_id || "?"}`;
});

const selectedFaceBoxLabel = computed(() => {
  const face = selectedFace.value;
  if (!face) return "Selected face";
  return `${selectedFaceLabel.value} · cluster ${face.cluster_id || "unknown"}`;
});

const mergeTargets = computed(() => {
  const q = mergeSearch.value.toLowerCase();
  return persons.value.filter(p =>
    p.id !== selectedId.value &&
    !p.merged_into_person_id &&
    (!q || (p.display_name || "").toLowerCase().includes(q) || (p.aliases || []).some(a => a.toLowerCase().includes(q)))
  );
});

const assignTargets = computed(() => {
  const q = assignSearch.value.toLowerCase();
  return allPersonsForAssign.value.filter(p =>
    !p.merged_into_person_id &&
    (!q || (p.display_name || "").toLowerCase().includes(q) || (p.aliases || []).some(a => a.toLowerCase().includes(q)))
  );
});


// --- Helpers ---
function clearStatus() {
  error.value = "";
  success.value = "";
}

function setSuccess(msg) {
  success.value = msg;
  error.value = "";
  setTimeout(() => { if (success.value === msg) success.value = ""; }, 4000);
}

function setError(msg) {
  error.value = msg;
  success.value = "";
}

function sourceLabel(source) {
  if (source === "face") return "face";
  if (source === "manual") return "manual";
  if (source === "nlp") return "nlp";
  return source;
}

function displayPersonName(personId) {
  const pid = String(personId || "").trim();
  if (!pid) return "Unassigned";
  return personNameById.value.get(pid) || pid;
}

function faceKey(face) {
  return `${face?.cluster_id || ""}::${face?.figure_id || ""}`;
}

function faceHasOverride(face) {
  return !!(face?.has_override || face?.override_person_id || face?.override_excluded);
}

function overrideKey(item) {
  return `${item?.asset_id_canon || item?.asset_id || ""}::${item?.cluster_id || ""}::${item?.figure_id || ""}`;
}


// --- Image loading (3-tier) ---
async function loadPhotoUrls(items) {
  const result = [];
  for (const item of items) {
    const assetId = item.asset_id || item.id;
    let objectUrl = "";
    try {
      const candidateUrl = String(item.url || "").trim();
      if (candidateUrl && /^https?:\/\//i.test(candidateUrl)) {
        objectUrl = candidateUrl;
      } else if (candidateUrl) {
        const signed = await apiGetAssetUrl(cfg.value, String(assetId), { expires_s: 3600 });
        const url = String(signed?.url || "").trim();
        if (url && /^https?:\/\//i.test(url)) {
          objectUrl = url;
        } else {
          const rel = url || candidateUrl || `/assets/${encodeURIComponent(assetId)}`;
          const blob = await getBlob(cfg.value, rel);
          objectUrl = blob.objectUrl;
        }
      } else {
        const signed = await apiGetAssetUrl(cfg.value, String(assetId), { expires_s: 3600 });
        const url = String(signed?.url || "").trim();
        if (url && /^https?:\/\//i.test(url)) {
          objectUrl = url;
        } else {
          const rel = url || `/assets/${encodeURIComponent(assetId)}`;
          const blob = await getBlob(cfg.value, rel);
          objectUrl = blob.objectUrl;
        }
      }
    } catch {
      objectUrl = "";
    }
    result.push({
      ...item,
      asset_id: assetId,
      objectUrl,
      best_source: item.best_source || (item.links && item.links.length ? item.links[0].source : ""),
    });
  }
  return result;
}

async function loadClusterCoverUrls(clustersList) {
  const map = {};
  for (const c of clustersList) {
    if (c.cover_url && /^https?:\/\//i.test(c.cover_url)) {
      map[c.cluster_id] = c.cover_url;
    } else if (c.cover_uri) {
      try {
        const signed = await apiGetAssetUrl(cfg.value, c.cover_uri, { expires_s: 3600 });
        const url = String(signed?.url || "").trim();
        if (url && /^https?:\/\//i.test(url)) {
          map[c.cluster_id] = url;
        } else {
          const blob = await getBlob(cfg.value, url || `/assets/${encodeURIComponent(c.cover_uri)}`);
          map[c.cluster_id] = blob.objectUrl;
        }
      } catch {
        // no cover
      }
    }
  }
  coverUrls.value = map;
}

// --- Data loading ---
async function loadPersons(query) {
  try {
    const res = await apiListPersons(cfg.value, {
      q: query || undefined,
      limit: 200,
      include_merged: showMergedPersons.value,
    });
    persons.value = res.results || [];
  } catch (e) {
    setError("Failed to load persons: " + (e?.message || e));
  }
}

async function loadClusters() {
  try {
    const res = await apiListPeopleClusters(cfg.value, { limit: 200 });
    clusters.value = res.results || [];
    await loadClusterCoverUrls(clusters.value);
  } catch (e) {
    setError("Failed to load clusters: " + (e?.message || e));
  }
}

async function loadAll() {
  if (!currentSpaceId.value) return;
  loading.value = true;
  clearStatus();
  try {
    await Promise.all([loadPersons(), loadClusters()]);
  } finally {
    loading.value = false;
  }
}

async function loadPhotos() {
  if (!selectedId.value) {
    photos.value = [];
    return;
  }
  photoLoading.value = true;
  try {
    if (selectedType.value === "person") {
      const res = await apiListPersonAssets(cfg.value, selectedId.value, { with_urls: true, expires_s: 3600 });
      const items = res.results || [];
      photos.value = await loadPhotoUrls(items);
    } else if (selectedType.value === "cluster") {
      const res = await apiListAssetsForPeopleCluster(cfg.value, selectedId.value);
      const items = res.assets || [];
      photos.value = await loadPhotoUrls(items);
    }
  } catch (e) {
    setError("Failed to load photos: " + (e?.message || e));
    photos.value = [];
  } finally {
    photoLoading.value = false;
  }
}

async function reloadPhotos() {
  await loadPhotos();
}

// --- Selection ---
function selectPerson(p) {
  selectedType.value = "person";
  selectedId.value = p.id;
  editPersonName.value = p.display_name || "";
  editPersonAliases.value = (p.aliases || []).join(", ");
}

function selectCluster(c) {
  selectedType.value = "cluster";
  selectedId.value = c.cluster_id;
  editClusterLabel.value = c.label || "";
}

// --- Person operations ---
async function savePersonName() {
  if (!selectedId.value || !editPersonName.value.trim()) return;
  try {
    await apiUpdatePerson(cfg.value, selectedId.value, { display_name: editPersonName.value.trim() });
    await loadPersons(personSearch.value);
    setSuccess("Name updated");
  } catch (e) {
    setError("Update failed: " + (e?.message || e));
  }
}

async function savePersonAliases() {
  if (!selectedId.value) return;
  const aliases = editPersonAliases.value.split(",").map(s => s.trim()).filter(Boolean);
  try {
    await apiUpdatePerson(cfg.value, selectedId.value, { aliases });
    await loadPersons(personSearch.value);
    setSuccess("Aliases updated");
  } catch (e) {
    setError("Update failed: " + (e?.message || e));
  }
}

async function createPerson() {
  const name = newPersonName.value.trim();
  if (!name) return;
  const aliases = newPersonAliases.value.split(",").map(s => s.trim()).filter(Boolean);
  try {
    await apiCreatePerson(cfg.value, { display_name: name, aliases: aliases.length ? aliases : undefined });
    showCreatePerson.value = false;
    newPersonName.value = "";
    newPersonAliases.value = "";
    await loadPersons(personSearch.value);
    setSuccess("Person created");
  } catch (e) {
    setError("Create failed: " + (e?.message || e));
  }
}

async function mergePerson() {
  if (!selectedId.value || !mergeTargetId.value) return;
  try {
    await apiMergePerson(cfg.value, mergeTargetId.value, { source_person_id: selectedId.value });
    showMergeModal.value = false;
    mergeTargetId.value = null;
    mergeSearch.value = "";
    await loadPersons(personSearch.value);
    selectedType.value = null;
    selectedId.value = null;
    photos.value = [];
    setSuccess("Person merged");
  } catch (e) {
    setError("Merge failed: " + (e?.message || e));
  }
}

async function undoMerge() {
  if (!selectedId.value) return;
  try {
    await apiUndoMergePerson(cfg.value, selectedId.value);
    await loadPersons(personSearch.value);
    setSuccess("Merge undone");
  } catch (e) {
    setError("Undo failed: " + (e?.message || e));
  }
}

async function deletePerson() {
  if (!selectedId.value) return;
  try {
    // Dry run first
    const dry = await apiDeletePerson(cfg.value, selectedId.value, { dry_run: true });
    const affected = dry?.affected_relations || dry?.affected || 0;
    const msg = affected ? `This will affect ${affected} linked record(s). Confirm delete?` : "Confirm delete this person?";
    if (!window.confirm(msg)) return;
    await apiDeletePerson(cfg.value, selectedId.value, { dry_run: false, force: true });
    await loadPersons(personSearch.value);
    selectedType.value = null;
    selectedId.value = null;
    photos.value = [];
    setSuccess("Person deleted");
  } catch (e) {
    setError("Delete failed: " + (e?.message || e));
  }
}

// --- Cluster operations ---
async function saveClusterLabel() {
  if (!selectedId.value || !editClusterLabel.value.trim()) return;
  try {
    await apiUpdatePeopleLabel(cfg.value, selectedId.value, { label: editClusterLabel.value.trim() });
    await loadClusters();
    setSuccess("Label updated");
  } catch (e) {
    setError("Update failed: " + (e?.message || e));
  }
}

async function unassignCluster() {
  if (!selectedId.value) return;
  try {
    await apiUnassignClusterPerson(cfg.value, selectedId.value);
    await loadClusters();
    setSuccess("Cluster unlinked");
  } catch (e) {
    setError("Unlink failed: " + (e?.message || e));
  }
}

// --- Assign modal ---
async function openAssignModal() {
  showAssignModal.value = true;
  assignTargetId.value = null;
  assignNewName.value = "";
  assignSearch.value = "";

  // Load cluster photos for verification
  assignClusterPhotosLoading.value = true;
  assignClusterPhotos.value = [];
  try {
    const res = await apiListAssetsForPeopleCluster(cfg.value, selectedId.value);
    const items = res.assets || [];
    assignClusterPhotos.value = await loadPhotoUrls(items);
  } catch {
    assignClusterPhotos.value = [];
  } finally {
    assignClusterPhotosLoading.value = false;
  }

  // Load all persons for picker
  try {
    const res = await apiListPersons(cfg.value, { limit: 200 });
    allPersonsForAssign.value = (res.results || []).filter(p => !p.merged_into_person_id);
  } catch {
    allPersonsForAssign.value = [];
  }
}

async function confirmAssign() {
  if (!selectedId.value) return;
  try {
    let personId = assignTargetId.value;
    // Create new person if needed
    if (!personId && assignNewName.value.trim()) {
      const res = await apiCreatePerson(cfg.value, { display_name: assignNewName.value.trim() });
      personId = res.person_id || res.id;
    }
    if (!personId) return;

    await apiAssignClusterPerson(cfg.value, selectedId.value, {
      person_id: personId,
      lock_mapping: false,
    });
    showAssignModal.value = false;
    await loadClusters();
    await loadPersons(personSearch.value);
    setSuccess("Cluster assigned to person");
  } catch (e) {
    setError("Assignment failed: " + (e?.message || e));
  }
}

// --- Advanced (IMM) ---
async function runClustering() {
  immLoading.value = true;
  immStatus.value = "Running face clustering...";
  try {
    await apiImmRunFaceClustering(cfg.value, {});
    immStatus.value = "Clustering job submitted";
    await loadClusters();
    await loadPersons(personSearch.value);
  } catch (e) {
    immStatus.value = "Failed: " + (e?.message || e);
  } finally {
    immLoading.value = false;
  }
}

async function syncFaces() {
  immLoading.value = true;
  immStatus.value = "Syncing clusters to local...";
  try {
    await apiImmSyncFaces(cfg.value, {});
    immStatus.value = "Sync complete";
    await loadClusters();
    await loadPersons(personSearch.value);
  } catch (e) {
    immStatus.value = "Failed: " + (e?.message || e);
  } finally {
    immLoading.value = false;
  }
}

async function pruneFaces() {
  immLoading.value = true;
  immStatus.value = "Pruning ghost clusters...";
  try {
    const res = await apiImmPruneFaceClusters(cfg.value, { dry_run: true });
    immStatus.value = `Dry-run complete: ${res?.pruned || res?.affected || 0} cluster(s) would be pruned`;
  } catch (e) {
    immStatus.value = "Failed: " + (e?.message || e);
  } finally {
    immLoading.value = false;
  }
}

// --- Face corrections recovery list ---
async function loadOverrideRows() {
  overridesLoading.value = true;
  try {
    const res = await apiListAssetFaceOverrides(cfg.value, { limit: 500, include_asset_url: true });
    const rows = (res.results || []).map(item => ({
      ...item,
      asset_id: item.asset_id || item.asset_id_canon,
      url: item.asset_url || "",
    }));
    overrideRows.value = await loadPhotoUrls(rows);
  } catch (e) {
    setError("Failed to load face corrections: " + (e?.message || e));
    overrideRows.value = [];
  } finally {
    overridesLoading.value = false;
  }
}

async function openOverridesModal() {
  showOverridesModal.value = true;
  await loadOverrideRows();
}

function closeOverridesModal() {
  showOverridesModal.value = false;
}

async function openFaceCorrectionFromOverride(item) {
  if (!item?.asset_id && !item?.asset_id_canon) return;
  await openFaceCorrectionModal({
    ...item,
    asset_id: item.asset_id || item.asset_id_canon,
    objectUrl: item.objectUrl || item.asset_url || "",
    url: item.asset_url || item.url || "",
    caption: item.caption || "",
  });
}

async function undoOverrideFromList(item) {
  const assetId = item?.asset_id_canon || item?.asset_id;
  if (!assetId || !item?.cluster_id || !item?.figure_id) return;
  faceActionLoading.value = true;
  try {
    await apiDeleteAssetFaceOverride(cfg.value, assetId, item.cluster_id, String(item.figure_id));
    await loadOverrideRows();
    if (showFaceCorrectionModal.value && faceCorrectionPhoto.value?.asset_id) {
      await loadFaceRowsForCurrentPhoto();
    }
    await loadPhotos();
    setSuccess("Face correction undone");
  } catch (e) {
    setError("Undo face correction failed: " + (e?.message || e));
  } finally {
    faceActionLoading.value = false;
  }
}


// --- Face-level correction modal ---
async function loadFaceTargetPersons() {
  try {
    const res = await apiListPersons(cfg.value, { limit: 500, include_merged: false });
    faceTargetPersons.value = res.results || [];
  } catch {
    faceTargetPersons.value = persons.value.filter(p => !p.merged_into_person_id);
  }
}

async function openFaceCorrectionModal(photo) {
  if (!photo?.asset_id) return;
  faceCorrectionPhoto.value = photo;
  showFaceCorrectionModal.value = true;
  faceRows.value = [];
  faceTargetByKey.value = {};
  selectedFaceKey.value = "";
  facePreviewNaturalSize.value = { width: 0, height: 0 };
  await loadFaceTargetPersons();
  await loadFaceRowsForCurrentPhoto();
}

function closeFaceCorrectionModal() {
  showFaceCorrectionModal.value = false;
  faceCorrectionPhoto.value = null;
  faceRows.value = [];
  faceTargetByKey.value = {};
  selectedFaceKey.value = "";
  facePreviewNaturalSize.value = { width: 0, height: 0 };
}

async function loadFaceRowsForCurrentPhoto() {
  const assetId = faceCorrectionPhoto.value?.asset_id;
  if (!assetId) return;
  faceRowsLoading.value = true;
  try {
    const res = await apiListAssetFaces(cfg.value, assetId);
    const rows = res.faces || [];
    faceRows.value = rows;
    if (!selectedFaceKey.value || !rows.some(face => faceKey(face) === selectedFaceKey.value)) {
      const firstWithBox = rows.find(face => getFaceBox(face));
      selectedFaceKey.value = faceKey(firstWithBox || rows[0] || {});
    }
    const targetMap = {};
    for (const face of rows) {
      targetMap[faceKey(face)] = face.override_person_id || face.person_id || "";
    }
    faceTargetByKey.value = targetMap;
  } catch (e) {
    setError("Failed to load face rows: " + (e?.message || e));
    faceRows.value = [];
    selectedFaceKey.value = "";
  } finally {
    faceRowsLoading.value = false;
  }
}

function onFacePreviewImageLoad(event) {
  const img = event?.target;
  facePreviewNaturalSize.value = {
    width: Number(img?.naturalWidth || 0),
    height: Number(img?.naturalHeight || 0),
  };
}

function selectFaceRow(face) {
  selectedFaceKey.value = faceKey(face);
}

async function refreshAfterFaceCorrectionChange() {
  await loadFaceRowsForCurrentPhoto();
  if (showOverridesModal.value) await loadOverrideRows();
  await loadPhotos();
}

function parseBoundaryValue(face) {
  const raw = face?.boundary_json ?? face?.boundary ?? face?.Boundary;
  if (!raw) return null;
  if (typeof raw === "object") return raw;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

function pickBoundaryNumber(obj, keys) {
  if (!obj || typeof obj !== "object") return null;
  for (const key of keys) {
    const value = obj[key];
    if (value !== undefined && value !== null && value !== "") {
      const n = Number(value);
      if (Number.isFinite(n)) return n;
    }
  }
  return null;
}

function hasAnyBoundaryKey(obj, keys) {
  if (!obj || typeof obj !== "object") return false;
  return keys.some(key => obj[key] !== undefined && obj[key] !== null && obj[key] !== "");
}

function getFaceBox(face) {
  const data = parseBoundaryValue(face);
  const box = data?.Boundary || data?.boundary || data?.FaceBoundary || data?.face_boundary || data;
  if (!box || typeof box !== "object") return null;

  const percentKeys = [
    "LeftPercent", "left_percent", "left_pct",
    "TopPercent", "top_percent", "top_pct",
    "WidthPercent", "width_percent", "width_pct",
    "HeightPercent", "height_percent", "height_pct",
  ];
  const explicitlyPercent = hasAnyBoundaryKey(box, percentKeys);

  let left = pickBoundaryNumber(box, ["Left", "left", "X", "x", "LeftPercent", "left_percent", "left_pct", "x1"]);
  let top = pickBoundaryNumber(box, ["Top", "top", "Y", "y", "TopPercent", "top_percent", "top_pct", "y1"]);
  let width = pickBoundaryNumber(box, ["Width", "width", "W", "w", "WidthPercent", "width_percent", "width_pct"]);
  let height = pickBoundaryNumber(box, ["Height", "height", "H", "h", "HeightPercent", "height_percent", "height_pct"]);
  const right = pickBoundaryNumber(box, ["Right", "right", "X2", "x2"]);
  const bottom = pickBoundaryNumber(box, ["Bottom", "bottom", "Y2", "y2"]);

  if (left === null || top === null) return null;
  if ((width === null || height === null) && right !== null && bottom !== null) {
    width = Math.max(0, right - left);
    height = Math.max(0, bottom - top);
  }
  if (width === null || height === null || width <= 0 || height <= 0) return null;

  const imgW = facePreviewNaturalSize.value.width || 0;
  const imgH = facePreviewNaturalSize.value.height || 0;
  const rawValues = [left, top, width, height];
  const looksLikeRatio = rawValues.every(value => value >= 0 && value <= 1);

  const normalizeX = value => {
    if (explicitlyPercent) return value > 1 ? value : value * 100;
    if (looksLikeRatio) return value * 100;
    // Alibaba Cloud IMM Boundary values are pixel coordinates in the original image.
    // Do not treat numbers like 69 or 87 as percentages; they can be valid pixel values.
    return imgW > 0 ? (value / imgW) * 100 : null;
  };
  const normalizeY = value => {
    if (explicitlyPercent) return value > 1 ? value : value * 100;
    if (looksLikeRatio) return value * 100;
    return imgH > 0 ? (value / imgH) * 100 : null;
  };

  left = normalizeX(left);
  width = normalizeX(width);
  top = normalizeY(top);
  height = normalizeY(height);

  if ([left, top, width, height].some(v => v === null || !Number.isFinite(v))) return null;

  return {
    left: Math.max(0, Math.min(100, left)),
    top: Math.max(0, Math.min(100, top)),
    width: Math.max(0.5, Math.min(100, width)),
    height: Math.max(0.5, Math.min(100, height)),
  };
}

function faceBoxStyle(box) {
  return {
    left: `${box.left}%`,
    top: `${box.top}%`,
    width: `${box.width}%`,
    height: `${box.height}%`,
  };
}

async function applyFaceOverride(face) {
  const assetId = faceCorrectionPhoto.value?.asset_id;
  const targetPersonId = faceTargetByKey.value[faceKey(face)];
  if (!assetId || !face?.cluster_id || !face?.figure_id || !targetPersonId) return;
  faceActionLoading.value = true;
  try {
    await apiOverrideAssetFace(cfg.value, assetId, face.cluster_id, String(face.figure_id), {
      override_person_id: targetPersonId,
      excluded: false,
      note: "set from People page",
    });
    await refreshAfterFaceCorrectionChange();
    setSuccess("Face override applied. You can undo it from this modal or from Face Corrections.");
  } catch (e) {
    setError("Face override failed: " + (e?.message || e));
  } finally {
    faceActionLoading.value = false;
  }
}

async function excludeFace(face) {
  const assetId = faceCorrectionPhoto.value?.asset_id;
  if (!assetId || !face?.cluster_id || !face?.figure_id) return;
  faceActionLoading.value = true;
  try {
    await apiOverrideAssetFace(cfg.value, assetId, face.cluster_id, String(face.figure_id), {
      override_person_id: null,
      excluded: true,
      note: "excluded from People page",
    });
    await refreshAfterFaceCorrectionChange();
    setSuccess("Face excluded. You can undo it from this modal or from Face Corrections.");
  } catch (e) {
    setError("Exclude failed: " + (e?.message || e));
  } finally {
    faceActionLoading.value = false;
  }
}

async function undoFaceOverride(face) {
  const assetId = faceCorrectionPhoto.value?.asset_id;
  if (!assetId || !face?.cluster_id || !face?.figure_id) return;
  faceActionLoading.value = true;
  try {
    await apiDeleteAssetFaceOverride(cfg.value, assetId, face.cluster_id, String(face.figure_id));
    await refreshAfterFaceCorrectionChange();
    setSuccess("Face override undone");
  } catch (e) {
    setError("Undo face override failed: " + (e?.message || e));
  } finally {
    faceActionLoading.value = false;
  }
}

// --- Add photo modal ---
async function openAddPhotoModal() {
  showAddPhotoModal.value = true;
  addPhotoSelected.value = new Set();
  addPhotoLoading.value = true;
  try {
    const res = await apiListAllSpaceAssets(cfg.value, currentSpaceId.value);
    const allItems = Array.isArray(res?.items) ? res.items : [];
    const imageItems = allItems.filter(a => {
      const hint = String(a.mime || a.mime_type || a.content_type || a.filename || a.path || "").toLowerCase();
      if (/\.(mp3|wav|m4a|aac|ogg|flac|webm)\b/.test(hint) || hint.includes("audio/")) return false;
      return true;
    });
    addPhotoItems.value = await loadPhotoUrls(imageItems);
  } catch (e) {
    setError("Failed to load space photos: " + (e?.message || e));
    addPhotoItems.value = [];
  } finally {
    addPhotoLoading.value = false;
  }
}

function addPhotoToggle(assetId) {
  const s = new Set(addPhotoSelected.value);
  if (s.has(assetId)) s.delete(assetId);
  else s.add(assetId);
  addPhotoSelected.value = s;
}

function addPhotoSelectAll() {
  addPhotoSelected.value = new Set(addPhotoItems.value.map(p => p.asset_id));
}

function addPhotoClear() {
  addPhotoSelected.value = new Set();
}

async function confirmAddPhotos() {
  if (!selectedId.value || !addPhotoSelected.value.size) return;
  addPhotoConfirming.value = true;
  let ok = 0, fail = 0;
  for (const assetId of addPhotoSelected.value) {
    try {
      await apiAddManualAssetPerson(cfg.value, assetId, { person_id: selectedId.value });
      ok++;
    } catch { fail++; }
  }
  addPhotoConfirming.value = false;
  showAddPhotoModal.value = false;
  await loadPhotos();
  if (fail) setError(`${ok} added, ${fail} failed`);
  else setSuccess(`${ok} photo(s) added to ${selectedPerson.value?.display_name || "person"}`);
}

async function removeManualTag(assetId) {
  if (!selectedType.value || !selectedId.value) return;
  try {
    if (selectedType.value === "person") {
      await apiRemoveManualAssetPerson(cfg.value, assetId, selectedId.value);
    } else {
      const res = await apiGetAssetPeople(cfg.value, assetId);
      const manual = (res.results || []).find(r => r.source === "manual");
      if (manual) {
        await apiRemoveManualAssetPerson(cfg.value, assetId, manual.person_id);
      }
    }
    await loadPhotos();
    setSuccess("Manual tag removed");
  } catch (e) {
    setError("Remove failed: " + (e?.message || e));
  }
}

// --- Search debounce ---
let searchTimer = null;
function debouncedSearchPersons() {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => loadPersons(personSearch.value), 300);
}

watch(showMergedPersons, async () => {
  await loadPersons(personSearch.value);
  if (selectedType.value === "person" && selectedId.value && !persons.value.some(p => p.id === selectedId.value)) {
    selectedType.value = null;
    selectedId.value = null;
    photos.value = [];
  }
});

// --- Lifecycle ---
onMounted(async () => {
  if (currentSpaceId.value) await loadAll();
  markOnboardingStep(tester.cfg.value, 5);
});

watch(currentSpaceId, async (sid) => {
  if (sid) {
    selectedType.value = null;
    selectedId.value = null;
    photos.value = [];
    await loadAll();
  }
});

watch(selectedId, async () => {
  if (selectedId.value) {
    await loadPhotos();
  } else {
    photos.value = [];
  }
});
</script>

<style scoped>
.people-page {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.page-intro {
  margin-bottom: 4px;
}
.page-intro h1 {
  font-size: 2rem;
  margin: 4px 0 6px;
}
.page-intro p {
  color: #64748b;
  font-size: 0.95rem;
}

/* Summary grid */
.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}
.summary-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 22px;
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.summary-card strong {
  font-size: 1.6rem;
  color: #18322c;
}
.summary-card span {
  font-size: 0.82rem;
  color: #64748b;
  font-weight: 600;
}

/* Main grid */
.people-grid {
  display: grid;
  grid-template-columns: 0.95fr 1.35fr 1.05fr;
  gap: 18px;
  align-items: start;
  min-width: 0;
}

/* Tabs */
.tab-row {
  display: flex;
  gap: 6px;
  margin-bottom: 14px;
}
.tab-btn {
  flex: 1;
  padding: 8px 0;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  background: #f8fafc;
  color: #475569;
  font-size: 0.82rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s;
}
.tab-btn.active {
  background: #2f8f71;
  color: white;
  border-color: #2f8f71;
}

/* Search */
.search-row {
  margin-bottom: 12px;
}
.search-input {
  width: 100%;
  padding: 10px 14px;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  font-size: 0.9rem;
  outline: none;
  transition: border-color 0.15s;
  box-sizing: border-box;
}
.search-input:focus {
  border-color: #2f8f71;
}
.person-search-tools {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.show-merged-toggle {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 0.78rem;
  font-weight: 600;
  color: #64748b;
}
.show-merged-toggle input {
  accent-color: #2f8f71;
}

/* Queue list */
.queue-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  max-height: 520px;
  overflow-y: auto;
  padding-right: 4px;
}
.queue-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 14px;
  cursor: pointer;
  transition: background 0.12s;
}
.queue-item:hover {
  background: #f1f5f9;
}
.queue-item.selected {
  background: #f0faf6;
  border: 1px solid #b6e2d2;
}

/* Item thumb */
.item-thumb {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  overflow: hidden;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}
.person-thumb {
  background: #e8f5f0;
  color: #4338ca;
  font-weight: 700;
  font-size: 1rem;
}
.cluster-thumb {
  background: #f1f5f9;
}
.cluster-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.cluster-thumb span {
  color: #94a3b8;
  font-size: 0.85rem;
}

/* Item info */
.item-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.item-info strong {
  font-size: 0.88rem;
  color: #18322c;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.item-info small {
  font-size: 0.75rem;
  color: #94a3b8;
}
.merged-tag {
  color: #b91c1c !important;
  font-weight: 600;
}
.linked-tag {
  color: #16a34a !important;
  font-weight: 600;
}
.unlinked-tag {
  color: #d97706 !important;
  font-weight: 600;
}

/* Empty states */
.empty-box {
  padding: 20px;
  text-align: center;
  color: #94a3b8;
  font-size: 0.85rem;
}
.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 200px;
  color: #94a3b8;
  font-size: 0.95rem;
}

/* Photo grid */
.photo-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(130px, 1fr));
  gap: 10px;
}
.photo-grid-gap { margin-bottom: 8px; }
.photo-cell {
  position: relative;
  border-radius: 14px;
  overflow: hidden;
  aspect-ratio: 1;
  background: #f1f5f9;
  cursor: pointer;
  transition: border-color 0.15s, box-shadow 0.15s;
  border: 2px solid transparent;
}
.photo-cell:hover {
  border-color: #b6e2d2;
}
.photo-cell.selected {
  border-color: #2f8f71;
  box-shadow: 0 0 0 2px rgba(47, 143, 113, 0.2);
}
.photo-cell img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.photo-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #94a3b8;
  font-size: 0.8rem;
}
.source-badge {
  position: absolute;
  bottom: 6px;
  left: 6px;
  font-size: 0.65rem;
  font-weight: 700;
  padding: 2px 6px;
  border-radius: 6px;
  text-transform: uppercase;
}
.source-badge.face {
  background: #dff1ea;
  color: #2f8f71;
}
.source-badge.manual {
  background: #dcfce7;
  color: #16a34a;
}
.source-badge.nlp {
  background: #fef3c7;
  color: #d97706;
}
.face-correction-btn {
  position: absolute;
  right: 6px;
  bottom: 6px;
  border: none;
  border-radius: 7px;
  padding: 3px 7px;
  background: rgba(15, 23, 42, 0.72);
  color: white;
  font-size: 0.65rem;
  font-weight: 700;
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.15s;
}
.photo-cell:hover .face-correction-btn {
  opacity: 1;
}

/* Selection overlay */
.select-overlay {
  position: absolute;
  top: 6px;
  right: 6px;
  width: 22px;
  height: 22px;
  border-radius: 6px;
  border: 2px solid rgba(255,255,255,0.7);
  background: rgba(0,0,0,0.15);
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.15s;
}
.select-overlay.checked {
  background: #2f8f71;
  border-color: #2f8f71;
}
.select-overlay svg {
  width: 14px;
  height: 14px;
}

/* Remove tag button */
.remove-tag-btn {
  position: absolute;
  top: 6px;
  left: 6px;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  border: none;
  background: rgba(185, 28, 28, 0.8);
  color: white;
  font-size: 0.85rem;
  line-height: 1;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  opacity: 0;
  transition: opacity 0.15s;
}
.photo-cell:hover .remove-tag-btn {
  opacity: 1;
}

/* Selection helpers (used in add-photo modal) */
.selection-count {
  font-size: 0.82rem;
  font-weight: 700;
  color: #2f8f71;
}
.selection-hint {
  font-size: 0.78rem;
  color: #94a3b8;
}
.selection-actions {
  display: flex;
  gap: 6px;
}
.tiny-btn {
  padding: 4px 10px;
  font-size: 0.72rem;
}

/* Operations */
.ops-section {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.op-block {
  padding: 14px;
  background: #f8fafc;
  border-radius: 16px;
  border: 1px solid #e2e8f0;
}
.op-label {
  font-size: 0.78rem;
  font-weight: 700;
  color: #475569;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  margin: 0 0 8px;
}
.op-hint {
  font-size: 0.78rem;
  color: #94a3b8;
  margin: 0 0 8px;
}
.op-value {
  font-size: 0.9rem;
  color: #18322c;
  font-weight: 600;
  margin: 0;
}
.op-row {
  display: flex;
  gap: 8px;
}
.op-row .field-input {
  flex: 1;
}
.danger-zone {
  border-color: #fecaca;
  background: #fef2f2;
}
.merged-warning {
  border-color: #fed7aa;
  background: #fff7ed;
}

/* Face-level correction preview */
.face-image-stage {
  position: relative;
  display: inline-block;
  max-width: 100%;
  max-height: 520px;
  line-height: 0;
  border-radius: 18px;
  overflow: hidden;
  background: #f1f5f9;
}

.face-image-stage img {
  display: block;
  max-width: 100%;
  max-height: 520px;
  object-fit: contain;
}

.face-box-highlight {
  position: absolute;
  z-index: 3;
  border: 3px solid #f97316;
  border-radius: 12px;
  background: rgba(249, 115, 22, 0.14);
  box-shadow: 0 0 0 9999px rgba(15, 23, 42, 0.12), 0 10px 30px rgba(15, 23, 42, 0.25);
  pointer-events: none;
}

.face-box-highlight span {
  position: absolute;
  left: -3px;
  top: -28px;
  padding: 4px 8px;
  border-radius: 999px;
  background: #f97316;
  color: #fff;
  font-size: 0.76rem;
  font-weight: 800;
  line-height: 1;
  white-space: nowrap;
}

.face-preview-hint {
  color: #64748b;
}

.face-row-card {
  cursor: pointer;
}

.face-row-card.selected {
  border-color: #f97316;
  background: #fff7ed;
  box-shadow: 0 10px 28px rgba(249, 115, 22, 0.16);
}

.face-row-card.noBox:not(.selected) {
  border-style: dashed;
}

.muted-text {
  color: #94a3b8;
}

/* Add photo cell (+) */
.add-photo-cell {
  background: #f1f5f9;
  border: 2px dashed #cbd5e1;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}
.add-photo-cell:hover {
  border-color: #2f8f71;
  background: #f0faf6;
}
.add-photo-inner {
  width: 36px;
  height: 36px;
  color: #94a3b8;
  transition: color 0.15s;
}
.add-photo-cell:hover .add-photo-inner {
  color: #2f8f71;
}
.add-photo-inner svg {
  width: 100%;
  height: 100%;
}

/* Recovery list */
.recovery-section {
  margin-bottom: 16px;
}
.recovery-block {
  background: #f0faf6;
  border-color: #b6e2d2;
}
.modal-title-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.modal-title-row h3 {
  margin-bottom: 6px;
}
.overrides-modal {
  width: min(920px, 94vw);
  max-width: 94vw;
}
.override-row-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 560px;
  overflow-y: auto;
  padding-right: 4px;
}
.override-row-card {
  display: grid;
  grid-template-columns: 96px minmax(0, 1fr) auto;
  gap: 12px;
  align-items: center;
  padding: 12px;
  border: 1px solid #e2e8f0;
  border-radius: 18px;
  background: #f8fafc;
}
.override-thumb {
  width: 96px;
  height: 96px;
  border-radius: 14px;
  overflow: hidden;
  background: #f1f5f9;
  cursor: pointer;
}
.override-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.override-main {
  min-width: 0;
}
.override-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.override-head strong {
  color: #18322c;
}
.override-actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

/* Add photo modal */
.add-photo-modal {
  width: 680px;
  max-width: 95vw;
}
.add-photo-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}
.add-photo-status {
  text-align: center;
  color: #94a3b8;
  font-size: 0.9rem;
  padding: 32px 0;
}
.add-photo-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(100px, 1fr));
  gap: 8px;
  max-height: 400px;
  overflow-y: auto;
  margin-bottom: 16px;
}
.add-photo-thumb {
  position: relative;
  border-radius: 10px;
  overflow: hidden;
  aspect-ratio: 1;
  background: #f1f5f9;
  cursor: pointer;
  border: 2px solid transparent;
  transition: border-color 0.15s;
}
.add-photo-thumb:hover {
  border-color: #b6e2d2;
}
.add-photo-thumb.picked {
  border-color: #2f8f71;
  box-shadow: 0 0 0 2px rgba(47, 143, 113, 0.2);
}
.add-photo-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

/* Detail refresh button */
.refresh-photos-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  min-width: 108px;
  border: 1px solid #b6e2d2;
  border-radius: 999px;
  background: linear-gradient(135deg, #f0faf6 0%, #ffffff 100%);
  color: #2f8f71;
  font-weight: 700;
  cursor: pointer;
  box-shadow: 0 8px 20px rgba(47, 143, 113, 0.1);
  transition: transform 0.15s ease, box-shadow 0.15s ease, background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.refresh-photos-btn:hover {
  background: #dff1ea;
  border-color: #7bc8ad;
  color: #1f7a5f;
  transform: translateY(-1px);
  box-shadow: 0 12px 24px rgba(47, 143, 113, 0.16);
}

.refresh-photos-btn:active {
  transform: translateY(0);
  box-shadow: 0 6px 16px rgba(47, 143, 113, 0.12);
}

.refresh-icon {
  width: 14px;
  height: 14px;
  flex: 0 0 14px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.9;
  stroke-linecap: round;
  stroke-linejoin: round;
}

/* Merge action button */
.merge-into-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-width: 132px;
  border: 1px solid #b6e2d2;
  border-radius: 999px;
  background: linear-gradient(135deg, #f0faf6 0%, #ffffff 100%);
  color: #2f8f71;
  font-weight: 700;
  cursor: pointer;
  box-shadow: 0 8px 20px rgba(47, 143, 113, 0.1);
  transition: transform 0.15s ease, box-shadow 0.15s ease, background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.merge-into-btn:hover:not(:disabled) {
  background: #dff1ea;
  border-color: #7bc8ad;
  color: #1f7a5f;
  transform: translateY(-1px);
  box-shadow: 0 12px 24px rgba(47, 143, 113, 0.16);
}

.merge-into-btn:active:not(:disabled) {
  transform: translateY(0);
  box-shadow: 0 6px 16px rgba(47, 143, 113, 0.12);
}

.merge-into-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

/* Pipeline actions */
.pipeline-section {
  margin-top: 16px;
  border-top: 1px solid #e2e8f0;
  padding-top: 12px;
}
.pipeline-buttons {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.imm-status {
  font-size: 0.78rem;
  color: #64748b;
  margin: 8px 0 0;
  font-style: italic;
}

/* Button overrides */
.btn-ghost {
  background: #f1f5f9;
  color: #475569;
  border: 1px solid #e2e8f0;
}

.btn-ghost:hover {
  background: #e2e8f0;
}
.small-btn {
  padding: 7px 14px;
  font-size: 0.8rem;
}

/* Field input */
.field-input {
  padding: 8px 12px;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  font-size: 0.85rem;
  outline: none;
  transition: border-color 0.15s;
  box-sizing: border-box;
}
.field-input:focus {
  border-color: #2f8f71;
}

/* Modals */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.4);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}
.modal-card {
  background: white;
  border-radius: 24px;
  padding: 28px;
  width: 420px;
  max-width: 90vw;
  max-height: 85vh;
  overflow-y: auto;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.15);
}
.modal-card h3 {
  font-size: 1.2rem;
  margin: 0 0 16px;
}
.face-correction-modal {
  width: min(960px, 94vw);
  max-width: 94vw;
}
.face-modal-layout {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}
.face-preview {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}
.face-preview img {
  width: 100%;
  max-height: 360px;
  border-radius: 16px;
  object-fit: cover;
  background: #f1f5f9;
}
.face-preview small {
  color: #94a3b8;
  overflow-wrap: anywhere;
}
.face-list-panel {
  min-width: 0;
}
.face-row-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 520px;
  overflow-y: auto;
  padding-right: 4px;
}
.face-row-card {
  border: 1px solid #e2e8f0;
  border-radius: 16px;
  padding: 12px;
  background: #f8fafc;
}
.face-row-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 8px;
}
.face-row-head strong {
  color: #18322c;
}
.override-badge {
  font-size: 0.65rem;
  font-weight: 800;
  color: #7c2d12;
  background: #ffedd5;
  border-radius: 999px;
  padding: 3px 7px;
}
.face-row-meta {
  display: flex;
  flex-direction: column;
  gap: 4px;
  color: #64748b;
  font-size: 0.78rem;
  margin-bottom: 10px;
}
.face-row-meta code {
  font-size: 0.72rem;
  overflow-wrap: anywhere;
}
.excluded-text {
  color: #b91c1c;
  font-weight: 700;
}
.face-action-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto auto;
  gap: 8px;
  align-items: center;
}
.modal-desc {
  color: #475569;
  font-size: 0.9rem;
  margin: 0 0 16px;
}
.modal-field {
  margin-bottom: 14px;
}
.modal-field label {
  display: block;
  font-size: 0.78rem;
  font-weight: 700;
  color: #475569;
  margin-bottom: 6px;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.modal-field .field-input {
  width: 100%;
}
.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 20px;
}

/* Merge list */
.merge-search {
  margin-bottom: 12px;
}
.merge-search .field-input {
  width: 100%;
  box-sizing: border-box;
}
.merge-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  max-height: 240px;
  overflow-y: auto;
  margin-bottom: 8px;
}
.merge-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 12px;
  cursor: pointer;
  transition: background 0.12s;
  font-size: 0.88rem;
}
.merge-item:hover {
  background: #f1f5f9;
}
.merge-item.picked {
  background: #f0faf6;
  border: 1px solid #b6e2d2;
}
.merge-radio {
  font-size: 1rem;
  color: #2f8f71;
  flex-shrink: 0;
}
.merge-item small {
  color: #94a3b8;
}

/* Assign modal */
.assign-modal {
  width: 560px;
}
.assign-photos-section {
  margin-bottom: 20px;
}
.assign-section-label {
  font-size: 0.82rem;
  font-weight: 700;
  color: #475569;
  margin: 0 0 10px;
}
.assign-loading {
  text-align: center;
  color: #94a3b8;
  font-size: 0.85rem;
  padding: 16px;
}
.assign-photo-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(80px, 1fr));
  gap: 8px;
}
.assign-photo-cell {
  border-radius: 10px;
  overflow: hidden;
  aspect-ratio: 1;
  background: #f1f5f9;
}
.assign-photo-cell img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.assign-person-section {
  margin-bottom: 16px;
}
.assign-new-person {
  margin-top: 10px;
}
.assign-new-person .field-input {
  width: 100%;
  box-sizing: border-box;
}

/* Responsive */
@media (max-width: 1200px) {
  .people-grid {
    grid-template-columns: 1fr;
  }
  .summary-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}
@media (max-width: 640px) {
  .summary-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 860px) {
  .face-modal-layout {
    grid-template-columns: 1fr;
  }
  .face-action-row {
    grid-template-columns: 1fr;
  }
  .override-row-card {
    grid-template-columns: 72px minmax(0, 1fr);
  }
  .override-thumb {
    width: 72px;
    height: 72px;
  }
  .override-actions {
    grid-column: 1 / -1;
    flex-direction: row;
    justify-content: flex-end;
  }
}
</style>
