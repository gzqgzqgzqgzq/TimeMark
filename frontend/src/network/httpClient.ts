// src/network/httpClient.ts

// @ts-ignore – JS module, no TS declarations
import { getStoredAccessToken, getStoredActiveSpaceId, tryRefreshToken } from "../utils/tokenRefresh.js";

export type ResponseType = "auto" | "json" | "text" | "blob";

export type RetryOptions =
    | number
    | {
  enabled?: boolean;
  retries?: number;
  baseDelayMs?: number;
  maxDelayMs?: number;
};

export type HttpRequestError = Error & {
  status: number;
  method: string;
  url: string;
  data: any;
  isNetworkError: boolean;
  retryable: boolean;
  cause?: any;
};

export type BuildAuthHeadersArgs = {
  apiKey?: string;
  apiKeyHeader?: string;
  spaceId?: string;
  includeSpace?: boolean;
  extra?: Record<string, string>;
};

export type RequestArgs = {
  url: string;
  method?: string;
  headers?: HeadersInit;
  body?: BodyInit | null;
  responseType?: ResponseType;
  retry?: RetryOptions;
  signal?: AbortSignal;
  includeResponse?: boolean;
};

function stripTrailingSlash(v: any) {
  return String(v || "").replace(/\/+$/, "");
}

function isAbsoluteUrl(v: any) {
  return /^https?:\/\//i.test(String(v || ""));
}

function parseRetryOptions(retry: RetryOptions | undefined) {
  if (!retry) return { enabled: false, retries: 0, baseDelayMs: 250, maxDelayMs: 2000 };
  if (typeof retry === "number") {
    return { enabled: retry > 0, retries: Math.max(0, retry), baseDelayMs: 250, maxDelayMs: 2000 };
  }
  return {
    enabled: !!retry.enabled,
    retries: Math.max(0, Number(retry.retries ?? 0)),
    baseDelayMs: Math.max(0, Number(retry.baseDelayMs ?? 250)),
    maxDelayMs: Math.max(0, Number(retry.maxDelayMs ?? 2000)),
  };
}

function canRetryByStatus(status: number) {
  return status === 429 || status >= 500;
}

function toErrorMessage(data: any, fallback: string) {
  if (data && typeof data === "object") {
    if (typeof (data as any).detail === "string" && (data as any).detail) return (data as any).detail;
    if ((data as any).detail && typeof (data as any).detail === "object") {
      const msg = (data as any).detail.message;
      if (typeof msg === "string" && msg) return msg;
    }
    if (typeof (data as any).message === "string" && (data as any).message) return (data as any).message;
  }
  if (typeof data === "string" && data) return data;
  return fallback;
}

function createError({
                       message,
                       status = 0,
                       method = "GET",
                       url = "",
                       data = null,
                       isNetworkError = false,
                       retryable = false,
                       cause = undefined,
                     }: {
  message: string;
  status?: number;
  method?: string;
  url?: string;
  data?: any;
  isNetworkError?: boolean;
  retryable?: boolean;
  cause?: any;
}): HttpRequestError {
  const err = new Error(message) as HttpRequestError;
  err.name = "HttpRequestError";
  err.status = status;
  err.method = method;
  err.url = url;
  err.data = data;
  err.isNetworkError = isNetworkError;
  err.retryable = retryable;
  if (cause) err.cause = cause;
  return err;
}

async function parseJsonSafe(text: string) {
  if (!text) return null;
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

async function parseResponse(res: Response, responseType: ResponseType = "auto") {
  if (responseType === "blob") return await res.blob();
  if (responseType === "text") return await res.text();
  if (responseType === "json") {
    const text = await res.text();
    return parseJsonSafe(text);
  }

  const ct = String(res.headers.get("content-type") || "").toLowerCase();
  if (ct.includes("application/json")) {
    const text = await res.text();
    return parseJsonSafe(text);
  }
  if (ct.startsWith("text/") || ct.includes("xml") || ct.includes("javascript")) {
    return await res.text();
  }
  if (res.status === 204) return null;
  return await res.blob();
}

async function sleep(ms: number) {
  if (ms <= 0) return;
  await new Promise((resolve) => setTimeout(resolve, ms));
}

export function buildRequestUrl(baseUrl: string, pathOrUrl: string) {
  if (isAbsoluteUrl(pathOrUrl)) return String(pathOrUrl);
  const base = stripTrailingSlash(baseUrl);
  const path = String(pathOrUrl || "");
  if (!base) return path;
  return `${base}${path.startsWith("/") ? "" : "/"}${path}`;
}

function hasHeader(headers: Record<string, string>, name: string) {
  const target = String(name || "").toLowerCase();
  return Object.keys(headers || {}).some((k) => k.toLowerCase() === target);
}

function normalizeBearerValue(value: any) {
  const v = String(value || "").trim();
  if (!v) return "";
  return /^Bearer\s+/i.test(v) ? v : `Bearer ${v}`;
}

export function buildAuthHeaders({
                                   apiKey = "",
                                   apiKeyHeader = "",
                                   spaceId = "",
                                   includeSpace = true,
                                   extra = {},
                                 }: BuildAuthHeadersArgs = {}) {
  const h: Record<string, string> = { ...(extra || {}) };
  const headerName = String(apiKeyHeader || "").trim();
  const headerValue = String(apiKey || "").trim();

  // English: JWT is now the single normal auth mechanism. Prefer an explicit
  // Authorization value if a caller provides one; otherwise read the persisted login session.
  let authValue = "";
  if (headerName.toLowerCase() === "authorization" && headerValue) {
    authValue = normalizeBearerValue(headerValue);
  } else {
    const stored = getStoredAccessToken();
    if (stored) authValue = normalizeBearerValue(stored);
  }

  if (authValue && !hasHeader(h, "Authorization")) {
    h["Authorization"] = authValue;
  }

  // Compatibility only: preserve a non-Authorization custom header when a caller
  // intentionally passed one. Backend auth no longer relies on this path.
  if (headerName && headerValue && headerName.toLowerCase() !== "authorization" && !hasHeader(h, headerName)) {
    h[headerName] = headerValue;
  }

  const sid = String(spaceId || getStoredActiveSpaceId() || "").trim();
  if (includeSpace && sid && !hasHeader(h, "X-Space-Id")) h["X-Space-Id"] = sid;
  return h;
}

/**
 * Clone the given headers and replace the Authorization value with a new token.
 * Returns null if the original headers don't carry an Authorization entry.
 */
function patchAuthHeader(headers: any, newToken: string): Record<string, string> | null {
  if (!newToken) return null;

  // Headers as a plain object (most common case in this codebase).
  if (headers && typeof headers === "object" && !Array.isArray(headers) && !(headers instanceof Headers)) {
    const keys = Object.keys(headers);
    const authKey = keys.find((k) => k.toLowerCase() === "authorization");
    if (!authKey) return null;
    return { ...headers, [authKey]: `Bearer ${newToken}` };
  }

  // Headers instance.
  if (headers instanceof Headers) {
    if (!headers.has("Authorization")) return null;
    const h: Record<string, string> = {};
    headers.forEach((v, k) => { h[k] = v; });
    h["Authorization"] = `Bearer ${newToken}`;
    return h;
  }

  // Array of [key, value] pairs.
  if (Array.isArray(headers)) {
    let found = false;
    const h: Record<string, string> = {};
    for (const [k, v] of headers) {
      if (String(k).toLowerCase() === "authorization") {
        h[k] = `Bearer ${newToken}`;
        found = true;
      } else {
        h[k] = v;
      }
    }
    return found ? h : null;
  }

  return null;
}

function withLatestStoredAuthHeader(headers: any): HeadersInit {
  const latest = getStoredAccessToken();
  if (!latest) return headers;
  return patchAuthHeader(headers, latest) || headers;
}

function shouldTryRefresh(url: string) {
  const path = String(url || "").toLowerCase();
  // Avoid recursive or unnecessary refresh attempts on auth endpoints themselves.
  return !(
    path.includes("/auth/login") ||
    path.includes("/auth/register") ||
    path.includes("/auth/refresh")
  );
}

// Overloads keep runtime behavior unchanged, but provide TS hints for callers.
export async function request<T = any>(args: RequestArgs & { includeResponse?: false }): Promise<T>;
export async function request<T = any>(
    args: RequestArgs & { includeResponse: true }
): Promise<{ data: T; response: Response }>;
export async function request<T = any>({
                                         url,
                                         method = "GET",
                                         headers = {},
                                         body = undefined,
                                         responseType = "auto",
                                         retry = undefined,
                                         signal = undefined,
                                         includeResponse = false,
                                       }: any = {}): Promise<any> {
  const m = String(method || "GET").toUpperCase();
  const retryCfg = parseRetryOptions(retry);
  const canRetry = retryCfg.enabled && m === "GET";

  let attempt = 0;
  let lastError: any = null;
  let refreshed = false; // only attempt token refresh once per request
  let requestHeaders: HeadersInit = withLatestStoredAuthHeader(headers);

  while (true) {
    try {
      requestHeaders = withLatestStoredAuthHeader(requestHeaders);
      const res = await fetch(url, { method: m, headers: requestHeaders, body, signal });
      const data = await parseResponse(res, responseType);

      if (!res.ok) {
        // --- 401 auto-refresh: intercept before throwing ---
        if (res.status === 401 && !refreshed && shouldTryRefresh(url)) {
          refreshed = true;
          const newToken = await tryRefreshToken();
          if (newToken) {
            // Patch the Authorization header and retry immediately.
            const h = patchAuthHeader(requestHeaders, newToken);
            if (h) {
              requestHeaders = h;
              const retryRes = await fetch(url, { method: m, headers: requestHeaders, body, signal });
              const retryData = await parseResponse(retryRes, responseType);
              if (retryRes.ok) {
                return includeResponse ? { data: retryData, response: retryRes } : retryData;
              }
              // If the retry also failed, fall through to normal error handling.
              throw createError({
                message: toErrorMessage(retryData, `${m} ${url} failed (${retryRes.status})`),
                status: retryRes.status,
                method: m,
                url,
                data: retryData,
                isNetworkError: false,
                retryable: canRetryByStatus(retryRes.status),
              });
            }
          }
          // Refresh failed → fall through to throw the original 401 error.
        }

        const retryable = canRetryByStatus(res.status);
        const err = createError({
          message: toErrorMessage(data, `${m} ${url} failed (${res.status})`),
          status: res.status,
          method: m,
          url,
          data,
          isNetworkError: false,
          retryable,
        });

        if (canRetry && retryable && attempt < retryCfg.retries) {
          attempt += 1;
          const delay = Math.min(retryCfg.baseDelayMs * 2 ** (attempt - 1), retryCfg.maxDelayMs);
          await sleep(delay);
          continue;
        }
        throw err;
      }

      return includeResponse ? { data, response: res } : data;
    } catch (e: any) {
      // Pass through normalized HTTP errors.
      if (e?.name === "HttpRequestError") throw e;
      // Abort should not be wrapped as retryable/network errors.
      if (e?.name === "AbortError") throw e;

      const err = createError({
        message: e?.message || `${m} ${url} network error`,
        status: 0,
        method: m,
        url,
        data: null,
        isNetworkError: true,
        retryable: true,
        cause: e,
      });
      lastError = err;

      if (canRetry && attempt < retryCfg.retries) {
        attempt += 1;
        const delay = Math.min(retryCfg.baseDelayMs * 2 ** (attempt - 1), retryCfg.maxDelayMs);
        await sleep(delay);
        continue;
      }
      throw lastError;
    }
  }
}

export async function openStream({
                                   url,
                                   method = "GET",
                                   headers = {},
                                   body = undefined,
                                   retry = undefined,
                                   signal = undefined,
                                 }: any = {}): Promise<Response> {
  const m = String(method || "GET").toUpperCase();
  const retryCfg = parseRetryOptions(retry);
  const canRetry = retryCfg.enabled && m === "GET";
  let attempt = 0;
  let refreshed = false;
  let requestHeaders: HeadersInit = withLatestStoredAuthHeader(headers);

  while (true) {
    try {
      requestHeaders = withLatestStoredAuthHeader(requestHeaders);
      const res = await fetch(url, { method: m, headers: requestHeaders, body, signal });
      if (!res.ok) {
        // --- 401 auto-refresh for streams ---
        if (res.status === 401 && !refreshed && shouldTryRefresh(url)) {
          refreshed = true;
          const newToken = await tryRefreshToken();
          if (newToken) {
            const h = patchAuthHeader(requestHeaders, newToken);
            if (h) {
              requestHeaders = h;
              const retryRes = await fetch(url, { method: m, headers: requestHeaders, body, signal });
              if (retryRes.ok) return retryRes;
            }
          }
        }

        const data = await parseResponse(res, "auto");
        const retryable = canRetryByStatus(res.status);
        const err = createError({
          message: toErrorMessage(data, `${m} ${url} failed (${res.status})`),
          status: res.status,
          method: m,
          url,
          data,
          isNetworkError: false,
          retryable,
        });
        if (canRetry && retryable && attempt < retryCfg.retries) {
          attempt += 1;
          const delay = Math.min(retryCfg.baseDelayMs * 2 ** (attempt - 1), retryCfg.maxDelayMs);
          await sleep(delay);
          continue;
        }
        throw err;
      }
      return res;
    } catch (e: any) {
      if (e?.name === "HttpRequestError" || e?.name === "AbortError") throw e;
      const err = createError({
        message: e?.message || `${m} ${url} network error`,
        status: 0,
        method: m,
        url,
        data: null,
        isNetworkError: true,
        retryable: true,
        cause: e,
      });
      if (canRetry && attempt < retryCfg.retries) {
        attempt += 1;
        const delay = Math.min(retryCfg.baseDelayMs * 2 ** (attempt - 1), retryCfg.maxDelayMs);
        await sleep(delay);
        continue;
      }
      throw err;
    }
  }
}
