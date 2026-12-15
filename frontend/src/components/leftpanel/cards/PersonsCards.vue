<template>
  <section class="card">
    <h2>GET /v1/persons</h2>
    <div class="formGrid">
      <div class="label">q (optional)</div>
      <input v-model="personsQuery" class="input" placeholder='e.g. "alice"' />

      <div class="label">limit</div>
      <input v-model.number="personsLimit" class="input" placeholder="e.g. 50" />

      <div class="label">include_merged?</div>
      <label class="row" style="gap: 8px;">
        <input type="checkbox" v-model="personsIncludeMerged" />
        <span class="hint">Show merged/source people (for debugging and undo).</span>
      </label>

      <div class="label"></div>
      <div class="row">
        <button class="btn" @click="doListPersons">Fetch</button>
      </div>
    </div>
    <p class="hint">List canonical persons (the stable people entity used by mapping + manual tags).</p>
  </section>

  <section class="card">
    <h2>POST /v1/persons</h2>
    <div class="formGrid">
      <div class="label">display_name</div>
      <input v-model="personCreateDisplayName" class="input" placeholder='e.g. "Alice"' />

      <div class="label">aliases (JSON array or CSV)</div>
      <input v-model="personCreateAliasesJson" class="input" placeholder='e.g. ["Alice", "Alice Zhang"]  or  Alice, Alice Zhang' />

      <div class="label">metadata_json (optional)</div>
      <input v-model="personCreateMetaJson" class="input" placeholder='e.g. {"source":"manual","note":"created in UI"}' />

      <div class="label"></div>
      <div class="row">
        <button class="btn" @click="doCreatePerson">Create</button>
      </div>
    </div>
    <p class="hint">Create a canonical person. This does NOT change provider clusters.</p>
  </section>

  <section class="card">
    <h2>PATCH /v1/persons/{person_id}</h2>
    <div class="formGrid">
      <div class="label">person_id</div>
      <input v-model="personUpdatePersonId" class="input" placeholder='e.g. "person_abc123"' />

      <div class="label">display_name (optional)</div>
      <input v-model="personUpdateDisplayName" class="input" placeholder='e.g. "Alice Zhang"' />

      <div class="label">aliases (optional)</div>
      <input v-model="personUpdateAliasesJson" class="input" placeholder='e.g. ["Alice","A.Z."]  or  Alice, A.Z.' />

      <div class="label">metadata_json (optional)</div>
      <input v-model="personUpdateMetaJson" class="input" placeholder='e.g. {"note":"rename"}' />

      <div class="label"></div>
      <div class="row">
        <button class="btn" @click="doUpdatePerson">Update</button>
      </div>
    </div>
  </section>

  <section class="card">
    <h2>GET /v1/persons/{person_id}/assets</h2>
    <div class="formGrid">
      <div class="label">person_id</div>
      <input v-model="personAssetsPersonId" class="input" placeholder='e.g. "person_abc123"' />

      <div class="label">include_merged?</div>
      <label class="row" style="gap: 8px;">
        <input type="checkbox" v-model="personAssetsIncludeMerged" />
        <span class="hint">If checked, includes assets linked to merged children too.</span>
      </label>

      <div class="label">limit</div>
      <input v-model.number="personAssetsLimit" class="input" placeholder="e.g. 200" />

      <div class="label">with_urls?</div>
      <label class="row" style="gap: 8px;">
        <input type="checkbox" v-model="personAssetsWithUrls" />
        <span class="hint">If checked, each asset includes a best-effort URL (signed if needed).</span>
      </label>

      <div class="label">expires_s</div>
      <input v-model.number="personAssetsExpiresS" class="input" placeholder="e.g. 3600" />

      <div class="label"></div>
      <div class="row">
        <button class="btn" @click="doListCanonicalPersonAssets">Fetch</button>
      </div>
    </div>
    <p class="hint">
      This endpoint reads <code>asset_people</code> and returns the canonical person’s assets, including manual tags.
    </p>
  </section>

  <section class="card">
    <h2>POST /v1/persons/{target_person_id}/merge</h2>
    <div class="formGrid">
      <div class="label">target_person_id</div>
      <input v-model="personMergeTargetPersonId" class="input" placeholder='e.g. "person_target"' />

      <div class="label">source_person_id</div>
      <input v-model="personMergeSourcePersonId" class="input" placeholder='e.g. "person_source"' />

      <div class="label"></div>
      <div class="row">
        <button class="btn" @click="doMergePersons">Merge</button>
      </div>
    </div>
    <p class="hint">Soft merge (redirect): only writes people.merged_into_person_id. Undo is O(1).</p>
  </section>

  <section class="card">
    <h2>POST /v1/persons/{source_person_id}/merge/undo</h2>
    <div class="formGrid">
      <div class="label">source_person_id</div>
      <input v-model="personUndoSourcePersonId" class="input" placeholder='e.g. "person_source"' />

      <div class="label"></div>
      <div class="row">
        <button class="btn" @click="doUndoMergePerson">Undo Merge</button>
      </div>
    </div>
    <p class="hint">Undo a soft merge by clearing people.merged_into_person_id.</p>
  </section>

  <section class="card">
    <h2>DELETE /v1/persons/{person_id}</h2>
    <div class="formGrid">
      <div class="label">person_id</div>
      <input v-model="personDeletePersonId" class="input" placeholder='e.g. "person_abc123"' />

      <div class="label">dry_run?</div>
      <label class="row" style="gap: 8px;">
        <input type="checkbox" v-model="personDeleteDryRun" />
        <span class="hint">Recommended: check first, then uncheck to execute.</span>
      </label>

      <div class="label">force?</div>
      <label class="row" style="gap: 8px;">
        <input type="checkbox" v-model="personDeleteForce" />
        <span class="hint">If checked, clears links / unmerges children when needed.</span>
      </label>

      <div class="label"></div>
      <div class="row">
        <button class="btn" @click="doDeletePerson">Delete</button>
      </div>
    </div>
    <p class="hint">Default: dry_run=true + force=false (orphan-only). If deleting a merged source, refs are reassigned to its root automatically.</p>
  </section>
</template>

<script setup>
import { inject } from "vue";

const tester = inject("tester");
if (!tester) throw new Error("tester context missing");

const {
  personsQuery,
  personsLimit,
  personsIncludeMerged,
  doListPersons,
  personCreateDisplayName,
  personCreateAliasesJson,
  personCreateMetaJson,
  doCreatePerson,
  personUpdatePersonId,
  personUpdateDisplayName,
  personUpdateAliasesJson,
  personUpdateMetaJson,
  doUpdatePerson,
  personAssetsPersonId,
  personAssetsIncludeMerged,
  personAssetsLimit,
  personAssetsWithUrls,
  personAssetsExpiresS,
  doListCanonicalPersonAssets,
  personMergeTargetPersonId,
  personMergeSourcePersonId,
  doMergePersons,
  personUndoSourcePersonId,
  doUndoMergePerson,
  personDeletePersonId,
  personDeleteDryRun,
  personDeleteForce,
  doDeletePerson,
} = tester;
</script>
