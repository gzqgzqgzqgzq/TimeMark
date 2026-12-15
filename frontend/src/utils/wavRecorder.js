const TARGET_SAMPLE_RATE = 16000;

function getAudioContextClass() {
  if (typeof window === "undefined") return null;
  return window.AudioContext || window.webkitAudioContext || null;
}

export function canUseWavInlineRecorder() {
  const AudioContextClass = getAudioContextClass();
  return Boolean(
    typeof window !== "undefined" &&
      window.isSecureContext &&
      typeof navigator !== "undefined" &&
      navigator.mediaDevices &&
      typeof navigator.mediaDevices.getUserMedia === "function" &&
      AudioContextClass
  );
}

function mergeFloat32Chunks(chunks) {
  const totalLength = chunks.reduce((sum, chunk) => sum + chunk.length, 0);
  const result = new Float32Array(totalLength);
  let offset = 0;

  for (const chunk of chunks) {
    result.set(chunk, offset);
    offset += chunk.length;
  }

  return result;
}

function downsampleBuffer(buffer, sourceRate, targetRate) {
  if (!buffer.length || sourceRate === targetRate) return buffer;
  if (sourceRate < targetRate) return buffer;

  const ratio = sourceRate / targetRate;
  const newLength = Math.round(buffer.length / ratio);
  const result = new Float32Array(newLength);

  let offsetResult = 0;
  let offsetBuffer = 0;

  while (offsetResult < result.length) {
    const nextOffsetBuffer = Math.round((offsetResult + 1) * ratio);
    let acc = 0;
    let count = 0;

    for (let i = offsetBuffer; i < nextOffsetBuffer && i < buffer.length; i += 1) {
      acc += buffer[i];
      count += 1;
    }

    result[offsetResult] = count > 0 ? acc / count : 0;
    offsetResult += 1;
    offsetBuffer = nextOffsetBuffer;
  }

  return result;
}

function writeString(view, offset, value) {
  for (let i = 0; i < value.length; i += 1) {
    view.setUint8(offset + i, value.charCodeAt(i));
  }
}

function encodeWav(samples, sampleRate) {
  const bytesPerSample = 2;
  const channelCount = 1;
  const blockAlign = channelCount * bytesPerSample;
  const buffer = new ArrayBuffer(44 + samples.length * bytesPerSample);
  const view = new DataView(buffer);

  writeString(view, 0, "RIFF");
  view.setUint32(4, 36 + samples.length * bytesPerSample, true);
  writeString(view, 8, "WAVE");
  writeString(view, 12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, channelCount, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * blockAlign, true);
  view.setUint16(32, blockAlign, true);
  view.setUint16(34, 16, true);
  writeString(view, 36, "data");
  view.setUint32(40, samples.length * bytesPerSample, true);

  let offset = 44;
  for (let i = 0; i < samples.length; i += 1, offset += 2) {
    const sample = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true);
  }

  return buffer;
}

export async function startWavRecorder() {
  if (!canUseWavInlineRecorder()) {
    throw new Error("Inline microphone recording requires a secure context and AudioContext support.");
  }

  const AudioContextClass = getAudioContextClass();
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const audioContext = new AudioContextClass();
  const source = audioContext.createMediaStreamSource(stream);
  const processor = audioContext.createScriptProcessor(4096, 1, 1);
  const silentGain = audioContext.createGain();

  silentGain.gain.value = 0;

  const chunks = [];
  const sourceSampleRate = audioContext.sampleRate;
  let stopped = false;

  processor.onaudioprocess = (event) => {
    if (stopped) return;
    const input = event.inputBuffer.getChannelData(0);
    chunks.push(new Float32Array(input));
  };

  source.connect(processor);
  processor.connect(silentGain);
  silentGain.connect(audioContext.destination);

  return {
    async stop() {
      if (stopped) return null;
      stopped = true;

      try {
        processor.disconnect();
      } catch (_) {}
      try {
        silentGain.disconnect();
      } catch (_) {}
      try {
        source.disconnect();
      } catch (_) {}

      stream.getTracks().forEach((track) => track.stop());

      if (audioContext.state !== "closed") {
        await audioContext.close();
      }

      const merged = mergeFloat32Chunks(chunks);
      if (!merged.length) return null;

      const samples = downsampleBuffer(merged, sourceSampleRate, TARGET_SAMPLE_RATE);
      const wavBuffer = encodeWav(samples, TARGET_SAMPLE_RATE);
      const blob = new Blob([wavBuffer], { type: "audio/wav" });

      return new File([blob], `voice-question-${Date.now()}.wav`, { type: "audio/wav" });
    },
  };
}

export function isWavAudioFile(file) {
  if (!file) return false;
  const name = String(file.name || "").toLowerCase();
  const type = String(file.type || "").toLowerCase();

  return (
    name.endsWith(".wav") &&
    (!type ||
      type === "audio/wav" ||
      type === "audio/x-wav" ||
      type === "audio/wave" ||
      type === "audio/vnd.wave" ||
      type === "application/octet-stream")
  );
}
