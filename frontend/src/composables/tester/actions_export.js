// actions_export.js
// English: Keep logic identical to the previous monolithic useTester.js; only split into modules.

export function createExportActions(deps) {
  const {
    cfg,
    // helpers
    setOk,
    setErr,
    postBlob,

    // state
    lastJson,
    streamText,
    streamMeta,
    streamQuery,
  } = deps;



  function _downloadObjectUrl(objectUrl, filename) {
    const a = document.createElement("a");
    a.href = objectUrl;
    a.download = filename || "rag_export.pdf";
    document.body.appendChild(a);
    a.click();
    a.remove();
    // Release later to allow download to start
    setTimeout(() => URL.revokeObjectURL(objectUrl), 30_000);
  }

  async function exportLastAnswerPdf() {
    const d = lastJson.value || {};
    const answer = d?.answer ?? d?.answer_text ?? d?.output ?? d?.result ?? d?.text ?? d?.output_text ?? "";
    if (!answer) {
      throw new Error("No answer text to export.");
    }

    const title = (d?.title || "RAG Export").toString();
    const query = (d?.query || "").toString() || null;

    const resp = await postBlob(cfg.value, "/export/pdf", {
      title,
      query,
      content: answer,
      filename: "rag_export",
      include_images: true,
      images: Array.isArray(d?.images) ? d.images : (Array.isArray(d?.assets) ? d.assets : []),
      max_images: 10,
    });

    const filename = resp.filename || "rag_export.pdf";
    _downloadObjectUrl(resp.objectUrl, filename);
  }

  async function exportStreamAnswerPdf() {
    const meta = streamMeta.value || {};
    const answer = (streamText.value || "").toString();
    if (!answer) {
      throw new Error("No streamed answer text to export.");
    }

    const title = (meta?.title || "RAG Export").toString();
    const query = (meta?.query || streamQuery.value || "").toString() || null;

    // English: pass images from stream meta so backend can embed them reliably.
    const images = Array.isArray(meta?.images) ? meta.images : [];

    const resp = await postBlob(cfg.value, "/export/pdf", {
      title,
      query,
      content: answer,
      filename: "rag_export",
      include_images: true,
      images,
    });

    const filename = resp.filename || "rag_export.pdf";
    _downloadObjectUrl(resp.objectUrl, filename);
  }


  return {
    exportLastAnswerPdf,
    exportStreamAnswerPdf,
  };
}
