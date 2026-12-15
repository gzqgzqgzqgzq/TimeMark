<template>
<aside class="right">
        <div class="sticky">
          <div class="tabs">
            <button class="tab" :class="{ active: rightTab === 'last' }" @click="goTab('last')">Last</button>
            <button class="tab" :class="{ active: rightTab === 'stream' }" @click="goTab('stream')">Stream</button>
            <button class="tab" :class="{ active: rightTab === 'asset' }" @click="goTab('asset')">Asset</button>

            <div class="tabsRight">
              <button class="tabSmall" @click="clearLast" :disabled="!hasLastJson && !globalError">Clear</button>
              <button class="tabSmall" :disabled="rightTab === 'stream' ? !streamText : !lastAnswer" @click="rightTab === 'stream' ? exportStreamAnswerPdf() : exportLastAnswerPdf()">Export PDF</button>
              <button
                  class="tabSmall"
                  @click="copyText(rightTab === 'last' ? lastJsonPretty : streamMetaPretty)"
                  :disabled="rightTab === 'asset'"
              >
                Copy JSON
              </button>
            </div>
          </div>

          <!-- LAST TAB -->
          <div v-if="rightTab === 'last'">
            <h2 class="panelTitle">Last Response</h2>

            <div v-if="globalError" class="error">{{ globalError }}</div>

            <template v-else>
              <div v-if="lastReasoningEnabled && lastReasoning" class="block">
                <h3 class="blockTitle">Reasoning</h3>
                <pre class="pre preWrap">{{ lastReasoning }}</pre>
              </div>

              <!-- Answer block (best-effort) -->
              <div v-if="lastAnswer" class="block">
                <h3 class="blockTitle">Answer</h3>
                <pre class="pre preWrap">{{ lastAnswer }}</pre>
              </div>

              <!-- Audio (TTS / voice answer) -->
      <div
        v-if="hasTtsSegments || lastAudioUrl || lastAudioError"
        class="mb-2 rounded-2xl border border-slate-200 bg-white p-3"
      >
        <div class="flex items-center justify-between">
          <div>
            <div class="text-sm font-semibold text-slate-900">Audio</div>
            <div v-if="hasTtsSegments" class="mt-0.5 text-xs text-slate-500">
              Segments: {{ ttsSegmentCount }}
              <span v-if="!isTtsReady" class="text-amber-700"> (generating...)</span>
            </div>
          </div>
          <div class="flex items-center gap-2">
            <label class="flex items-center gap-1 text-xs text-slate-600">
              <input
                type="checkbox"
                class="h-3.5 w-3.5"
                :checked="ttsAutoPlay"
                @change="setTtsAutoPlayEnabled($event.target.checked)"
              />
              Auto-play
            </label>
            <button
              class="rounded-lg border border-slate-200 px-2 py-1 text-xs hover:bg-slate-50 disabled:opacity-50"
              :disabled="!hasTtsSegments"
              @click="startTtsAutoPlay(0)"
              title="Auto-play all segments from #0"
            >
              Play all
            </button>
            <button
              class="rounded-lg border border-slate-200 px-2 py-1 text-xs hover:bg-slate-50 disabled:opacity-50"
              :disabled="!ttsAutoPlay && !ttsAutoPlaying"
              @click="stopTtsAutoPlay"
              title="Stop auto-play"
            >
              Stop
            </button>
            <button
              class="rounded-lg border border-slate-200 px-2 py-1 text-xs hover:bg-slate-50 disabled:opacity-50"
              :disabled="!hasTtsSegments"
              @click="exportTtsAudio"
              title="One-click export (auto-merge segments)"
            >
              Export audio
            </button>
            <label class="flex items-center gap-2 text-xs text-slate-500">
              <input type="checkbox" v-model="ttsExportUseFile" />
              temp export (no asset)
            </label>
            <button
              class="rounded-lg border border-slate-200 px-2 py-1 text-xs hover:bg-slate-50"
              @click="() => { clearAudioPreview(); clearTtsSegments(); }"
            >
              Clear
            </button>
          </div>
        </div>

        <div v-if="lastAudioUrl" class="mt-2">
        <audio ref="ttsAudioEl" :src="lastAudioUrl" controls class="w-full" />
          <div v-if="lastAudioContentType" class="mt-1 text-xs text-slate-500">
            {{ lastAudioContentType }}
          </div>
        </div>

        <div v-if="lastAudioError" class="mt-2 rounded-xl bg-rose-50 p-2 text-xs text-rose-700">
          {{ lastAudioError }}
        </div>

        <div v-if="ttsAutoPlaying" class="mt-2 text-xs text-slate-500">
          Auto-playing: #{{ ttsAutoCurrentIndex }}
        </div>
        <div v-if="ttsAutoError" class="mt-2 rounded-xl bg-amber-50 p-2 text-xs text-amber-800">
          {{ ttsAutoError }}
        </div>

        <div v-if="hasTtsSegments" class="mt-3">
          <div class="text-xs font-semibold text-slate-700">Segments</div>
          <div class="mt-2 flex flex-wrap gap-2">
            <button
              v-for="seg in ttsSegments"
              :key="seg.index"
              class="rounded-lg border border-slate-200 px-2 py-1 text-xs hover:bg-slate-50"
              @click="playTtsSegment(seg.index)"
            >
              Play #{{ seg.index }}
            </button>
          </div>
          <div v-if="!isTtsReady" class="mt-2 text-xs text-amber-700">
            TTS is still generating. Export will be available when all segments finish.
          </div>
        </div>
      </div>

      <!-- Text blocks -->
              <div v-if="lastTextChunks.length" class="block">
                <h3 class="blockTitle">Text Results</h3>
                <div class="list">
                  <div v-for="(c, idx) in lastTextChunks" :key="c.chunk_id || idx" class="listItem">
                    <div class="metaLine">
                      <span class="mono">chunk_id:</span> {{ c.chunk_id ?? "(n/a)" }}
                      <span class="sep">|</span>
                      <span class="mono">score:</span> {{ c.score ?? "(n/a)" }}
                      <span class="sep">|</span>
                      <span class="mono">document_id:</span> {{ c.document_id ?? "(n/a)" }}
                    </div>
                    <pre v-if="c.text || c.content || c.snippet" class="snippet">{{ c.text || c.content || c.snippet }}</pre>
                  </div>
                </div>
              </div>

              <!-- Image blocks -->
              <div v-if="lastImages.length" class="block">
                <h3 class="blockTitle">Image Results</h3>
                <div class="imgGrid">
                  <div v-for="it in lastImages" :key="it.asset_id" class="imgCard">
                    <div class="metaLine">
                      <span class="mono">{{ it.asset_id }}</span>
                      <span class="sep">|</span>
                      <span class="mono">score:</span> {{ fmtNum(it.score) }}
                      <template v-if="it.vec_score_norm !== undefined">
                        <span class="sep">|</span>
                        <span class="mono">vec:</span> {{ fmtNum(it.vec_score_norm) }}
                      </template>
                      <template v-if="it.caption_score !== undefined">
                        <span class="sep">|</span>
                        <span class="mono">cap:</span> {{ fmtNum(it.caption_score) }}
                      </template>
                      <template v-if="it.caption_vec_score_norm !== undefined">
                        <span class="sep">|</span>
                        <span class="mono">capVec:</span> {{ fmtNum(it.caption_vec_score_norm) }}
                      </template>
                      <template v-if="it.face_score !== undefined">
                        <span class="sep">|</span>
                        <span class="mono">face:</span> {{ fmtNum(it.face_score) }}
                      </template>
                    </div>
                    <div v-if="it.caption" class="metaLine">{{ it.caption }}</div>
                    <div v-else-if="it.captured_at" class="metaLine">
                      <span class="mono">captured_at:</span> {{ it.captured_at }}
                    </div>

                    <img v-if="imagePreviews[it.asset_id]?.objectUrl" :src="imagePreviews[it.asset_id].objectUrl" class="img" />
                    <div v-else class="imgError">
                      {{ imagePreviews[it.asset_id]?.error || "No preview" }}
                    </div>
                  </div>
                </div>
              </div>

              <!-- Raw JSON -->
              <details class="raw" :open="!lastAnswer && !lastTextChunks.length && !lastImages.length">
                <summary>Raw JSON</summary>
                <pre class="pre">{{ lastJsonPretty }}</pre>
              </details>
            </template>
          </div>

          <!-- STREAM TAB -->
          <div v-else-if="rightTab === 'stream'">
            <h2 class="panelTitle">Stream Output</h2>

            <div v-if="streamError" class="error">{{ streamError }}</div>

            <div v-if="streamReasoningEnabled && streamReasoning" class="block">
              <h3 class="blockTitle">Reasoning (streamed)</h3>
              <pre class="pre preWrap">{{ streamReasoning }}</pre>
            </div>

            <div class="block">
              <h3 class="blockTitle">Answer (streamed)</h3>
              <pre class="pre preWrap">{{ streamText }}</pre>
            </div>

            <div v-if="streamTextChunks.length" class="block">
              <h3 class="blockTitle">Evidence Chunks</h3>
              <div class="list">
                <div v-for="(c, idx) in streamTextChunks" :key="c.chunk_id || idx" class="listItem">
                  <div class="metaLine">
                    <span class="mono">chunk_id:</span> {{ c.chunk_id ?? "(n/a)" }}
                    <span class="sep">|</span>
                    <span class="mono">score:</span> {{ c.score ?? "(n/a)" }}
                    <span class="sep">|</span>
                    <span class="mono">document_id:</span> {{ c.document_id ?? "(n/a)" }}
                  </div>
                </div>
              </div>
            </div>


      <!-- Stream Audio (TTS) -->
      <div v-if="hasTtsSegments || lastAudioUrl || lastAudioError" class="block">
        <div class="flex items-center justify-between">
          <h3 class="blockTitle">Audio</h3>
          <div class="flex items-center gap-2">
            <label class="flex items-center gap-1 text-xs text-slate-600">
              <input
                type="checkbox"
                class="h-3.5 w-3.5"
                :checked="ttsAutoPlay"
                @change="setTtsAutoPlayEnabled($event.target.checked)"
              />
              Auto-play
            </label>
            <button
              class="rounded-lg border border-slate-200 px-2 py-1 text-xs hover:bg-slate-50 disabled:opacity-50"
              :disabled="!hasTtsSegments"
              @click="startTtsAutoPlay(0)"
              title="Auto-play all segments from #0"
            >
              Play all
            </button>
            <button
              class="rounded-lg border border-slate-200 px-2 py-1 text-xs hover:bg-slate-50 disabled:opacity-50"
              :disabled="!ttsAutoPlay && !ttsAutoPlaying"
              @click="stopTtsAutoPlay"
              title="Stop auto-play"
            >
              Stop
            </button>
            <button
              class="rounded-lg border border-slate-200 px-2 py-1 text-xs hover:bg-slate-50 disabled:opacity-50"
              :disabled="!hasTtsSegments"
              @click="exportTtsAudio"
              title="One-click export (auto-merge segments)"
            >
              Export audio
            </button>
            <label class="flex items-center gap-2 text-xs text-slate-500">
              <input type="checkbox" v-model="ttsExportUseFile" />
              temp export (no asset)
            </label>
            <button
              class="rounded-lg border border-slate-200 px-2 py-1 text-xs hover:bg-slate-50"
              @click="() => { clearAudioPreview(); clearTtsSegments(); }"
            >
              Clear
            </button>
          </div>
        </div>

        <div v-if="hasTtsSegments" class="blockSub">
          Segments: {{ ttsSegmentCount }}
          <span v-if="!isTtsReady" class="text-amber-700"> (generating...)</span>
        </div>

        <div v-if="lastAudioUrl" class="mt-2">
        <audio ref="ttsAudioEl" :src="lastAudioUrl" controls class="w-full" />
          <div v-if="lastAudioContentType" class="mt-1 text-xs text-slate-500">
            {{ lastAudioContentType }}
          </div>
        </div>

        <div v-if="lastAudioError" class="mt-2 rounded-xl bg-rose-50 p-2 text-xs text-rose-700">
          {{ lastAudioError }}
        </div>

        <div v-if="ttsAutoPlaying" class="mt-2 text-xs text-slate-500">
          Auto-playing: #{{ ttsAutoCurrentIndex }}
        </div>
        <div v-if="ttsAutoError" class="mt-2 rounded-xl bg-amber-50 p-2 text-xs text-amber-800">
          {{ ttsAutoError }}
        </div>

        <div v-if="hasTtsSegments" class="mt-3">
          <div class="mt-2 flex flex-wrap gap-2">
            <button
              v-for="seg in ttsSegments"
              :key="seg.index"
              class="rounded-lg border border-slate-200 px-2 py-1 text-xs hover:bg-slate-50"
              @click="playTtsSegment(seg.index)"
            >
              Play #{{ seg.index }}
            </button>
          </div>
          <div v-if="!isTtsReady" class="mt-2 text-xs text-amber-700">
            TTS is still generating. Export will be available when all segments finish.
          </div>
        </div>
      </div>

      <div v-if="streamImages.length" class="block">
              <h3 class="blockTitle">Evidence Images</h3>
              <div class="imgGrid">
                <div v-for="it in streamImages" :key="it.asset_id" class="imgCard">
                  <div class="metaLine">
                    <span class="mono">{{ it.asset_id }}</span>
                    <span class="sep">|</span>
                    <span class="mono">score:</span> {{ fmtNum(it.score) }}
                    <template v-if="it.vec_score_norm !== undefined">
                      <span class="sep">|</span>
                      <span class="mono">vec:</span> {{ fmtNum(it.vec_score_norm) }}
                    </template>
                    <template v-if="it.caption_score !== undefined">
                      <span class="sep">|</span>
                      <span class="mono">cap:</span> {{ fmtNum(it.caption_score) }}
                    </template>
                    <template v-if="it.caption_vec_score_norm !== undefined">
                      <span class="sep">|</span>
                      <span class="mono">capVec:</span> {{ fmtNum(it.caption_vec_score_norm) }}
                    </template>
                    <template v-if="it.face_score !== undefined">
                      <span class="sep">|</span>
                      <span class="mono">face:</span> {{ fmtNum(it.face_score) }}
                    </template>
                  </div>
                  <div v-if="it.caption" class="metaLine">{{ it.caption }}</div>
                  <div v-else-if="it.captured_at" class="metaLine">
                    <span class="mono">captured_at:</span> {{ it.captured_at }}
                  </div>
                  <img v-if="imagePreviews[it.asset_id]?.objectUrl" :src="imagePreviews[it.asset_id].objectUrl" class="img" />
                  <div v-else class="imgError">
                    {{ imagePreviews[it.asset_id]?.error || "No preview" }}
                  </div>
                </div>
              </div>
            </div>

            <details class="raw" open>
              <summary>Status</summary>
              <pre class="pre">{{ streamStatusPretty }}</pre>
            </details>

            <details class="raw">
              <summary>Meta (Raw JSON)</summary>
              <pre class="pre">{{ streamMetaPretty }}</pre>
            </details>

            <details class="raw">
              <summary>Usage</summary>
              <pre class="pre">{{ streamUsagePretty }}</pre>
            </details>
          </div>

          <!-- ASSET TAB -->
          <div v-else>
            <h2 class="panelTitle">Asset Preview</h2>

            <div v-if="!assetPreviewUrl" class="hint" style="margin-top: 8px;">
              Use GET /assets/{asset_id} on the left to preview here.
            </div>

            <div v-else class="block">
              <div class="metaLine">
                <span class="mono">mime:</span> {{ assetMime }}
              </div>

              <img v-if="assetIsImage" :src="assetPreviewUrl" class="assetImg" />

              <audio v-else-if="(assetMime || '').startsWith('audio/')" controls :src="assetPreviewUrl" style="width: 100%; margin-top: 10px;"></audio>

              <div v-else style="margin-top: 10px;">
                <a :href="assetPreviewUrl" download>Download blob</a>
              </div>
            </div>
          </div>
        </div>
      </aside>
</template>
<script setup>
import { inject, onBeforeUnmount, ref, watch } from "vue";
import { useRouter } from "vue-router";

const tester = inject("tester");
if (!tester) throw new Error("tester context missing");

const router = useRouter();

// English: Use router navigation for tab clicks so refresh/back works.
function goTab(tab) {
  const t = String(tab || "last");
  const path = t === "stream" ? "/stream" : t === "asset" ? "/asset" : "/last";
  router.push(path);
}

function fmtNum(x) {
  if (x === null || x === undefined || x === "") return "(n/a)";
  const n = Number(x);
  if (Number.isNaN(n)) return String(x);
  return n.toFixed(4);
}


const {
    apiPrefix, apiKeyHeader, apiKey, cfg, rightTab, globalError, lastJson, lastJsonPretty, hasLastJson, lastTextChunks,
    lastImages, lastAnswer, lastReasoning, lastReasoningEnabled, imagePreviews, lastAudioUrl, lastAudioContentType, lastAudioError, itDocId, itText, itMetaJson, ifDocId, ifFile, iiFile, iiAssetId,
    iiDocId, iiCaption, assetId, assetPreviewUrl, assetMime, assetIsImage, qdQuery, qdTopK, qiQuery, qiTopK,
    qsQuery, qsTopKText, qsTopKImages, qaQuery, qaTopK, streamQuery, streamTopK, streamStatus, streamText, streamReasoning, streamReasoningEnabled, streamMeta,
    streamUsage, streamDone, streamError, streaming, streamMetaPretty, streamStatusPretty, streamUsagePretty, streamTextChunks, streamImages, adminBusy,
    delDocId, delDocDeleteAssets, delAssetId, assetPrevObjectUrl, aborter, setOk, setErr, safeParseJson, confirmTrailingSlashRemoved, normalizePathForClient,
		    preloadImages, copyText, exportLastAnswerPdf, exportStreamAnswerPdf, exportTtsAudio, ttsExportUseFile, clearAudioPreview,
    hasTtsSegments, ttsSegments, ttsSegmentCount, isTtsReady,
    ttsAutoPlay, ttsAutoPlaying, ttsAutoCurrentIndex, ttsAutoError, setTtsAutoPlayEnabled, startTtsAutoPlay, stopTtsAutoPlay,
    clearTtsSegments, playTtsSegment, registerTtsAudioElement,
    clearLast, buildUrl, authHeaders, requestNoBody, doIngestText, doIngestFile, doIngestImage, doGetAssetPreview,
    doQueryDocs, doQueryImages, doQuerySearch, doQueryAnswer, resetStreamUI, startStream, stopStream, doAdminRebuildContent, doAdminRebuildImages, doDeleteDocument,
    revokePreviewForAsset, doDeleteAsset, fillDeleteAssetFromPreview, healthPath, pingPath, debugSettingsPath, doGetHealth, doGetPing, doGetDebugSettings, assetUrlAssetId,
    assetUrlExpiresS, doGetAssetUrl, immRunProject, immRunDataset, doImmRunClustering, immSyncProject, immSyncDataset, immSyncClusterId, immSyncMaxClusters, immSyncMaxResultsPerQuery,
    doImmSyncFaces, peopleLabelFilter, peopleLimit, doListPeople, peoplePatchClusterId, peoplePatchLabel, doPatchPersonLabel, peopleAssetsClusterId, peopleAssetsLimit, doListPersonAssets,
    requestJson
} = tester;

// Bind the real <audio> element so manual + auto play share one player.
// English: When the panel swaps tabs, the <audio> node is re-created; we re-register it.
const ttsAudioEl = ref(null);
watch(
  ttsAudioEl,
  (el) => {
    if (typeof registerTtsAudioElement === "function") {
      registerTtsAudioElement(el);
    }
  },
  { immediate: true }
);
onBeforeUnmount(() => {
  if (typeof registerTtsAudioElement === "function") {
    registerTtsAudioElement(null);
  }
});
</script>
