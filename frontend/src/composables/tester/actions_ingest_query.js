// actions_ingest_query.js
// English: Keep logic identical to the previous monolithic useTester.js; only split into modules.

export function createIngestQueryActions(deps) {
  const {
    cfg,

    // helpers
    safeParseJson,
    setOk,
    setErr,
    postJson,
    postForm,
    preloadImages,
    extractExifFromFile,
    upsertExifLine,
    stripExifLines,

    // ingest state
    itMetaJson,
    itDocId,
    itText,
    ifDocId,
    ifFile,
    iiFile,
    iiAssetId,
    iiCaption,
    iiCapturedAt,

    // query state
    qdQuery,
    qdTopK,
    qiQuery,
    qiTopK,
    qsQuery,
    qsTopKText,
    qsTopKImages,
    qaQuery,
    qaTopK,
  } = deps;



  async function doIngestText() {
    try {
      const meta = safeParseJson(itMetaJson.value) ?? {};
      const res = await postJson(cfg.value, "/ingest/text", {
        document_id: itDocId.value,
        text: itText.value,
        metadata: meta,
      });
      setOk(res);
    } catch (e) {
      setErr(e);
    }
  }

  async function doIngestFile() {
    try {
      if (!ifFile.value) throw new Error("Please choose a file first.");
      const fd = new FormData();
      fd.append("document_id", ifDocId.value);
      fd.append("file", ifFile.value);
      const res = await postForm(cfg.value, "/ingest/file", fd);
      setOk(res);
    } catch (e) {
      setErr(e);
    }
  }

  async function doIngestImage() {
    try {
      if (!iiFile.value) throw new Error("Please choose an image first.");
      const fd = new FormData();
      fd.append("file", iiFile.value);
      fd.append("asset_id", iiAssetId.value || "");
        fd.append("caption", iiCaption.value || "");

      // English: New fields for backend EXIF flow
      fd.append("captured_at", iiCapturedAt.value || "");
      // English: Server can still re-extract EXIF as fallback; keep it true for robustness.
      // If you want strictly "client decides", set this to "false".
      fd.append("auto_exif", "true");

      const res = await postForm(cfg.value, "/ingest/image", fd);
      setOk(res);
    } catch (e) {
      setErr(e);
    }
  }

  function setIngestImageFile(file) {
    // English: file can be null when user clears the input.
    iiFile.value = file || null;

    // English: Clear previously auto-filled EXIF fields to avoid leaking old info.
    iiCapturedAt.value = "";

    // English: Remove old EXIF tagged lines but keep user caption lines.
    iiCaption.value = stripExifLines(iiCaption.value || "");

    // Optional: show info on the right panel so user knows it was reset.
    // setOk({ ok: true, note: "Image file changed. Cleared captured_at and removed EXIF lines from caption." });
  }

  async function extractExifForIngestImage() {
    try {
      if (!iiFile.value) throw new Error("Please choose an image first.");

      const { capturedAtLocal, gpsLine, cameraLine } = await extractExifFromFile(iiFile.value);

      // English: Fill captured_at if present
      if (capturedAtLocal) {
        iiCapturedAt.value = capturedAtLocal;
      }

      // English: Upsert EXIF lines into caption (replace old ones, avoid duplicates)
      let cap = iiCaption.value || "";
      if (gpsLine) cap = upsertExifLine(cap, "[EXIF GPS]", gpsLine);
      if (cameraLine) cap = upsertExifLine(cap, "[EXIF CAMERA]", cameraLine);
      iiCaption.value = cap;

      // English: Show a small JSON result on the right panel (optional but helpful)
      setOk({
        ok: true,
        exif: {
          captured_at: capturedAtLocal || null,
          gps_line: gpsLine || null,
          camera_line: cameraLine || null,
        },
      });
    } catch (e) {
      setErr(e);
    }
  }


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
    doIngestText,
    doIngestFile,
    doIngestImage,
    setIngestImageFile,
    extractExifForIngestImage,

    doQueryDocs,
    doQueryImages,
    doQuerySearch,
    doQueryAnswer,
  };
}
