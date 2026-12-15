<template>
  <div class="twoCol">
    <section class="card">
      <h2>DELETE /documents/{document_id}</h2>
      <div class="row">
        <input v-model="delDocId" class="input" placeholder="document_id" />
      </div>
      <div class="row">
        <label style="display:flex; align-items:center; gap:8px;">
          <input type="checkbox" v-model="delDocDeleteAssets" />
          delete_assets=true
        </label>
        <button class="btn" @click="doDeleteDocument">Delete</button>
      </div>
      <p class="hint">Danger: irreversible. delete_assets will also remove associated assets.</p>
    </section>

    <section class="card">
      <h2>DELETE /assets/{asset_id}</h2>
      <div class="row">
        <input v-model="delAssetId" class="input" placeholder="asset_id" />
        <button class="btn btnGhost" @click="fillDeleteAssetFromPreview" :disabled="!assetId">Use preview id</button>
      </div>
      <div class="row">
        <button class="btn" @click="doDeleteAsset">Delete</button>
      </div>
      <p class="hint">If you already fetched an asset on the left, “Use preview id” can fill it here.</p>
    </section>
  </div>
</template>

<script setup>
import { inject } from "vue";

const tester = inject("tester");
if (!tester) throw new Error("tester context missing");

const { assetId, delDocId, delDocDeleteAssets, doDeleteDocument, delAssetId, doDeleteAsset, fillDeleteAssetFromPreview } = tester;
</script>
