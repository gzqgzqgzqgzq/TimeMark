// src/composables/tester/personEdit.js

// English:
// This module powers the Person Edit / Tagging cards.
// The goal is to migrate API calls to typed wrappers (src/apiContract.ts)
// WITHOUT changing existing UI behavior.
//
// Key constraints:
// - Do NOT introduce new refs here (forms.js owns those), otherwise we may override ctx fields.
// - Keep method names exactly as used by UI cards (PersonsCards / TaggingCards).
// - Keep error handling stable: setErr only, do not re-throw (avoid "Uncaught (in promise)").

import {
  apiListPersons,
  apiCreatePerson,
  apiUpdatePerson,
  apiMergePerson,
  apiUndoMergePerson,
  apiDeletePerson,
  apiListPersonAssets,
  apiAssignClusterPerson,
  apiUnassignClusterPerson,
  apiOverrideAssetFace,
  apiDeleteAssetFaceOverride,
  apiGetAssetPeople,
  apiAddManualAssetPerson,
  apiRemoveManualAssetPerson,
  apiFacesRebuild,
} from "../../apiContract";

function parseJsonArrayOrCsv(ctx, input) {
  const s = String(input ?? "").trim();
  if (!s) return [];

  const j = ctx.safeParseJson(s);
  if (Array.isArray(j)) {
    return j
      .map((x) => String(x))
      .map((x) => x.trim())
      .filter(Boolean);
  }

  // If it looks like "[a,b]" but is not valid JSON, try a forgiving split.
  if (s.startsWith("[") && s.endsWith("]")) {
    const inner = s.slice(1, -1);
    return inner
      .split(",")
      .map((x) => x.trim())
      .filter(Boolean)
      .map((x) => x.replace(/^['"]|['"]$/g, ""))
      .map((x) => x.trim())
      .filter(Boolean);
  }

  // CSV / whitespace
  return s
    .split(/[\s,]+/g)
    .map((x) => x.trim())
    .filter(Boolean);
}

function normalizeMetadataJson(ctx, input) {
  const s = String(input ?? "").trim();
  if (!s) return null;

  const j = ctx.safeParseJson(s);
  if (j === null || j === undefined) return s;
  try {
    return JSON.stringify(j);
  } catch {
    return s;
  }
}

export function createPersonEdit(ctx) {
  async function run(fn) {
    ctx.clearLast();
    try {
      const data = await fn();
      ctx.setOk(data);
      return data;
    } catch (e) {
      ctx.setErr(e);
      return null;
    }
  }

  // ----------------------------
  // Persons
  // ----------------------------

  async function doListPersons() {
    return await run(async () => {
      const q = String(ctx.personsQuery?.value ?? "").trim();
      const include_merged = !!ctx.personsIncludeMerged?.value;
      const limitRaw = Number(ctx.personsLimit?.value ?? 0);
      const limit = Number.isFinite(limitRaw) && limitRaw > 0 ? limitRaw : undefined;
      return await apiListPersons(ctx.cfg.value, {
        q: q || undefined,
        include_merged: include_merged ? true : undefined,
        limit,
      });
    });
  }

  async function doCreatePerson() {
    return await run(async () => {
      const display_name = String(ctx.personCreateDisplayName?.value ?? "").trim();
      if (!display_name) throw new Error("display_name is required");

      const aliases = parseJsonArrayOrCsv(ctx, ctx.personCreateAliasesJson?.value);
      const metadata_json = normalizeMetadataJson(ctx, ctx.personCreateMetaJson?.value);

      // Keep behavior aligned with legacy: always include aliases/metadata_json fields.
      const payload = {
        display_name,
        aliases,
        metadata_json,
      };

      return await apiCreatePerson(ctx.cfg.value, payload);
    });
  }

  async function doUpdatePerson() {
    return await run(async () => {
      const person_id = String(ctx.personUpdatePersonId?.value ?? "").trim();
      if (!person_id) throw new Error("person_id is required");

      const payload = {};

      const dn = String(ctx.personUpdateDisplayName?.value ?? "").trim();
      if (dn) payload.display_name = dn;

      const aliases_raw = String(ctx.personUpdateAliasesJson?.value ?? "").trim();
      if (aliases_raw) payload.aliases = parseJsonArrayOrCsv(ctx, aliases_raw);

      const meta_raw = String(ctx.personUpdateMetaJson?.value ?? "").trim();
      if (meta_raw) payload.metadata_json = normalizeMetadataJson(ctx, meta_raw);

      return await apiUpdatePerson(ctx.cfg.value, person_id, payload);
    });
  }

  async function doListCanonicalPersonAssets() {
    return await run(async () => {
      const person_id = String(ctx.personAssetsPersonId?.value ?? "").trim();
      if (!person_id) throw new Error("person_id is required");

      const include_merged = !!ctx.personAssetsIncludeMerged?.value;
      const with_urls = !!ctx.personAssetsWithUrls?.value;

      const limitRaw = Number(ctx.personAssetsLimit?.value ?? 0);
      const limit = Number.isFinite(limitRaw) && limitRaw > 0 ? limitRaw : undefined;

      const expiresRaw = Number(ctx.personAssetsExpiresS?.value ?? 0);
      const expires_s = Number.isFinite(expiresRaw) && expiresRaw > 0 ? expiresRaw : undefined;

      return await apiListPersonAssets(ctx.cfg.value, person_id, {
        include_merged: include_merged ? true : undefined,
        limit,
        with_urls: with_urls ? true : undefined,
        expires_s,
      });
    });
  }

  async function doMergePersons() {
    return await run(async () => {
      const target_person_id = String(ctx.personMergeTargetPersonId?.value ?? "").trim();
      const source_person_id = String(ctx.personMergeSourcePersonId?.value ?? "").trim();
      if (!target_person_id) throw new Error("target_person_id is required");
      if (!source_person_id) throw new Error("source_person_id is required");

      const data = await apiMergePerson(ctx.cfg.value, target_person_id, { source_person_id });

      // Convenience: prefill undo input with the last merged source.
      const curUndo = String(ctx.personUndoSourcePersonId?.value ?? "").trim();
      if (!curUndo && ctx.personUndoSourcePersonId) ctx.personUndoSourcePersonId.value = source_person_id;

      return data;
    });
  }

  async function doUndoMergePerson() {
    return await run(async () => {
      const source_person_id = String(ctx.personUndoSourcePersonId?.value ?? "").trim();
      if (!source_person_id) throw new Error("source_person_id is required");
      return await apiUndoMergePerson(ctx.cfg.value, source_person_id);
    });
  }

  async function doDeletePerson() {
    return await run(async () => {
      const person_id = String(ctx.personDeletePersonId?.value ?? "").trim();
      if (!person_id) throw new Error("person_id is required");

      // Keep behavior aligned with legacy: send both flags explicitly.
      const dry_run = !!ctx.personDeleteDryRun?.value;
      const force = !!ctx.personDeleteForce?.value;

      return await apiDeletePerson(ctx.cfg.value, person_id, { dry_run, force });
    });
  }

  // ----------------------------
  // Cluster ↔ Person mapping
  // ----------------------------

  async function doAssignClusterPerson() {
    return await run(async () => {
      const cluster_id = String(ctx.clusterAssignClusterId?.value ?? "").trim();
      if (!cluster_id) throw new Error("cluster_id is required");

      const person_id = String(ctx.clusterAssignPersonId?.value ?? "").trim();
      const display_name = String(ctx.clusterAssignDisplayName?.value ?? "").trim();
      const lock_mapping = !!ctx.clusterAssignLock?.value;

      if (!person_id && !display_name) {
        throw new Error("Either person_id or display_name is required");
      }

      const payload = { lock_mapping };
      if (person_id) payload.person_id = person_id;
      if (!person_id && display_name) payload.display_name = display_name;

      return await apiAssignClusterPerson(ctx.cfg.value, cluster_id, payload);
    });
  }

  async function doUnassignClusterPerson() {
    return await run(async () => {
      const cluster_id = String(ctx.clusterUnassignClusterId?.value ?? "").trim();
      if (!cluster_id) throw new Error("cluster_id is required");
      return await apiUnassignClusterPerson(ctx.cfg.value, cluster_id);
    });
  }

  // ----------------------------
  // Per-face override
  // ----------------------------

  async function doOverrideAssetFace() {
    return await run(async () => {
      const asset_id = String(ctx.faceOverrideAssetId?.value ?? "").trim();
      const cluster_id = String(ctx.faceOverrideClusterId?.value ?? "").trim();
      const figure_id = String(ctx.faceOverrideFigureId?.value ?? "").trim();
      if (!asset_id || !cluster_id || !figure_id) {
        throw new Error("asset_id / cluster_id / figure_id are required");
      }

      const override_person_id_raw = String(ctx.faceOverridePersonId?.value ?? "").trim();
      const excluded = !!ctx.faceOverrideExcluded?.value;
      const noteRaw = String(ctx.faceOverrideMetaJson?.value ?? "").trim();

      const payload = {
        override_person_id: override_person_id_raw ? override_person_id_raw : null,
        excluded,
        note: noteRaw ? noteRaw : null,
      };

      return await apiOverrideAssetFace(ctx.cfg.value, asset_id, cluster_id, figure_id, payload);
    });
  }

  async function doDeleteAssetFaceOverride() {
    return await run(async () => {
      const asset_id = String(ctx.faceOverrideAssetId?.value ?? "").trim();
      const cluster_id = String(ctx.faceOverrideClusterId?.value ?? "").trim();
      const figure_id = String(ctx.faceOverrideFigureId?.value ?? "").trim();
      if (!asset_id || !cluster_id || !figure_id) {
        throw new Error("asset_id / cluster_id / figure_id are required");
      }
      return await apiDeleteAssetFaceOverride(ctx.cfg.value, asset_id, cluster_id, figure_id);
    });
  }

  // ----------------------------
  // Asset people tags
  // ----------------------------

  async function doGetAssetPeople() {
    return await run(async () => {
      const asset_id = String(ctx.assetPeopleAssetId?.value ?? "").trim();
      if (!asset_id) throw new Error("asset_id is required");
      return await apiGetAssetPeople(ctx.cfg.value, asset_id);
    });
  }

  async function doAddManualAssetPerson() {
    return await run(async () => {
      const asset_id = String(ctx.assetPeopleAssetId?.value ?? "").trim();
      if (!asset_id) throw new Error("asset_id is required");

      const person_id = String(ctx.manualTagPersonId?.value ?? "").trim();
      const display_name = String(ctx.manualTagDisplayName?.value ?? "").trim();

      // Backend expects ONLY { person_id? , display_name? }.
      if (!person_id && !display_name) {
        throw new Error("Either person_id or display_name is required");
      }

      const payload = {};
      if (person_id) payload.person_id = person_id;
      if (!person_id && display_name) payload.display_name = display_name;

      return await apiAddManualAssetPerson(ctx.cfg.value, asset_id, payload);
    });
  }

  async function doRemoveManualAssetPerson() {
    return await run(async () => {
      const asset_id = String(ctx.assetPeopleAssetId?.value ?? "").trim();
      const person_id = String(ctx.manualUntagPersonId?.value ?? "").trim();
      if (!asset_id) throw new Error("asset_id is required");
      if (!person_id) throw new Error("person_id is required");
      return await apiRemoveManualAssetPerson(ctx.cfg.value, asset_id, person_id);
    });
  }

  // ----------------------------
  // Local rebuild
  // ----------------------------

  async function doFaceLocalRebuild() {
    return await run(async () => {
      const payload = {
        asset_ids: parseJsonArrayOrCsv(ctx, ctx.rebuildAssetIdsJson?.value),
        cluster_ids: parseJsonArrayOrCsv(ctx, ctx.rebuildClusterIdsJson?.value),
        create_missing_cluster_links: !!ctx.rebuildCreateLinks?.value,
        ensure_person_rows: !!ctx.rebuildEnsurePersonRows?.value,
        apply_overrides: !!ctx.rebuildApplyOverrides?.value,
        rebuild_asset_people: !!ctx.rebuildRebuildAssetPeople?.value,
        dry_run: !!ctx.rebuildDryRun?.value,
      };
      return await apiFacesRebuild(ctx.cfg.value, payload);
    });
  }

  return {
    doListPersons,
    doCreatePerson,
    doUpdatePerson,
    doListCanonicalPersonAssets,
    doMergePersons,
    doUndoMergePerson,
    doDeletePerson,
    doAssignClusterPerson,
    doUnassignClusterPerson,
    doOverrideAssetFace,
    doDeleteAssetFaceOverride,
    doGetAssetPeople,
    doAddManualAssetPerson,
    doRemoveManualAssetPerson,
    doFaceLocalRebuild,
  };
}
