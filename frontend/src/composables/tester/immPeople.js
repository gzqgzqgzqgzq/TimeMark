import {
  apiImmRunFaceClustering,
  apiImmSyncFaces,
  apiImmPruneFaceClusters,
  apiListPeopleClusters,
  apiUpdatePeopleLabel,
  apiListAssetsForPeopleCluster,
} from "../../apiContract";

/**
 * Face clustering sync (IMM) + People endpoints.
 *
 * This module is aligned with backend routes:
 *   POST /imm/face/clustering/run
 *   POST /imm/face/sync
 *   POST /imm/face/prune
 *   GET  /people?limit=...
 *   PATCH /people/{cluster_id}  { label }
 *   GET  /people/{cluster_id}/assets?limit=...
 */
export function createImmPeople(ctx) {
  function _peopleBasePath() {
    return "/people";
  }

  function _buildPeopleQuery() {
    // Backend supports: include_assets, limit (no label filter).
    const params = new URLSearchParams();
    const lim = ctx.peopleLimit.value ? Number(ctx.peopleLimit.value) : 0;
    if (lim) params.set("limit", String(lim));
    const s = params.toString();
    return s ? `?${s}` : "";
  }

  // ---------------------------
  // IMM face clustering routes
  // ---------------------------
  async function doImmRunClustering() {
    try {
      const project = (ctx.immRunProject.value || "").trim();
      const dataset = (ctx.immRunDataset.value || "").trim();

      // Keep legacy UX: require both, even though backend can default from settings.
      if (!project) throw new Error("Please input imm project.");
      if (!dataset) throw new Error("Please input imm dataset.");

      const res = await apiImmRunFaceClustering(ctx.cfg.value, {
        project_name: project,
        dataset_name: dataset,
      });
      ctx.setOk(res);
      ctx.rightTab.value = "last";
    } catch (e) {
      ctx.setErr(e);
    }
  }

  async function doImmSyncFaces() {
    try {
      const project = (ctx.immSyncProject.value || "").trim();
      const dataset = (ctx.immSyncDataset.value || "").trim();
      const clusterId = (ctx.immSyncClusterId.value || "").trim();

      if (!project) throw new Error("Please input imm project.");
      if (!dataset) throw new Error("Please input imm dataset.");

      const maxClusters = ctx.immSyncMaxClusters.value ? Number(ctx.immSyncMaxClusters.value) : 50;
      const maxResultsPerQuery = ctx.immSyncMaxResultsPerQuery.value
        ? Number(ctx.immSyncMaxResultsPerQuery.value)
        : 100;

      const res = await apiImmSyncFaces(ctx.cfg.value, {
        project_name: project,
        dataset_name: dataset,
        cluster_id: clusterId || null,
        max_clusters: maxClusters,
        max_results_per_query: maxResultsPerQuery,
      });
      ctx.setOk(res);
      ctx.rightTab.value = "last";
    } catch (e) {
      ctx.setErr(e);
    }
  }

  async function doImmPruneFaces(dryRun = false) {
    try {
      const onlyUnlabeled = !!ctx.immPruneOnlyUnlabeled.value;
      const deleteOrphanPeople = !!ctx.immPruneDeleteOrphanPeople.value;

      const res = await apiImmPruneFaceClusters(ctx.cfg.value, {
        only_unlabeled: onlyUnlabeled,
        dry_run: !!dryRun,
        delete_orphan_people: deleteOrphanPeople,
      });
      ctx.setOk(res);
      ctx.rightTab.value = "last";
    } catch (e) {
      ctx.setErr(e);
    }
  }

  // ---------------------------
  // People routes
  // ---------------------------
  async function doListPeople() {
    try {
      const lim = ctx.peopleLimit.value ? Number(ctx.peopleLimit.value) : 0;
      const res = await apiListPeopleClusters(ctx.cfg.value, lim ? { limit: lim } : undefined);

      // Optional client-side label filter (backend does not filter by label).
      const filter = (ctx.peopleLabelFilter.value || "").trim();
      if (filter && res && Array.isArray(res.results)) {
        const f = filter.toLowerCase();
        res.results = res.results.filter((x) => ((x?.label || "") + "").toLowerCase().includes(f));
      }

      ctx.setOk(res);
      ctx.rightTab.value = "last";
    } catch (e) {
      ctx.setErr(e);
    }
  }

  async function doPatchPersonLabel() {
    try {
      const cid = (ctx.peoplePatchClusterId.value || "").trim();
      const label = (ctx.peoplePatchLabel.value || "").trim();
      if (!cid) throw new Error("Please input cluster_id.");
      if (!label) throw new Error("Please input label (non-empty).");

      const res = await apiUpdatePeopleLabel(ctx.cfg.value, cid, { label });
      ctx.setOk(res);
      ctx.rightTab.value = "last";
    } catch (e) {
      ctx.setErr(e);
    }
  }

  async function doListPersonAssets() {
    try {
      const cid = (ctx.peopleAssetsClusterId.value || "").trim();
      if (!cid) throw new Error("Please input cluster_id.");
      const lim = ctx.peopleAssetsLimit.value ? Number(ctx.peopleAssetsLimit.value) : 0;
      const res = await apiListAssetsForPeopleCluster(ctx.cfg.value, cid, lim ? { limit: lim } : undefined);

      ctx.setOk(res);
      ctx.rightTab.value = "last";
      // Best effort: preload image previews
      await ctx.preloadImages(res?.assets || res?.results || res?.items || []);
    } catch (e) {
      ctx.setErr(e);
    }
  }

  // Backward-compatible aliases (older names that might still be referenced somewhere).
  const doImmRun = doImmRunClustering;
  const doImmSync = doImmSyncFaces;
  const doImmPrune = doImmPruneFaces;

  return {
    // New names expected by LeftPanel.vue
    doImmRunClustering,
    doImmSyncFaces,
    doImmPruneFaces,

    // Old names (keep to avoid breaking any existing calls)
    doImmRun,
    doImmSync,
    doImmPrune,

    // People
    doListPeople,
    doPatchPersonLabel,
    doListPersonAssets,
  };
}
