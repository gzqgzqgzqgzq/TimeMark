// src/contract/authNormalize.ts
// Normalize legacy/variant auth responses into a stable shape.
// Keep behavior compatible; do not assume backend already follows the final contract.

export type SpaceSummary = {
    space_id: string;
    name: string;
    role: string | null;
};

export type AuthSessionPatch = {
    access_token?: string;
    refresh_token?: string;
    refresh_expires_at?: string | number | null;
    active_space_id?: string | null;
    spaces?: SpaceSummary[];
};

export function normalizeAuthSession(raw: unknown): AuthSessionPatch {
    const r = (raw ?? {}) as any;
    const out: AuthSessionPatch = {};

    if (typeof r.access_token === "string") out.access_token = r.access_token;
    if (typeof r.refresh_token === "string") out.refresh_token = r.refresh_token;

    if (typeof r.refresh_expires_at === "string" || typeof r.refresh_expires_at === "number") {
        out.refresh_expires_at = r.refresh_expires_at;
    }

    const sid =
        r.active_space_id ||
        r.space_id ||
        (Array.isArray(r.spaces) ? r.spaces?.[0]?.space_id : undefined);

    if (typeof sid === "string") out.active_space_id = sid;

    const arr = r?.spaces || r?.results || r?.items || [];
    if (Array.isArray(arr)) {
        const normalized = arr
            .map((x: any) => ({
                space_id: (x?.space_id || x?.id || "").toString(),
                name: (x?.name || x?.title || x?.space_id || x?.id || "").toString(),
                role: (x?.role || x?.member_role || null) as string | null,
            }))
            .filter((x) => !!x.space_id);

        out.spaces = normalized;
    } else {
        out.spaces = [];
    }

    return out;
}