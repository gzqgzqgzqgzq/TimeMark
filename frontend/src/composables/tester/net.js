/**
 * Low-level helpers: JSON parsing, URL building, auth headers, and request helpers.
 * This module also exports small utility functions used directly by components.
 */
import { buildAuthHeaders, buildRequestUrl, request } from "../../network/httpClient.js";

export function createNet(ctx) {
  function safeParseJson(s) {
    if (!s) return null;
    try {
      return JSON.parse(s);
    } catch {
      return null;
    }
  }

  function confirmTrailingSlashRemoved(p) {
    return p.endsWith("/") ? p.slice(0, -1) : p;
  }

  /**
   * If backend returns url like "/v1/assets/xxx" and apiPrefix is "/v1",
   * strip the prefix before passing into getBlob (which will prepend apiPrefix).
   */
  function normalizePathForClient(pathOrUrl) {
    if (!pathOrUrl) return "";
    if (/^https?:\/\//i.test(pathOrUrl)) return pathOrUrl;

    const prefix = confirmTrailingSlashRemoved(ctx.apiPrefix.value || "");
    if (!prefix) return pathOrUrl;

    if (pathOrUrl.startsWith(prefix + "/")) return pathOrUrl.slice(prefix.length);
    return pathOrUrl;
  }

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      // ignore if clipboard is unavailable
    }
  }

  function clearLast() {
    ctx.globalError.value = "";
    ctx.lastJson.value = null;
    // Audio preview cleanup lives in previews module
    if (typeof ctx.clearAudioPreview === "function") ctx.clearAudioPreview();
  }

  function buildUrl(path) {
    return buildRequestUrl(ctx.apiPrefix.value || "", path);
  }

  function authHeaders(opts = {}) {
    return buildAuthHeaders({
      apiKey: ctx.apiKey.value,
      apiKeyHeader: ctx.apiKeyHeader.value,
      spaceId: ctx.spaceId.value,
      includeSpace: opts?.includeSpace !== false,
    });
  }

  async function requestNoBody(method, path, opts = undefined) {
    const url = buildUrl(path);
    return await request({
      url,
      method,
      headers: authHeaders(opts),
      responseType: "auto",
      retry: opts?.retry,
    });
  }

  async function requestJson(method, path, payload, opts = undefined) {
    const url = buildUrl(path);
    return await request({
      url,
      method,
      headers: {
        ...authHeaders(opts),
        "Content-Type": "application/json",
      },
      body: payload === undefined ? undefined : JSON.stringify(payload),
      responseType: "auto",
      retry: opts?.retry,
    });
  }

  return {
    safeParseJson,
    confirmTrailingSlashRemoved,
    normalizePathForClient,
    copyText,
    clearLast,
    buildUrl,
    authHeaders,
    requestNoBody,
    requestJson,
  };
}