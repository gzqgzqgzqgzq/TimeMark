<template>
  <section class="card">
    <h2>GET /assets/{asset_id}</h2>
    <div class="row">
      <input v-model="assetId" class="input" placeholder="asset_id" />
      <button class="btn" @click="doGetAssetPreview">Fetch</button>
    </div>
    <p class="hint">Tip: This opens the Asset tab on the right panel.</p>
  </section>

  <section class="card">
    <h2>GET /assets/{asset_id}/faces</h2>
    <div class="row">
      <input v-model="assetFacesAssetId" class="input" placeholder="asset_id (empty = use above)" />
      <button class="btn" @click="doGetAssetFaces">Fetch</button>
    </div>
    <p class="hint">Lists face rows for an asset in current space (returns boundary_json, person_id, cluster_id...).</p>
  </section>

  <section class="card">
    <h2>GET /assets/audio</h2>
    <div class="formGrid compact">
      <div class="label">kind</div>
      <input v-model="audioListKind" class="input" placeholder="optional: tts / tts_merged / ..." />

      <div class="label">limit</div>
      <input type="number" v-model.number="audioListLimit" class="input" />

      <div class="label">offset</div>
      <input type="number" v-model.number="audioListOffset" class="input" />
    </div>
    <div class="row" style="margin-top: 8px;">
      <button class="btn" @click="doListAudioAssets" :disabled="audioAssetsLoading">List</button>
    </div>

    <div v-if="audioAssets?.length" style="margin-top: 10px;">
      <div class="subLabel">items ({{ audioAssets.length }})</div>
      <div class="miniList">
        <div v-for="it in audioAssets" :key="it.asset_id" class="miniRow">
          <div class="miniMain">
            <div class="mono" style="font-size: 12px; word-break: break-all;">
              {{ it.asset_id }}
            </div>
            <div class="hint" style="margin-top: 2px;">
              {{ it.kind || "" }} · {{ it.mime || "" }} · {{ it.bytes ?? "" }} bytes
            </div>
          </div>
          <div class="miniActions">
            <button class="btn btnSmall" @click="previewAudio(it.asset_id)" title="Preview in right panel (Asset tab)">
              Preview
            </button>
            <button class="btn btnSmall btnDanger" @click="deleteAudio(it.asset_id)" title="Delete this audio asset">
              Delete
            </button>
          </div>
        </div>
      </div>
    </div>

    <p class="hint">
      Tip: Audio assets are stored for TTS/history. They are excluded from image rebuild and won't affect RAG image retrieval.
    </p>
  </section>

  <section class="card">
    <h2>GET /assets/{asset_id}/url</h2>
    <div class="row">
      <input v-model="assetUrlAssetId" class="input" placeholder="asset_id" />
      <input v-model.number="assetUrlExpiresS" class="input" placeholder="expires_s" />
    </div>
    <div class="row">
      <button class="btn" @click="doGetAssetUrl">Fetch</button>
    </div>
    <p class="hint">Returns a signed OSS URL if configured; otherwise returns a relative /v1/assets URL.</p>
  </section>

  <section class="card">
    <h2>GET /spaces/{space_id}/assets</h2>
    <div class="row">
      <input
          v-model="assetsSpaceId"
          class="input"
          placeholder="space_id (empty = use current)"
      />
      <button class="btn" @click="doListSpaceAssets" :disabled="assetsLoading">
        {{ assetsLoading ? "Loading..." : "Fetch" }}
      </button>
    </div>

    <div v-if="assetsItems?.length" style="margin-top: 10px;">
      <div class="subLabel">items ({{ assetsItems.length }})</div>
      <div class="miniList">
        <div v-for="it in assetsItems" :key="it.id" class="miniRow">
          <div class="miniMain">
            <div class="mono" style="font-size: 12px; word-break: break-all;">
              {{ it.id }}
            </div>
            <div class="hint" style="margin-top: 2px;">
              {{ it.source_type || "" }}
              <span v-if="it.created_at"> · {{ it.created_at }}</span>
              <span v-if="it.content_hash"> · {{ it.content_hash }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <p class="hint">Lists assets under a given space. Response is also shown in the right panel (Last tab).</p>
  </section>

</template>

<script setup>
import { inject } from "vue";

const tester = inject("tester");
if (!tester) throw new Error("tester context missing");

const {
  assetId,
  doGetAssetPreview,
  assetFacesAssetId,
  doGetAssetFaces,
  audioListKind,
  audioListLimit,
  audioListOffset,
  audioAssets,
  audioAssetsLoading,
  doListAudioAssets,
  delAssetId,
  doDeleteAsset,
  assetUrlAssetId,
  assetUrlExpiresS,
  doGetAssetUrl,
  assetsSpaceId,
  assetsItems,
  assetsLoading,
  doListSpaceAssets,
} = tester;

async function previewAudio(id) {
  assetId.value = id;
  await doGetAssetPreview();
}

async function deleteAudio(id) {
  delAssetId.value = id;
  await doDeleteAsset();
}
</script>
