import { apiSpeechAsr, apiSpeechTts, apiSpeechTtsFile, apiQueryAnswerVoice } from "../../apiContract";

/**
 * Speech endpoints (ASR/TTS) and voice answer endpoint.
 */
export function createSpeech(ctx) {
  async function doSpeechAsr() {
    try {
      if (!ctx.speechAsrFile.value) throw new Error("Please choose an audio file first.");
      const fd = new FormData();
      fd.append("audio", ctx.speechAsrFile.value);
      const lang = (ctx.speechAsrLanguage.value || "").trim();
      if (lang) fd.append("language", lang);

      const res = await apiSpeechAsr(ctx.cfg.value, fd);
      ctx.setOk(res);
    } catch (e) {
      ctx.setErr(e);
    }
  }

  async function doSpeechTts() {
    try {
      ctx.clearAudioPreview();
      if (ctx.clearTtsSegments) ctx.clearTtsSegments();
      const t = (ctx.speechTtsText.value || "").trim();
      if (!t) throw new Error("Please input tts text first.");

      const v = (ctx.speechTtsVoice.value || "").trim() || null;
      const lt = (ctx.speechTtsLanguageType.value || "").trim() || null;
      const fmt = (ctx.speechTtsFormat.value || "").trim() || null;
      const mode = (ctx.speechTtsStoreMode.value || "").trim() || null;

      if (mode === "file") {
        const bin = await apiSpeechTtsFile(ctx.cfg.value, {
          text: t,
          voice: v,
          language_type: lt,
          fmt,
        });

        // For binary response, we show a compact JSON summary and set the audio preview directly.
        ctx.setOk({
          ok: true,
          store_mode: "file",
          content_type: bin.contentType || "",
          filename: bin.filename || "",
          note: "Binary audio returned from /speech/tts/file (not stored in assets).",
        });
        ctx.audioPreview.value = {
          objectUrl: bin.objectUrl,
          contentType: bin.contentType || "audio/wav",
          external: false,
          error: "",
        };
        return;
      }

      const res = await apiSpeechTts(ctx.cfg.value, {
        text: t,
        voice: v,
        language_type: lt,
        fmt,
        store_mode: mode,
      });
      ctx.setOk(res);

      // English: /speech/tts returns a single TTS payload at top-level.
      // Our unified audio preview expects a {tts:{...}} or {speech:{tts:{...}}} shape.
      // Wrap it so the right panel can immediately show a player.
      await ctx.preloadAudioFromResponse({ tts: res });

    } catch (e) {
      ctx.setErr(e);
    }
  }

  async function doQueryAnswerVoice() {
    try {
      ctx.clearAudioPreview();
      if (ctx.clearTtsSegments) ctx.clearTtsSegments();
      const qText = (ctx.voiceText.value || "").trim();
      if (!qText && !ctx.voiceFile.value) throw new Error("Please provide either text or an audio file.");

      const fd = new FormData();
      if (qText) {
        fd.append("query", qText);
      } else {
        fd.append("audio", ctx.voiceFile.value);
      }
      fd.append("top_k", String(Number(ctx.voiceTopK.value || 5)));
      fd.append("include_reasoning", ctx.voiceIncludeReasoning.value ? "true" : "false");
      fd.append("with_tts", ctx.voiceWithTts.value ? "true" : "false");

      const lang = (ctx.voiceAsrLanguage.value || "").trim();
      if (lang) fd.append("language", lang);

      const tv = (ctx.voiceTtsVoice.value || "").trim();
      if (tv) fd.append("tts_voice", tv);

      const tlt = (ctx.voiceTtsLanguageType.value || "").trim();
      if (tlt) fd.append("tts_language_type", tlt);

      const fmt = (ctx.voiceTtsFormat.value || "").trim();
      if (fmt) fd.append("tts_format", fmt);

      const mode = (ctx.voiceTtsStoreMode.value || "").trim();
      if (mode) fd.append("tts_store_mode", mode);

      const res = await apiQueryAnswerVoice(ctx.cfg.value, fd);
      if (res?.images?.length) await ctx.preloadImages(res.images);
      ctx.setOk(res);
      await ctx.preloadAudioFromResponse(res);
    } catch (e) {
      ctx.setErr(e);
    }
  }

  return {
    doSpeechAsr,
    doSpeechTts,
    doQueryAnswerVoice,
  };
}
