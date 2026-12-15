// src/api.ts
import { buildAuthHeaders, buildRequestUrl, openStream, request } from "./network/httpClient";

export type ApiConfig = {
  apiPrefix?: string;
  apiKey?: string;
  apiKeyHeader?: string;
  spaceId?: string;
};

export type BlobResult = {
  blob: Blob;
  objectUrl: string;
  contentType: string;
};

export type BinaryResult = {
  blob: Blob;
  objectUrl: string;
  contentType: string;
  filename: string;
};

function resolveUrl(cfg: ApiConfig | undefined, pathOrUrl: string) {
  if (String(pathOrUrl || "").startsWith("http")) return String(pathOrUrl);

  const prefix = String(cfg?.apiPrefix || "");
  if (prefix && String(pathOrUrl || "").startsWith(prefix)) {
    return String(pathOrUrl);
  }
  return buildRequestUrl(prefix, pathOrUrl);
}

function baseHeaders(cfg: ApiConfig | undefined, extra: Record<string, string> = {}, includeSpace = true) {
  return buildAuthHeaders({
    apiKey: cfg?.apiKey || "",
    apiKeyHeader: cfg?.apiKeyHeader || "",
    spaceId: cfg?.spaceId || "",
    includeSpace,
    extra,
  });
}

export async function postJson<T = any>(
    cfg: ApiConfig,
    path: string,
    body: any,
    includeSpace = true,
    extraHeaders: Record<string, string> = {}
): Promise<T> {
  const url = resolveUrl(cfg, path);
  return await request<T>({
    url,
    method: "POST",
    headers: baseHeaders(
        cfg,
        { "Content-Type": "application/json", ...(extraHeaders || {}) },
        includeSpace
    ),
    body: JSON.stringify(body),
    responseType: "auto",
  });
}


export async function postNoBody<T = any>(
    cfg: ApiConfig,
    path: string,
    includeSpace = true,
    extraHeaders: Record<string, string> = {}
): Promise<T> {
  const url = resolveUrl(cfg, path);
  return await request<T>({
    url,
    method: "POST",
    headers: baseHeaders(cfg, { ...(extraHeaders || {}) }, includeSpace),
    responseType: "auto",
  });
}


export async function getJson<T = any>(
    cfg: ApiConfig,
    pathOrUrl: string,
    extraHeaders: Record<string, string> = {},
    includeSpace = true
): Promise<T> {
  const url = resolveUrl(cfg, pathOrUrl);
  return await request<T>({
    url,
    method: "GET",
    headers: baseHeaders(cfg, extraHeaders, includeSpace),
    responseType: "auto",
  });
}

export async function patchJson<T = any>(
    cfg: ApiConfig,
    path: string,
    body: any,
    includeSpace = true,
    extraHeaders: Record<string, string> = {}
): Promise<T> {
  const url = resolveUrl(cfg, path);
  return await request<T>({
    url,
    method: "PATCH",
    headers: baseHeaders(
        cfg,
        { "Content-Type": "application/json", ...(extraHeaders || {}) },
        includeSpace
    ),
    body: body === undefined ? undefined : JSON.stringify(body),
    responseType: "auto",
  });
}

export async function putJson<T = any>(
    cfg: ApiConfig,
    path: string,
    body: any,
    includeSpace = true,
    extraHeaders: Record<string, string> = {}
): Promise<T> {
  const url = resolveUrl(cfg, path);
  return await request<T>({
    url,
    method: "PUT",
    headers: baseHeaders(
        cfg,
        { "Content-Type": "application/json", ...(extraHeaders || {}) },
        includeSpace
    ),
    body: body === undefined ? undefined : JSON.stringify(body),
    responseType: "auto",
  });
}

export async function deleteJson<T = any>(
    cfg: ApiConfig,
    path: string,
    body: any = undefined,
    includeSpace = true,
    extraHeaders: Record<string, string> = {}
): Promise<T> {
  const url = resolveUrl(cfg, path);
  const headers = body === undefined
      ? baseHeaders(cfg, { ...(extraHeaders || {}) }, includeSpace)
      : baseHeaders(cfg, { "Content-Type": "application/json", ...(extraHeaders || {}) }, includeSpace);

  return await request<T>({
    url,
    method: "DELETE",
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    responseType: "auto",
  });
}

export async function deleteNoBody<T = any>(
    cfg: ApiConfig,
    path: string,
    includeSpace = true,
    extraHeaders: Record<string, string> = {}
): Promise<T> {
  const url = resolveUrl(cfg, path);
  return await request<T>({
    url,
    method: "DELETE",
    headers: baseHeaders(cfg, { ...(extraHeaders || {}) }, includeSpace),
    responseType: "auto",
  });
}

export async function postForm<T = any>(cfg: ApiConfig, path: string, formData: FormData): Promise<T> {
  const url = resolveUrl(cfg, path);
  return await request<T>({
    url,
    method: "POST",
    headers: baseHeaders(cfg),
    body: formData,
    responseType: "auto",
  });
}


export async function postUrlEncoded<T = any>(
    cfg: ApiConfig,
    path: string,
    body: Record<string, any> | URLSearchParams,
    includeSpace = true,
    extraHeaders: Record<string, string> = {}
): Promise<T> {
  const url = resolveUrl(cfg, path);

  const params = body instanceof URLSearchParams ? body : new URLSearchParams();
  if (!(body instanceof URLSearchParams)) {
    for (const [k, v] of Object.entries(body || {})) {
      if (v === undefined || v === null || v === "") continue;
      params.set(k, String(v));
    }
  }

  return await request<T>({
    url,
    method: "POST",
    headers: baseHeaders(
        cfg,
        { "Content-Type": "application/x-www-form-urlencoded", ...(extraHeaders || {}) },
        includeSpace
    ),
    body: params.toString(),
    responseType: "auto",
  });
}

export async function postUrlEncodedBinary(
    cfg: ApiConfig,
    path: string,
    body: Record<string, any> | URLSearchParams,
    accept = "*/*",
    includeSpace = true
): Promise<BinaryResult> {
  const url = resolveUrl(cfg, path);

  const params = body instanceof URLSearchParams ? body : new URLSearchParams();
  if (!(body instanceof URLSearchParams)) {
    for (const [k, v] of Object.entries(body || {})) {
      if (v === undefined || v === null || v === "") continue;
      params.set(k, String(v));
    }
  }

  const { data: blob, response } = await request<Blob>({
    url,
    method: "POST",
    headers: baseHeaders(cfg, {
      "Content-Type": "application/x-www-form-urlencoded",
      Accept: accept,
    }, includeSpace),
    body: params.toString(),
    responseType: "blob",
    includeResponse: true,
  });

  const cd = response.headers.get("content-disposition") || "";
  let filename = "";
  const m = /filename="([^"]+)"/i.exec(cd) || /filename=([^;]+)/i.exec(cd);
  if (m) filename = (m[1] || "").trim();

  return {
    blob,
    objectUrl: URL.createObjectURL(blob),
    contentType: response.headers.get("content-type") || "",
    filename,
  };
}

export async function postBlob(cfg: ApiConfig, path: string, body: any): Promise<BinaryResult> {
  const url = resolveUrl(cfg, path);
  const { data: blob, response } = await request<Blob>({
    url,
    method: "POST",
    headers: baseHeaders(cfg, {
      "Content-Type": "application/json",
      Accept: "application/pdf",
    }),
    body: JSON.stringify(body),
    responseType: "blob",
    includeResponse: true,
  });

  const cd = response.headers.get("content-disposition") || "";
  let filename = "";
  const m = /filename="([^"]+)"/i.exec(cd) || /filename=([^;]+)/i.exec(cd);
  if (m) filename = (m[1] || "").trim();

  return {
    blob,
    objectUrl: URL.createObjectURL(blob),
    contentType: response.headers.get("content-type") || "",
    filename,
  };
}

export async function postBinary(cfg: ApiConfig, path: string, body: any, accept = "*/*"): Promise<BinaryResult> {
  const url = resolveUrl(cfg, path);
  const { data: blob, response } = await request<Blob>({
    url,
    method: "POST",
    headers: baseHeaders(cfg, {
      "Content-Type": "application/json",
      Accept: accept,
    }),
    body: JSON.stringify(body),
    responseType: "blob",
    includeResponse: true,
  });

  const cd = response.headers.get("content-disposition") || "";
  let filename = "";
  const m = /filename="([^"]+)"/i.exec(cd) || /filename=([^;]+)/i.exec(cd);
  if (m) filename = (m[1] || "").trim();

  return {
    blob,
    objectUrl: URL.createObjectURL(blob),
    contentType: response.headers.get("content-type") || "",
    filename,
  };
}

export async function postFormBinary(
    cfg: ApiConfig,
    path: string,
    formData: FormData,
    accept = "*/*"
): Promise<BinaryResult> {
  const url = resolveUrl(cfg, path);
  const { data: blob, response } = await request<Blob>({
    url,
    method: "POST",
    headers: baseHeaders(cfg, { Accept: accept }),
    body: formData,
    responseType: "blob",
    includeResponse: true,
  });

  const cd = response.headers.get("content-disposition") || "";
  let filename = "";
  const m = /filename="([^"]+)"/i.exec(cd) || /filename=([^;]+)/i.exec(cd);
  if (m) filename = (m[1] || "").trim();

  return {
    blob,
    objectUrl: URL.createObjectURL(blob),
    contentType: response.headers.get("content-type") || "",
    filename,
  };
}

export async function getBlob(cfg: ApiConfig, pathOrUrl: string): Promise<BlobResult> {
  const url = resolveUrl(cfg, pathOrUrl);
  const { data: blob, response } = await request<Blob>({
    url,
    method: "GET",
    headers: baseHeaders(cfg),
    responseType: "blob",
    includeResponse: true,
  });

  return {
    blob,
    objectUrl: URL.createObjectURL(blob),
    contentType: response.headers.get("content-type") || "",
  };
}

/**
 * Stream SSE via fetch (supports custom headers).
 * Backend emits: event: <name>\ndata: <json>\n\n
 */
export async function streamSSE(
    cfg: ApiConfig,
    path: string,
    payload: any,
    onEvent?: (eventName: string, data: any) => void,
    signal?: AbortSignal
): Promise<void> {
  const url = resolveUrl(cfg, path);
  const res = await openStream({
    url,
    method: "POST",
    headers: baseHeaders(cfg, {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    }),
    body: JSON.stringify(payload),
    signal,
  });

  const reader = res.body!.getReader();
  const decoder = new TextDecoder("utf-8");

  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });

    let idx: number;
    while ((idx = buffer.indexOf("\n\n")) >= 0) {
      const frame = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);

      let eventName = "message";
      const dataLines: string[] = [];

      for (const rawLine of frame.split("\n")) {
        const line = rawLine.replace(/\r$/, "");
        if (!line || line.startsWith(":")) continue;
        if (line.startsWith("event:")) {
          eventName = line.slice("event:".length).trim();
        } else if (line.startsWith("data:")) {
          dataLines.push(line.slice("data:".length).trim());
        }
      }

      const dataText = dataLines.join("\n");
      if (!dataText) continue;

      let data: any;
      try {
        data = JSON.parse(dataText);
      } catch {
        data = dataText;
      }

      onEvent?.(eventName, data);
    }
  }
}

/**
 * Stream SSE via fetch (supports custom headers) using multipart/form-data.
 * Useful for endpoints that accept file upload (e.g. voice -> ASR -> RAG streaming).
 */
export async function streamSSEForm(
    cfg: ApiConfig,
    path: string,
    formData: FormData,
    onEvent?: (eventName: string, data: any) => void,
    signal?: AbortSignal
): Promise<void> {
  const url = resolveUrl(cfg, path);
  const res = await openStream({
    url,
    method: "POST",
    headers: baseHeaders(cfg, { Accept: "text/event-stream" }),
    body: formData,
    signal,
  });

  const reader = res.body!.getReader();
  const decoder = new TextDecoder("utf-8");

  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });

    let idx: number;
    while ((idx = buffer.indexOf("\n\n")) >= 0) {
      const frame = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);

      let eventName = "message";
      const dataLines: string[] = [];

      for (const rawLine of frame.split("\n")) {
        const line = rawLine.replace(/\r$/, "");
        if (!line || line.startsWith(":")) continue;
        if (line.startsWith("event:")) {
          eventName = line.slice("event:".length).trim();
        } else if (line.startsWith("data:")) {
          dataLines.push(line.slice("data:".length).trim());
        }
      }

      const dataText = dataLines.join("\n");
      if (!dataText) continue;

      let data: any;
      try {
        data = JSON.parse(dataText);
      } catch {
        data = dataText;
      }

      onEvent?.(eventName, data);
    }
  }
}