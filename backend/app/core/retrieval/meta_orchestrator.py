# app/core/retrieval/meta_orchestrator.py
from __future__ import annotations


from app.core.retrieval.meta_debug import record_meta_rag_debug
import json
import time
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import settings
from app.core.utils.space import normalize_space_id
from app.core.retrieval.relation_resolver import build_retrieval_context, RetrievalContext

from app.core.retrieval.pipeline import (
    retrieve_chunks,
    retrieve_images,
    get_system_prompt,
    build_generation_system_prompt,
    enforce_citations_if_needed,
)
from app.core.providers.llm import get_chat_provider, get_small_chat_provider
from app.core.providers.vlm import get_vlm_provider

from .meta_types import (
    MetaTrace,
    MetaRetrievalPlan,
    MetaImageWeightProfile,
    MetaRouteDecision
)
from .meta_rules import (
    classify_query_rule_based,
    rewrite_query_rule_based,
    verify_pre_generation,
    verify_post_generation,
    build_evidence_stats,
)


def _now_ms() -> int:
    return int(time.time() * 1000)


def _safe_call_retrieve_chunks(query: str, *, top_k: int, space_id: str, user_id: str | None = None, retrieval_ctx: RetrievalContext | None = None):
    try:
        return retrieve_chunks(query, top_k=top_k, space_id=space_id, user_id=user_id, retrieval_ctx=retrieval_ctx)  # type: ignore
    except TypeError:
        return retrieve_chunks(query, top_k=top_k)


def _safe_call_retrieve_images(query: str, *, top_k: int, space_id: str, user_id: str | None = None, retrieval_ctx: RetrievalContext | None = None, weight_profile: Optional[Dict[str, float]] = None):
    try:
        return retrieve_images(query, top_k=top_k, space_id=space_id, user_id=user_id, retrieval_ctx=retrieval_ctx, weight_profile=weight_profile)  # type: ignore
    except TypeError:
        # Backward compatibility if retrieve_images() has old signature.
        try:
            return retrieve_images(query, top_k=top_k, space_id=space_id, user_id=user_id, retrieval_ctx=retrieval_ctx)  # type: ignore
        except TypeError:
            return retrieve_images(query, top_k=top_k)


def _to_dict_verifier(v) -> Dict[str, Any]:
    return {
        "ok": bool(getattr(v, "ok", False)),
        "confidence": float(getattr(v, "confidence", 0.0)),
        "reason_codes": list(getattr(v, "reason_codes", []) or []),
        "message": str(getattr(v, "message", "") or ""),
    }

_ALLOWED_ROUTES = {"text", "image", "person", "mixed"}


def _safe_json_extract(text: str) -> Dict[str, Any]:
    """
    English: Try to parse JSON from a raw LLM output.
    Supports raw JSON or JSON inside markdown/code fences.
    """
    s = (text or "").strip()
    if not s:
        return {}

    try:
        obj = json.loads(s)
        return obj if isinstance(obj, dict) else {}
    except Exception:
        pass

    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            obj = json.loads(s[start:end + 1])
            return obj if isinstance(obj, dict) else {}
        except Exception:
            return {}

    return {}


def _classify_query_with_llm(query: str) -> MetaRouteDecision:
    """
    English: Use the normal LLM provider to classify the query route.
    Return structured JSON only; fallback is handled by caller.
    """
    llm = get_small_chat_provider(purpose="classifier")

    system = (
        "You are a query routing classifier for a multimodal memory RAG system.\n"
        "Classify the user query into one route: text, image, person, or mixed.\n"
        "Return ONLY valid JSON with keys: route, reason.\n"
        "Use 'mixed' for memory/travel/recall style requests that may benefit from both images and text.\n"
        "Do not answer the user's question.\n"
    )

    user = (
        f"Query: {query}\n\n"
        "Return JSON only, example:\n"
        '{"route":"mixed","reason":"Travel/memory query likely needs image grounding and text context."}'
    )

    raw = llm.chat(system=system, user=user, context_chunks=[])
    obj = _safe_json_extract(raw)

    route = str(obj.get("route", "")).strip().lower()
    reason = str(obj.get("reason", "")).strip()

    if route not in _ALLOWED_ROUTES:
        raise ValueError(f"Invalid route from LLM classifier: {route!r}")

    return MetaRouteDecision(
        route=route,  # type: ignore[arg-type]
        reason=reason or "LLM classifier decision.",
    )


def _resolve_generation_policy(*, images_count: int) -> str:
    """
    English: Decide generator mode independently from retrieval route.
    Returns: 'vlm' | 'llm' | 'dual'
    """
    policy = str(getattr(settings, "meta_rag_generation_policy", "auto")).strip().lower()

    if policy == "always_vlm":
        # English: Try VLM whenever possible; fallback to LLM if no images/provider later.
        return "vlm"
    if policy == "always_llm":
        return "llm"
    if policy == "dual_if_images":
        return "dual" if int(images_count) > 0 else "llm"

    # English: auto (default fallback strategy)
    return "vlm" if int(images_count) > 0 else "llm"


def _prepare_images_for_vlm(images: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    English: Prepare/validate image inputs before VLM call.
    We do NOT resolve URLs here (provider can resolve oss/local path), but we record debug info.
    """
    prepared: List[Dict[str, Any]] = []
    missing_asset_id = 0
    missing_locator = 0
    has_url_count = 0
    has_path_count = 0
    asset_ids: List[str] = []

    for img in (images or []):
        if not isinstance(img, dict):
            continue

        aid = str(img.get("asset_id") or "").strip()
        if not aid:
            missing_asset_id += 1
            continue

        url = str(img.get("url") or "").strip()
        path = str(img.get("path") or "").strip()

        if url:
            has_url_count += 1
        if path:
            has_path_count += 1

        # English: VLM provider can resolve from url or path.
        if not url and not path:
            missing_locator += 1
            continue

        prepared.append(img)
        asset_ids.append(aid)

    debug = {
        "vlm_input_image_count": len(prepared),
        "vlm_input_asset_ids": asset_ids,
        "vlm_missing_asset_id_count": missing_asset_id,
        "vlm_missing_locator_count": missing_locator,
        "vlm_has_url_count": has_url_count,
        "vlm_has_path_count": has_path_count,
    }
    return prepared, debug

def _build_plan(route: str, *, top_k: int) -> MetaRetrievalPlan:
    base_top_k = max(1, int(top_k))
    vlm_image_max = int(getattr(settings, "vlm_image_max", 5))
    global_img_k = int(getattr(settings, "meta_rag_global_image_top_k", 0))
    global_img_k = max(0, min(global_img_k, vlm_image_max))

    if route == "text":
        # English: Even for text route, retrieve some images for VLM grounding if configured.
        img_k = global_img_k
        return MetaRetrievalPlan(
            policy="text_grounded" if img_k > 0 else "text_only",
            top_k_text=base_top_k,
            top_k_images=img_k,
            # English: plan.use_vlm is advisory; generator_mode will be resolved later anyway.
            use_vlm=bool(img_k > 0),
            image_weight_profile=(MetaImageWeightProfile(w_vec=0.60, w_face=0.10, w_cap=0.30, w_capvec=0.35) if img_k > 0 else None),
        )

    if route == "image":
        return MetaRetrievalPlan(
            policy="image_heavy",
            top_k_text=max(2, min(base_top_k, 4)),
            top_k_images=max(1, min(base_top_k + 1, vlm_image_max + 2)),
            use_vlm=True,
            image_weight_profile=MetaImageWeightProfile(w_vec=0.75, w_face=0.10, w_cap=0.20, w_capvec=0.30),
        )

    if route == "person":
        return MetaRetrievalPlan(
            policy="person_boost",
            top_k_text=max(2, min(base_top_k, 4)),
            top_k_images=max(2, min(base_top_k + 2, vlm_image_max + 3)),
            use_vlm=True,
            image_weight_profile=MetaImageWeightProfile(w_vec=0.55, w_face=0.45, w_cap=0.10, w_capvec=0.10),
        )

    # mixed / default
    return MetaRetrievalPlan(
        policy="balanced",
        top_k_text=base_top_k,
        top_k_images=max(1, min(base_top_k, vlm_image_max)),
        use_vlm=True,
            image_weight_profile=None,
    )


def _generate_answer(
    *,
    query_for_generation: str,
    chunks: List[Dict[str, Any]],
    images: List[Dict[str, Any]],
    generator_mode: str,
    retrieval_ctx: Optional[RetrievalContext] = None,
) -> Tuple[str, bool]:
    """
    English: Generate final answer using generator_mode independent of retrieval route.
    Returns (answer, used_vlm_actual).
    """
    mode = (generator_mode or "").strip().lower()
    system_prompt = build_generation_system_prompt(query_for_generation, retrieval_ctx=retrieval_ctx)

    # English: Treat 'dual' as VLM-first for now (can upgrade to true dual-stage later).
    prefer_vlm = mode in ("vlm", "dual")

    if prefer_vlm:
        vlm = get_vlm_provider()
        if vlm is not None and len(images or []) > 0:
            ans = vlm.chat_mm(
                system=system_prompt,
                user=query_for_generation,
                context_chunks=chunks,
                images=images,
            )
            return ans, True

    llm = get_chat_provider()
    ans = llm.chat(
        system=system_prompt,
        user=query_for_generation,
        context_chunks=chunks,
    )
    return ans, False

def prepare_meta_rag_for_stream(query: str, *, top_k: int, space_id: Optional[str] = None, user_id: Optional[str] = None, has_audio: bool = False) -> Dict[str, Any]:
    """Prepare Meta-RAG decisions + evidence for streaming generation.

    English:
    - Runs classify -> rewrite -> adaptive retrieval -> pre-verifier -> (optional) one retry -> generator policy resolution.
    - Does NOT call the model to generate the final answer. Streaming endpoints will do the generation step.
    - Returns a dict containing: space_id, query, query_retrieval, route, route_reason, retrieval_plan, chunks, images,
      images_for_generation, generator_mode, trace (partial), verifier_pre, evidence_stats, retry_count, vlm_debug.
    """
    sid = normalize_space_id(space_id)
    t0 = _now_ms()

    trace = MetaTrace(original_query=query)
    retry_count = 0
    retrieval_ctx = build_retrieval_context(space_id=sid, user_id=user_id, query=query)
    vlm_debug_info: Dict[str, Any] = {}
    generator_mode = "llm"

    # 1) classify
    t_classify_0 = _now_ms()
    classifier_enable = bool(getattr(settings, "meta_rag_classifier_enable", True))
    classifier_mode = str(getattr(settings, "meta_rag_classifier_mode", "rule")).strip().lower()

    if not classifier_enable:
        route_decision = MetaRouteDecision(route="mixed", reason="Classifier disabled by config.")
    else:
        try:
            if classifier_mode == "llm":
                route_decision = _classify_query_with_llm(query)
            else:
                route_decision = classify_query_rule_based(query, has_audio=has_audio)
        except Exception as e:
            # English: Fail-open fallback to rule-based classifier.
            try:
                route_decision = classify_query_rule_based(query, has_audio=has_audio)
                route_decision.reason = f"{route_decision.reason} (fallback: {type(e).__name__})"
            except Exception:
                route_decision = MetaRouteDecision(route="mixed", reason=f"Classifier fallback failed: {type(e).__name__}")

    trace.route = route_decision.route
    trace.route_reason = route_decision.reason
    t_classify_1 = _now_ms()

    # 2) rewrite (optional)
    t_rewrite_0 = _now_ms()
    rewrite_enable = bool(getattr(settings, "meta_rag_rewrite_enable", True))
    if rewrite_enable:
        rw = rewrite_query_rule_based(query, route_decision.route)
    else:
        rw = rewrite_query_rule_based(query, route_decision.route)
        rw.changed = False
        rw.rewritten_query = query
        rw.rewrite_type = "noop"
        rw.reason = "Rewrite disabled by config."

    # English: Keep streaming trace fields consistent with non-stream path.
    trace.rewritten_query = rw.rewritten_query
    trace.rewrite_changed = bool(rw.changed)
    trace.rewrite_type = str(rw.rewrite_type)
    trace.rewrite_reason = rw.reason
    t_rewrite_1 = _now_ms()

    q_retrieval = rw.rewritten_query if (rw and rw.changed) else query
    # English: Keep relation resolution based on the original user query.
    # The rewritten query may remove relation words such as "dad", so it must not replace retrieval_ctx.

    # 3) plan (adaptive retrieval budgets)
    t_plan_0 = _now_ms()
    plan = _build_plan(route_decision.route, top_k=top_k)

    # English: Optional per-request image rerank weight profile (Meta-RAG Phase3).
    wp: Optional[Dict[str, float]] = None
    if getattr(plan, "image_weight_profile", None) is not None:
        p = plan.image_weight_profile
        wp = {
            "w_vec": float(p.w_vec),
            "w_face": float(p.w_face),
            "w_cap": float(p.w_cap),
            "w_capvec": float(p.w_capvec),
        }

    trace.retrieval_plan = {
        "route": route_decision.route,
        "relation": retrieval_ctx.to_debug_dict(),
        "policy": plan.policy,
        "top_k_text": plan.top_k_text,
        "top_k_images": plan.top_k_images,
        "image_weight_profile": wp,
        "query_retrieval": q_retrieval,
        "use_vlm": bool(plan.use_vlm),
        "classifier_mode": (classifier_mode if classifier_enable else "disabled"),
        "generation_policy": str(getattr(settings, "meta_rag_generation_policy", "auto")).strip().lower(),
    }
    t_plan_1 = _now_ms()

    # 4) retrieval
    t_retrieval_0 = _now_ms()
    chunks = _safe_call_retrieve_chunks(q_retrieval, top_k=plan.top_k_text, space_id=sid, user_id=user_id, retrieval_ctx=retrieval_ctx)
    images = (
        _safe_call_retrieve_images(q_retrieval, top_k=plan.top_k_images, space_id=sid, user_id=user_id, retrieval_ctx=retrieval_ctx, weight_profile=wp)
        if plan.top_k_images > 0
        else []
    )
    t_retrieval_1 = _now_ms()

    # 5) pre-verify + evidence stats
    t_verify_pre_0 = _now_ms()
    v_pre = verify_pre_generation(
        route=route_decision.route,
        chunks=chunks,
        images=images,
        min_chunks_text=int(getattr(settings, "meta_rag_min_chunks_text_query", 1)),
        min_images_image=int(getattr(settings, "meta_rag_min_images_image_query", 1)),
    )
    trace.verifier_pre = _to_dict_verifier(v_pre)

    stats = build_evidence_stats(chunks, images)
    trace.evidence_stats = {
        "chunk_count": stats.chunk_count,
        "image_count": stats.image_count,
        "max_chunk_score": stats.max_chunk_score,
        "max_image_score": stats.max_image_score,
        "avg_chunk_score": stats.avg_chunk_score,
        "avg_image_score": stats.avg_image_score,
    }
    t_verify_pre_1 = _now_ms()

    # 6) bounded retry (at most 1)
    max_retry = max(0, int(getattr(settings, "meta_rag_max_retry", 1)))
    if (not v_pre.ok) and max_retry > 0:
        retry_count = 1
        trace.retry_count = retry_count
        trace.retry_trigger = ",".join(v_pre.reason_codes) if v_pre.reason_codes else "PRE_VERIFIER_FAIL"

        extra_text = max(1, int(getattr(settings, "meta_rag_retry_topk_text_delta", 3)))
        extra_img = max(1, int(getattr(settings, "meta_rag_retry_topk_image_delta", 2)))

        retry_top_k_text = max(1, plan.top_k_text + extra_text)
        retry_top_k_images = max(0, plan.top_k_images + extra_img)
        trace.retry_action = f"expand_topk(text:+{extra_text},image:+{extra_img})"

        chunks_retry = _safe_call_retrieve_chunks(q_retrieval, top_k=retry_top_k_text, space_id=sid, user_id=user_id, retrieval_ctx=retrieval_ctx)
        images_retry = (
            _safe_call_retrieve_images(q_retrieval, top_k=retry_top_k_images, space_id=sid, user_id=user_id, retrieval_ctx=retrieval_ctx, weight_profile=wp)
            if retry_top_k_images > 0
            else []
        )

        if (len(chunks_retry) + len(images_retry)) >= (len(chunks) + len(images)):
            chunks, images = chunks_retry, images_retry

        v_pre_2 = verify_pre_generation(
            route=route_decision.route,
            chunks=chunks,
            images=images,
            min_chunks_text=int(getattr(settings, "meta_rag_min_chunks_text_query", 1)),
            min_images_image=int(getattr(settings, "meta_rag_min_images_image_query", 1)),
        )
        trace.verifier_pre = _to_dict_verifier(v_pre_2)

        stats2 = build_evidence_stats(chunks, images)
        trace.evidence_stats = {
            "chunk_count": stats2.chunk_count,
            "image_count": stats2.image_count,
            "max_chunk_score": stats2.max_chunk_score,
            "max_image_score": stats2.max_image_score,
            "avg_chunk_score": stats2.avg_chunk_score,
            "avg_image_score": stats2.avg_image_score,
        }

    # 7) resolve generator mode + prepare images for VLM
    generation_policy_cfg = str(getattr(settings, "meta_rag_generation_policy", "dual_if_images")).strip().lower()
    generator_mode = _resolve_generation_policy(images_count=len(images or []))
    plan.use_vlm = generator_mode in ("vlm", "dual")

    images_for_generation = images
    if generator_mode in ("vlm", "dual"):
        images_for_generation, vlm_debug_info = _prepare_images_for_vlm(images)
    else:
        vlm_debug_info = {"vlm_input_image_count": 0, "vlm_input_asset_ids": [], "reason": "Generator mode is llm"}

    trace.retrieval_plan["generator_mode"] = generator_mode
    trace.retrieval_plan["vlm_debug"] = vlm_debug_info

    trace.timings_ms.update(
        {
            "classify": t_classify_1 - t_classify_0,
            "rewrite": t_rewrite_1 - t_rewrite_0,
            "plan": t_plan_1 - t_plan_0,
            "retrieval": t_retrieval_1 - t_retrieval_0,
            "verify_pre": t_verify_pre_1 - t_verify_pre_0,
            "prepare_total": _now_ms() - t0,
        }
    )

    # 8) Build a stream-friendly payload aligned with QueryAnswerResponse optional fields.
    strategy = {
        "route": route_decision.route,
        "policy": plan.policy,
        "generator_mode": generator_mode,
        "generation_policy": generation_policy_cfg,
        "used_vlm": None,  # unknown at prepare-time (no generation yet)
        "used_vlm_planned": bool(generator_mode in ("vlm", "dual")),
        "rewrite_changed": bool(rw.changed),
        "image_weight_profile": wp,
    }
    verifier = {"pre": trace.verifier_pre, "post": None}


    # English: Record a debug item for admin/demo (in-memory ring buffer).
    try:
        record_meta_rag_debug(
            {
                "kind": "prepare",
                "space_id": sid,
                "query": query,
                "query_retrieval": q_retrieval,
                "route": route_decision.route,
                "policy": plan.policy,
                "generator_mode": generator_mode,
                "retry_count": retry_count,
                "strategy": strategy,
                "verifier": verifier,
                "evidence_stats": trace.evidence_stats,
                "trace": trace.to_dict(),
            }
        )
    except Exception:
        pass

    return {
        "space_id": sid,
        "query": query,
        "query_retrieval": q_retrieval,
        "route": route_decision.route,
        "route_reason": route_decision.reason,
        "retrieval_plan": trace.retrieval_plan,
        "strategy": strategy,
        "verifier": verifier,
        "chunks": chunks,
        "images": images,
        "images_for_generation": images_for_generation,
        "generator_mode": generator_mode,
        "retry_count": retry_count,
        "verifier_pre": trace.verifier_pre,
        "evidence_stats": trace.evidence_stats,
        "trace": trace.to_dict(),
        "relation_context_text": str(getattr(retrieval_ctx, "relation_context_text", "") or ""),
    }

def answer_with_meta_rag(query: str, *, top_k: int, space_id: Optional[str] = None, user_id: Optional[str] = None) -> Dict[str, Any]:
    sid = normalize_space_id(space_id)
    t0 = _now_ms()

    trace = MetaTrace(original_query=query)
    retry_count = 0
    retrieval_ctx = build_retrieval_context(space_id=sid, user_id=user_id, query=query)
    vlm_debug_info: Dict[str, Any] = {}
    generator_mode = "llm"
    used_vlm_actual = False

    # 1) classify
    t_classify_0 = _now_ms()

    classifier_enable = bool(getattr(settings, "meta_rag_classifier_enable", True))
    classifier_mode = str(getattr(settings, "meta_rag_classifier_mode", "rule")).strip().lower()

    if not classifier_enable:
        route_decision = MetaRouteDecision(route="mixed", reason="Classifier disabled by config.")
    else:
        try:
            if classifier_mode == "llm":
                route_decision = _classify_query_with_llm(query)
            else:
                route_decision = classify_query_rule_based(query, has_audio=False)
        except Exception as e:
            # English: Fail-open fallback to rule-based classifier.
            try:
                route_decision = classify_query_rule_based(query, has_audio=False)
                route_decision.reason = f"{route_decision.reason} (LLM classifier fallback: {type(e).__name__})"
            except Exception:
                route_decision = MetaRouteDecision(route="mixed", reason=f"Classifier fallback failed: {type(e).__name__}")

    trace.route = route_decision.route
    trace.route_reason = route_decision.reason
    t_classify_1 = _now_ms()

    # 2) rewrite (optional)
    t_rewrite_0 = _now_ms()
    rewrite_enable = bool(getattr(settings, "meta_rag_rewrite_enable", True))
    if rewrite_enable:
        rw = rewrite_query_rule_based(query, route_decision.route)
    else:
        rw = rewrite_query_rule_based(query, route_decision.route)
        rw.changed = False
        rw.rewritten_query = query
        rw.rewrite_type = "noop"
        rw.reason = "Rewrite disabled by config."

    trace.rewritten_query = rw.rewritten_query
    trace.rewrite_changed = bool(rw.changed)
    trace.rewrite_type = rw.rewrite_type
    trace.rewrite_reason = rw.reason
    t_rewrite_1 = _now_ms()

    q_retrieval = rw.rewritten_query if rw.changed else query
    # English: Keep relation resolution based on the original user query.
    # The rewritten query may remove relation words such as "dad", so it must not replace retrieval_ctx.

    # 3) build retrieval plan (route decides retrieval strategy only)
    plan = _build_plan(route_decision.route, top_k=top_k)

    generation_policy_cfg = str(getattr(settings, "meta_rag_generation_policy", "auto")).strip().lower()

    # English: If generation policy wants VLM broadly, ensure even text route retrieves some images.
    if generation_policy_cfg in ("always_vlm", "dual_if_images"):
        global_img_k = max(1, int(getattr(settings, "meta_rag_global_image_top_k", 4)))
        if plan.top_k_images < global_img_k:
            plan.top_k_images = global_img_k
            if plan.policy == "text_only":
                plan.policy = "text_plus_image"

    # English: Optional per-request image rerank weight profile (Meta-RAG Phase3).
    wp: Optional[Dict[str, float]] = None
    if getattr(plan, "image_weight_profile", None) is not None:
        p = plan.image_weight_profile
        wp = {
            "w_vec": float(p.w_vec),
            "w_face": float(p.w_face),
            "w_cap": float(p.w_cap),
            "w_capvec": float(p.w_capvec),
        }

    trace.retrieval_plan = {
        "policy": plan.policy,
        "relation": retrieval_ctx.to_debug_dict(),
        "top_k_text": plan.top_k_text,
        "top_k_images": plan.top_k_images,
        "image_weight_profile": wp,
        "use_vlm": plan.use_vlm,  # legacy field kept for compatibility/debug
        "classifier_mode": classifier_mode if classifier_enable else "disabled",
        "generation_policy": generation_policy_cfg,
    }

    # 4) retrieve
    t_retrieval_0 = _now_ms()
    chunks = _safe_call_retrieve_chunks(q_retrieval, top_k=plan.top_k_text, space_id=sid, user_id=user_id, retrieval_ctx=retrieval_ctx)
    images = (
        _safe_call_retrieve_images(q_retrieval, top_k=plan.top_k_images, space_id=sid, user_id=user_id, retrieval_ctx=retrieval_ctx, weight_profile=wp)
        if plan.top_k_images > 0
        else []
    )
    t_retrieval_1 = _now_ms()

    # 5) pre-verify
    t_verify_pre_0 = _now_ms()
    v_pre = verify_pre_generation(
        route=route_decision.route,
        chunks=chunks,
        images=images,
        min_chunks_text=int(getattr(settings, "meta_rag_min_chunks_text_query", 1)),
        min_images_image=int(getattr(settings, "meta_rag_min_images_image_query", 1)),
    )
    trace.verifier_pre = _to_dict_verifier(v_pre)

    stats = build_evidence_stats(chunks, images)
    trace.evidence_stats = {
        "chunk_count": stats.chunk_count,
        "image_count": stats.image_count,
        "max_chunk_score": stats.max_chunk_score,
        "max_image_score": stats.max_image_score,
        "avg_chunk_score": stats.avg_chunk_score,
        "avg_image_score": stats.avg_image_score,
    }
    t_verify_pre_1 = _now_ms()

    # 6) bounded retry (optional, at most 1)
    max_retry = max(0, int(getattr(settings, "meta_rag_max_retry", 1)))
    if (not v_pre.ok) and max_retry > 0:
        retry_count = 1
        trace.retry_count = retry_count
        trace.retry_trigger = ",".join(v_pre.reason_codes) if v_pre.reason_codes else "PRE_VERIFIER_FAIL"

        extra_text = max(1, int(getattr(settings, "meta_rag_retry_topk_text_delta", 3)))
        extra_img = max(1, int(getattr(settings, "meta_rag_retry_topk_image_delta", 2)))

        retry_top_k_text = max(1, plan.top_k_text + extra_text)
        retry_top_k_images = max(0, plan.top_k_images + extra_img)
        trace.retry_action = f"expand_topk(text:+{extra_text},image:+{extra_img})"

        t_retry_ret_0 = _now_ms()
        chunks_retry = _safe_call_retrieve_chunks(q_retrieval, top_k=retry_top_k_text, space_id=sid, user_id=user_id, retrieval_ctx=retrieval_ctx)
        images_retry = (
            _safe_call_retrieve_images(q_retrieval, top_k=retry_top_k_images, space_id=sid, user_id=user_id, retrieval_ctx=retrieval_ctx, weight_profile=wp)
            if retry_top_k_images > 0
            else []
        )
        t_retry_ret_1 = _now_ms()

        if (len(chunks_retry) + len(images_retry)) >= (len(chunks) + len(images)):
            chunks, images = chunks_retry, images_retry

        v_pre_2 = verify_pre_generation(
            route=route_decision.route,
            chunks=chunks,
            images=images,
            min_chunks_text=int(getattr(settings, "meta_rag_min_chunks_text_query", 1)),
            min_images_image=int(getattr(settings, "meta_rag_min_images_image_query", 1)),
        )
        trace.verifier_pre = _to_dict_verifier(v_pre_2)

        stats2 = build_evidence_stats(chunks, images)
        trace.evidence_stats = {
            "chunk_count": stats2.chunk_count,
            "image_count": stats2.image_count,
            "max_chunk_score": stats2.max_chunk_score,
            "max_image_score": stats2.max_image_score,
            "avg_chunk_score": stats2.avg_chunk_score,
            "avg_image_score": stats2.avg_image_score,
        }
        trace.timings_ms["retry_retrieval"] = t_retry_ret_1 - t_retry_ret_0

    # 7) resolve generator mode + prepare VLM images
    generator_mode = _resolve_generation_policy(images_count=len(images or []))
    plan.use_vlm = generator_mode in ("vlm", "dual")

    images_for_generation = images
    if generator_mode in ("vlm", "dual"):
        images_for_generation, vlm_debug_info = _prepare_images_for_vlm(images)
    else:
        vlm_debug_info = {"vlm_input_image_count": 0, "vlm_input_asset_ids": [], "reason": "Generator mode is llm"}

    trace.retrieval_plan["generator_mode"] = generator_mode
    trace.retrieval_plan["vlm_debug"] = vlm_debug_info

    # 8) generate
    t_gen_0 = _now_ms()
    answer, used_vlm_actual = _generate_answer(
        query_for_generation=query,
        chunks=chunks,
        images=images_for_generation,
        generator_mode=generator_mode,
        retrieval_ctx=retrieval_ctx,
    )
    t_gen_1 = _now_ms()

    answer = enforce_citations_if_needed(
        query=query,
        draft_answer=answer,
        chunks=chunks,
        images=images,
        relation_context_text=str(getattr(retrieval_ctx, "relation_context_text", "") or ""),
    )

    # 9) post-verify (optional)
    t_verify_post_0 = _now_ms()
    verifier_enable = bool(getattr(settings, "meta_rag_verifier_enable", True))
    if verifier_enable:
        v_post = verify_post_generation(route=route_decision.route, answer=answer, chunks=chunks, images=images)
    else:
        from .meta_rules import MetaVerifierResult
        v_post = MetaVerifierResult(ok=True, confidence=1.0, reason_codes=[], message="Verifier disabled.")

    trace.verifier_post = _to_dict_verifier(v_post)
    t_verify_post_1 = _now_ms()

    # 10) timings
    trace.retry_count = retry_count
    trace.timings_ms.update(
        {
            "classify": t_classify_1 - t_classify_0,
            "rewrite": t_rewrite_1 - t_rewrite_0,
            "retrieval": t_retrieval_1 - t_retrieval_0,
            "verify_pre": t_verify_pre_1 - t_verify_pre_0,
            "generation": t_gen_1 - t_gen_0,
            "verify_post": t_verify_post_1 - t_verify_post_0,
            "total": _now_ms() - t0,
        }
    )

    payload: Dict[str, Any] = {
        "space_id": sid,
        "query": query,
        "answer": answer,
        "chunks": [
            {
                "chunk_id": c.get("chunk_id"),
                "score": c.get("score"),
                "document_id": c.get("document_id"),
                "text": c.get("text"),
                "metadata": c.get("metadata"),
            }
            for c in (chunks or [])
        ],
        "images": [
            {
                "asset_id": i.get("asset_id"),
                "score": i.get("score"),
                "path": i.get("path"),
                "mime": i.get("mime"),
                "url": i.get("url"),
                "caption": i.get("caption"),
                "captured_at": i.get("captured_at"),
                "vec_score": i.get("vec_score"),
                "face_score": i.get("face_score"),
                "caption_score": i.get("caption_score"),
                "caption_vec_score": i.get("caption_vec_score"),
                "matched_person_ids": i.get("matched_person_ids"),
                "asset_person_ids": i.get("asset_person_ids"),
                "document_id": i.get("document_id"),
            }
            for i in (images or [])
        ],
        "strategy": {
            "route": route_decision.route,
            "policy": plan.policy,
            "generator_mode": generator_mode,
            "generation_policy": generation_policy_cfg,
            "used_vlm": used_vlm_actual,
            "used_vlm_planned": bool(generator_mode in ("vlm", "dual")),
            "rewrite_changed": bool(rw.changed),
            "image_weight_profile": wp,
        },
        "verifier": {"pre": trace.verifier_pre, "post": trace.verifier_post},
        "retry_count": retry_count,
        "evidence_stats": trace.evidence_stats,
        "relation_context_text": str(getattr(retrieval_ctx, "relation_context_text", "") or ""),
    }

    if bool(getattr(settings, "meta_rag_return_trace", False)):
        payload["trace"] = {
            "route": trace.route,
            "route_reason": trace.route_reason,
            "original_query": trace.original_query,
            "rewritten_query": trace.rewritten_query,
            "rewrite_changed": trace.rewrite_changed,
            "rewrite_type": trace.rewrite_type,
            "rewrite_reason": trace.rewrite_reason,
            "retrieval_plan": trace.retrieval_plan,
            "verifier_pre": trace.verifier_pre,
            "verifier_post": trace.verifier_post,
            "retry_count": trace.retry_count,
            "retry_trigger": trace.retry_trigger,
            "retry_action": trace.retry_action,
            "timings_ms": trace.timings_ms,
            "evidence_stats": trace.evidence_stats,
            "vlm_debug": vlm_debug_info,
            "used_vlm_actual": used_vlm_actual,
        }


    # English: Record a debug item for admin/demo (in-memory ring buffer).
    try:
        record_meta_rag_debug(
            {
                "kind": "answer",
                "space_id": sid,
                "query": query,
                "query_retrieval": (rw.rewritten_query if (rw and rw.changed) else query),
                "route": route_decision.route,
                "policy": plan.policy,
                "generator_mode": generator_mode,
                "used_vlm": used_vlm_actual,
                "retry_count": retry_count,
                "strategy": payload.get("strategy"),
                "verifier": payload.get("verifier"),
                "evidence_stats": payload.get("evidence_stats"),
                "trace": payload.get("trace") or trace.to_dict(),
            }
        )
    except Exception:
        pass

    return payload