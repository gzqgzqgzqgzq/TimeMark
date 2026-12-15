// src/contract/queryNormalize.ts
// Normalize query answer responses into a stable shape without breaking existing UI.
// Rules:
// - Do NOT overwrite existing canonical fields if present.
// - Fill missing fields using best-effort aliases.
// - Preserve all original fields by spreading raw objects.

export type NormalizedImageItem = {
    asset_id: string;
    canonical_id?: string | null;

    // total score + sub-scores (optional)
    score?: number;
    vec_score_norm?: number;
    caption_score?: number;
    caption_vec_score_norm?: number;
    face_score?: number;

    // metadata used by UI / export
    caption?: string;
    captured_at?: string;
    url?: string;
    mime?: string;

    // extra nested breakdown (non-breaking)
    score_breakdown?: Record<string, number>;

    // keep any extra fields from backend
    [k: string]: any;
};

export type NormalizedChunkItem = {
    chunk_id?: string;
    document_id?: string;
    score?: number;
    text?: string;
    content?: string;
    snippet?: string;
    [k: string]: any;
};

export type NormalizedQueryAnswer = {
    answer: string;
    chunks: NormalizedChunkItem[];
    images: NormalizedImageItem[];
    [k: string]: any;
};

function isObj(x: any): x is Record<string, any> {
    return x && typeof x === "object" && !Array.isArray(x);
}

function asArray<T = any>(x: any): T[] {
    return Array.isArray(x) ? x : [];
}

function pickFirstString(obj: any, keys: string[]): string | "" {
    if (!isObj(obj)) return "";
    for (const k of keys) {
        const v = obj[k];
        if (typeof v === "string" && v.trim()) return v;
    }
    return "";
}

function pickFirstNumber(obj: any, keys: string[]): number | undefined {
    if (!isObj(obj)) return undefined;
    for (const k of keys) {
        const v = obj[k];
        if (typeof v === "number" && Number.isFinite(v)) return v;
    }
    return undefined;
}

function deriveAssetId(it: any): string {
    if (!isObj(it)) return "";
    const direct =
        it.asset_id ||
        it.assetId ||
        it.id ||
        it.asset?.asset_id ||
        it.asset?.id ||
        it.asset_ref;

    return typeof direct === "string" ? direct : "";
}

function deriveCanonicalId(it: any): string {
    if (!isObj(it)) return "";
    const c =
        it.canonical_id ||
        it.canonicalId ||
        it.canonical_asset_id ||
        it.canonicalAssetId ||
        it.canonical_person_id ||
        it.canonicalPersonId;

    return typeof c === "string" ? c : "";
}

function normalizeImageItem(raw: any): NormalizedImageItem | null {
    if (!isObj(raw)) return null;

    const out: any = { ...raw };

    // asset_id (must)
    if (!out.asset_id) {
        const aid = deriveAssetId(raw);
        if (aid) out.asset_id = aid;
    }
    if (!out.asset_id) return null;

    // canonical_id (preserve if exists; otherwise fill)
    if (out.canonical_id === undefined) {
        const cid = deriveCanonicalId(raw);
        if (cid) out.canonical_id = cid;
    }

    // score (preserve if exists; otherwise fill)
    if (out.score === undefined) {
        const s = pickFirstNumber(raw, ["score", "total_score", "final_score", "combined_score"]);
        if (s !== undefined) out.score = s;
    }

    // sub-scores: preserve if exists; otherwise fill from common aliases / nested fields
    const nestedScores = isObj(raw.scores) ? raw.scores : null;

    if (out.vec_score_norm === undefined) {
        const v =
            pickFirstNumber(raw, ["vec_score_norm", "vec_score", "vector_score_norm"]) ??
            (nestedScores ? pickFirstNumber(nestedScores, ["vec", "vector", "vec_norm"]) : undefined);
        if (v !== undefined) out.vec_score_norm = v;
    }

    if (out.caption_score === undefined) {
        const c =
            pickFirstNumber(raw, ["caption_score", "cap_score"]) ??
            (nestedScores ? pickFirstNumber(nestedScores, ["caption", "cap"]) : undefined);
        if (c !== undefined) out.caption_score = c;
    }

    if (out.caption_vec_score_norm === undefined) {
        const cv =
            pickFirstNumber(raw, ["caption_vec_score_norm", "cap_vec_score_norm", "caption_vec"]) ??
            (nestedScores ? pickFirstNumber(nestedScores, ["caption_vec", "cap_vec"]) : undefined);
        if (cv !== undefined) out.caption_vec_score_norm = cv;
    }

    if (out.face_score === undefined) {
        const f =
            pickFirstNumber(raw, ["face_score", "face"]) ??
            (nestedScores ? pickFirstNumber(nestedScores, ["face"]) : undefined);
        if (f !== undefined) out.face_score = f;
    }

    // meta fields
    if (out.caption === undefined && typeof raw.caption === "string") out.caption = raw.caption;
    if (out.captured_at === undefined && typeof raw.captured_at === "string") out.captured_at = raw.captured_at;
    if (out.url === undefined && typeof raw.url === "string") out.url = raw.url;
    if (out.mime === undefined && typeof raw.mime === "string") out.mime = raw.mime;

    // add a non-breaking breakdown object (handy for future UI)
    const bd: Record<string, number> = {};
    if (typeof out.score === "number") bd.total = out.score;
    if (typeof out.vec_score_norm === "number") bd.vec = out.vec_score_norm;
    if (typeof out.caption_score === "number") bd.caption = out.caption_score;
    if (typeof out.caption_vec_score_norm === "number") bd.captionVec = out.caption_vec_score_norm;
    if (typeof out.face_score === "number") bd.face = out.face_score;
    if (Object.keys(bd).length && out.score_breakdown === undefined) out.score_breakdown = bd;

    return out as NormalizedImageItem;
}

function extractImages(raw: any): any[] {
    if (!isObj(raw)) return [];
    // prefer canonical "images"
    const cands: any[] = [];
    const direct = asArray(raw.images);
    if (direct.length) return direct;

    // common alternates
    cands.push(...asArray(raw.image_results));
    cands.push(...asArray(raw.assets));
    cands.push(...asArray(raw.items));
    cands.push(...asArray(raw.results));

    // nested alternates
    if (isObj(raw.retrieval)) {
        cands.push(...asArray(raw.retrieval.images));
        cands.push(...asArray(raw.retrieval.assets));
        cands.push(...asArray(raw.retrieval.results));
    }

    // keep only entries that look like image hits (have some id/url-ish fields)
    return cands.filter((x) => isObj(x) && (x.asset_id || x.assetId || x.id || x.url));
}

function normalizeChunks(raw: any): NormalizedChunkItem[] {
    if (!isObj(raw)) return [];
    const base = asArray(raw.chunks).length
        ? raw.chunks
        : asArray(raw.text_chunks).length
            ? raw.text_chunks
            : asArray(raw.passages).length
                ? raw.passages
                : asArray(raw.matches).length
                    ? raw.matches
                    : [];

    return asArray(base).map((it: any) => (isObj(it) ? { ...it } : it));
}

export function normalizeQueryAnswer(raw: any): NormalizedQueryAnswer {
    const base = isObj(raw) ? raw : { raw };

    // do not destroy raw keys; only add/patch stable keys
    const out: any = { ...base };

    // answer (best-effort) — only fill if missing
    if (out.answer === undefined) {
        out.answer = pickFirstString(base, [
            "answer",
            "answer_text",
            "output",
            "result",
            "text",
            "output_text",
        ]);
    }
    if (typeof out.answer !== "string") out.answer = String(out.answer ?? "");

    // chunks — only fill if missing
    if (!Array.isArray(out.chunks)) out.chunks = normalizeChunks(base);

    // images — only fill if missing
    const rawImages = Array.isArray(out.images) ? out.images : extractImages(base);
    const normImages = rawImages
        .map((it: any) => normalizeImageItem(it))
        .filter((x: NormalizedImageItem | null): x is NormalizedImageItem => !!x);

    out.images = normImages;

    return out as NormalizedQueryAnswer;
}