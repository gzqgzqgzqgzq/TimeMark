// src/composables/tester/query.js
import { normalizeQueryAnswer } from "../../contract/queryNormalize";
import {
  apiQueryDocs,
  apiQueryImages,
  apiQuerySearch,
  apiQueryAnswer,
} from "../../apiContract";

/**
 * Query endpoints (docs/images/search/answer).
 * English: Only migrate the API calling layer; keep UI state logic unchanged.
 */
export function createQuery(ctx) {
  async function doQueryDocs() {
    try {
      const query = String(ctx.qdQuery?.value ?? "").trim();
      const top_k = Number(ctx.qdTopK?.value ?? 5);

      const res = await apiQueryDocs(ctx.cfg.value, { query, top_k });
      ctx.setOk(res);
    } catch (e) {
      ctx.setErr(e);
    }
  }

  async function doQueryImages() {
    try {
      const query = String(ctx.qiQuery?.value ?? "").trim();
      const top_k = Number(ctx.qiTopK?.value ?? 5);

      const res = await apiQueryImages(ctx.cfg.value, { query, top_k });

      // Keep behavior stable: normalize + preload to guarantee asset_id etc.
      const norm = normalizeQueryAnswer(res);
      await ctx.preloadImages(norm.images);

      ctx.setOk(norm);
    } catch (e) {
      ctx.setErr(e);
    }
  }

  async function doQuerySearch() {
    try {
      const query = String(ctx.qsQuery?.value ?? "").trim();
      const top_k_text = Number(ctx.qsTopKText?.value ?? 5);
      const top_k_images = Number(ctx.qsTopKImages?.value ?? 5);

      const res = await apiQuerySearch(ctx.cfg.value, { query, top_k_text, top_k_images });

      // Keep behavior stable: normalize + preload
      const norm = normalizeQueryAnswer(res);
      await ctx.preloadImages(norm.images);

      ctx.setOk(norm);
    } catch (e) {
      ctx.setErr(e);
    }
  }

  async function doQueryAnswer() {
    try {
      const query = String(ctx.qaQuery?.value ?? "").trim();
      const top_k = Number(ctx.qaTopK?.value ?? 5);
      const include_reasoning = !!ctx.qaIncludeReasoning?.value;

      const res = await apiQueryAnswer(ctx.cfg.value, { query, top_k, include_reasoning });

      const norm = normalizeQueryAnswer(res);
      await ctx.preloadImages(norm.images);

      ctx.setOk(norm);
    } catch (e) {
      ctx.setErr(e);
    }
  }

  return {
    doQueryDocs,
    doQueryImages,
    doQuerySearch,
    doQueryAnswer,
  };
}
