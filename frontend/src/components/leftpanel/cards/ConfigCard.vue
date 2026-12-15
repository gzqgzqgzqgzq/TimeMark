<template>
  <section class="card">
    <h2>Config</h2>

    <div class="formGrid">
      <div class="label">API Prefix</div>
      <input v-model="apiPrefix" class="input" />

      <div class="label">Auth Header</div>
      <input v-model="apiKeyHeader" class="input" readonly />

      <div class="label">Bearer Token</div>
      <input v-model="apiKey" class="input" readonly placeholder="Sign in to fill automatically" />

      <div class="label">Space (X-Space-Id)</div>
      <div class="row" style="margin-top: 0;">
        <select
          v-if="spacesList && spacesList.length"
          v-model="spaceId"
          class="input"
          style="flex: 1;"
        >
          <option v-for="s in spacesList" :key="s.space_id" :value="s.space_id">
            {{ s.name }} ({{ s.space_id }})
          </option>
        </select>
        <input
          v-else
          v-model="spaceId"
          class="input"
          placeholder="space_xxx (optional)"
          style="flex: 1;"
        />
        <button
          class="btn"
          style="white-space: nowrap;"
          @click="doListSpaces"
          :disabled="spacesLoading || !apiKey"
          title="Fetch spaces list (requires login token)"
        >
          Get spaces
        </button>
      </div>
    </div>

    <p class="hint">JWT is sent as <b>Authorization</b>; the active family space is sent as <b>X-Space-Id</b>.</p>
  </section>
</template>

<script setup>
import { inject } from "vue";

const tester = inject("tester");
if (!tester) throw new Error("tester context missing");

const { apiPrefix, apiKeyHeader, apiKey, spaceId, spacesList, spacesLoading, doListSpaces } = tester;
</script>
