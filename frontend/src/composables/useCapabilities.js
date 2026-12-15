import { onMounted, reactive } from "vue";
import { apiHealth } from "../apiContract";

// A disabled service should not be offered as an action in the offline demo.
export function useCapabilities(tester) {
  const capabilities = reactive({ asr: false, tts: false, faces: false, vlm: false, excerpts: false });
  onMounted(async () => {
    try {
      const health = await apiHealth(tester.cfg.value);
      capabilities.faces = Boolean(health.faces_enabled);
      capabilities.asr = Boolean(health.asr_enabled);
      capabilities.tts = Boolean(health.tts_enabled);
      capabilities.vlm = Boolean(health.vlm_enabled);
      capabilities.excerpts = health.llm_provider === "mock" && !capabilities.vlm;
    } catch {
      // Leave optional services off. The main view handles request errors.
    }
  });
  return capabilities;
}
