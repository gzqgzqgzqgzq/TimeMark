<template>
  <div class="twoCol">
    <section class="card">
      <h2>POST /ingest/text</h2>
      <div class="formGrid">
        <div class="label">document_id</div>
        <input v-model="itDocId" class="input" />
      </div>

      <div class="subLabel">text</div>
      <textarea v-model="itText" rows="6" class="textarea" />

      <div class="subLabel">metadata (JSON)</div>
      <textarea v-model="itMetaJson" rows="3" class="textarea" />

      <button class="btn" @click="doIngestText">Send</button>
    </section>

    <section class="card">
      <h2>POST /ingest/file</h2>
      <div class="formGrid">
        <div class="label">document_id</div>
        <input v-model="ifDocId" class="input" />
      </div>
      <div class="row">
        <input type="file" @change="onIngestFileChange" />
        <button class="btn" @click="doIngestFile">Send</button>
      </div>

      <hr class="divider" />

      <h2>POST /ingest/image</h2>
      <div class="row">
        <input type="file" accept="image/*" @change="onIngestImageChange" />
        <button class="btn" @click="extractExifForIngestImage">EXIF → Fill</button>
        <button class="btn" @click="doIngestImage">Send</button>
      </div>

      <div class="formGrid" style="margin-top: 8px;">
        <div class="label">asset_id</div>
        <input v-model="iiAssetId" class="input" placeholder="optional (server can generate)" />

        <div class="label">captured_at</div>
        <input v-model="iiCapturedAt" type="datetime-local" class="input" />

        <div class="label">caption</div>
        <input v-model="iiCaption" class="input" placeholder="optional" />
      </div>
    </section>
  </div>
</template>

<script setup>
import { inject } from "vue";

const tester = inject("tester");
if (!tester) throw new Error("tester context missing");

const {
  itDocId,
  itText,
  itMetaJson,
  doIngestText,
  ifDocId,
  ifFile,
  doIngestFile,
  setIngestImageFile,
  extractExifForIngestImage,
  doIngestImage,
  iiAssetId,
  iiCapturedAt,
  iiCaption,
} = tester;

function onIngestFileChange(e) {
  ifFile.value = e?.target?.files?.[0] ?? null;
}

function onIngestImageChange(e) {
  setIngestImageFile(e?.target?.files?.[0] ?? null);
}
</script>
