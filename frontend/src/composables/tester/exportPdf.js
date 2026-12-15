import { getBlob } from "../../api.js";
import { apiExportPdf, apiSpeechTtsMerge, apiSpeechTtsMergeFile } from "../../apiContract";

/**
 * PDF export helpers.
 *
 * Backend supports embedding images when:
 *   - include_images: true
 *   - images: array (usually items returned by /query/images or /query/answer)
 *
 * Keep payload compatible with the legacy monolithic implementation.
 */
export function createExportPdf(ctx) {
  function _downloadObjectUrl(objectUrl, filename) {
    const a = document.createElement("a");
    a.href = objectUrl;
    a.download = filename || "rag_export.pdf";
    a.style.display = "none";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  }

  function _pickImagesFromLastJson(d) {
    if (!d) return [];
    if (Array.isArray(d.images)) return d.images;
    if (Array.isArray(d.assets)) return d.assets;
    return [];
  }

  function _pickChunksFromLastJson(d) {
    if (!d) return [];
    if (Array.isArray(d.chunks)) return d.chunks;
    if (Array.isArray(d.text_chunks)) return d.text_chunks;
    if (Array.isArray(d.sources)) return d.sources;
    return [];
  }

  async function exportLastAnswerPdf() {
    try {
      const d = ctx.lastJson.value || {};
      const answer = ctx.lastAnswer.value || "";
      if (!answer.trim()) throw new Error("No answer to export.");

      const title = (d?.title || "RAG Export").toString();
      const query = (d?.query || d?.question || ctx.qaQuery?.value || "").toString() || null;

      // English: Include both image and text evidence so the PDF can preserve the full answer context.
      const images = _pickImagesFromLastJson(d);
      const chunks = _pickChunksFromLastJson(d);

      const { objectUrl, filename } = await apiExportPdf(ctx.cfg.value, {
        title,
        query,
        content: answer,
        filename: "rag_export",
        include_images: true,
        images,
        chunks,
        max_images: 10,
      });

      _downloadObjectUrl(objectUrl, filename || "rag_export.pdf");
      setTimeout(() => {
        try {
          URL.revokeObjectURL(objectUrl);
        } catch {
          // ignore
        }
      }, 30_000);
    } catch (e) {
      ctx.setErr(e);
    }
  }

  async function exportStreamAnswerPdf() {
    try {
      const meta = ctx.streamMeta.value || {};
      const answer = (ctx.streamText.value || "").toString();
      if (!answer.trim()) throw new Error("No streamed answer to export.");

      const title = (meta?.title || "RAG Export").toString();
      const query = (meta?.query || ctx.streamQuery.value || "").toString() || null;

      // English: Stream meta carries the evidence lists used by the answer.
      const images = Array.isArray(meta?.images) ? meta.images : [];
      const chunks = Array.isArray(meta?.chunks) ? meta.chunks : [];

      const { objectUrl, filename } = await apiExportPdf(ctx.cfg.value, {
        title,
        query,
        content: answer,
        filename: "rag_export",
        include_images: true,
        images,
        chunks,
        max_images: 10,
      });

      _downloadObjectUrl(objectUrl, filename || "rag_export.pdf");
      setTimeout(() => {
        try {
          URL.revokeObjectURL(objectUrl);
        } catch {
          // ignore
        }
      }, 30_000);
    } catch (e) {
      ctx.setErr(e);
    }
  }



  function _downloadUrl(url, filename) {
    const a = document.createElement("a");
    a.href = url;
    if (filename) a.download = filename;
    a.style.display = "none";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  }

  async function exportTtsAudio() {
    try {
      // One-click export: if multi-segment, backend merges on demand; if not ready, prompt.
      if (!ctx.isTtsReady?.value) {
        throw new Error("TTS is still generating. Please wait for all segments to finish.");
      }
      const segs = Array.isArray(ctx.ttsSegments?.value) ? ctx.ttsSegments.value : [];
      if (!segs.length) throw new Error("No TTS audio to export.");

      // If enabled, export as a direct file (no asset record) via /speech/tts/merge/file.
      if (ctx.ttsExportUseFile?.value) {
        const sorted = segs.slice().sort((a, b) => Number(a.index) - Number(b.index));
        const bin = await apiSpeechTtsMergeFile(ctx.cfg.value, { segments: sorted });
        const ts = new Date().toISOString().replaceAll(":", "").replaceAll("-", "").slice(0, 15);
        const filename = `tts_${ts}.wav`;
        _downloadUrl(bin.objectUrl, filename);
        setTimeout(() => {
          try {
            URL.revokeObjectURL(bin.objectUrl);
          } catch {
            // ignore
          }
        }, 60_000);
        ctx.setOk({
          ok: true,
          store_mode: "file",
          content_type: bin.contentType || "",
          filename,
          note: "Downloaded merged audio via /speech/tts/merge/file (not stored in assets).",
        });
        return;
      }

      const merged = await apiSpeechTtsMerge(ctx.cfg.value, { segments: segs });

      const url = String(merged?.audio_url || "").trim();
      if (!url) throw new Error("Merge succeeded but no audio_url returned.");

      const ts = new Date().toISOString().replaceAll(":", "").replaceAll("-", "").slice(0, 15);
      const filename = `tts_${ts}.wav`;

      // Absolute URL (OSS signed / provider url): download directly.
      if (/^https?:\/\//i.test(url)) {
        _downloadUrl(url, filename);
        return;
      }

      // Relative URL: fetch with auth header and download as blob
      const rel = ctx.normalizePathForClient(url);
      const { objectUrl } = await getBlob(ctx.cfg.value, rel);
      _downloadUrl(objectUrl, filename);
      setTimeout(() => {
        try {
          URL.revokeObjectURL(objectUrl);
        } catch {
          // ignore
        }
      }, 60_000);
    } catch (e) {
      ctx.setErr(e);
    }
  }

  return {
    exportLastAnswerPdf,
    exportStreamAnswerPdf,
    exportTtsAudio,
  };
}
