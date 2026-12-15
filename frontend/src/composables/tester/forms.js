import { computed, ref } from "vue";

/**
 * All UI form inputs and derived UI flags (pure reactive data).
 * Actions are implemented in separate modules.
 */
export function createForms() {
  /* ---------- Ingest ---------- */

  // ingest/text
  const itDocId = ref("doc-001");
  const itText = ref("Hello world. This is a test document.");
  const itMetaJson = ref('{"source":"ui"}');
  const itAllowOverwrite = ref(false);

  // ingest/file
  const ifDocId = ref("doc-file-001");
  const ifFile = ref(null);
  const ifAllowOverwrite = ref(false);

  // ingest/image
  const iiFile = ref(null);
  const iiAssetId = ref(""); // optional; backend can generate if empty
  const iiDocId = ref("");
  const iiCaption = ref("");
  const iiAllowOverwrite = ref(false);

  // New. User-visible capture time (datetime-local string: "YYYY-MM-DDTHH:MM").
  const iiCapturedAt = ref("");

  /* ---------- Asset preview ---------- */

  const assetId = ref("");
  const assetPreviewUrl = ref("");
  const assetMime = ref("");
  const assetIsImage = computed(() => {
    if (!assetPreviewUrl.value) return false;
    if ((assetMime.value || "").startsWith("image/")) return true;
    return /\.(png|jpe?g|webp|gif|bmp|svg)(\?|#|$)/i.test(assetPreviewUrl.value);
  });

  /* ---------- Query ---------- */

  // query/docs
  const qdQuery = ref("What is this document about?");
  const qdTopK = ref(5);

  // query/images
  const qiQuery = ref("Find an image about ...");
  const qiTopK = ref(5);

  // query/search
  const qsQuery = ref("Search both text and images");
  const qsTopKText = ref(5);
  const qsTopKImages = ref(5);

  // query/answer
  const qaQuery = ref("Give me an answer with RAG");
  const qaTopK = ref(5);
  const qaIncludeReasoning = ref(false);

  /* ---------- Speech ---------- */

  // speech/asr
  const speechAsrFile = ref(null);
  const speechAsrLanguage = ref("zh");

  // speech/tts
  const speechTtsText = ref("你好，我是语音回复。");
  const speechTtsVoice = ref("");
  const speechTtsLanguageType = ref("");
  const speechTtsFormat = ref("wav");
  const speechTtsStoreMode = ref("external"); // external | asset | file

  // One-click export audio: when true, export uses /speech/tts/merge/file (no AssetRow persistence).
  const ttsExportUseFile = ref(false);

  /* ---------- Audio assets listing ---------- */

  // List audio assets stored in backend (GET /assets/audio)
  const audioListKind = ref(""); // optional kind filter (e.g. tts, tts_merged)
  const audioListLimit = ref(50);
  const audioListOffset = ref(0);
  const audioAssets = ref([]);
  const audioAssetsLoading = ref(false);

  /* ---------- Voice answer ---------- */

  // query/answer/voice
// query/answer/voice
  const voiceFile = ref(null);
  const voiceText = ref(""); // optional alternative to audio
  const voiceTopK = ref(5);

// Keep reasoning available, but SearchPage now renders it as an expandable trace
// instead of always exposing the full raw stream inline.
  const voiceIncludeReasoning = ref(true);

  const voiceAsrLanguage = ref("zh");
  const voiceWithTts = ref(true);

// New: latest backend supports use_vlm in /query/answer/voice/stream
  const voiceUseVlm = ref(false);

  const voiceTtsVoice = ref("");
  const voiceTtsLanguageType = ref("");
  const voiceTtsFormat = ref("wav");
  const voiceTtsStoreMode = ref("external");

  /* ---------- Streaming ---------- */

  // query/answer/stream
  const streamQuery = ref("Stream an answer");
  const streamTopK = ref(5);
  const streamIncludeReasoning = ref(false);
  const streamStatus = ref([]);
  const streamText = ref("");
  const streamReasoning = ref("");
  const streamReasoningEnabled = ref(false);
  const streamMeta = ref(null);
  const streamUsage = ref(null);
  const streamDone = ref(false);
  const streamError = ref("");
  const streaming = ref(false);

  const streamMetaPretty = computed(() => (streamMeta.value ? JSON.stringify(streamMeta.value, null, 2) : ""));
  const streamStatusPretty = computed(() => JSON.stringify(streamStatus.value ?? [], null, 2));
  const streamUsagePretty = computed(() => (streamUsage.value ? JSON.stringify(streamUsage.value, null, 2) : ""));

  const streamTextChunks = computed(() => streamMeta.value?.chunks ?? []);
  const streamImages = computed(() => streamMeta.value?.images ?? []);

  /* ---------- Admin / Delete ---------- */

  const adminBusy = ref(false);

  // English: Admin maintenance - cleanup orphan local audio files.
  // Backend endpoint: POST /v1/admin/cleanup/audio?dry_run=...&limit=...
  const cleanupAudioDryRun = ref(true);
  const cleanupAudioLimit = ref(5000);

  const delDocId = ref("");
  const delDocDeleteAssets = ref(false);

  const delAssetId = ref("");

  /* ---------- Utility endpoints ---------- */

  const healthPath = ref("/health");
  const pingPath = ref("/ping");
  const debugSettingsPath = ref("/debug/settings");

  /* ---------- Asset URL (signed) ---------- */

  const assetUrlAssetId = ref("");
  const assetUrlExpiresS = ref(3600);

  /* ---------- Asset faces ---------- */

  const assetFacesAssetId = ref("");

  /* ---------- Space member management ---------- */

  const spaceManageSpaceId = ref("");
  const spaceManageMemberUserId = ref("");
  const spaceManageMemberRole = ref("viewer");

  /* ---------- IMM + People ---------- */

  const immRunProject = ref("");
  const immRunDataset = ref("");

  const immSyncProject = ref("");
  const immSyncDataset = ref("");
  const immSyncClusterId = ref("");
  const immSyncMaxClusters = ref(50);
  const immSyncMaxResultsPerQuery = ref(100);

  const immPruneOnlyUnlabeled = ref(true);
  const immPruneDeleteOrphanPeople = ref(true);

  const peopleLabelFilter = ref("");
  const peopleLimit = ref(50);

  const peoplePatchClusterId = ref("");
  const peoplePatchLabel = ref("");

  const peopleAssetsClusterId = ref("" );
  const peopleAssetsLimit = ref(100);

  /* ---------- Person editing (middle-layer) ---------- */

  // canonical persons
  const personsQuery = ref("");
  const personsLimit = ref(50);
  const personsIncludeMerged = ref(false);

  const personCreateDisplayName = ref("");
  const personCreateAliasesJson = ref("[]");
  const personCreateMetaJson = ref("{}");

  const personUpdatePersonId = ref("");
  const personUpdateDisplayName = ref("");
  const personUpdateAliasesJson = ref("[]");
  const personUpdateMetaJson = ref("{}");

  const personMergeTargetPersonId = ref("");
  const personMergeSourcePersonId = ref("");
  const personUndoSourcePersonId = ref("");

  const personDeletePersonId = ref("");
  const personDeleteDryRun = ref(true);
  const personDeleteForce = ref(false);

  // canonical person -> assets (asset_people)
  const personAssetsPersonId = ref("");
  const personAssetsIncludeMerged = ref(true);
  const personAssetsLimit = ref(200);
  const personAssetsWithUrls = ref(true);
  const personAssetsExpiresS = ref(3600);

  // cluster -> person mapping
  const clusterAssignClusterId = ref("");
  const clusterAssignPersonId = ref("");
  const clusterAssignDisplayName = ref("");
  const clusterAssignLock = ref(false);
  const clusterUnassignClusterId = ref("");

  // per-face override
  const faceOverrideAssetId = ref("");
  const faceOverrideClusterId = ref("");
  const faceOverrideFigureId = ref("");
  const faceOverridePersonId = ref("");
  const faceOverrideExcluded = ref(false);
  const faceOverrideMetaJson = ref("{}");

  // asset people tags
  const assetPeopleAssetId = ref("");
  const manualTagPersonId = ref("");
  const manualTagDisplayName = ref("");
  const manualTagMetaJson = ref("{}");
  const manualUntagPersonId = ref("");

  // local rebuild
  const rebuildAssetIdsJson = ref("[]");
  const rebuildClusterIdsJson = ref("[]");
  const rebuildCreateLinks = ref(false);
  const rebuildEnsurePersonRows = ref(true);
  const rebuildApplyOverrides = ref(true);
  const rebuildRebuildAssetPeople = ref(true);
  const rebuildDryRun = ref(true);

  return {
    // ingest
    itDocId,
    itText,
    itMetaJson,
    itAllowOverwrite,
    ifDocId,
    ifFile,
    ifAllowOverwrite,
    iiFile,
    iiAssetId,
    iiDocId,
    iiCaption,
    iiAllowOverwrite,
    iiCapturedAt,

    // asset
    assetId,
    assetPreviewUrl,
    assetMime,
    assetIsImage,

    // query
    qdQuery,
    qdTopK,
    qiQuery,
    qiTopK,
    qsQuery,
    qsTopKText,
    qsTopKImages,
    qaQuery,
    qaTopK,
    qaIncludeReasoning,

    // speech
    speechAsrFile,
    speechAsrLanguage,
    speechTtsText,
    speechTtsVoice,
    speechTtsLanguageType,
    speechTtsFormat,
    speechTtsStoreMode,
    ttsExportUseFile,

    // audio assets
    audioListKind,
    audioListLimit,
    audioListOffset,
    audioAssets,
    audioAssetsLoading,


    // voice answer
    voiceFile,
    voiceText,
    voiceTopK,
    voiceIncludeReasoning,
    voiceAsrLanguage,
    voiceWithTts,
    voiceTtsVoice,
    voiceTtsLanguageType,
    voiceTtsFormat,
    voiceTtsStoreMode,
    voiceUseVlm,

    // streaming
    streamQuery,
    streamTopK,
    streamIncludeReasoning,
    streamStatus,
    streamText,
    streamReasoning,
    streamReasoningEnabled,
    streamMeta,
    streamUsage,
    streamDone,
    streamError,
    streaming,
    streamMetaPretty,
    streamStatusPretty,
    streamUsagePretty,
    streamTextChunks,
    streamImages,

    // admin/delete
    adminBusy,
    cleanupAudioDryRun,
    cleanupAudioLimit,
    delDocId,
    delDocDeleteAssets,
    delAssetId,

    // utility endpoints
    healthPath,
    pingPath,
    debugSettingsPath,

    // asset url
    assetUrlAssetId,
    assetUrlExpiresS,

    // asset faces
    assetFacesAssetId,

    // space members
    spaceManageSpaceId,
    spaceManageMemberUserId,
    spaceManageMemberRole,

    // imm + people
    immRunProject,
    immRunDataset,
    immSyncProject,
    immSyncDataset,
    immSyncClusterId,
    immSyncMaxClusters,
    immSyncMaxResultsPerQuery,
    immPruneOnlyUnlabeled,
    immPruneDeleteOrphanPeople,
    peopleLabelFilter,
    peopleLimit,
    peoplePatchClusterId,
    peoplePatchLabel,
    peopleAssetsClusterId,
    peopleAssetsLimit,

    // person editing (middle-layer)
    personsQuery,
    personsLimit,
    personsIncludeMerged,
    personCreateDisplayName,
    personCreateAliasesJson,
    personCreateMetaJson,
    personUpdatePersonId,
    personUpdateDisplayName,
    personUpdateAliasesJson,
    personUpdateMetaJson,
    personMergeTargetPersonId,
    personMergeSourcePersonId,
    personUndoSourcePersonId,
    personDeletePersonId,
    personDeleteDryRun,
    personDeleteForce,

    // canonical person -> assets
    personAssetsPersonId,
    personAssetsIncludeMerged,
    personAssetsLimit,
    personAssetsWithUrls,
    personAssetsExpiresS,
    clusterAssignClusterId,
    clusterAssignPersonId,
    clusterAssignDisplayName,
    clusterAssignLock,
    clusterUnassignClusterId,
    faceOverrideAssetId,
    faceOverrideClusterId,
    faceOverrideFigureId,
    faceOverridePersonId,
    faceOverrideExcluded,
    faceOverrideMetaJson,
    assetPeopleAssetId,
    manualTagPersonId,
    manualTagDisplayName,
    manualTagMetaJson,
    manualUntagPersonId,
    rebuildAssetIdsJson,
    rebuildClusterIdsJson,
    rebuildCreateLinks,
    rebuildEnsurePersonRows,
    rebuildApplyOverrides,
    rebuildRebuildAssetPeople,
    rebuildDryRun,
  };
}
