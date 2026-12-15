import { apiIngestFile, apiIngestImage, apiIngestText } from "../../apiContract";
import { extractExifFromFile, stripExifLines, upsertExifLine } from "../../utils/exif";
import { getUploadSizeError } from "../../utils/uploadLimits.js";

/**
 * Ingest endpoints (text/file/image) + client-side EXIF helper.
 */
export function createIngest(ctx) {
  async function doIngestText() {
    try {
      const meta = ctx.safeParseJson(ctx.itMetaJson.value) || {};
      const res = await apiIngestText(ctx.cfg.value, {
        document_id: ctx.itDocId.value || "",
        text: ctx.itText.value,
        metadata: meta,
        allow_overwrite: !!ctx.itAllowOverwrite?.value,
      });
      ctx.setOk(res);
    } catch (e) {
      ctx.setErr(e);
    }
  }

  async function doIngestFile() {
    try {
      if (!ctx.ifFile.value) throw new Error("Please choose a file first.");
      const sizeError = getUploadSizeError(ctx.ifFile.value);
      if (sizeError) throw new Error(sizeError);
      const fd = new FormData();
      fd.append("file", ctx.ifFile.value);
      fd.append("document_id", ctx.ifDocId.value || "");
      fd.append("allow_overwrite", ctx.ifAllowOverwrite?.value ? "true" : "false");
      const res = await apiIngestFile(ctx.cfg.value, fd);
      ctx.setOk(res);
    } catch (e) {
      ctx.setErr(e);
    }
  }

  async function doIngestImage() {
    try {
      if (!ctx.iiFile.value) throw new Error("Please choose an image first.");
      const sizeError = getUploadSizeError(ctx.iiFile.value);
      if (sizeError) throw new Error(sizeError);
      const fd = new FormData();
      fd.append("file", ctx.iiFile.value);
      fd.append("asset_id", ctx.iiAssetId.value || "");
      fd.append("caption", ctx.iiCaption.value || "");
      fd.append("allow_overwrite", ctx.iiAllowOverwrite?.value ? "true" : "false");

      // New fields for backend EXIF flow
      fd.append("captured_at", ctx.iiCapturedAt.value || "");
      // Server can still re-extract EXIF as fallback; keep it true for robustness.
      fd.append("auto_exif", "true");

      const res = await apiIngestImage(ctx.cfg.value, fd);
      ctx.setOk(res);
    } catch (e) {
      ctx.setErr(e);
    }
  }

  function setIngestImageFile(file) {
    // file can be null when user clears the input.
    ctx.iiFile.value = file || null;

    // Clear previously auto-filled EXIF fields to avoid leaking old info.
    ctx.iiCapturedAt.value = "";

    // Remove old EXIF tagged lines but keep user caption lines.
    ctx.iiCaption.value = stripExifLines(ctx.iiCaption.value || "");
  }

  async function extractExifForIngestImage() {
    try {
      if (!ctx.iiFile.value) throw new Error("Please choose an image first.");

      const { capturedAtLocal, gpsLine, cameraLine } = await extractExifFromFile(ctx.iiFile.value);

      // Fill captured_at if present
      if (capturedAtLocal) {
        ctx.iiCapturedAt.value = capturedAtLocal;
      }

      // Upsert EXIF lines into caption (replace old ones, avoid duplicates)
      let cap = ctx.iiCaption.value || "";
      if (gpsLine) cap = upsertExifLine(cap, "[EXIF GPS]", gpsLine);
      if (cameraLine) cap = upsertExifLine(cap, "[EXIF CAMERA]", cameraLine);
      ctx.iiCaption.value = cap;

      ctx.setOk({
        ok: true,
        exif: {
          captured_at: capturedAtLocal || null,
          gps_line: gpsLine || null,
          camera_line: cameraLine || null,
        },
      });
    } catch (e) {
      ctx.setErr(e);
    }
  }

  return {
    doIngestText,
    doIngestFile,
    doIngestImage,
    setIngestImageFile,
    extractExifForIngestImage,
  };
}
