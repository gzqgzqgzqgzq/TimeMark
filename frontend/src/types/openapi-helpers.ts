// src/types/openapi-helpers.ts
// Type-only helpers for extracting request/response shapes from OpenAPI-generated types.

import type { paths } from "./api";

export type Paths = paths;
export type HttpMethod = "get" | "post" | "put" | "delete" | "patch";

export type Operation<
    P extends keyof Paths,
    M extends keyof Paths[P] & HttpMethod
> = Paths[P][M];

type Responses<
    P extends keyof Paths,
    M extends keyof Paths[P] & HttpMethod
> = Operation<P, M> extends { responses: infer R } ? R : never;

export type QueryParams<
    P extends keyof Paths,
    M extends keyof Paths[P] & HttpMethod
> = Operation<P, M> extends { parameters: infer PM }
    ? PM extends { query?: infer Q }
        ? Q
        : never
    : never;

export type HeaderParams<
    P extends keyof Paths,
    M extends keyof Paths[P] & HttpMethod
> = Operation<P, M> extends { parameters: infer PM }
    ? PM extends { header?: infer H }
        ? H
        : never
    : never;

export type RequestJson<
    P extends keyof Paths,
    M extends keyof Paths[P] & HttpMethod
> = Operation<P, M> extends { requestBody: infer RB }
    ? RB extends { content: infer C }
        ? C extends { "application/json": infer T }
            ? T
            : never
        : never
    : never;

export type RequestFormData<
    P extends keyof Paths,
    M extends keyof Paths[P] & HttpMethod
> = Operation<P, M> extends { requestBody: infer RB }
    ? RB extends { content: infer C }
        ? C extends { "multipart/form-data": infer T }
            ? T
            : never
        : never
    : never;

export type RequestFormUrlEncoded<
    P extends keyof Paths,
    M extends keyof Paths[P] & HttpMethod
> = Operation<P, M> extends { requestBody: infer RB }
    ? RB extends { content: infer C }
        ? C extends { "application/x-www-form-urlencoded": infer T }
            ? T
            : never
        : never
    : never;

export type ResponseJson<
    P extends keyof Paths,
    M extends keyof Paths[P] & HttpMethod,
    Code extends keyof NonNullable<Responses<P, M>>
> = NonNullable<Responses<P, M>>[Code] extends { content: infer C }
    ? C extends { "application/json": infer T }
        ? T
        : never
    : never;