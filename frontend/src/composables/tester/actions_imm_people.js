// actions_imm_people.js
// English: Keep logic identical to the previous monolithic useTester.js; only split into modules.

export function createImmPeopleActions(deps) {
  const {
    cfg,
    // helpers
    setOk,
    setErr,
    postJson,
    requestJson,
    preloadImages,

    // imm run/sync/prune state
    immRunProject,
    immRunDataset,

    immSyncProject,
    immSyncDataset,
    immSyncOnlyUnlabeled,
    immSyncDeleteOrphans,

    immPruneProject,
    immPruneDataset,
    immPruneDryRun,

    // people state
    peopleListQuery,
    peoplePatchClusterId,
    peoplePatchLabel,
    peopleAssetsClusterId,
    peopleAssetsLimit,
  } = deps;

/* ---------- IMM + People actions ---------- */

  async function doImmRunClustering() {
    try {
      const payload = {
        project_name: immRunProject.value.trim() || null,
        dataset_name: immRunDataset.value.trim() || null,
      };
      const data = await postJson(cfg.value, "/imm/face/clustering/run", payload);
      setOk(data);
    } catch (e) {
      setErr(e);
    }
  }

  async function doImmSyncFaces() {
    try {
      const payload = {
        project_name: immSyncProject.value.trim() || null,
        dataset_name: immSyncDataset.value.trim() || null,
        cluster_id: immSyncClusterId.value.trim() || null,
        max_clusters: Number(immSyncMaxClusters.value || 50),
        max_results_per_query: Number(immSyncMaxResultsPerQuery.value || 100),
      };
      const data = await postJson(cfg.value, "/imm/face/sync", payload);
      setOk(data);
    } catch (e) {
      setErr(e);
    }
  }

  async function doImmPruneFaces(dryRun = true) {
    try {
      const payload = {
        only_unlabeled: !!immPruneOnlyUnlabeled.value,
        dry_run: !!dryRun,
        delete_orphan_people: !!immPruneDeleteOrphanPeople.value,
      };

      if (!dryRun) {
        const ok = window.confirm(
          "This will DELETE local DB rows for this space (ghost clusters). Continue?\n\nTip: run Dry-run first to see what will be removed."
        );
        if (!ok) return;
      }

      const data = await postJson(cfg.value, "/imm/face/prune", payload);
      setOk(data);
    } catch (e) {
      setErr(e);
    }
  }

  async function doListPeople() {
    try {
      const qs = new URLSearchParams();
      const label = peopleLabelFilter.value.trim();
      if (label) qs.set("label", label);
      qs.set("limit", String(Number(peopleLimit.value || 50)));
      const data = await requestNoBody("GET", `/people?${qs.toString()}`);
      setOk(data);
    } catch (e) {
      setErr(e);
    }
  }

  async function doPatchPersonLabel() {
    try {
      const cid = peoplePatchClusterId.value.trim();
      if (!cid) throw new Error("cluster_id is required");
      const label = peoplePatchLabel.value.trim();
      const data = await requestJson("PATCH", `/people/${encodeURIComponent(cid)}`, {
        label: label ? label : null,
      });
      setOk(data);
    } catch (e) {
      setErr(e);
    }
  }

  async function doListPersonAssets() {
    try {
      const cid = peopleAssetsClusterId.value.trim();
      if (!cid) throw new Error("cluster_id is required");
      const qs = new URLSearchParams();
      qs.set("limit", String(Number(peopleAssetsLimit.value || 100)));

      const data = await requestNoBody("GET", `/people/${encodeURIComponent(cid)}/assets?${qs.toString()}`);

      // Also project assets into images so the existing right panel can render previews.
      const images = (data.assets || []).map((a) => ({
        asset_id: a.asset_id,
        score: null,
        mime: a.mime || "image/jpeg",
        url: a.url || "",
        path: a.path || "",
      }));

      setOk({ ...data, images });
      await preloadImages(images);
    } catch (e) {
      setErr(e);
    }
  }

  return {
    doImmRunClustering,
    doImmSyncFaces,
    doImmPruneFaces,

    doListPeople,
    doPatchPersonLabel,
    doListPersonAssets,
  };
}
