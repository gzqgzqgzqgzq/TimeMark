<template>
  <aside class="right">
    <div class="sticky">
      <div class="tabs">
        <button class="tab" :class="{ active: tester.rightTab === 'last' }" @click="tester.rightTab = 'last'">
          Last Result
        </button>
        <button class="tab" :class="{ active: tester.rightTab === 'stream' }" @click="tester.rightTab = 'stream'">
          SSE Stream
        </button>
        <button class="tab" :class="{ active: tester.rightTab === 'asset' }" @click="tester.rightTab = 'asset'">
          Asset Preview
        </button>

        <div class="tabsRight">
          <button class="tabSmall" @click="tester.copyText(tester.lastJsonPretty)">
            Copy JSON
          </button>
          <button class="tabSmall" :disabled="!tester.lastAnswer" @click="tester.exportLastAnswerPdf()">
            Export PDF
          </button>
          <button class="tabSmall" @click="tester.clearLast">
            Clear
          </button>
        </div>
      </div>

      <div v-if="tester.globalError" class="error">
        {{ tester.globalError }}
      </div>

      <!-- Last Result -->
      <div v-show="tester.rightTab === 'last'">
        <h3 class="panelTitle">Last API Response</h3>

        <div v-if="tester.lastAnswer" class="block">
          <div class="blockTitle">Answer</div>
          <pre class="pre preWrap">{{ tester.lastAnswer }}</pre>
        </div>

        <div v-if="tester.lastTextChunks?.length" class="block">
          <div class="blockTitle">Text Chunks</div>
          <div class="list">
            <div v-for="c in tester.lastTextChunks" :key="c.chunk_id" class="listItem">
              <div class="metaLine">
                <span class="mono">{{ c.chunk_id }}</span>
                <span class="sep">·</span>
                score={{ Number(c.score).toFixed(4) }}
                <span class="sep">·</span>
                doc={{ c.document_id }}
              </div>
              <div v-if="c.text" class="snippet">{{ c.text }}</div>
            </div>
          </div>
        </div>

        <div v-if="tester.lastPeople?.length" class="block">
          <div class="blockTitle">People (Clusters)</div>
          <div class="list">
            <div v-for="p in tester.lastPeople" :key="p.cluster_id" class="listItem">
              <div class="metaLine">
                <span class="mono">{{ p.cluster_id }}</span>
                <span class="sep">·</span>
                label={{ p.label || '(none)' }}
                <span class="sep">·</span>
                faces={{ p.face_count }}
                <span class="sep">·</span>
                images={{ p.image_count }}
              </div>
              <div class="metaLine">
                project={{ p.project_name || '-' }} <span class="sep">·</span> dataset={{ p.dataset_name || '-' }}
              </div>
              <img v-if="p.cover_url" class="img" :src="p.cover_url" alt="cover" />
            </div>
          </div>
        </div>

        <div v-if="tester.lastImages?.length" class="block">
          <div class="blockTitle">Images</div>
          <div class="imgGrid">
            <div v-for="it in tester.lastImages" :key="it.asset_id || it.id" class="imgCard">
              <div class="metaLine">
                <span class="mono">{{ it.asset_id || it.id }}</span>
                <span class="sep">·</span>
                score={{ it.score !== undefined ? Number(it.score).toFixed(4) : 'n/a' }}
              </div>
              <div class="metaLine">{{ it.caption || it.path || '' }}</div>

              <template v-if="tester.imagePreviews[it.asset_id || it.id]">
                <img
                  v-if="tester.imagePreviews[it.asset_id || it.id].objectUrl && !tester.imagePreviews[it.asset_id || it.id].error"
                  class="img"
                  :src="tester.imagePreviews[it.asset_id || it.id].objectUrl"
                  alt="result"
                />
                <div v-if="tester.imagePreviews[it.asset_id || it.id].error" class="imgError">
                  {{ tester.imagePreviews[it.asset_id || it.id].error }}
                </div>
              </template>
            </div>
          </div>
        </div>

        <div class="raw">
          <div class="blockTitle">Raw JSON</div>
          <pre class="pre">{{ tester.lastJsonPretty }}</pre>
        </div>
      </div>

      <!-- SSE Stream -->
      <div v-show="tester.rightTab === 'stream'">
        <h3 class="panelTitle">SSE Stream</h3>

        <div class="row" style="margin-top: 0">
          <div class="statusText" v-if="tester.streaming">Streaming...</div>
          <button class="btn" v-if="tester.streaming" @click="tester.stopStream">Stop</button>
        </div>

        <div class="block">
          <div class="blockTitle">Status</div>
          <pre class="pre">{{ tester.streamStatusPretty }}</pre>
        </div>

        <div v-if="tester.streamMeta" class="block">
          <div class="blockTitle">Meta</div>
          <pre class="pre">{{ tester.streamMetaPretty }}</pre>
        </div>

        <div v-if="tester.streamText" class="block">
          <div class="blockTitle">Answer (streamed)</div>
          <pre class="pre preWrap">{{ tester.streamText }}</pre>
        </div>

        <div v-if="tester.streamTextChunks?.length" class="block">
          <div class="blockTitle">Text Chunks</div>
          <div class="list">
            <div v-for="c in tester.streamTextChunks" :key="c.chunk_id" class="listItem">
              <div class="metaLine">
                <span class="mono">{{ c.chunk_id }}</span>
                <span class="sep">·</span>
                score={{ Number(c.score).toFixed(4) }}
                <span class="sep">·</span>
                doc={{ c.document_id }}
              </div>
            </div>
          </div>
        </div>

        <div v-if="tester.streamImages?.length" class="block">
          <div class="blockTitle">Images (meta)</div>
          <div class="imgGrid">
            <div v-for="it in tester.streamImages" :key="it.asset_id" class="imgCard">
              <div class="metaLine">
                <span class="mono">{{ it.asset_id }}</span>
                <span class="sep">·</span>
                score={{ it.score !== undefined ? Number(it.score).toFixed(4) : 'n/a' }}
              </div>
              <div class="metaLine">{{ it.caption || it.path || '' }}</div>

              <template v-if="tester.imagePreviews[it.asset_id]">
                <img
                  v-if="tester.imagePreviews[it.asset_id].objectUrl && !tester.imagePreviews[it.asset_id].error"
                  class="img"
                  :src="tester.imagePreviews[it.asset_id].objectUrl"
                  alt="stream"
                />
                <div v-if="tester.imagePreviews[it.asset_id].error" class="imgError">
                  {{ tester.imagePreviews[it.asset_id].error }}
                </div>
              </template>
            </div>
          </div>
        </div>

        <div v-if="tester.streamUsage" class="block">
          <div class="blockTitle">Usage</div>
          <pre class="pre">{{ tester.streamUsagePretty }}</pre>
        </div>

        <div v-if="tester.streamError" class="block">
          <div class="blockTitle">Error</div>
          <pre class="pre">{{ tester.streamError }}</pre>
        </div>

        <div v-if="tester.streamDone" class="block">
          <div class="blockTitle">Done</div>
          <pre class="pre">{{ JSON.stringify(tester.streamDone, null, 2) }}</pre>
        </div>
      </div>

      <!-- Asset Preview -->
      <div v-show="tester.rightTab === 'asset'">
        <h3 class="panelTitle">Asset Preview</h3>

        <div class="formGrid">
          <div class="label">asset_id</div>
          <input class="input" v-model="tester.assetId" placeholder="asset-..." />
        </div>
        <div class="row">
          <button class="btn" @click="tester.doGetAssetPreview">Load</button>
          <div class="statusText" v-if="tester.assetMime">{{ tester.assetMime }}</div>
        </div>

        <div v-if="tester.assetPreviewUrl" class="block">
          <div class="blockTitle">Resolved URL</div>
          <pre class="pre preWrap">{{ tester.assetPreviewUrl }}</pre>

          <img v-if="tester.assetIsImage" class="assetImg" :src="tester.assetPreviewUrl" alt="asset" />
        </div>
      </div>
    </div>
  </aside>
</template>

<script setup>
defineProps({
  tester: { type: Object, required: true },
});
</script>
