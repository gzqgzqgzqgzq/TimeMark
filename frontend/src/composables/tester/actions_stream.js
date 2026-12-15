// actions_stream.js
// English: Keep logic identical to the previous monolithic useTester.js; only split into modules.

export function createStreamActions(deps) {
  const {
    cfg,
    // helpers
    setOk,
    setErr,
    preloadImages,
    preloadAudioFromResponse,
    streamSSE,
    streamSSEForm,

    // ui state
    rightTab,
    lastJson,

    // stream state
    streamQuery,
    streamTopK,
    streaming,
    streamStatus,
    streamText,
    streamMeta,
    streamUsage,
    streamDone,
    streamError,

    // voice inputs (for /query/answer/voice/stream)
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

  // English: local abort controller, same behavior as previous file-scoped variable
  let aborter = null;



  function resetStreamUI() {
    streamStatus.value = [];
    streamText.value = "";
    streamMeta.value = null;
    streamUsage.value = null;
    streamDone.value = false;
    streamError.value = "";
  }

  async function startStream() {
    if (streaming.value) return;

    resetStreamUI();
    streaming.value = true;
    streamDone.value = false;
    rightTab.value = "stream";
    aborter = new AbortController();

    try {
      await streamSSE(
          cfg.value,
          "/query/answer/stream",
          { query: streamQuery.value, top_k: streamTopK.value },
          async (event, data) => {
            if (event === "status") {
              streamStatus.value.push(data);
            } else if (event === "meta") {
              streamMeta.value = data;
              if (data?.images?.length) await preloadImages(data.images);
            } else if (event === "delta") {
              streamText.value += data?.text ?? "";
            } else if (event === "final") {
              // English: Backend may emit a final, citation-enforced answer to replace streamed text.
              if (data?.replace && typeof data?.answer === "string") {
                streamText.value = data.answer;
                streamStatus.value.push({ stage: "final", message: "Replaced with final answer (citations enforced)." });
              }
            } else if (event === "usage") {
              streamUsage.value = data;
            } else if (event === "error") {
              streamError.value = data?.message || JSON.stringify(data);
              streaming.value = false;
            } else if (event === "done") {
              streamDone.value = true;
              streaming.value = false;

              // English: Treat streamed output as the latest response as well (for export/copy consistency).
              try {
                globalError.value = "";
                const meta = streamMeta.value || {};
                lastJson.value = { ...meta, answer: streamText.value };
              } catch {
                // ignore
              }
            }
          },
          aborter.signal
      );
    } catch (e) {
      // English: Treat AbortController cancellation as a normal stop, not an error.
      if (e && (e.name === "AbortError" || String(e?.message || "").toLowerCase().includes("aborted"))) {
        streaming.value = false;
        streamDone.value = true;
        streamStatus.value.push({ stage: "cancelled", message: "Cancelled by user." });
        return;
      }

      streamError.value = e?.message || String(e);
      streaming.value = false;
    }
  }

  /**
   * Stream voice RAG with optional audio input + optional TTS.
   * Backend: POST /query/answer/voice/stream (multipart/form-data, SSE).
   */
  async function startVoiceStream() {
    if (streaming.value) return;

    resetStreamUI();
    clearAudioPreview();
    streaming.value = true;
    streamDone.value = false;
    rightTab.value = "stream";
    aborter = new AbortController();

    // English: Keep the latest TTS payload (if any) so we can put it into lastJson on done.
    let ttsPayload = null;

    try {
      const fd = new FormData();
      const qText = String(voiceText.value || "").trim();
      if (qText) {
        fd.append("query", qText);
      } else if (voiceFile.value) {
        fd.append("audio", voiceFile.value);
      } else {
        throw new Error("Please input voiceText OR choose a voiceFile.");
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

      await streamSSEForm(
          cfg.value,
          "/query/answer/voice/stream",
          fd,
          async (event, data) => {
            if (event === "status") {
              streamStatus.value.push(data);
            } else if (event === "asr") {
              // English: Show recognized text as a status line.
              streamStatus.value.push({ stage: "asr", recognized: data?.text ?? "" });
            } else if (event === "meta") {
              streamMeta.value = data;
              if (data?.images?.length) await preloadImages(data.images);
            } else if (event === "delta") {
              streamText.value += data?.text ?? "";
            } else if (event === "final") {
              // English: Backend may emit a final, citation-enforced answer to replace streamed text.
              if (data?.replace && typeof data?.answer === "string") {
                streamText.value = data.answer;
                streamStatus.value.push({ stage: "final", message: "Replaced with final answer (citations enforced)." });
              }
            } else if (event === "usage") {
              streamUsage.value = data;
            } else if (event === "tts") {
              ttsPayload = data;
              // English: Reuse existing audio preload logic (expects nested speech.tts).
              await preloadAudioFromResponse({ speech: { tts: data } });
            } else if (event === "done") {
              streamDone.value = true;
              streaming.value = false;

              // English: Persist as lastJson for consistency (export/copy, and audio in Last tab).
              try {
                globalError.value = "";
                const meta = streamMeta.value || {};
                const out = { ...meta, answer: streamText.value };
                if (ttsPayload) out.speech = { ...(out.speech || {}), tts: ttsPayload };
                lastJson.value = out;
              } catch {
                // ignore
              }
            } else if (event === "error") {
              streamError.value = data?.message || JSON.stringify(data);
              streaming.value = false;
            }
          },
          aborter.signal
      );
    } catch (e) {
      if (e && (e.name === "AbortError" || String(e?.message || "").toLowerCase().includes("aborted"))) {
        streaming.value = false;
        streamDone.value = true;
        streamStatus.value.push({ stage: "cancelled", message: "Cancelled by user." });
        return;
      }

      streamError.value = e?.message || String(e);
      streaming.value = false;
    }
  }

  function stopStream() {
    if (aborter) {
      aborter.abort();
      aborter = null;
    }
    // English: Update UI state immediately.
    streaming.value = false;
    streamDone.value = true;
    streamStatus.value.push({ stage: "cancelled", message: "Cancelled by user." });
  }




  return {
    resetStreamUI,
    startStream,
    startVoiceStream,
    stopStream,
  };
}
