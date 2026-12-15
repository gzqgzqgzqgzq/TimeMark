import { computed, ref } from "vue";
import { getBlob } from "../../api.js";
import { apiGetAssetUrl } from "../../apiContract";

/**
 * Image + audio preview caches. Keeps memory cleanup consistent.
 *
 * English:
 * - audioPreview: the currently selected audio (used by <audio> tag)
 * - ttsSegments: raw segments metadata (urls/asset_ids) for progressive playback + export merge
 */
export function createPreviews(ctx) {
  /** One unified preview cache for all image lists */
  const imagePreviews = ref({}); // asset_id -> { objectUrl, contentType, external, error }

  /** Audio preview cache (for TTS / voice answer) */
  const audioPreview = ref({ objectUrl: "", contentType: "", external: true, error: "" });
  let audioPrevObjectUrl = "";

  /** TTS segmented metadata (raw, NOT blob URLs) */
  const ttsSegments = ref([]); // [{index, audio_url, asset_id, mime, format, provider, model}, ...]
  const ttsDone = ref(false);

  /**
   * Segmented TTS playback controller.
   * English:
   * - ttsAutoPlay: user preference (checkbox). DOES NOT start playback by itself.
   * - ttsQueueActive: a playback session that continues to next segments automatically.
   *   It is armed only by user actions (Play all / manual Play #n).
   * - We use ONE audio element (the UI <audio> tag) as the actual player.
   *   This prevents double-audio and prevents new segments from interrupting current playback.
   */
  const ttsAutoPlay = ref(false); // preference only
  const ttsQueueActive = ref(false);
  const ttsAutoPlaying = ref(false);
  const ttsAutoNextIndex = ref(0);
  const ttsAutoCurrentIndex = ref(null);
  const ttsAutoWaiting = ref(false);
  const ttsAutoError = ref("");

  // The real audio player (bound from RightPanel's <audio> element).
  let ttsAudioEl = null;
  let ttsAudioElBound = false;

  const lastAudioUrl = computed(() => audioPreview.value?.objectUrl || "");
  const lastAudioContentType = computed(() => audioPreview.value?.contentType || "");
  const lastAudioError = computed(() => audioPreview.value?.error || "");

  const hasTtsSegments = computed(() => (ttsSegments.value || []).length > 0);
  const ttsSegmentCount = computed(() => (ttsSegments.value || []).length);
  const isTtsReady = computed(() => !!ttsDone.value);

  function clearAudioPreview() {
    const u = audioPrevObjectUrl || audioPreview.value?.objectUrl || "";
    if (u && u.startsWith("blob:")) {
      try {
        URL.revokeObjectURL(u);
      } catch {
        // ignore
      }
    }
    audioPrevObjectUrl = "";
    audioPreview.value = { objectUrl: "", contentType: "", external: true, error: "" };
  }

  function clearTtsSegments() {
    // Stop current playback session, but DO NOT reset the auto-play preference.
    stopTtsAutoPlay(false);
    ttsSegments.value = [];
    ttsDone.value = false;
  }

  function _sortedSegments() {
    return (ttsSegments.value || []).slice().sort((a, b) => Number(a?.index) - Number(b?.index));
  }

  function _findSegmentByIndex(i) {
    return (ttsSegments.value || []).find((x) => Number(x?.index) === Number(i)) || null;
  }

  function _findNextSegment() {
    const next = Number(ttsAutoNextIndex.value || 0);
    const seg = _findSegmentByIndex(next);
    if (seg) return seg;

    // If indices are not contiguous, pick the smallest index >= next.
    const sorted = _sortedSegments();
    for (const s of sorted) {
      const idx = Number(s?.index);
      if (Number.isFinite(idx) && idx >= next) return s;
    }
    return null;
  }

  async function _playSegmentNow(seg) {
    if (!seg) return;

    ttsAutoError.value = "";
    ttsAutoWaiting.value = false;
    ttsAutoCurrentIndex.value = Number(seg.index);
    ttsAutoNextIndex.value = Number(seg.index) + 1;

    // Resolve URL (signed URL / blob) and update preview.
    const resolvedUrl = await _setAudioPreviewFromSegment(seg);
    const url = String(resolvedUrl || audioPreview.value?.objectUrl || "").trim();
    if (!url) return;

    // Ensure we have an audio element to play.
    if (!ttsAudioEl) {
      // No UI audio element mounted yet. We can only preload preview.
      return;
    }

    try {
      // Stop any current playback before switching src.
      try {
        ttsAudioEl.pause();
      } catch {
        // ignore
      }

      ttsAutoPlaying.value = true;
      ttsAudioEl.src = url;
      ttsAudioEl.currentTime = 0;
      await ttsAudioEl.play();
    } catch (e) {
      // Some browsers may block play() if no user gesture has armed the session.
      ttsAutoPlaying.value = false;
      ttsAutoError.value = e?.message || String(e);
    }
  }

  async function maybeAutoPlay() {
    // Only continue if a session is active.
    if (!ttsQueueActive.value) return;
    if (ttsAutoPlaying.value) return;

    const seg = _findNextSegment();
    if (!seg) {
      ttsAutoWaiting.value = true;
      return;
    }
    await _playSegmentNow(seg);
  }

  function setTtsAutoPlayEnabled(v) {
    // User preference.
    ttsAutoPlay.value = !!v;
    if (!ttsAutoPlay.value) {
      // If user disables auto-play, stop everything.
      stopTtsAutoPlay(true);
      return;
    }

    // Enable: start/continue a queue session.
    // English: We MUST NOT interrupt a segment that is currently playing.
    if (!ttsQueueActive.value) {
      ttsQueueActive.value = true;
      // If user is already playing some segment, continue from next; otherwise start from 0.
      if (ttsAutoCurrentIndex.value !== null && Number.isFinite(Number(ttsAutoCurrentIndex.value))) {
        ttsAutoNextIndex.value = Number(ttsAutoCurrentIndex.value) + 1;
      } else if (!Number.isFinite(Number(ttsAutoNextIndex.value))) {
        ttsAutoNextIndex.value = 0;
      }
    }
    void maybeAutoPlay();
  }

  function startTtsAutoPlay(fromIndex = 0) {
    // User intent: start/arm a session.
    ttsQueueActive.value = true;
    ttsAutoNextIndex.value = Number(fromIndex) || 0;
    // Keep preference ON for clarity (Play all implies auto-continue).
    ttsAutoPlay.value = true;
    void maybeAutoPlay();
  }

  function stopTtsAutoPlay(disablePreference = false) {
    // Stop session and playback.
    ttsQueueActive.value = false;
    ttsAutoWaiting.value = false;
    ttsAutoPlaying.value = false;
    ttsAutoCurrentIndex.value = null;
    ttsAutoNextIndex.value = 0;
    ttsAutoError.value = "";
    if (disablePreference) ttsAutoPlay.value = false;

    try {
      if (ttsAudioEl) {
        ttsAudioEl.pause();
      }
    } catch {
      // ignore
    }
  }

  function _extractTtsNode(d) {
    if (!d) return null;
    const speech = d.speech || {};
    const tts = speech.tts || d.tts || d.answer_audio || d.answerAudio || null;
    return tts;
  }

  function _extractTtsSegments(d) {
    const tts = _extractTtsNode(d);
    if (!tts) return [];

    // Preferred: segmented payload
    const segs = Array.isArray(tts.segments) ? tts.segments : [];

    // Backward-compat: single audio_url / asset_id
    if (segs.length === 0) {
      const url = tts.audio_url || tts.audioUrl || tts.url || "";
      const assetId = tts.asset_id || tts.assetId || "";
      const mime = tts.content_type || tts.contentType || tts.mime || "";
      const format = tts.format || tts.ext || "";
      if (url || assetId) {
        return [{ index: 0, audio_url: url, asset_id: assetId, mime, format }];
      }
    }

    return segs;
  }

  async function _setAudioPreviewFromSegment(seg) {
    try {
      // NOTE: do NOT clear/revoke the current blob URL while it might be playing.
      // We pause before switching src in _playSegmentNow().
      clearAudioPreview();

      const url0 = String(seg?.audio_url || seg?.audioUrl || seg?.url || "").trim();
      const assetId0 = String(seg?.asset_id || seg?.assetId || "").trim();
      const mime0 = String(seg?.mime || seg?.content_type || seg?.contentType || "").trim();

      let url = url0;
      const assetId = assetId0;
      const mime = mime0;

      // If only asset_id is present, ask backend for a signed URL
      if (!url && assetId) {
        try {
          const signed = await apiGetAssetUrl(ctx.cfg.value, String(assetId), { expires_s: 3600 });
          url = String(signed?.url || "").trim();
        } catch {
          // ignore
        }
      }

      if (!url) return "";

      // Absolute URL: use directly
      if (/^https?:\/\//i.test(url)) {
        audioPreview.value = { objectUrl: url, contentType: mime || "audio/wav", external: true, error: "" };
        audioPrevObjectUrl = url;
        return url;
      }

      // Relative URL: fetch bytes with auth headers and create blob URL
      const rel = ctx.normalizePathForClient(url);
      const resp = await getBlob(ctx.cfg.value, rel);
      audioPreview.value = {
        objectUrl: resp.objectUrl,
        contentType: mime || resp.contentType || "audio/wav",
        external: false,
        error: "",
      };
      audioPrevObjectUrl = resp.objectUrl;
      return resp.objectUrl;
    } catch (e) {
      audioPreview.value = { objectUrl: "", contentType: "", external: true, error: e?.message || String(e) };
      return "";
    }
  }

  /**
   * Called for non-stream responses (POST /query/answer/voice).
   * Stores segments metadata, and preloads the FIRST segment for immediate playback.
   */
  async function preloadAudioFromResponse(d) {
    clearTtsSegments();
    const segs = _extractTtsSegments(d);
    ttsSegments.value = (segs || []).map((x, i) => ({ index: x?.index ?? i, ...x }));
    ttsDone.value = true;

    if (ttsSegments.value.length) {
      await _setAudioPreviewFromSegment(ttsSegments.value[0]);
    }

    // Do NOT auto-start just because preference is ON.
  }

  /**
   * Called during SSE stream: push a single segment as soon as it arrives.
   * Also auto-preloads the first segment for playback.
   */
  async function addTtsSegment(seg) {
    if (!seg) return;
    const idx = Number.isFinite(seg.index) ? seg.index : ttsSegments.value.length;
    ttsSegments.value.push({ index: idx, ...seg });

    // Preload the first segment immediately, so user can click play right away.
    if (ttsSegments.value.length === 1) {
      await _setAudioPreviewFromSegment(ttsSegments.value[0]);
    }

    // Only continue if a session is active AND we are waiting for the next segment.
    if (ttsQueueActive.value) {
      void maybeAutoPlay();
    }
  }

  function markTtsDone(v = true) {
    ttsDone.value = !!v;
  }

  /**
   * Called for SSE final summary event (event: tts).
   * English: In streaming mode, we already received tts_segment events.
   * So we must NOT clear segments or reset auto-play. We only mark done and
   * fill segments if the backend did not stream them.
   */
  async function finalizeTtsFromSummary(ttsSummary) {
    if (!ttsSummary) {
      ttsDone.value = true;
      return;
    }

    // If no segments were streamed, fall back to summary payload.
    if (!Array.isArray(ttsSegments.value) || ttsSegments.value.length === 0) {
      const segs = _extractTtsSegments({ speech: { tts: ttsSummary } });
      ttsSegments.value = (segs || []).map((x, i) => ({ index: x?.index ?? i, ...x }));
      if (ttsSegments.value.length) {
        await _setAudioPreviewFromSegment(ttsSegments.value[0]);
      }
    }

    ttsDone.value = true;
    // If we were waiting for the next segment, try continuing.
    if (ttsQueueActive.value) {
      void maybeAutoPlay();
    }
  }

  /**
   * Let UI pick a segment to play.
   */
  async function playTtsSegment(index) {
    const seg = (ttsSegments.value || []).find((x) => Number(x.index) === Number(index));
    if (!seg) return;

    // Manual play always uses the unified audio element.
    // If preference is ON, arm the session so it continues to subsequent segments.
    if (ttsAutoPlay.value) {
      ttsQueueActive.value = true;
      ttsAutoNextIndex.value = Number(seg.index);
      await maybeAutoPlay();
      return;
    }

    // Preference OFF: play just this one segment and do not auto-continue.
    ttsQueueActive.value = false;
    await _playSegmentNow(seg);
  }

  /**
   * Bind the UI <audio> element as the one and only player.
   * Called from RightPanel whenever the audio element is mounted/updated.
   */
  function registerTtsAudioElement(el) {
    if (el === ttsAudioEl) return;

    // Unbind old listeners
    if (ttsAudioEl && ttsAudioElBound) {
      try {
        ttsAudioEl.removeEventListener("ended", _onAudioEnded);
        ttsAudioEl.removeEventListener("play", _onAudioPlay);
        ttsAudioEl.removeEventListener("pause", _onAudioPause);
        ttsAudioEl.removeEventListener("error", _onAudioError);
      } catch {
        // ignore
      }
    }

    ttsAudioEl = el || null;
    ttsAudioElBound = false;
    if (!ttsAudioEl) return;

    try {
      ttsAudioEl.addEventListener("ended", _onAudioEnded);
      ttsAudioEl.addEventListener("play", _onAudioPlay);
      ttsAudioEl.addEventListener("pause", _onAudioPause);
      ttsAudioEl.addEventListener("error", _onAudioError);
      ttsAudioElBound = true;
    } catch {
      ttsAudioElBound = false;
    }

    // If user already started a session before the <audio> element mounted,
    // try to continue now that we have a player.
    if (ttsQueueActive.value) {
      void maybeAutoPlay();
    }
  }

  function _onAudioPlay() {
    ttsAutoPlaying.value = true;
    ttsAutoError.value = "";
  }

  function _onAudioPause() {
    // pause fires on ended too, so keep ended handler as the source of truth.
    ttsAutoPlaying.value = false;
  }

  function _onAudioError() {
    ttsAutoPlaying.value = false;
    ttsAutoError.value = "Audio playback error";
  }

  function _onAudioEnded() {
    ttsAutoPlaying.value = false;
    ttsAutoCurrentIndex.value = null;
    void maybeAutoPlay();
  }

  async function preloadImages(images) {
    // Ensure the result gallery can render images without requiring auth headers:
    // - Prefer OSS signed URLs from GET /assets/{asset_id}/url
    // - If backend returns a relative URL (non-OSS), fetch as blob with auth header and createObjectURL
    // - If images already contain absolute URL, use it directly

    // Clean up old blob URLs to avoid memory leaks
    for (const k of Object.keys(imagePreviews.value || {})) {
      const u = imagePreviews.value[k]?.objectUrl;
      if (u && u.startsWith("blob:")) URL.revokeObjectURL(u);
    }
    imagePreviews.value = {};

    const map = {};
    for (const it of images || []) {
      const aid = it?.asset_id;
      if (!aid) continue;

      try {
        // 1) If a usable absolute URL already exists, use it.
        const candidateUrl = String(it.url || "").trim();
        if (candidateUrl && /^https?:\/\//i.test(candidateUrl)) {
          map[aid] = {
            objectUrl: candidateUrl,
            contentType: it.mime || "image/jpeg",
            external: true,
            error: "",
          };
          continue;
        }

        // 2) Ask backend for OSS signed URL (or local relative fallback)
        const encoded = encodeURIComponent(aid);
const signed = await apiGetAssetUrl(ctx.cfg.value, String(aid), { expires_s: 3600 });
        const url = String(signed?.url || "").trim();
        if (url && /^https?:\/\//i.test(url)) {
          map[aid] = {
            objectUrl: url,
            contentType: it.mime || "image/jpeg",
            external: true,
            error: "",
          };
          continue;
        }

        // 3) Non-OSS: fetch bytes with auth header, then make blob URL for <img>
        const rel = ctx.normalizePathForClient(url || candidateUrl || `/assets/${encoded}`);
        const { objectUrl, contentType } = await getBlob(ctx.cfg.value, rel);

        map[aid] = {
          objectUrl,
          contentType: it.mime || contentType || "application/octet-stream",
          external: false,
          error: "",
        };
      } catch (e) {
        map[aid] = {
          objectUrl: "",
          contentType: it?.mime || "image/jpeg",
          external: true,
          error: e?.message || String(e),
        };
      }
    }

    imagePreviews.value = map;
  }

  // Lifecycle cleanup
  if (typeof ctx._registerCleanup === "function") {
    ctx._registerCleanup(() => {
      try {
        clearAudioPreview();
      } catch {
        // ignore
      }
      try {
        for (const k of Object.keys(imagePreviews.value || {})) {
          const u = imagePreviews.value[k]?.objectUrl;
          if (u && u.startsWith("blob:")) URL.revokeObjectURL(u);
        }
      } catch {
        // ignore
      }
    });
  }

  return {
    imagePreviews,

    audioPreview,
    lastAudioUrl,
    lastAudioContentType,
    lastAudioError,
    clearAudioPreview,

    // segmented TTS state
    ttsSegments,
    hasTtsSegments,
    ttsSegmentCount,
    isTtsReady,
    ttsAutoPlay,
    ttsQueueActive,
    ttsAutoPlaying,
    ttsAutoCurrentIndex,
    ttsAutoError,
    setTtsAutoPlayEnabled,
    startTtsAutoPlay,
    stopTtsAutoPlay,
    clearTtsSegments,
    addTtsSegment,
    markTtsDone,
    finalizeTtsFromSummary,
    registerTtsAudioElement,
    playTtsSegment,

    preloadImages,
    preloadAudioFromResponse,
  };
}
