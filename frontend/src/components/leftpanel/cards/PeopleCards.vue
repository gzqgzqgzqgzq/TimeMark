<template>
  <section class="card">
    <h2>GET /people</h2>
    <div class="row stack">
      <input v-model="peopleLabelFilter" class="input" placeholder="label (optional filter)" />
      <input v-model.number="peopleLimit" class="input" placeholder="limit" />
    </div>
    <div class="row">
      <button class="btn" @click="doListPeople">Fetch</button>
    </div>
    <p class="hint">List person clusters; response includes cover_url if available.</p>
  </section>

  <section class="card">
    <h2>PATCH /people/{cluster_id}</h2>
    <div class="row stack">
      <input v-model="peoplePatchClusterId" class="input" placeholder="cluster_id" />
      <input v-model="peoplePatchLabel" class="input" placeholder="label (cannot be empty)" />
    </div>
    <div class="row">
      <button class="btn" @click="doPatchPersonLabel">Update</button>
    </div>
    <p class="hint">Updates label for a person cluster. Leave label empty to set null (clear label).</p>
  </section>

  <section class="card">
    <h2>GET /people/{cluster_id}/assets</h2>
    <div class="row stack">
      <input v-model="peopleAssetsClusterId" class="input" placeholder="cluster_id" />
      <input v-model.number="peopleAssetsLimit" class="input" placeholder="limit" />
    </div>
    <div class="row">
      <button class="btn" @click="doListPersonAssets">Fetch</button>
    </div>
    <p class="hint">Returns asset list for a person. Previews use OSS signed URLs when available.</p>
  </section>
</template>

<script setup>
import { inject } from "vue";

const tester = inject("tester");
if (!tester) throw new Error("tester context missing");

const {
  peopleLabelFilter,
  peopleLimit,
  doListPeople,
  peoplePatchClusterId,
  peoplePatchLabel,
  doPatchPersonLabel,
  peopleAssetsClusterId,
  peopleAssetsLimit,
  doListPersonAssets,
} = tester;
</script>
