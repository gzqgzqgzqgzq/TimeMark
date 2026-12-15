<template>
  <div class="twoCol">
    <section class="card">
      <h2>GET /health</h2>
      <div class="row">
        <input v-model="healthPath" class="input" placeholder="/health" />
        <button class="btn" @click="doGetHealth">Call</button>
      </div>
    </section>

    <section class="card">
      <h2>GET /ping</h2>
      <div class="row">
        <input v-model="pingPath" class="input" placeholder="/ping" />
        <button class="btn" @click="doGetPing">Call</button>
      </div>
    </section>

    <section class="card">
      <h2>GET /debug/settings</h2>
      <div class="row">
        <input v-model="debugSettingsPath" class="input" placeholder="/debug/settings" />
        <button class="btn" @click="doGetDebugSettings">Call</button>
      </div>
    </section>
  </div>
</template>

<script setup>
import { inject } from "vue";

const tester = inject("tester");
if (!tester) throw new Error("tester context missing");

const { healthPath, pingPath, debugSettingsPath, doGetHealth, doGetPing, doGetDebugSettings } = tester;
</script>
