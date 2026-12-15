import { apiQueryAnswerStream, apiQueryAnswerVoiceStream } from "../../apiContract";
import { normalizeQueryAnswer } from "../../contract/queryNormalize";

/**
 * SSE streaming endpoints.
 */
export function createStream(ctx) {
  let aborter = null;

  function resetStreamUI() {
    ctx.streamStatus.value = [];
    ctx.streamText.value = "";
    ctx.streamReasoning.value = "";
    ctx.streamReasoningEnabled.value = false;
    ctx.streamMeta.value = null;
    ctx.streamUsage.value = null;
    ctx.streamDone.value = false;
    ctx.streamError.value = "";
  }

  async function startStream() {
    if (ctx.streaming.value) return;

    resetStreamUI();
    ctx.streaming.value = true;
    ctx.streamDone.value = false;
    ctx.rightTab.value = "stream";
    aborter = new AbortController();

    try {
      await apiQueryAnswerStream(
          ctx.cfg.value,
          {
            query: ctx.streamQuery.value,
            top_k: ctx.streamTopK.value,
            include_reasoning: !!ctx.streamIncludeReasoning?.value,
          },
          async (event, data) => {
            if (event === "status") {
              ctx.streamStatus.value.push(data);
            } else if (event === "meta") {
              // Normalize meta to ensure images always have asset_id/canonical_id/scores in a stable shape.
              const normMeta = normalizeQueryAnswer(data);
              ctx.streamMeta.value = normMeta;
              if (normMeta?.images?.length) await ctx.preloadImages(normMeta.images);
            } else if (event === "reasoning") {
              ctx.streamReasoningEnabled.value = true;
              ctx.streamReasoning.value += data?.text ?? "";
            } else if (event === "delta") {
              ctx.streamText.value += data?.text ?? "";
            } else if (event === "final") {
              // English: Backend may emit a final, citation-enforced answer to replace streamed text.
              if (data?.replace && typeof data?.answer === "string") {
                ctx.streamText.value = data.answer;
                ctx.streamStatus.value.push({ stage: "final", message: "Replaced with final answer (citations enforced)." });
              }
            } else if (event === "usage") {
              ctx.streamUsage.value = data;
            } else if (event === "error") {
              // English: v2 backend may emit an error event and close the stream WITHOUT 'done'.
              ctx.streamError.value = data?.message || JSON.stringify(data);
              ctx.streaming.value = false;
              ctx.streamDone.value = true;
              ctx.streamStatus.value.push({ stage: "error", message: "Stream error." });
            } else if (event === "done") {
              ctx.streamDone.value = true;
              ctx.streaming.value = false;

              // Treat streamed output as the latest response as well (for export/copy consistency).
              try {
                ctx.globalError.value = "";
                const meta = ctx.streamMeta.value || {};
                const merged = {
                  ...meta,
                  answer: ctx.streamText.value,
                  reasoning: ctx.streamReasoning.value || null,
                  reasoning_enabled: ctx.streamReasoningEnabled.value || null,
                };
                ctx.lastJson.value = normalizeQueryAnswer(merged);
              } catch {
                // ignore
              }
            }
          },
          aborter.signal
      );
    } catch (e) {
      // Treat AbortController cancellation as a normal stop, not an error.
      if (e && (e.name === "AbortError" || String(e?.message || "").toLowerCase().includes("aborted"))) {
        ctx.streaming.value = false;
        ctx.streamDone.value = true;
        ctx.streamStatus.value.push({ stage: "cancelled", message: "Cancelled by user." });
        return;
      }

      ctx.streamError.value = e?.message || String(e);
      ctx.streaming.value = false;
      ctx.streamDone.value = true;
    } finally {
      // English: If stream ends without a 'done' event, ensure UI is not stuck in 'streaming'.
      if (ctx.streaming.value) ctx.streaming.value = false;
      if (!ctx.streamDone.value) {
        ctx.streamDone.value = true;
        ctx.streamStatus.value.push({ stage: "eos", message: "Stream closed (no done event)." });
      }
    }
  }

  /**
   * Stream voice RAG with optional audio input + optional TTS.
   * Backend: POST /query/answer/voice/stream (multipart/form-data, SSE).
   */
  async function startVoiceStream() {
    if (ctx.streaming.value) return;

    resetStreamUI();
    ctx.clearAudioPreview();
    if (ctx.clearTtsSegments) ctx.clearTtsSegments();
    ctx.streaming.value = true;
    ctx.streamDone.value = false;
    ctx.rightTab.value = "stream";
    aborter = new AbortController();

    // Keep the latest TTS payload (if any) so we can put it into lastJson on done.
    let ttsPayload = null;

    try {
      const fd = new FormData();
      const qText = String(ctx.voiceText.value || "").trim();
      if (qText) {
        fd.append("query", qText);
      } else if (ctx.voiceFile.value) {
        fd.append("audio", ctx.voiceFile.value);
      } else {
        throw new Error("Please input voiceText OR choose a voiceFile.");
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

      // New: latest backend supports use_vlm
      if (ctx.voiceUseVlm?.value !== undefined) {
        fd.append("use_vlm", ctx.voiceUseVlm.value ? "true" : "false");
      }

      await apiQueryAnswerVoiceStream(
          ctx.cfg.value,
          fd,
          async (event, data) => {
            if (event === "status") {
              ctx.streamStatus.value.push(data);
            } else if (event === "asr" && data?.provider !== "text") {
              // Show recognized text as a status line.
              ctx.streamStatus.value.push({
                stage: "asr",
                recognized: data?.text ?? "",
                message: data?.text ? "Voice question recognized." : "ASR finished.",
              });
            } else if (event === "meta") {
              // Normalize meta to ensure images always have asset_id/canonical_id/scores in a stable shape.
              const normMeta = normalizeQueryAnswer(data);
              ctx.streamMeta.value = normMeta;
              if (normMeta?.images?.length) await ctx.preloadImages(normMeta.images);
            } else if (event === "reasoning") {
              ctx.streamReasoningEnabled.value = true;
              ctx.streamReasoning.value += data?.text ?? "";
            } else if (event === "delta") {
              ctx.streamText.value += data?.text ?? "";
            } else if (event === "final") {
              // New: latest backend may emit a final citation-enforced answer
              if (data?.replace && typeof data?.answer === "string") {
                ctx.streamText.value = data.answer;
                ctx.streamStatus.value.push({
                  stage: "final",
                  message: "Replaced with final answer (citations enforced).",
                });
              }
            } else if (event === "usage") {
              ctx.streamUsage.value = data;
            } else if (event === "tts_segment") {
              // Progressive TTS segment
              if (ctx.addTtsSegment) await ctx.addTtsSegment(data);
              ctx.streamStatus.value.push({
                stage: "tts_segment",
                index: data?.index,
                message: `TTS segment #${data?.index ?? "?"} ready`,
              });
            } else if (event === "tts") {
              ttsPayload = data;
              // Final summary for streaming TTS.
              // English: do NOT clear segments here, otherwise it interrupts playback
              // and resets the segment list.
              if (ctx.finalizeTtsFromSummary) {
                await ctx.finalizeTtsFromSummary(data);
              } else {
                // Fallback: just mark ready.
                if (ctx.markTtsDone) ctx.markTtsDone(true);
              }
            } else if (event === "done") {
              ctx.streamDone.value = true;
              ctx.streaming.value = false;

              // Persist as lastJson for consistency (export/copy, and audio in Last tab).
              try {
                ctx.globalError.value = "";
                const meta = ctx.streamMeta.value || {};
                const out = {
                  ...meta,
                  answer: ctx.streamText.value,
                  reasoning: ctx.streamReasoning.value || null,
                  reasoning_enabled: ctx.streamReasoningEnabled.value || null,
                };
                if (ttsPayload) out.speech = { ...(out.speech || {}), tts: ttsPayload };
                ctx.lastJson.value = normalizeQueryAnswer(out);
              } catch {
                // ignore
              }
            } else if (event === "error") {
              ctx.streamError.value = data?.message || JSON.stringify(data);
              ctx.streaming.value = false;
              ctx.streamDone.value = true;
              ctx.streamStatus.value.push({
                stage: "error",
                message: "Stream error.",
              });
            }
          },
          aborter.signal
      );
    } catch (e) {
      if (e && (e.name === "AbortError" || String(e?.message || "").toLowerCase().includes("aborted"))) {
        ctx.streaming.value = false;
        ctx.streamDone.value = true;
        ctx.streamStatus.value.push({ stage: "cancelled", message: "Cancelled by user." });
        return;
      }

      ctx.streamError.value = e?.message || String(e);
      ctx.streaming.value = false;
      ctx.streamDone.value = true;
    } finally {
      // Keep behavior aligned with normal stream: never leave UI stuck in streaming state
      if (ctx.streaming.value) ctx.streaming.value = false;
      if (!ctx.streamDone.value) {
        ctx.streamDone.value = true;
        ctx.streamStatus.value.push({
          stage: "eos",
          message: "Stream closed (no done event).",
        });
      }
    }
  }

  function stopStream() {
    if (aborter) {
      aborter.abort();
      aborter = null;
    }
    // Update UI state immediately.
    ctx.streaming.value = false;
    ctx.streamDone.value = true;
    ctx.streamStatus.value.push({ stage: "cancelled", message: "Cancelled by user." });
  }

  // Cleanup: stop SSE when component is unmounted.
  ctx._registerCleanup?.(() => {
    if (aborter) {
      try {
        aborter.abort();
      } catch {
        // ignore
      }
      aborter = null;
    }
  });

  return {
    aborter,
    resetStreamUI,
    startStream,
    startVoiceStream,
    stopStream,
  };
}