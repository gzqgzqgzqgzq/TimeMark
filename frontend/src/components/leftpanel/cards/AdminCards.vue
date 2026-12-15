<template>
  <div class="twoCol">
    <section class="card">
      <h2>POST /admin/rebuild/content</h2>
      <p class="hint">Rebuild text/content index (maintenance). Requires a global-admin Bearer token.</p>
      <button class="btn" @click="doAdminRebuildContent" :disabled="adminBusy">Run</button>
    </section>

    <section class="card">
      <h2>POST /admin/rebuild/images</h2>
      <p class="hint">Rebuild image index (maintenance). Requires a global-admin Bearer token.</p>
      <button class="btn" @click="doAdminRebuildImages" :disabled="adminBusy">Run</button>
    </section>

    <section class="card">
      <h2>POST /admin/rebuild/captions</h2>
      <p class="hint">Rebuild caption embeddings index (maintenance). Requires a global-admin Bearer token.</p>
      <button class="btn" @click="doAdminRebuildCaptions" :disabled="adminBusy">Run</button>
    </section>

    <section class="card">
      <h2>POST /admin/cleanup/audio</h2>
      <p class="hint">
        Cleanup orphan <b>local</b> audio cache files under <code>STORAGE_DIR/assets/audio/**</code>.
        Safe: only deletes files whose sha256 is not referenced by any asset row.
      </p>

      <div class="row">
        <label class="inline">
          <input type="checkbox" v-model="cleanupAudioDryRun" />
          Dry-run
        </label>
        <input v-model.number="cleanupAudioLimit" class="input" style="max-width: 140px" placeholder="limit" />
      </div>

      <button class="btn" @click="doAdminCleanupAudioOrphans" :disabled="adminBusy">
        Run
      </button>
    </section>

    <section class="card">
      <h2>Space management</h2>

      <button class="btn btnDanger"
              @click="onPurge(spaceMgmtTargetSpaceId)"
              :disabled="adminBusy || !spaceMgmtTargetSpaceId">
        Purge
      </button>

      <p class="hint">
        Soft-delete / restore spaces (reversible). Requires <code>Authorization</code> header and <b>owner</b> role.
        Tip: click “Refresh” first to load your spaces.
      </p>

      <div class="row" style="gap: 12px; align-items: center;">
        <label class="inline" style="display:flex; align-items:center; gap:8px;">
          <input type="checkbox" v-model="spaceMgmtIncludeDeleted" />
          include_deleted
        </label>
        <button class="btn btnGhost" @click="doAdminListSpacesForMgmt" :disabled="adminBusy">Refresh</button>
      </div>

      <div class="row">
        <input v-model="spaceMgmtTargetSpaceId" class="input" placeholder="space_id (optional)" />
      </div>

      <div class="row" style="gap: 10px;">
        <button class="btn" @click="onSoftDelete(spaceMgmtTargetSpaceId)" :disabled="adminBusy || !spaceMgmtTargetSpaceId">
          Soft delete
        </button>
        <button class="btn" @click="onRestore(spaceMgmtTargetSpaceId)" :disabled="adminBusy || !spaceMgmtTargetSpaceId">
          Restore
        </button>
      </div>

      <div v-if="(spaceMgmtSpaces || []).length" style="margin-top: 10px; display:flex; flex-direction:column; gap:8px;">
        <div
          v-for="s in spaceMgmtSpaces"
          :key="s.space_id"
          style="border-top: 1px solid rgba(0,0,0,0.08); padding-top: 8px; display:flex; justify-content:space-between; gap:12px;"
        >
          <div style="min-width: 0;">
            <div style="display:flex; gap:8px; align-items:baseline; flex-wrap:wrap;">
              <b>{{ s.name || s.space_id }}</b>
              <code>{{ s.space_id }}</code>
              <span v-if="s.is_deleted" style="font-size: 12px; opacity: 0.75;">[deleted]</span>
            </div>
            <div v-if="s.is_deleted" class="hint" style="margin-top: 4px;">
              deleted_at: {{ s.deleted_at || '-' }} &nbsp;|&nbsp; purge_at: {{ s.purge_at || '-' }}
            </div>
          </div>

          <div style="display:flex; gap:8px; align-items:center; flex-shrink:0;">
            <button class="btn btnGhost" @click="spaceMgmtTargetSpaceId = s.space_id">Use</button>
            <button v-if="!s.is_deleted" class="btn" @click="onSoftDelete(s.space_id)" :disabled="adminBusy">Delete</button>
            <button v-else class="btn" @click="onRestore(s.space_id)" :disabled="adminBusy">Restore</button>
          </div>

          <button v-if="s.is_deleted"
                  class="btn btnDanger"
                  @click="onPurge(s.space_id)"
                  :disabled="adminBusy">
            Purge
          </button>

        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { inject } from "vue";

const tester = inject("tester");
if (!tester) throw new Error("tester context missing");

const {
  adminBusy,
  cleanupAudioDryRun,
  cleanupAudioLimit,
  doAdminRebuildContent,
  doAdminRebuildImages,
  doAdminRebuildCaptions,
  doAdminCleanupAudioOrphans,
  spaceMgmtIncludeDeleted,
  spaceMgmtSpaces,
  spaceMgmtTargetSpaceId,
  doAdminListSpacesForMgmt,
  doAdminSoftDeleteSpace,
  doAdminRestoreSpace,
  doAdminPurgeSpace
} = tester;

function onSoftDelete(spaceId) {
  const sid = String(spaceId || "").trim();
  if (!sid) return;
  const ok = window.confirm(`Soft delete space ${sid}? (You can restore later)`);
  if (!ok) return;
  doAdminSoftDeleteSpace(sid);
}

function onRestore(spaceId) {
  const sid = String(spaceId || "").trim();
  if (!sid) return;
  doAdminRestoreSpace(sid);
}

function onPurge(spaceId) {
  const sid = String(spaceId || "").trim();
  if (!sid) return;
  const ok = window.confirm(`Purge space ${sid}?\n\nThis is irreversible (hard delete).`);
  if (!ok) return;
  doAdminPurgeSpace(sid);
}
</script>
