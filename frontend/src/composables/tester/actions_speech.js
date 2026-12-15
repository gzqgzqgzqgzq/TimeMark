// actions_speech.js
// English: Keep logic identical to the previous monolithic useTester.js; only split into modules.

export function createSpeechActions(deps) {
  const {
    cfg,
    // helpers
    setOk,
    setErr,
    postForm,
    preloadImages,
    preloadAudioFromResponse,

    // speech state
    speechAsrFile,
    speechAsrLanguage,
    speechTtsText,
    speechTtsVoice,
    speechTtsLanguageType,
    speechTtsFormat,
    speechTtsStoreMode,

    // voice RAG state
    voiceText,
    voiceFile,
    voiceTopK,
    voiceWithTts,
    voiceAsrLanguage,
    voiceTtsVoice,
    voiceTtsLanguageType,
    voiceTtsFormat,
    voiceTtsStoreMode,
  } = deps;



  async function doSpeechAsr() {
    try {
      if (!speechAsrFile.value) throw new Error("Please choose an audio file first.");
      const fd = new FormData();
      fd.append("audio", speechAsrFile.value);
      const lang = (speechAsrLanguage.value || "").trim();
      if (lang) fd.append("language", lang);

      const res = await postForm(cfg.value, "/speech/asr", fd);
      setOk(res);
    } catch (e) {
      setErr(e);
    }
  }

  async function doSpeechTts() {
    try {
      const t = (speechTtsText.value || "").trim();
      if (!t) throw new Error("Please input tts text first.");

      const fd = new FormData();
      fd.append("text", t);
      const v = (speechTtsVoice.value || "").trim();
      if (v) fd.append("voice", v);
      const lt = (speechTtsLanguageType.value || "").trim();
      if (lt) fd.append("language_type", lt);
      const fmt = (speechTtsFormat.value || "").trim();
      if (fmt) fd.append("fmt", fmt);
      const mode = (speechTtsStoreMode.value || "").trim();
      if (mode) fd.append("store_mode", mode);

      const res = await postForm(cfg.value, "/speech/tts", fd);
      setOk(res);
      await preloadAudioFromResponse(res);
    } catch (e) {
      setErr(e);
    }
  }

  async function doQueryAnswerVoice() {
    try {
      const qText = (voiceText.value || "").trim();
      if (!qText && !voiceFile.value) throw new Error("Please provide either text or an audio file.");

      const fd = new FormData();
      if (qText) {
        fd.append("query", qText);
      } else {
        fd.append("audio", voiceFile.value);
      }
      fd.append("top_k", String(Number(voiceTopK.value || 5)));
      fd.append("with_tts", voiceWithTts.value ? "true" : "false");
      const lang = (voiceAsrLanguage.value || "").trim();
      if (lang) fd.append("language", lang);
      const tv = (voiceTtsVoice.value || "").trim();
      if (tv) fd.append("tts_voice", tv);
      const tlt = (voiceTtsLanguageType.value || "").trim();
      if (tlt) fd.append("tts_language_type", tlt);

      const fmt = (voiceTtsFormat.value || "").trim();
      if (fmt) fd.append("tts_format", fmt);
      const mode = (voiceTtsStoreMode.value || "").trim();
      if (mode) fd.append("tts_store_mode", mode);

      const res = await postForm(cfg.value, "/query/answer/voice", fd);
      if (res?.images?.length) await preloadImages(res.images);
      setOk(res);
      await preloadAudioFromResponse(res);
    } catch (e) {
      setErr(e);
    }
  }

  return {
    doSpeechAsr,
    doSpeechTts,
    doQueryAnswerVoice,
  };
}
