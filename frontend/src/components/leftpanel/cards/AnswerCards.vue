<template>
  <div class="twoCol">
    <section class="card">
      <h2>POST /query/answer</h2>
      <div class="formGrid compact">
        <div class="label">query</div>
        <input v-model="qaQuery" class="input" />
        <div class="label">top_k</div>
        <input type="number" v-model.number="qaTopK" class="input" />
        <div class="label">include_reasoning</div>
        <label class="row">
          <input type="checkbox" v-model="qaIncludeReasoning" />
          <span class="hint">show reasoning in response</span>
        </label>
      </div>
      <button class="btn" @click="doQueryAnswer">Send</button>
    </section>

    <section class="card">
      <h2>POST /query/answer/stream (SSE)</h2>
      <div class="formGrid compact">
        <div class="label">query</div>
        <input v-model="streamQuery" class="input" />
        <div class="label">top_k</div>
        <input type="number" v-model.number="streamTopK" class="input" />
        <div class="label">include_reasoning</div>
        <label class="row">
          <input type="checkbox" v-model="streamIncludeReasoning" />
          <span class="hint">stream reasoning first</span>
        </label>
      </div>

      <div class="row" style="margin-top: 8px;">
        <button class="btn" @click="startStream" :disabled="streaming">Start</button>
        <button class="btn btnGhost" @click="stopStream" :disabled="!streaming">Stop</button>
        <div class="statusText">
          {{ streaming ? "streaming..." : (streamDone ? "done" : "") }}
        </div>
      </div>

      <div v-if="streamError" class="error" style="margin-top: 8px;">
        {{ streamError }}
      </div>

      <p class="hint">Stream details (status/meta/reasoning/answer) are shown in the right panel (Stream tab).</p>
    </section>
  </div>
</template>

<script setup>
import { inject } from "vue";

const tester = inject("tester");
if (!tester) throw new Error("tester context missing");

const {
  qaQuery,
  qaTopK,
  qaIncludeReasoning,
  doQueryAnswer,
  streamQuery,
  streamTopK,
  streamIncludeReasoning,
  startStream,
  stopStream,
  streaming,
  streamDone,
  streamError,
} = tester;
</script>
