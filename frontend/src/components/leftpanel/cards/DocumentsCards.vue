<template>
  <section class="card">
    <h2>GET /spaces/{space_id}/documents</h2>
    <div class="row">
      <input
          v-model="documentsSpaceId"
          class="input"
          placeholder="space_id (empty = use current)"
      />
      <button class="btn" @click="doListSpaceDocuments" :disabled="documentsLoading">
        {{ documentsLoading ? "Loading..." : "Fetch" }}
      </button>
    </div>

    <div v-if="documentsItems?.length" style="margin-top: 10px;">
      <div class="subLabel">items ({{ documentsItems.length }})</div>
      <div class="miniList">
        <div v-for="it in documentsItems" :key="it.id" class="miniRow">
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

    <p class="hint">Lists documents under a given space. Response is also shown in the right panel (Last tab).</p>
  </section>
</template>

<script setup>
import { inject } from "vue";

const tester = inject("tester");
if (!tester) throw new Error("tester context missing");

const {
  documentsSpaceId,
  documentsItems,
  documentsLoading,
  doListSpaceDocuments,
} = tester;
</script>