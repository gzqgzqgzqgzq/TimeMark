<template>
  <div class="twoCol">
    <section class="card">
      <h2>POST /query/docs</h2>
      <div class="formGrid compact">
        <div class="label">query</div>
        <input v-model="qdQuery" class="input" />
        <div class="label">top_k</div>
        <input type="number" v-model.number="qdTopK" class="input" />
      </div>
      <button class="btn" @click="doQueryDocs">Send</button>
    </section>

    <section class="card">
      <h2>POST /query/images</h2>
      <div class="formGrid compact">
        <div class="label">query</div>
        <input v-model="qiQuery" class="input" />
        <div class="label">top_k</div>
        <input type="number" v-model.number="qiTopK" class="input" />
      </div>
      <button class="btn" @click="doQueryImages">Send</button>
      <p class="hint">Image previews will be shown in the right panel (Last tab).</p>
    </section>
  </div>

  <section class="card">
    <h2>POST /query/search</h2>
    <div class="formGrid compact">
      <div class="label">query</div>
      <input v-model="qsQuery" class="input" />
      <div class="label">top_k_text</div>
      <input type="number" v-model.number="qsTopKText" class="input" />
      <div class="label">top_k_images</div>
      <input type="number" v-model.number="qsTopKImages" class="input" />
    </div>
    <button class="btn" @click="doQuerySearch">Send</button>
    <p class="hint">Text + image results are unified in the right panel (Last tab).</p>
  </section>
</template>

<script setup>
import { inject } from "vue";

const tester = inject("tester");
if (!tester) throw new Error("tester context missing");

const {
  qdQuery,
  qdTopK,
  qiQuery,
  qiTopK,
  qsQuery,
  qsTopKText,
  qsTopKImages,
  doQueryDocs,
  doQueryImages,
  doQuerySearch,
} = tester;
</script>
