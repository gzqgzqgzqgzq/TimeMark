// src/apiContract.ts
// Typed API contract wrappers based on OpenAPI-generated types.
// Keep runtime behavior stable; only add typed wrappers and small URL helpers.

import {
  postJson,
  postNoBody,
  getJson,
  patchJson,
  putJson,
  deleteJson,
  deleteNoBody,
  postForm,
  streamSSE,
  streamSSEForm,
  postUrlEncoded,
  postUrlEncodedBinary,
  postBinary,
  postBlob,
} from "./api";

import type { ApiConfig, BinaryResult } from "./api";
import type {
  QueryParams,
  Paths,
  RequestJson,
  RequestFormData,
  RequestFormUrlEncoded,
  ResponseJson,
} from "./types/openapi-helpers";

function stripV1(path: string): string {
  // Our http client prepends cfg.apiPrefix (usually "/v1"). Most callers want to pass "/v1/xxx" here.
  return path.startsWith("/v1/") ? path.slice(3) : path;
}

function toQueryString(obj: Record<string, any> | undefined | null): string {
  if (!obj) return "";
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(obj)) {
    if (v === undefined || v === null || v === "") continue;
    qs.set(k, String(v));
  }
  const s = qs.toString();
  return s ? `?${s}` : "";
}

/** ----------------------------
 *  Utility / Health
 *  ---------------------------- */

export type PingResponse = ResponseJson<"/v1/ping", "get", 200>;
export async function apiPing(cfg: ApiConfig): Promise<PingResponse> {
  return await getJson<PingResponse>(cfg, stripV1("/v1/ping"), {}, false);
}

export type HealthResponse = ResponseJson<"/v1/health", "get", 200>;
export async function apiHealth(cfg: ApiConfig): Promise<HealthResponse> {
  return await getJson<HealthResponse>(cfg, stripV1("/v1/health"), {}, false);
}

export type DebugSettingsResponse = ResponseJson<"/v1/debug/settings", "get", 200>;
export async function apiDebugSettings(cfg: ApiConfig): Promise<DebugSettingsResponse> {
  return await getJson<DebugSettingsResponse>(cfg, stripV1("/v1/debug/settings"), {}, false);
}

/** ----------------------------
 *  Auth
 *  ---------------------------- */

export type LoginRequest = RequestJson<"/v1/auth/login", "post">;
export type LoginResponse = ResponseJson<"/v1/auth/login", "post", 200>;
export async function apiLogin(cfg: ApiConfig, body: LoginRequest): Promise<LoginResponse> {
  return await postJson<LoginResponse>(cfg, stripV1("/v1/auth/login"), body, false);
}

export type RegisterRequest = RequestJson<"/v1/auth/register", "post">;
export type RegisterResponse = ResponseJson<"/v1/auth/register", "post", 200>;
export async function apiRegister(cfg: ApiConfig, body: RegisterRequest): Promise<RegisterResponse> {
  return await postJson<RegisterResponse>(cfg, stripV1("/v1/auth/register"), body, false);
}

export type RefreshRequest = RequestJson<"/v1/auth/refresh", "post">;
export type RefreshResponse = ResponseJson<"/v1/auth/refresh", "post", 200>;
export async function apiRefresh(cfg: ApiConfig, body: RefreshRequest): Promise<RefreshResponse> {
  return await postJson<RefreshResponse>(cfg, stripV1("/v1/auth/refresh"), body, false);
}

export type LogoutRequest = RequestJson<"/v1/auth/logout", "post">;
export type LogoutResponse = ResponseJson<"/v1/auth/logout", "post", 200>;
export async function apiLogout(cfg: ApiConfig, body: LogoutRequest): Promise<LogoutResponse> {
  return await postJson<LogoutResponse>(cfg, stripV1("/v1/auth/logout"), body, false);
}

export type MeResponse = ResponseJson<"/v1/auth/me", "get", 200>;
export async function apiMe(cfg: ApiConfig): Promise<MeResponse> {
  return await getJson<MeResponse>(cfg, stripV1("/v1/auth/me"), {}, false);
}

export type OnboardingStep = { id: number; label: string; done: boolean };
export type OnboardingProgressResponse = { steps: OnboardingStep[]; completed_percent: number };
export async function apiGetOnboardingProgress(cfg: ApiConfig): Promise<OnboardingProgressResponse> {
  return await getJson<OnboardingProgressResponse>(cfg, stripV1("/v1/user/onboarding-progress"), {}, false);
}
export async function apiMarkOnboardingStep(cfg: ApiConfig, step: number): Promise<OnboardingProgressResponse> {
  return await patchJson<OnboardingProgressResponse>(cfg, stripV1("/v1/user/onboarding-progress"), { step }, false);
}

/** ----------------------------
 *  Spaces
 *  ---------------------------- */

export type ListSpacesQuery = QueryParams<"/v1/spaces", "get">;
export type ListSpacesResponse = ResponseJson<"/v1/spaces", "get", 200>;
export async function apiListSpaces(
  cfg: ApiConfig,
  query?: ListSpacesQuery
): Promise<ListSpacesResponse> {
  const qp: ListSpacesQuery = (query ?? {}) as ListSpacesQuery;
  return await getJson<ListSpacesResponse>(
    cfg,
    stripV1("/v1/spaces") + toQueryString(qp),
    {},
    false
  );
}

export type SoftDeleteSpaceResponse = ResponseJson<
  "/v1/spaces/{space_id}",
  "delete",
  200
>;
export async function apiSoftDeleteSpace(
  cfg: ApiConfig,
  space_id: string
): Promise<SoftDeleteSpaceResponse> {
  return await deleteNoBody<SoftDeleteSpaceResponse>(
    cfg,
    stripV1(`/v1/spaces/${encodeURIComponent(space_id)}`),
    false
  );
}

export type RestoreSpaceResponse = ResponseJson<
  "/v1/spaces/{space_id}/restore",
  "post",
  200
>;
export async function apiRestoreSpace(
  cfg: ApiConfig,
  space_id: string
): Promise<RestoreSpaceResponse> {
  return await postNoBody<RestoreSpaceResponse>(
    cfg,
    stripV1(`/v1/spaces/${encodeURIComponent(space_id)}/restore`),
    false
  );
}

export type CreateSpaceRequest = RequestJson<"/v1/spaces", "post">;
export type CreateSpaceResponse = ResponseJson<"/v1/spaces", "post", 200>;
export async function apiCreateSpace(cfg: ApiConfig, body: CreateSpaceRequest): Promise<CreateSpaceResponse> {
  return await postJson<CreateSpaceResponse>(cfg, stripV1("/v1/spaces"), body, false);
}

export type CreateInviteRequest = RequestJson<"/v1/spaces/{space_id}/invites", "post">;
export type CreateInviteResponse = ResponseJson<"/v1/spaces/{space_id}/invites", "post", 200>;
export async function apiCreateInvite(
  cfg: ApiConfig,
  spaceId: string,
  body: CreateInviteRequest
): Promise<CreateInviteResponse> {
  const path = stripV1(`/v1/spaces/${encodeURIComponent(spaceId)}/invites`);
  return await postJson<CreateInviteResponse>({ ...cfg, spaceId }, path, body, true);
}

export type JoinSpaceRequest = RequestJson<"/v1/spaces/join", "post">;
export type JoinSpaceResponse = ResponseJson<"/v1/spaces/join", "post", 200>;
export async function apiJoinSpace(cfg: ApiConfig, body: JoinSpaceRequest): Promise<JoinSpaceResponse> {
  return await postJson<JoinSpaceResponse>(cfg, stripV1("/v1/spaces/join"), body, false);
}

export type SpaceMembersListResponse = ResponseJson<"/v1/spaces/{space_id}/members", "get", 200>;
export async function apiListSpaceMembers(cfg: ApiConfig, spaceId: string): Promise<SpaceMembersListResponse> {
  const path = stripV1(`/v1/spaces/${encodeURIComponent(spaceId)}/members`);
  return await getJson<SpaceMembersListResponse>({ ...cfg, spaceId }, path, {}, true);
}

export type UpdateMemberRoleRequest = RequestJson<"/v1/spaces/{space_id}/members/{member_user_id}", "patch">;
export type UpdateMemberRoleResponse = ResponseJson<"/v1/spaces/{space_id}/members/{member_user_id}", "patch", 200>;
export async function apiUpdateSpaceMemberRole(
  cfg: ApiConfig,
  spaceId: string,
  userId: string,
  body: UpdateMemberRoleRequest
): Promise<UpdateMemberRoleResponse> {
  const path = stripV1(`/v1/spaces/${encodeURIComponent(spaceId)}/members/${encodeURIComponent(userId)}`);
  return await patchJson<UpdateMemberRoleResponse>({ ...cfg, spaceId }, path, body, true);
}

export type RemoveMemberResponse = ResponseJson<"/v1/spaces/{space_id}/members/{member_user_id}", "delete", 200>;
export async function apiRemoveSpaceMember(
  cfg: ApiConfig,
  spaceId: string,
  userId: string
): Promise<RemoveMemberResponse> {
  const path = stripV1(`/v1/spaces/${encodeURIComponent(spaceId)}/members/${encodeURIComponent(userId)}`);
  return await deleteNoBody<RemoveMemberResponse>({ ...cfg, spaceId }, path, true);
}

export type LeaveSpaceResponse = ResponseJson<"/v1/spaces/{space_id}/leave", "post", 200>;
export async function apiLeaveSpace(cfg: ApiConfig, spaceId: string): Promise<LeaveSpaceResponse> {
  const path = stripV1(`/v1/spaces/${encodeURIComponent(spaceId)}/leave`);
  return await postJson<LeaveSpaceResponse>({ ...cfg, spaceId }, path, undefined, true);
}

/** ----------------------------
 *  Person ↔ User mapping & Relations
 *  ---------------------------- */

export async function apiGetMyPerson(cfg: ApiConfig): Promise<any> {
  return await getJson(cfg, stripV1("/v1/me/person"), {}, true);
}

export async function apiSetMyPerson(cfg: ApiConfig, body: { person_id: string }): Promise<any> {
  return await putJson(cfg, stripV1("/v1/me/person"), body, true);
}

export async function apiGetMyRelations(cfg: ApiConfig): Promise<any> {
  return await getJson(cfg, stripV1("/v1/me/relations"), {}, true);
}

export type SetRelationBody = {
  relation_type: string;
  dst_person_id: string;
  create_reciprocal?: boolean;
  note?: string;
};

export async function apiSetMyRelation(cfg: ApiConfig, body: SetRelationBody): Promise<any> {
  return await putJson(cfg, stripV1("/v1/me/relations"), body, true);
}

export async function apiDeleteMyRelation(cfg: ApiConfig, dst_person_id: string, relation_type: string): Promise<any> {
  const qs = toQueryString({ dst_person_id, relation_type });
  return await deleteJson(cfg, stripV1(`/v1/me/relations${qs}`), undefined, true);
}

/** ----------------------------
 *  Ingest
 *  ---------------------------- */

export type IngestTextRequest = RequestJson<"/v1/ingest/text", "post">;
export type IngestTextResponse = ResponseJson<"/v1/ingest/text", "post", 200>;
export async function apiIngestText(cfg: ApiConfig, body: IngestTextRequest): Promise<IngestTextResponse> {
  // Requires X-Space-Id
  return await postJson<IngestTextResponse>(cfg, stripV1("/v1/ingest/text"), body, true);
}

export type IngestFileBodySchema = RequestFormData<"/v1/ingest/file", "post">;
export type IngestFileResponse = ResponseJson<"/v1/ingest/file", "post", 200>;
export async function apiIngestFile(cfg: ApiConfig, formData: FormData): Promise<IngestFileResponse> {
  // multipart/form-data; keep runtime behavior stable by accepting FormData.
  // Requires X-Space-Id
  return await postForm<IngestFileResponse>(cfg, stripV1("/v1/ingest/file"), formData);
}

export type IngestImageBodySchema = RequestFormData<"/v1/ingest/image", "post">;
export type IngestImageResponse = ResponseJson<"/v1/ingest/image", "post", 200>;
export async function apiIngestImage(cfg: ApiConfig, formData: FormData): Promise<IngestImageResponse> {
  // multipart/form-data; keep runtime behavior stable by accepting FormData.
  // Requires X-Space-Id
  return await postForm<IngestImageResponse>(cfg, stripV1("/v1/ingest/image"), formData);
}

/** ----------------------------
 *  Assets (list + URL)
 *  ---------------------------- */

export type AudioListResponse = ResponseJson<"/v1/assets/audio", "get", 200>;
export type AudioListParams = QueryParams<"/v1/assets/audio", "get">;
export async function apiListAudioAssets(cfg: ApiConfig, params?: AudioListParams): Promise<AudioListResponse> {
  const qp: AudioListParams = params || {};
  return await getJson<AudioListResponse>(cfg, stripV1("/v1/assets/audio") + toQueryString(qp));
}

export type GetAssetUrlParams = QueryParams<"/v1/assets/{asset_id}/url", "get">;
export type GetAssetUrlResponse = ResponseJson<"/v1/assets/{asset_id}/url", "get", 200>;
export async function apiGetAssetUrl(
  cfg: ApiConfig,
  assetId: string,
  params?: GetAssetUrlParams
): Promise<GetAssetUrlResponse> {
  const qp: GetAssetUrlParams = params || {};
  return await getJson<GetAssetUrlResponse>(
    cfg,
    stripV1(`/v1/assets/${encodeURIComponent(assetId)}/url`) + toQueryString(qp)
  );
}




export type ListAssetFacesResponse = ResponseJson<"/v1/assets/{asset_id}/faces", "get", 200>;
export async function apiListAssetFaces(cfg: ApiConfig, assetId: string): Promise<ListAssetFacesResponse> {
  return await getJson<ListAssetFacesResponse>(
    cfg,
    stripV1(`/v1/assets/${encodeURIComponent(assetId)}/faces`)
  );
}

export type AssetFaceOverrideListItem = {
  space_id?: string;
  asset_id: string;
  asset_id_canon?: string | null;
  asset_url?: string | null;
  caption?: string | null;
  cluster_id: string;
  figure_id: string;
  face_person_id?: string | null;
  face_person_display_name?: string | null;
  override_person_id?: string | null;
  override_person_display_name?: string | null;
  override_excluded?: boolean;
  override_note?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
};

export type ListAssetFaceOverridesResponse = {
  ok?: boolean;
  space_id?: string;
  results?: AssetFaceOverrideListItem[];
};

export async function apiListAssetFaceOverrides(
  cfg: ApiConfig,
  query?: { limit?: number; include_asset_url?: boolean }
): Promise<ListAssetFaceOverridesResponse> {
  const path = stripV1(`/v1/asset-face-overrides${toQueryString(query as any)}`);
  return await getJson<ListAssetFaceOverridesResponse>(cfg, path, {}, true);
}

/**
 * Delete Asset (best-effort).
 * Note: OpenAPI may omit query param `delete_from_cloud`, but backend supports it.
 */
export type DeleteAssetResponse = ResponseJson<"/v1/assets/{asset_id}", "delete", 200>;
export async function apiDeleteAsset(
  cfg: ApiConfig,
  assetId: string,
  opts?: { delete_from_cloud?: boolean }
): Promise<DeleteAssetResponse> {
  const qp = { delete_from_cloud: opts?.delete_from_cloud };
  return await deleteNoBody<DeleteAssetResponse>(
    cfg,
    stripV1(`/v1/assets/${encodeURIComponent(assetId)}`) + toQueryString(qp)
  );
}

/** Delete Document */
export type DeleteDocumentParams = QueryParams<"/v1/documents/{document_id}", "delete">;
export type DeleteDocumentResponse = ResponseJson<"/v1/documents/{document_id}", "delete", 200>;
export async function apiDeleteDocument(
  cfg: ApiConfig,
  documentId: string,
  params?: DeleteDocumentParams
): Promise<DeleteDocumentResponse> {
  const qp: DeleteDocumentParams = params || {};
  return await deleteNoBody<DeleteDocumentResponse>(
    cfg,
    stripV1(`/v1/documents/${encodeURIComponent(documentId)}`) + toQueryString(qp)
  );
}


/** ----------------------------
 *  Speech (ASR/TTS) + Voice Answer
 *  ---------------------------- */

export type SpeechAsrBodySchema = RequestFormData<"/v1/speech/asr", "post">;
export type SpeechAsrResponse = ResponseJson<"/v1/speech/asr", "post", 200>;
export async function apiSpeechAsr(cfg: ApiConfig, formData: FormData): Promise<SpeechAsrResponse> {
  // multipart/form-data; keep runtime behavior stable by accepting FormData.
  // Requires X-Space-Id
  return await postForm<SpeechAsrResponse>(cfg, stripV1("/v1/speech/asr"), formData);
}

export type SpeechTtsRequest = RequestFormUrlEncoded<"/v1/speech/tts", "post">;
export type SpeechTtsResponse = ResponseJson<"/v1/speech/tts", "post", 200>;
export async function apiSpeechTts(cfg: ApiConfig, body: SpeechTtsRequest): Promise<SpeechTtsResponse> {
  // application/x-www-form-urlencoded (per OpenAPI)
  // Requires X-Space-Id
  return await postUrlEncoded<SpeechTtsResponse>(cfg, stripV1("/v1/speech/tts"), body as any, true);
}

export type SpeechTtsFileRequest = RequestFormUrlEncoded<"/v1/speech/tts/file", "post">;
export async function apiSpeechTtsFile(cfg: ApiConfig, body: SpeechTtsFileRequest) {
  // application/x-www-form-urlencoded (per OpenAPI) -> binary audio
  // Requires X-Space-Id
  return await postUrlEncodedBinary(cfg, stripV1("/v1/speech/tts/file"), body as any, "audio/*", true);
}

export type QueryAnswerVoiceBodySchema = RequestFormData<"/v1/query/answer/voice", "post">;
export type QueryAnswerVoiceResponse = ResponseJson<"/v1/query/answer/voice", "post", 200>;
export async function apiQueryAnswerVoice(cfg: ApiConfig, formData: FormData): Promise<QueryAnswerVoiceResponse> {
  // multipart/form-data; keep runtime behavior stable by accepting FormData.
  // Requires X-Space-Id
  return await postForm<QueryAnswerVoiceResponse>(cfg, stripV1("/v1/query/answer/voice"), formData);
}


/** ----------------------------
 *  Speech TTS Merge (export helpers)
 *  ---------------------------- */

export type SpeechTtsMergeRequest = RequestJson<"/v1/speech/tts/merge", "post">;
export type SpeechTtsMergeResponse = ResponseJson<"/v1/speech/tts/merge", "post", 200>;
export async function apiSpeechTtsMerge(cfg: ApiConfig, body: SpeechTtsMergeRequest): Promise<SpeechTtsMergeResponse> {
  // application/json -> JSON response with audio_url (stored as asset)
  // Requires X-Space-Id
  return await postJson<SpeechTtsMergeResponse>(cfg, stripV1("/v1/speech/tts/merge"), body, true);
}

export type SpeechTtsMergeFileRequest = RequestJson<"/v1/speech/tts/merge/file", "post">;
export async function apiSpeechTtsMergeFile(cfg: ApiConfig, body: SpeechTtsMergeFileRequest): Promise<BinaryResult> {
  // application/json -> audio/wav (direct download, no asset record)
  // Requires X-Space-Id
  return await postBinary(cfg, stripV1("/v1/speech/tts/merge/file"), body, "audio/wav");
}

/** ----------------------------
 *  Export
 *  ---------------------------- */

export type ExportPdfRequest = RequestJson<"/v1/export/pdf", "post">;
export async function apiExportPdf(cfg: ApiConfig, body: ExportPdfRequest): Promise<BinaryResult> {
  // application/json -> application/pdf
  // Requires X-Space-Id
  return await postBlob(cfg, stripV1("/v1/export/pdf"), body);
}


/** ----------------------------
 *  Query / Answer
 *  ---------------------------- */
// --- Query typed wrappers (docs/images/search) ---
// English: These endpoints require space header; keep behavior stable by passing `true`.

export type QueryDocsRequest = RequestJson<"/v1/query/docs", "post">;
export type QueryDocsResponse = ResponseJson<"/v1/query/docs", "post", 200>;
export async function apiQueryDocs(cfg: ApiConfig, body: QueryDocsRequest): Promise<QueryDocsResponse> {
  return await postJson<QueryDocsResponse>(cfg, stripV1("/v1/query/docs"), body, true);
}

export type QueryImagesRequest = RequestJson<"/v1/query/images", "post">;
export type QueryImagesResponse = ResponseJson<"/v1/query/images", "post", 200>;
export async function apiQueryImages(cfg: ApiConfig, body: QueryImagesRequest): Promise<QueryImagesResponse> {
  return await postJson<QueryImagesResponse>(cfg, stripV1("/v1/query/images"), body, true);
}

export type QuerySearchRequest = RequestJson<"/v1/query/search", "post">;
export type QuerySearchResponse = ResponseJson<"/v1/query/search", "post", 200>;
export async function apiQuerySearch(cfg: ApiConfig, body: QuerySearchRequest): Promise<QuerySearchResponse> {
  return await postJson<QuerySearchResponse>(cfg, stripV1("/v1/query/search"), body, true);
}

export type QueryAnswerRequest = RequestJson<"/v1/query/answer", "post">;
export type QueryAnswerResponse = ResponseJson<"/v1/query/answer", "post", 200>;
export async function apiQueryAnswer(cfg: ApiConfig, body: QueryAnswerRequest): Promise<QueryAnswerResponse> {
  return await postJson<QueryAnswerResponse>(cfg, stripV1("/v1/query/answer"), body);
}

// --- Streaming (SSE) ---
// English: We keep the existing SSE implementation in src/api.ts, and only add typed wrappers here.
// This avoids changing UI streaming behavior while still enforcing request schemas.

export type QueryAnswerStreamRequest = RequestJson<"/v1/query/answer/stream", "post">;
export async function apiQueryAnswerStream(
  cfg: ApiConfig,
  body: QueryAnswerStreamRequest,
  onEvent?: (eventName: string, data: any) => void,
  signal?: AbortSignal
): Promise<void> {
  return await streamSSE(cfg, stripV1("/v1/query/answer/stream"), body, onEvent, signal);
}

export type QueryAnswerVoiceStreamBodySchema = RequestFormData<"/v1/query/answer/voice/stream", "post">;
export async function apiQueryAnswerVoiceStream(
  cfg: ApiConfig,
  formData: FormData,
  onEvent?: (eventName: string, data: any) => void,
  signal?: AbortSignal
): Promise<void> {
  return await streamSSEForm(cfg, stripV1("/v1/query/answer/voice/stream"), formData, onEvent, signal);
}

/** ----------------------------
 *  Person Editing (canonical persons + mappings)
 *  ---------------------------- */

export type ListPersonsQuery = QueryParams<"/v1/persons", "get">;
export type PersonsListResponse = ResponseJson<"/v1/persons", "get", 200>;
export async function apiListPersons(cfg: ApiConfig, query?: ListPersonsQuery): Promise<PersonsListResponse> {
  const path = stripV1(`/v1/persons${toQueryString(query as any)}`);
  return await getJson<PersonsListResponse>(cfg, path, {}, true);
}

export type CreatePersonRequest = RequestJson<"/v1/persons", "post">;
export type CreatePersonResponse = ResponseJson<"/v1/persons", "post", 200>;
export async function apiCreatePerson(cfg: ApiConfig, body: CreatePersonRequest): Promise<CreatePersonResponse> {
  return await postJson<CreatePersonResponse>(cfg, stripV1("/v1/persons"), body, true);
}

export type UpdatePersonRequest = RequestJson<"/v1/persons/{person_id}", "patch">;
export type UpdatePersonResponse = ResponseJson<"/v1/persons/{person_id}", "patch", 200>;
export async function apiUpdatePerson(cfg: ApiConfig, personId: string, body: UpdatePersonRequest): Promise<UpdatePersonResponse> {
  const path = stripV1(`/v1/persons/${encodeURIComponent(personId)}`);
  return await patchJson<UpdatePersonResponse>(cfg, path, body, true);
}

export type ListPersonAssetsQuery = QueryParams<"/v1/persons/{person_id}/assets", "get">;
export type ListPersonAssetsResponse = ResponseJson<"/v1/persons/{person_id}/assets", "get", 200>;
export async function apiListPersonAssets(
  cfg: ApiConfig,
  personId: string,
  query?: ListPersonAssetsQuery
): Promise<ListPersonAssetsResponse> {
  const path = stripV1(`/v1/persons/${encodeURIComponent(personId)}/assets${toQueryString(query as any)}`);
  return await getJson<ListPersonAssetsResponse>(cfg, path, {}, true);
}

export type MergePersonRequest = RequestJson<"/v1/persons/{target_person_id}/merge", "post">;
export type MergePersonResponse = ResponseJson<"/v1/persons/{target_person_id}/merge", "post", 200>;
export async function apiMergePerson(cfg: ApiConfig, targetPersonId: string, body: MergePersonRequest): Promise<MergePersonResponse> {
  const path = stripV1(`/v1/persons/${encodeURIComponent(targetPersonId)}/merge`);
  return await postJson<MergePersonResponse>(cfg, path, body, true);
}

export type UndoMergePersonResponse = ResponseJson<"/v1/persons/{source_person_id}/merge/undo", "post", 200>;
export async function apiUndoMergePerson(cfg: ApiConfig, sourcePersonId: string): Promise<UndoMergePersonResponse> {
  const path = stripV1(`/v1/persons/${encodeURIComponent(sourcePersonId)}/merge/undo`);
  return await postJson<UndoMergePersonResponse>(cfg, path, undefined, true);
}

export type DeletePersonQuery = QueryParams<"/v1/persons/{person_id}", "delete">;
export type DeletePersonResponse = ResponseJson<"/v1/persons/{person_id}", "delete", 200>;
export async function apiDeletePerson(
  cfg: ApiConfig,
  personId: string,
  query?: DeletePersonQuery
): Promise<DeletePersonResponse> {
  const path = stripV1(`/v1/persons/${encodeURIComponent(personId)}${toQueryString(query as any)}`);
  return await deleteNoBody<DeletePersonResponse>(cfg, path, true);
}

export type AssignClusterPersonRequest = RequestJson<"/v1/people/{cluster_id}/assign", "post">;
export type AssignClusterPersonResponse = ResponseJson<"/v1/people/{cluster_id}/assign", "post", 200>;
export async function apiAssignClusterPerson(
  cfg: ApiConfig,
  clusterId: string,
  body: AssignClusterPersonRequest
): Promise<AssignClusterPersonResponse> {
  const path = stripV1(`/v1/people/${encodeURIComponent(clusterId)}/assign`);
  return await postJson<AssignClusterPersonResponse>(cfg, path, body, true);
}

export type UnassignClusterPersonResponse = ResponseJson<"/v1/people/{cluster_id}/assign", "delete", 200>;
export async function apiUnassignClusterPerson(cfg: ApiConfig, clusterId: string): Promise<UnassignClusterPersonResponse> {
  const path = stripV1(`/v1/people/${encodeURIComponent(clusterId)}/assign`);
  return await deleteNoBody<UnassignClusterPersonResponse>(cfg, path, true);
}
/** ----------------------------
 *  Legacy People clusters + IMM face sync
 *  ---------------------------- */

// IMM face clustering / sync / prune
export type ImmRunFaceClusteringRequest = RequestJson<"/v1/imm/face/clustering/run", "post">;
export type ImmRunFaceClusteringResponse = ResponseJson<"/v1/imm/face/clustering/run", "post", 200>;
export async function apiImmRunFaceClustering(
  cfg: ApiConfig,
  body: ImmRunFaceClusteringRequest
): Promise<ImmRunFaceClusteringResponse> {
  return await postJson<ImmRunFaceClusteringResponse>(cfg, stripV1("/v1/imm/face/clustering/run"), body, true);
}

export type ImmSyncFacesRequest = RequestJson<"/v1/imm/face/sync", "post">;
export type ImmSyncFacesResponse = ResponseJson<"/v1/imm/face/sync", "post", 200>;
export async function apiImmSyncFaces(cfg: ApiConfig, body: ImmSyncFacesRequest): Promise<ImmSyncFacesResponse> {
  return await postJson<ImmSyncFacesResponse>(cfg, stripV1("/v1/imm/face/sync"), body, true);
}

export type ImmPruneFaceClustersRequest = RequestJson<"/v1/imm/face/prune", "post">;
export type ImmPruneFaceClustersResponse = ResponseJson<"/v1/imm/face/prune", "post", 200>;
export async function apiImmPruneFaceClusters(
  cfg: ApiConfig,
  body: ImmPruneFaceClustersRequest
): Promise<ImmPruneFaceClustersResponse> {
  return await postJson<ImmPruneFaceClustersResponse>(cfg, stripV1("/v1/imm/face/prune"), body, true);
}

// Legacy /people cluster endpoints (provider clusters)
export type ListPeopleClustersQuery = QueryParams<"/v1/people", "get">;
export type ListPeopleClustersResponse = ResponseJson<"/v1/people", "get", 200>;
export async function apiListPeopleClusters(cfg: ApiConfig, query?: ListPeopleClustersQuery): Promise<ListPeopleClustersResponse> {
  const path = stripV1(`/v1/people${toQueryString(query as any)}`);
  return await getJson<ListPeopleClustersResponse>(cfg, path, {}, true);
}

export type UpdatePeopleLabelRequest = RequestJson<"/v1/people/{cluster_id}", "patch">;
export type UpdatePeopleLabelResponse = ResponseJson<"/v1/people/{cluster_id}", "patch", 200>;
export async function apiUpdatePeopleLabel(
  cfg: ApiConfig,
  clusterId: string,
  body: UpdatePeopleLabelRequest
): Promise<UpdatePeopleLabelResponse> {
  const path = stripV1(`/v1/people/${encodeURIComponent(clusterId)}`);
  return await patchJson<UpdatePeopleLabelResponse>(cfg, path, body, true);
}

export type ListAssetsForPeopleClusterQuery = QueryParams<"/v1/people/{cluster_id}/assets", "get">;
export type ListAssetsForPeopleClusterResponse = ResponseJson<"/v1/people/{cluster_id}/assets", "get", 200>;
export async function apiListAssetsForPeopleCluster(
  cfg: ApiConfig,
  clusterId: string,
  query?: ListAssetsForPeopleClusterQuery
): Promise<ListAssetsForPeopleClusterResponse> {
  const path = stripV1(`/v1/people/${encodeURIComponent(clusterId)}/assets${toQueryString(query as any)}`);
  return await getJson<ListAssetsForPeopleClusterResponse>(cfg, path, {}, true);
}

export type OverrideAssetFaceRequest = RequestJson<"/v1/asset-faces/{asset_id}/{cluster_id}/{figure_id}/override", "put">;
export type OverrideAssetFaceResponse = ResponseJson<"/v1/asset-faces/{asset_id}/{cluster_id}/{figure_id}/override", "put", 200>;
export async function apiOverrideAssetFace(
  cfg: ApiConfig,
  assetId: string,
  clusterId: string,
  figureId: string,
  body: OverrideAssetFaceRequest
): Promise<OverrideAssetFaceResponse> {
  const path = stripV1(`/v1/asset-faces/${encodeURIComponent(assetId)}/${encodeURIComponent(clusterId)}/${encodeURIComponent(figureId)}/override`);
  return await putJson<OverrideAssetFaceResponse>(cfg, path, body, true);
}

export type DeleteAssetFaceOverrideResponse = ResponseJson<"/v1/asset-faces/{asset_id}/{cluster_id}/{figure_id}/override", "delete", 200>;
export async function apiDeleteAssetFaceOverride(
  cfg: ApiConfig,
  assetId: string,
  clusterId: string,
  figureId: string
): Promise<DeleteAssetFaceOverrideResponse> {
  const path = stripV1(`/v1/asset-faces/${encodeURIComponent(assetId)}/${encodeURIComponent(clusterId)}/${encodeURIComponent(figureId)}/override`);
  return await deleteNoBody<DeleteAssetFaceOverrideResponse>(cfg, path, true);
}

export type GetAssetPeopleResponse = ResponseJson<"/v1/assets/{asset_id}/people", "get", 200>;
export async function apiGetAssetPeople(cfg: ApiConfig, assetId: string): Promise<GetAssetPeopleResponse> {
  const path = stripV1(`/v1/assets/${encodeURIComponent(assetId)}/people`);
  return await getJson<GetAssetPeopleResponse>(cfg, path, {}, true);
}

export type ManualTagRequest = RequestJson<"/v1/assets/{asset_id}/people/manual", "post">;
export type ManualTagResponse = ResponseJson<"/v1/assets/{asset_id}/people/manual", "post", 200>;
export async function apiAddManualAssetPerson(
  cfg: ApiConfig,
  assetId: string,
  body: ManualTagRequest
): Promise<ManualTagResponse> {
  const path = stripV1(`/v1/assets/${encodeURIComponent(assetId)}/people/manual`);
  return await postJson<ManualTagResponse>(cfg, path, body, true);
}

export type ManualUntagResponse = ResponseJson<"/v1/assets/{asset_id}/people/manual/{person_id}", "delete", 200>;
export async function apiRemoveManualAssetPerson(
  cfg: ApiConfig,
  assetId: string,
  personId: string
): Promise<ManualUntagResponse> {
  const path = stripV1(`/v1/assets/${encodeURIComponent(assetId)}/people/manual/${encodeURIComponent(personId)}`);
  return await deleteNoBody<ManualUntagResponse>(cfg, path, true);
}

export type FacesRebuildRequest = RequestJson<"/v1/faces/rebuild", "post">;
export type FacesRebuildResponse = ResponseJson<"/v1/faces/rebuild", "post", 200>;
export async function apiFacesRebuild(cfg: ApiConfig, body: FacesRebuildRequest): Promise<FacesRebuildResponse> {
  return await postJson<FacesRebuildResponse>(cfg, stripV1("/v1/faces/rebuild"), body, true);
}
// =====================
// Admin (global) endpoints
// =====================

export type AdminRebuildContentResponse = ResponseJson<"/v1/admin/rebuild/content", "post", 200>;
export async function apiAdminRebuildContent(cfg: ApiConfig): Promise<AdminRebuildContentResponse> {
  return await postNoBody<AdminRebuildContentResponse>(
    cfg,
    stripV1("/v1/admin/rebuild/content"),
    false
  );
}

export type AdminRebuildImagesResponse = ResponseJson<"/v1/admin/rebuild/images", "post", 200>;
export async function apiAdminRebuildImages(cfg: ApiConfig): Promise<AdminRebuildImagesResponse> {
  return await postNoBody<AdminRebuildImagesResponse>(
    cfg,
    stripV1("/v1/admin/rebuild/images"),
    false
  );
}

export type AdminRebuildCaptionsResponse = ResponseJson<"/v1/admin/rebuild/captions", "post", 200>;
export async function apiAdminRebuildCaptions(cfg: ApiConfig): Promise<AdminRebuildCaptionsResponse> {
  return await postNoBody<AdminRebuildCaptionsResponse>(
    cfg,
    stripV1("/v1/admin/rebuild/captions"),
    false
  );
}

export type AdminRebuildDocumentPeopleResponse = ResponseJson<"/v1/admin/rebuild/document-people", "post", 200>;
export async function apiAdminRebuildDocumentPeople(cfg: ApiConfig): Promise<AdminRebuildDocumentPeopleResponse> {
  return await postNoBody<AdminRebuildDocumentPeopleResponse>(
    cfg,
    stripV1("/v1/admin/rebuild/document-people"),
    false
  );
}

export type AdminRebuildPeopleResponse = ResponseJson<"/v1/admin/rebuild/people", "post", 200>;
export async function apiAdminRebuildPeople(
  cfg: ApiConfig,
  space_id?: string
): Promise<AdminRebuildPeopleResponse> {
  const qp: QueryParams<"/v1/admin/rebuild/people", "post"> = { space_id };
  return await postNoBody<AdminRebuildPeopleResponse>(
    cfg,
    stripV1("/v1/admin/rebuild/people") + toQueryString(qp),
    false
  );
}

export type AdminPeopleIndexHealthResponse = ResponseJson<"/v1/admin/people/index/health", "get", 200>;
export async function apiAdminPeopleIndexHealth(
  cfg: ApiConfig,
  sample_size?: number,
  space_id?: string
): Promise<AdminPeopleIndexHealthResponse> {
  const qp: QueryParams<"/v1/admin/people/index/health", "get"> = { sample_size, space_id };
  return await getJson<AdminPeopleIndexHealthResponse>(
    cfg,
    stripV1("/v1/admin/people/index/health") + toQueryString(qp),
    {},
    false
  );
}

export type AdminCleanupAudioResponse = ResponseJson<"/v1/admin/cleanup/audio", "post", 200>;
export async function apiAdminCleanupAudio(
  cfg: ApiConfig,
  dry_run: boolean,
  limit?: number
): Promise<AdminCleanupAudioResponse> {
  const qp: QueryParams<"/v1/admin/cleanup/audio", "post"> = { dry_run, limit };
  return await postNoBody<AdminCleanupAudioResponse>(
    cfg,
    stripV1("/v1/admin/cleanup/audio") + toQueryString(qp),
    false
  );
}


// =====================
// Admin Meta-RAG Debug (Phase4)
// =====================

export type AdminMetaRagRecentQuery = QueryParams<"/v1/admin/meta-rag/recent", "get">;
export type AdminMetaRagRecentResponse = ResponseJson<"/v1/admin/meta-rag/recent", "get", 200>;
export async function apiAdminMetaRagRecent(
  cfg: ApiConfig,
  query?: AdminMetaRagRecentQuery
): Promise<AdminMetaRagRecentResponse> {
  const qp: AdminMetaRagRecentQuery = (query ?? {}) as AdminMetaRagRecentQuery;
  return await getJson<AdminMetaRagRecentResponse>(
    cfg,
    stripV1("/v1/admin/meta-rag/recent") + toQueryString(qp),
    {},
    false
  );
}

export type AdminMetaRagGetResponse = ResponseJson<"/v1/admin/meta-rag/{debug_id}", "get", 200>;
export async function apiAdminMetaRagGet(
  cfg: ApiConfig,
  debug_id: string
): Promise<AdminMetaRagGetResponse> {
  return await getJson<AdminMetaRagGetResponse>(
    cfg,
    stripV1(`/v1/admin/meta-rag/${encodeURIComponent(debug_id)}`),
    {},
    false
  );
}

export type AdminMetaRagClearResponse = ResponseJson<"/v1/admin/meta-rag/clear", "post", 200>;
export async function apiAdminMetaRagClear(cfg: ApiConfig): Promise<AdminMetaRagClearResponse> {
  return await postNoBody<AdminMetaRagClearResponse>(
    cfg,
    stripV1("/v1/admin/meta-rag/clear"),
    false
  );
}

export type AdminListUsersResponse = ResponseJson<"/v1/admin/users", "get", 200>;
export async function apiAdminListUsers(
  cfg: ApiConfig,
  q?: string,
  limit?: number
): Promise<AdminListUsersResponse> {
  const qp: QueryParams<"/v1/admin/users", "get"> = { q, limit };
  return await getJson<AdminListUsersResponse>(
    cfg,
    stripV1("/v1/admin/users") + toQueryString(qp),
    {},
    false
  );
}

export type AdminGetUserResponse = ResponseJson<"/v1/admin/users/{user_id}", "get", 200>;
export async function apiAdminGetUser(cfg: ApiConfig, user_id: string): Promise<AdminGetUserResponse> {
  return await getJson<AdminGetUserResponse>(
    cfg,
    stripV1(`/v1/admin/users/${encodeURIComponent(user_id)}`),
    {},
    false
  );
}

export type AdminDisableUserResponse = ResponseJson<"/v1/admin/users/{user_id}/disable", "post", 200>;
export async function apiAdminDisableUser(
  cfg: ApiConfig,
  user_id: string,
  reason?: string
): Promise<AdminDisableUserResponse> {
  const qp: QueryParams<"/v1/admin/users/{user_id}/disable", "post"> = { reason };
  return await postNoBody<AdminDisableUserResponse>(
    cfg,
    stripV1(`/v1/admin/users/${encodeURIComponent(user_id)}/disable`) + toQueryString(qp),
    false
  );
}

export type AdminEnableUserResponse = ResponseJson<"/v1/admin/users/{user_id}/enable", "post", 200>;
export async function apiAdminEnableUser(cfg: ApiConfig, user_id: string): Promise<AdminEnableUserResponse> {
  return await postNoBody<AdminEnableUserResponse>(
    cfg,
    stripV1(`/v1/admin/users/${encodeURIComponent(user_id)}/enable`),
    false
  );
}

export type AdminGrantGlobalAdminResponse = ResponseJson<"/v1/admin/users/{user_id}/grant_global_admin", "post", 200>;
export async function apiAdminGrantGlobalAdmin(
  cfg: ApiConfig,
  userId: string
): Promise<AdminGrantGlobalAdminResponse> {
  const path = stripV1(`/v1/admin/users/${encodeURIComponent(userId)}/grant_global_admin`);
  return await postNoBody<AdminGrantGlobalAdminResponse>(cfg, path, false);
}


export type AdminRevokeGlobalAdminResponse = ResponseJson<"/v1/admin/users/{user_id}/revoke_global_admin", "post", 200>;
export async function apiAdminRevokeGlobalAdmin(
  cfg: ApiConfig,
  userId: string
): Promise<AdminRevokeGlobalAdminResponse> {
  const path = stripV1(`/v1/admin/users/${encodeURIComponent(userId)}/revoke_global_admin`);
  return await postNoBody<AdminRevokeGlobalAdminResponse>(cfg, path, false);
}


export type AdminDeleteUserResponse = ResponseJson<"/v1/admin/users/{user_id}", "delete", 200>;
export async function apiAdminDeleteUser(
  cfg: ApiConfig,
  user_id: string,
  hard = false
): Promise<AdminDeleteUserResponse> {
  const qp: QueryParams<"/v1/admin/users/{user_id}", "delete"> = { hard };
  return await deleteNoBody<AdminDeleteUserResponse>(
    cfg,
    stripV1(`/v1/admin/users/${encodeURIComponent(user_id)}`) + toQueryString(qp),
    false
  );
}

export type ListSpaceDocumentsResponse = ResponseJson<
    "/v1/spaces/{space_id}/documents",
    "get",
    200
>;
export async function apiListSpaceDocuments(
    cfg: ApiConfig,
    spaceId: string
): Promise<ListSpaceDocumentsResponse> {
  const path = stripV1(`/v1/spaces/${encodeURIComponent(spaceId)}/documents`);
  return await getJson<ListSpaceDocumentsResponse>({ ...cfg, spaceId }, path, {}, true);
}

/** Get all chunks (original text) for a document. */
export type DocumentChunksResponse = {
  ok: boolean;
  document_id: string;
  chunks: { chunk_id: string; chunk_index: number; text: string }[];
};
export async function apiGetDocumentChunks(
    cfg: ApiConfig,
    documentId: string
): Promise<DocumentChunksResponse> {
  const path = stripV1(`/v1/documents/${encodeURIComponent(documentId)}/chunks`);
  return await getJson<DocumentChunksResponse>(cfg, path, {}, true);
}

/** Update the caption of an asset. */
export async function apiUpdateAssetCaption(
    cfg: ApiConfig,
    assetId: string,
    caption: string
): Promise<{ ok: boolean; asset_id: string; caption: string }> {
  const path = stripV1(`/v1/assets/${encodeURIComponent(assetId)}`);
  return await patchJson(cfg, path, { caption }, true);
}

/** Update the text content of a document (re-chunks and re-embeds). */
export async function apiUpdateDocumentText(
    cfg: ApiConfig,
    documentId: string,
    text: string
): Promise<{ ok: boolean; document_id: string }> {
  const path = stripV1(`/v1/documents/${encodeURIComponent(documentId)}`);
  return await patchJson(cfg, path, { text }, true);
}

export type ListSpaceAssetsResponse = ResponseJson<
    "/v1/spaces/{space_id}/assets",
    "get",
    200
>;
export type ListSpaceAssetsParams = QueryParams<"/v1/spaces/{space_id}/assets", "get">;
export async function apiListSpaceAssets(
    cfg: ApiConfig,
    spaceId: string,
    params?: ListSpaceAssetsParams
): Promise<ListSpaceAssetsResponse> {
  const path = stripV1(`/v1/spaces/${encodeURIComponent(spaceId)}/assets`);
  const qp: ListSpaceAssetsParams = params || {};
  return await getJson<ListSpaceAssetsResponse>({ ...cfg, spaceId }, path + toQueryString(qp), {}, true);
}

export async function apiListAllSpaceAssets(
    cfg: ApiConfig,
    spaceId: string,
    params?: ListSpaceAssetsParams
): Promise<ListSpaceAssetsResponse> {
  const pageSize = 500;
  const items: any[] = [];
  let offset = Number(params?.offset || 0);
  let dbTotal: number | null = null;
  let lastResp: ListSpaceAssetsResponse | null = null;

  while (true) {
    const resp = await apiListSpaceAssets(cfg, spaceId, {
      ...(params || {}),
      include_total: true,
      limit: pageSize,
      offset,
    });

    lastResp = resp;
    const pageItems = Array.isArray(resp?.items) ? resp.items : [];
    items.push(...pageItems);

    const total = Number(resp?.db_total);
    if (Number.isFinite(total)) dbTotal = total;

    offset += pageItems.length;
    if (pageItems.length === 0) break;
    if (dbTotal !== null && offset >= dbTotal) break;
    if (pageItems.length < pageSize) break;
  }

  return {
    ...(lastResp || {}),
    ok: lastResp?.ok ?? true,
    space_id: lastResp?.space_id ?? spaceId,
    db_total: dbTotal,
    limit: pageSize,
    offset: Number(params?.offset || 0),
    returned: items.length,
    items,
  } as ListSpaceAssetsResponse;
}

export type PurgeSpaceResponse = ResponseJson<
    "/v1/spaces/{space_id}/purge",
    "delete",
    200
>;

export async function apiPurgeSpace(
    cfg: ApiConfig,
    space_id: string
): Promise<PurgeSpaceResponse> {
  return await deleteNoBody<PurgeSpaceResponse>(
      cfg,
      stripV1(`/v1/spaces/${encodeURIComponent(space_id)}/purge`),
      false
  );
}
/** ----------------------------
 *  Stories
 *  ---------------------------- */

export type StoryListResponse = ResponseJson<"/v1/stories", "get", 200>;
export async function apiListStories(cfg: ApiConfig): Promise<StoryListResponse> {
  return await getJson<StoryListResponse>(cfg, stripV1("/v1/stories"), {}, true);
}

export type StoryCreateRequest = RequestJson<"/v1/stories", "post">;
export type StoryCreateResponse = ResponseJson<"/v1/stories", "post", 200>;
export async function apiCreateStory(
    cfg: ApiConfig,
    body: StoryCreateRequest
): Promise<StoryCreateResponse> {
  return await postJson<StoryCreateResponse>(cfg, stripV1("/v1/stories"), body, true);
}

export type StoryDetailResponse = ResponseJson<"/v1/stories/{story_id}", "get", 200>;
export async function apiGetStoryDetail(
    cfg: ApiConfig,
    storyId: string
): Promise<StoryDetailResponse> {
  return await getJson<StoryDetailResponse>(
      cfg,
      stripV1(`/v1/stories/${encodeURIComponent(storyId)}`),
      {},
      true
  );
}

export type StoryUpdateRequest = RequestJson<"/v1/stories/{story_id}", "patch">;
export type StoryUpdateResponse = ResponseJson<"/v1/stories/{story_id}", "patch", 200>;
export async function apiUpdateStory(
    cfg: ApiConfig,
    storyId: string,
    body: StoryUpdateRequest
): Promise<StoryUpdateResponse> {
  return await patchJson<StoryUpdateResponse>(
      cfg,
      stripV1(`/v1/stories/${encodeURIComponent(storyId)}`),
      body,
      true
  );
}

export type DeleteStoryResponse = ResponseJson<"/v1/stories/{story_id}", "delete", 200>;
export async function apiDeleteStory(
    cfg: ApiConfig,
    storyId: string
): Promise<DeleteStoryResponse> {
  return await deleteNoBody<DeleteStoryResponse>(
      cfg,
      stripV1(`/v1/stories/${encodeURIComponent(storyId)}`),
      true
  );
}

export type StoryAddAssetRequest = RequestJson<"/v1/stories/{story_id}/assets", "post">;
export type StoryAddAssetResponse = ResponseJson<"/v1/stories/{story_id}/assets", "post", 200>;
export async function apiAddAssetToStory(
    cfg: ApiConfig,
    storyId: string,
    body: StoryAddAssetRequest
): Promise<StoryAddAssetResponse> {
  return await postJson<StoryAddAssetResponse>(
      cfg,
      stripV1(`/v1/stories/${encodeURIComponent(storyId)}/assets`),
      body,
      true
  );
}

export type RemoveStoryAssetResponse = ResponseJson<
    "/v1/stories/{story_id}/assets/{asset_id}",
    "delete",
    200
>;
export async function apiRemoveAssetFromStory(
    cfg: ApiConfig,
    storyId: string,
    assetId: string
): Promise<RemoveStoryAssetResponse> {
  return await deleteNoBody<RemoveStoryAssetResponse>(
      cfg,
      stripV1(
          `/v1/stories/${encodeURIComponent(storyId)}/assets/${encodeURIComponent(assetId)}`
      ),
      true
  );
}

export type StoryAddDocumentRequest = RequestJson<"/v1/stories/{story_id}/documents", "post">;
export type StoryAddDocumentResponse = ResponseJson<
    "/v1/stories/{story_id}/documents",
    "post",
    200
>;
export async function apiAddDocumentToStory(
    cfg: ApiConfig,
    storyId: string,
    body: StoryAddDocumentRequest
): Promise<StoryAddDocumentResponse> {
  return await postJson<StoryAddDocumentResponse>(
      cfg,
      stripV1(`/v1/stories/${encodeURIComponent(storyId)}/documents`),
      body,
      true
  );
}

export type RemoveStoryDocumentResponse = ResponseJson<
    "/v1/stories/{story_id}/documents/{document_id}",
    "delete",
    200
>;
export async function apiRemoveDocumentFromStory(
    cfg: ApiConfig,
    storyId: string,
    documentId: string
): Promise<RemoveStoryDocumentResponse> {
  return await deleteNoBody<RemoveStoryDocumentResponse>(
      cfg,
      stripV1(
          `/v1/stories/${encodeURIComponent(storyId)}/documents/${encodeURIComponent(documentId)}`
      ),
      true
  );
}
