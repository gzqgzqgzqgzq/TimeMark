// Auto-refactor: split from useTester.js (logic unchanged)
export function createQueryActions(deps) {
  const {
    cfg,
    setOk,
    setErr,
    postJson,
    preloadImages,
    qQuery,
    qTopK,
    qTopKText,
    qTopKImages,
  } = deps;

async function doQueryDocs() {
  try {
    const res = await postJson(cfg.value, "/query/docs", {
      query: qdQuery.value,
      top_k: qdTopK.value,
    });
    setOk(res);
  } catch (e) {
    setErr(e);
  }
}

async function doQueryImages() {
  try {
    const res = await postJson(cfg.value, "/query/images", {
      query: qiQuery.value,
      top_k: qiTopK.value,
    });
    await preloadImages(res?.images);
    setOk(res);
  } catch (e) {
    setErr(e);
  }
}

async function doQuerySearch() {
  try {
    const res = await postJson(cfg.value, "/query/search", {
      query: qsQuery.value,
      top_k_text: qsTopKText.value,
      top_k_images: qsTopKImages.value,
    });
    await preloadImages(res?.images);
    setOk(res);
  } catch (e) {
    setErr(e);
  }
}

async function doQueryAnswer() {
  try {
    const res = await postJson(cfg.value, "/query/answer", {
      query: qaQuery.value,
      top_k: qaTopK.value,
    });
    await preloadImages(res?.images);
    setOk(res);
  } catch (e) {
    setErr(e);
  }
}

  return {
    doQueryDocs,
    doQueryImages,
    doQuerySearch,
    doQueryAnswer,
  };
}
