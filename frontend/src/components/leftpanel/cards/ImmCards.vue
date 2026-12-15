<template>
  <section class="card">
    <h2>POST /imm/face/clustering/run</h2>
    <div class="row stack">
      <input v-model="immRunProject" class="input" placeholder="project_name (optional)" />
      <input v-model="immRunDataset" class="input" placeholder="dataset_name (optional)" />
    </div>
    <div class="row">
      <button class="btn" @click="doImmRunClustering">Run</button>
    </div>
    <p class="hint">Run IMM face clustering task. If empty, backend uses default project/dataset.</p>
  </section>

  <section class="card">
    <h2>POST /imm/face/sync</h2>
    <div class="row stack">
      <input v-model="immSyncProject" class="input" placeholder="project_name (optional)" />
      <input v-model="immSyncDataset" class="input" placeholder="dataset_name (optional)" />
    </div>
    <div class="row">
      <input v-model="immSyncClusterId" class="input" placeholder="cluster_id (optional)" />
    </div>
    <div class="row stack">
      <input v-model.number="immSyncMaxClusters" class="input" placeholder="max_clusters" />
      <input v-model.number="immSyncMaxResultsPerQuery" class="input" placeholder="max_results_per_query" />
    </div>
    <div class="row">
      <button class="btn" @click="doImmSyncFaces">Sync</button>
    </div>
    <p class="hint">Sync IMM clusters/faces into local DB (people + assets). cluster_id empty means “all”.</p>
  </section>

  <section class="card">
    <h2>POST /imm/face/prune</h2>
    <div class="row" style="flex-wrap: wrap; gap: 14px;">
      <label style="display:flex; align-items:center; gap:8px;">
        <input type="checkbox" v-model="immPruneOnlyUnlabeled" />
        only_unlabeled (recommended)
      </label>
      <label style="display:flex; align-items:center; gap:8px;">
        <input type="checkbox" v-model="immPruneDeleteOrphanPeople" />
        delete_orphan_people
      </label>
    </div>
    <div class="row" style="gap: 8px;">
      <button class="btn btnGhost" @click="doImmPruneFaces(true)">Dry-run</button>
      <button class="btn" @click="doImmPruneFaces(false)">Prune</button>
    </div>
    <p class="hint">
      Clean up previous test data in the current space (ghost clusters with no assets). Use Dry-run first.
      Prune only removes local DB rows; it will NOT delete OSS objects.
    </p>
  </section>
</template>

<script setup>
import { inject } from "vue";

const tester = inject("tester");
if (!tester) throw new Error("tester context missing");

const {
  immRunProject,
  immRunDataset,
  doImmRunClustering,
  immSyncProject,
  immSyncDataset,
  immSyncClusterId,
  immSyncMaxClusters,
  immSyncMaxResultsPerQuery,
  doImmSyncFaces,
  immPruneOnlyUnlabeled,
  immPruneDeleteOrphanPeople,
  doImmPruneFaces,
} = tester;
</script>
