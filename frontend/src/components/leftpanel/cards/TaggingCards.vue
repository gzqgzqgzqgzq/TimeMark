<template>
  <section class="card">
    <h2>POST /v1/people/{cluster_id}/assign</h2>
    <div class="formGrid">
      <div class="label">cluster_id</div>
      <input v-model="clusterAssignClusterId" class="input" placeholder='e.g. "cluster_123"' />

      <div class="label">person_id (optional)</div>
      <input v-model="clusterAssignPersonId" class="input" placeholder='e.g. "person_abc123"' />

      <div class="label">display_name (if creating new)</div>
      <input v-model="clusterAssignDisplayName" class="input" placeholder='e.g. "Alice" (used only when person_id empty)' />

      <div class="label">lock mapping?</div>
      <label class="row" style="gap: 8px;">
        <input type="checkbox" v-model="clusterAssignLock" />
        <span class="hint">Recommended: prevents future sync from overwriting this mapping.</span>
      </label>

      <div class="label"></div>
      <div class="row">
        <button class="btn" @click="doAssignClusterPerson">Assign</button>
      </div>
    </div>
    <p class="hint">Map a provider cluster to a canonical person without changing cloud clusters.</p>
  </section>

  <section class="card">
    <h2>DELETE /v1/people/{cluster_id}/assign</h2>
    <div class="row" style="gap: 8px;">
      <input v-model="clusterUnassignClusterId" class="input" placeholder='e.g. "cluster_123"' />
      <button class="btn" @click="doUnassignClusterPerson">Unassign</button>
    </div>
    <p class="hint">Revert cluster mapping to the default provider-derived person_id.</p>
  </section>

  <section class="card">
    <h2>PUT /v1/asset-faces/{asset_id}/{cluster_id}/{figure_id}/override</h2>
    <div class="formGrid">
      <div class="label">asset_id</div>
      <input v-model="faceOverrideAssetId" class="input" placeholder='e.g. "space_x::asset_001"' />

      <div class="label">cluster_id</div>
      <input v-model="faceOverrideClusterId" class="input" placeholder='e.g. "cluster_123"' />

      <div class="label">figure_id</div>
      <input v-model="faceOverrideFigureId" class="input" placeholder='e.g. "0"' />

      <div class="label">override_person_id (optional)</div>
      <input v-model="faceOverridePersonId" class="input" placeholder='e.g. "person_abc123" (empty = no override_person_id)' />

      <div class="label">excluded?</div>
      <label class="row" style="gap: 8px;">
        <input type="checkbox" v-model="faceOverrideExcluded" />
        <span class="hint">If checked, exclude this face from tags.</span>
      </label>

      <div class="label">note (optional)</div>
      <input v-model="faceOverrideMetaJson" class="input" placeholder='e.g. "wrong face"' />

      <div class="label"></div>
      <div class="row" style="gap: 8px;">
        <button class="btn" @click="doOverrideAssetFace">Upsert override</button>
        <button class="btn" @click="doDeleteAssetFaceOverride">DELETE /override</button>
      </div>
    </div>
    <p class="hint">Per-face correction (exclude or force to another person). Does NOT affect cloud.</p>
  </section>

  <section class="card">
    <h2>GET /v1/assets/{asset_id}/people</h2>
    <div class="row" style="gap: 8px;">
      <input v-model="assetPeopleAssetId" class="input" placeholder='e.g. "space_x::asset_001"' />
      <button class="btn" @click="doGetAssetPeople">Fetch</button>
    </div>
    <p class="hint">Final tags for an asset (reads asset_people; includes source=face and source=manual).</p>
  </section>

  <div class="twoCol">
    <section class="card">
      <h2>POST /v1/assets/{asset_id}/people/manual</h2>
      <div class="formGrid">
        <div class="label">asset_id</div>
        <input v-model="assetPeopleAssetId" class="input" placeholder='e.g. "space_x::asset_001"' />

        <div class="label">person_id (optional)</div>
        <input v-model="manualTagPersonId" class="input" placeholder='e.g. "person_abc123"' />

        <div class="label">display_name (if creating new)</div>
        <input v-model="manualTagDisplayName" class="input" placeholder='e.g. "Alice" (used only when person_id empty)' />

        <div class="label"></div>
        <div class="row">
          <button class="btn" @click="doAddManualAssetPerson">Add manual tag</button>
        </div>
      </div>
      <p class="hint">Manual tag writes to asset_people with source=manual. Body supports person_id OR display_name.</p>
    </section>

    <section class="card">
      <h2>DELETE /v1/assets/{asset_id}/people/manual/{person_id}</h2>
      <div class="formGrid">
        <div class="label">asset_id</div>
        <input v-model="assetPeopleAssetId" class="input" placeholder='e.g. "space_x::asset_001"' />

        <div class="label">person_id</div>
        <input v-model="manualUntagPersonId" class="input" placeholder='e.g. "person_abc123"' />

        <div class="label"></div>
        <div class="row">
          <button class="btn" @click="doRemoveManualAssetPerson">Remove</button>
        </div>
      </div>
    </section>
  </div>

  <section class="card">
    <h2>POST /v1/faces/rebuild</h2>
    <div class="formGrid">
      <div class="label">asset_ids_json</div>
      <input v-model="rebuildAssetIdsJson" class="input" placeholder='[] means all; or ["asset_1","asset_2"]; or asset_1,asset_2' />

      <div class="label">cluster_ids_json</div>
      <input v-model="rebuildClusterIdsJson" class="input" placeholder='[] means all; or ["cluster_a"]; or cluster_a' />

      <div class="label">Options</div>
      <div class="row" style="gap: 12px; flex-wrap: wrap;">
        <label class="row" style="gap: 6px;"><input type="checkbox" v-model="rebuildDryRun" />Dry-run</label>
        <label class="row" style="gap: 6px;"><input type="checkbox" v-model="rebuildCreateLinks" />Create missing links</label>
        <label class="row" style="gap: 6px;"><input type="checkbox" v-model="rebuildEnsurePersonRows" />Ensure person rows</label>
        <label class="row" style="gap: 6px;"><input type="checkbox" v-model="rebuildApplyOverrides" />Apply overrides</label>
        <label class="row" style="gap: 6px;"><input type="checkbox" v-model="rebuildRebuildAssetPeople" />Rebuild asset_people(face)</label>
      </div>

      <div class="label"></div>
      <div class="row">
        <button class="btn" @click="doFaceLocalRebuild">Run rebuild</button>
      </div>
    </div>
    <p class="hint">Recommended after DB migration: rebuild derived face tags locally (no cloud writes). Use Dry-run first.</p>
  </section>
</template>

<script setup>
import { inject } from "vue";

const tester = inject("tester");
if (!tester) throw new Error("tester context missing");

const {
  clusterAssignClusterId,
  clusterAssignPersonId,
  clusterAssignDisplayName,
  clusterAssignLock,
  doAssignClusterPerson,
  clusterUnassignClusterId,
  doUnassignClusterPerson,
  faceOverrideAssetId,
  faceOverrideClusterId,
  faceOverrideFigureId,
  faceOverridePersonId,
  faceOverrideExcluded,
  faceOverrideMetaJson,
  doOverrideAssetFace,
  doDeleteAssetFaceOverride,
  assetPeopleAssetId,
  doGetAssetPeople,
  manualTagPersonId,
  manualTagDisplayName,
  doAddManualAssetPerson,
  manualUntagPersonId,
  doRemoveManualAssetPerson,
  rebuildAssetIdsJson,
  rebuildClusterIdsJson,
  rebuildCreateLinks,
  rebuildEnsurePersonRows,
  rebuildApplyOverrides,
  rebuildRebuildAssetPeople,
  rebuildDryRun,
  doFaceLocalRebuild,
} = tester;
</script>
