import { computed, ref } from "vue";
import { getStoredAccessToken, getStoredActiveSpaceId, getStoredApiPrefix } from "../../utils/tokenRefresh";

/**
 * Core reactive state shared across all tester features.
 *
 * Keep names aligned with the legacy `src/composables/useTester.js`
 * so existing components can keep destructuring without changes.
 */
export function createCore() {
  const initialToken = getStoredAccessToken();
  const apiPrefix = ref(getStoredApiPrefix());
  const apiKeyHeader = ref("Authorization");
  const apiKey = ref(initialToken ? `Bearer ${initialToken}` : "");

  // Multi-tenant space context. When set, it will be sent as X-Space-Id.
  const spaceId = ref(getStoredActiveSpaceId());

  const cfg = computed(() => ({
    apiPrefix: apiPrefix.value,
    apiKeyHeader: apiKeyHeader.value,
    apiKey: apiKey.value,
    spaceId: spaceId.value,
  }));

  // Right panel tabs
  const rightTab = ref("last"); // "last" | "stream" | "asset"

  // Common UI state
  const globalError = ref("");
  const lastJson = ref(null);

  function setOk(data) {
    globalError.value = "";
    lastJson.value = data;
    rightTab.value = "last";
  }

  function setErr(e) {
    if (e?.status === 413) {
      globalError.value = "File is too large. Maximum upload size is 1 MB. Please choose a smaller file.";
    } else {
      globalError.value = e?.message || String(e);
    }
    rightTab.value = "last";
  }

  const lastJsonPretty = computed(() => (lastJson.value ? JSON.stringify(lastJson.value, null, 2) : ""));
  const hasLastJson = computed(() => !!lastJson.value);

  // Normalized views for non-stream responses
  const lastTextChunks = computed(() => {
    const d = lastJson.value;
    return d?.chunks ?? d?.text_chunks ?? [];
  });

  const lastImages = computed(() => {
    const d = lastJson.value;
    return d?.images ?? [];
  });

  const lastAnswer = computed(() => {
    const d = lastJson.value;
    // Best effort to surface the main answer field (rag pipeline may vary)
    return d?.answer ?? d?.answer_text ?? d?.output ?? d?.result ?? d?.text ?? d?.output_text ?? "";
  });

  const lastReasoning = computed(() => {
    const d = lastJson.value;
    return d?.reasoning ?? "";
  });

  const lastReasoningEnabled = computed(() => {
    const d = lastJson.value;
    return !!d?.reasoning_enabled;
  });

  return {
    apiPrefix,
    apiKeyHeader,
    apiKey,
    spaceId,
    cfg,
    rightTab,
    globalError,
    lastJson,
    lastJsonPretty,
    hasLastJson,
    lastTextChunks,
    lastImages,
    lastAnswer,
    lastReasoning,
    lastReasoningEnabled,
    setOk,
    setErr,
  };
}
