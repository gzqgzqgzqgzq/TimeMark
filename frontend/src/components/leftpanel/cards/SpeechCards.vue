<template>
  <div class="twoCol">
    <section class="card">
      <h2>POST /speech/asr</h2>
      <div class="row">
        <input type="file" accept="audio/*" @change="onAsrFileChange" />
        <button class="btn" @click="doSpeechAsr">Send</button>
      </div>
      <div class="formGrid compact" style="margin-top: 8px;">
        <div class="label">language</div>
        <input v-model="speechAsrLanguage" class="input" placeholder="zh / en (optional)" />
      </div>
      <p class="hint">Tip: For best compatibility, upload WAV/MP3. Browser recordings may be webm and some providers may reject.</p>
    </section>

    <section class="card">
      <h2>POST /speech/tts</h2>
      <div class="subLabel">text</div>
      <textarea v-model="speechTtsText" rows="4" class="textarea" />
      <div class="formGrid compact" style="margin-top: 8px;">
        <div class="label">voice</div>
        <input v-model="speechTtsVoice" class="input" placeholder="optional (provider default)" />

        <div class="label">language_type</div>
        <input v-model="speechTtsLanguageType" class="input" placeholder="optional (provider-specific)" />

        <div class="label">format</div>
        <select v-model="speechTtsFormat" class="input">
          <option value="wav">wav</option>
          <option value="mp3">mp3</option>
          <option value="ogg">ogg</option>
        </select>

        <div class="label">store_mode</div>
        <select v-model="speechTtsStoreMode" class="input">
          <option value="external">external (provider URL)</option>
          <option value="asset">asset (store in backend)</option>
          <option value="file">file (no asset record)</option>
        </select>
      </div>
      <div class="row" style="margin-top: 8px;">
        <button class="btn" @click="doSpeechTts">Send</button>
      </div>
      <p class="hint">If the audio cannot play due to CORS, choose store_mode=asset (backend-hosted asset URL).</p>
    </section>
  </div>

  <section class="card">
    <h2>POST /query/answer/voice</h2>
    <div class="row" style="margin-bottom: 8px;">
      <textarea
        v-model="voiceText"
        class="input"
        placeholder="Optional: type a query here (if provided, audio upload is not required)"
      />
    </div>
    <div class="row">
      <input type="file" accept="audio/*" @change="onVoiceFileChange" />
      <button class="btn" @click="doQueryAnswerVoice">Send</button>
    </div>
    <div class="formGrid compact" style="margin-top: 8px;">
      <div class="label">top_k</div>
      <input type="number" v-model.number="voiceTopK" class="input" />
      <div class="label">include_reasoning</div>
      <select v-model="voiceIncludeReasoning" class="input">
        <option :value="true">true</option>
        <option :value="false">false</option>
      </select>
      <div class="label">asr_language</div>
      <input v-model="voiceAsrLanguage" class="input" placeholder="zh / en (optional)" />
      <div class="label">with_tts</div>
      <select v-model="voiceWithTts" class="input">
        <option :value="true">true</option>
        <option :value="false">false</option>
      </select>
      <div class="label">tts_voice</div>
      <input v-model="voiceTtsVoice" class="input" placeholder="optional" />
      <div class="label">tts_language_type</div>
      <input v-model="voiceTtsLanguageType" class="input" placeholder="optional" />
      <div class="label">tts_format</div>
      <select v-model="voiceTtsFormat" class="input">
        <option value="wav">wav</option>
        <option value="mp3">mp3</option>
        <option value="ogg">ogg</option>
      </select>
      <div class="label">tts_store_mode</div>
      <select v-model="voiceTtsStoreMode" class="input">
        <option value="external">external</option>
        <option value="asset">asset</option>
      </select>
    </div>
    <p class="hint">Pipeline: ASR → RAG → (optional) TTS. The right panel will show answer text, reasoning, and an audio player when available.</p>
  </section>

  <section class="card">
    <h2>POST /query/answer/voice/stream (SSE)</h2>
    <p class="hint" style="margin-top: 6px;">
      Uses the same inputs above (voiceText / voiceFile / reasoning / TTS options).
      Output goes to the right panel (Stream tab).
      If TTS is enabled, the audio will appear in the right panel (Last tab) after streaming finishes.
    </p>

    <div class="row" style="margin-top: 8px;">
      <button class="btn" @click="startVoiceStream" :disabled="streaming">Start</button>
      <button class="btn btnGhost" @click="stopStream" :disabled="!streaming">Stop</button>
      <div class="statusText">
        {{ streaming ? "streaming..." : (streamDone ? "done" : "") }}
      </div>
    </div>

    <div v-if="streamError" class="error" style="margin-top: 8px;">
      {{ streamError }}
    </div>
  </section>
</template>

<script setup>
import { inject } from "vue";

const tester = inject("tester");
if (!tester) throw new Error("tester context missing");

const {
  speechAsrFile,
  speechAsrLanguage,
  doSpeechAsr,
  speechTtsText,
  speechTtsVoice,
  speechTtsLanguageType,
  speechTtsFormat,
  speechTtsStoreMode,
  doSpeechTts,
  voiceText,
  voiceFile,
  voiceTopK,
  voiceIncludeReasoning,
  voiceAsrLanguage,
  voiceWithTts,
  voiceTtsVoice,
  voiceTtsLanguageType,
  voiceTtsFormat,
  voiceTtsStoreMode,
  doQueryAnswerVoice,
  startVoiceStream,
  stopStream,
  streaming,
  streamDone,
  streamError,
} = tester;

function onAsrFileChange(e) {
  speechAsrFile.value = e?.target?.files?.[0] ?? null;
}

function onVoiceFileChange(e) {
  voiceFile.value = e?.target?.files?.[0] ?? null;
}
</script>
