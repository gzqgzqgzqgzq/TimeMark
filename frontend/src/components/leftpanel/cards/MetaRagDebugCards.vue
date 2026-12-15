<template>
  <section class="card" style="margin-top: 12px;">
    <h2>Meta-RAG Debug (Phase4)</h2>
    <p class="hint">
      View recent Meta-RAG decision traces from the backend in-memory buffer.
      Requires a global-admin <code>Authorization</code> Bearer token.
    </p>

    <div class="row" style="gap: 10px; flex-wrap: wrap;">
      <input v-model.number="metaRagLimit" class="input" style="max-width: 120px" placeholder="limit" />
      <select v-model="metaRagKind" class="input" style="max-width: 160px;">
        <option value="">kind: all</option>
        <option value="answer">answer</option>
        <option value="prepare">prepare</option>
      </select>
      <input v-model="metaRagSpaceId" class="input" style="min-width: 220px; flex: 1" placeholder="space_id (optional filter)" />
      <button class="btn btnGhost" @click="useCurrentSpace" title="Use current X-Space-Id as filter">Use current space</button>
      <button class="btn" @click="doAdminMetaRagRecent" :disabled="adminBusy">Refresh</button>
      <button class="btn btnGhost" @click="doAdminMetaRagClear" :disabled="adminBusy">Clear</button>
    </div>

    <div v-if="(metaRagItems || []).length" style="margin-top: 10px; display:flex; flex-direction:column; gap:8px;">
      <div class="hint">Recent records (click one to load details)</div>
      <div
        v-for="it in metaRagItems"
        :key="it.debug_id"
        class="row"
        style="justify-content: space-between; gap: 12px; align-items: center; border-top: 1px solid rgba(0,0,0,0.08); padding-top: 8px;"
      >
        <div style="min-width: 0;">
          <div style="display:flex; gap:8px; align-items:baseline; flex-wrap:wrap;">
            <code>{{ it.debug_id }}</code>
            <span style="font-size: 12px; opacity: 0.75;">{{ it.created_at || '-' }}</span>
            <span v-if="it.kind" style="font-size: 12px; opacity: 0.75;">[{{ it.kind }}]</span>
          </div>
          <div class="hint" style="margin-top: 4px;">
            route: <b>{{ it.route || '-' }}</b> &nbsp;|&nbsp; policy: {{ it.policy || '-' }}
            <span v-if="it.space_id"> &nbsp;|&nbsp; space: <code>{{ it.space_id }}</code></span>
          </div>
          <div v-if="it.query" class="hint" style="margin-top: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">
            query: {{ it.query }}
          </div>
        </div>

        <div style="display:flex; gap:8px; flex-shrink:0;">
          <button class="btn btnGhost" @click="metaRagSelectedId = it.debug_id">Use</button>
          <button class="btn" @click="doAdminMetaRagGet(it.debug_id)" :disabled="adminBusy">Open</button>
        </div>
      </div>
    </div>

    <div v-else class="hint" style="margin-top: 10px;">
      No records yet. Run a few <code>/query/answer</code> or <code>/query/answer/stream</code> calls, then refresh.
    </div>

    <div style="margin-top: 12px;">
      <div class="row" style="gap: 10px; align-items: center;">
        <input v-model="metaRagSelectedId" class="input" style="flex:1" placeholder="debug_id" />
        <button class="btn" @click="doAdminMetaRagGet(metaRagSelectedId)" :disabled="adminBusy || !metaRagSelectedId">
          Fetch
        </button>
      </div>

      <textarea
        class="input"
        style="margin-top: 8px; width: 100%; min-height: 140px; font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', 'Courier New', monospace;"
        :value="metaRagSelectedPretty"
        readonly
        placeholder="Selected record JSON will appear here."
      />
    </div>
  </section>
</template>

<script setup>
import { computed, inject } from "vue";

const tester = inject("tester");
if (!tester) throw new Error("tester context missing");

const {
  adminBusy,
  spaceId,

  metaRagLimit,
  metaRagKind,
  metaRagSpaceId,
  metaRagItems,
  metaRagSelectedId,
  metaRagSelected,

  doAdminMetaRagRecent,
  doAdminMetaRagGet,
  doAdminMetaRagClear,
} = tester;

function useCurrentSpace() {
  metaRagSpaceId.value = String(spaceId?.value || "").trim();
}

const metaRagSelectedPretty = computed(() => {
  if (!metaRagSelected?.value) return "";
  try {
    return JSON.stringify(metaRagSelected.value, null, 2);
  } catch {
    return String(metaRagSelected.value);
  }
});
</script>
