# app/core/retrieval/meta_rules.py
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from .meta_types import (
    MetaRouteDecision,
    MetaRewriteDecision,
    MetaVerifierResult,
    MetaEvidenceStats,
)

# English: Lightweight keywords for routing (Chinese + English)
_IMAGE_HINTS = [
    "图片", "照片", "相片", "图", "截图", "image", "photo", "picture", "pic",
]
_PERSON_HINTS = [
    "谁", "这个人", "人物", "人脸", "脸", "someone", "who is", "person", "face",
]
_TIME_PLACE_HINTS = [
    "什么时候", "哪天", "几号", "日期", "时间", "where", "when", "在哪", "哪里", "location",
]

_NOISE_PREFIXES = [
    "帮我", "请帮我", "请你", "帮我找", "帮我看", "给我找", "给我看", "能不能", "有没有",
    "please", "can you", "could you", "help me",
]

# English: Citation token detection for post-verifier
# - Text chunk citation token example: [doc-file-xxx::c0001]
# - Image token example: [img:asset-xxxx]
_CITE_CHUNK_RE = re.compile(r"\[[^\[\]]+::c\d{4}\]")
_IMG_TOKEN_RE = re.compile(r"\[img:[^\]]+\]")



def _contains_any(text: str, words: List[str]) -> bool:
    t = (text or "").lower()
    return any(w.lower() in t for w in words)


def classify_query_rule_based(query: str, *, has_audio: bool = False) -> MetaRouteDecision:
    q = (query or "").strip()
    ql = q.lower()

    has_image = _contains_any(ql, _IMAGE_HINTS)
    has_person = _contains_any(ql, _PERSON_HINTS)
    has_tp = _contains_any(ql, _TIME_PLACE_HINTS)

    # English: input mode "voice" can be tracked elsewhere; route here should guide retrieval strategy.
    if has_person and (has_image or "谁" in q):
        return MetaRouteDecision(route="person", reason="Matched person/image intent keywords.")
    if has_image:
        return MetaRouteDecision(route="image", reason="Matched image intent keywords.")
    if has_tp:
        return MetaRouteDecision(route="mixed", reason="Matched time/place cues; caption/captured_at may help.")
    return MetaRouteDecision(route="text", reason="Default fallback route.")


def rewrite_query_rule_based(query: str, route: str) -> MetaRewriteDecision:
    q = (query or "").strip()
    if not q:
        return MetaRewriteDecision(original_query=q, rewritten_query=q, changed=False, reason="Empty query.")

    rewritten = q

    # English: Strip common polite/noise prefixes.
    for prefix in _NOISE_PREFIXES:
        if rewritten.lower().startswith(prefix.lower()):
            rewritten = rewritten[len(prefix):].strip(" ，,。.?？!！")
            break

    # English: For person/image query, remove some retrieval-intent wording but keep entities.
    if route in ("person", "image", "mixed"):
        rewritten = re.sub(r"(帮我找找|找一下|找找|看一下|看下|找出|show me|find me)", "", rewritten, flags=re.IGNORECASE).strip()
        rewritten = re.sub(r"\s{2,}", " ", rewritten).strip()

    changed = (rewritten != q)
    rewrite_type = "intent_cleanup" if changed else "noop"
    reason = "Removed retrieval-intent noise for better retrieval." if changed else "No rewrite needed."

    return MetaRewriteDecision(
        original_query=q,
        rewritten_query=rewritten,
        changed=changed,
        rewrite_type=rewrite_type,
        reason=reason,
    )


def build_evidence_stats(chunks: List[Dict[str, Any]], images: List[Dict[str, Any]]) -> MetaEvidenceStats:
    def _scores(items: List[Dict[str, Any]]) -> List[float]:
        out: List[float] = []
        for x in items or []:
            try:
                s = x.get("score", None)
                if s is None:
                    continue
                out.append(float(s))
            except Exception:
                continue
        return out

    c_scores = _scores(chunks or [])
    i_scores = _scores(images or [])

    return MetaEvidenceStats(
        chunk_count=len(chunks or []),
        image_count=len(images or []),
        max_chunk_score=max(c_scores) if c_scores else None,
        max_image_score=max(i_scores) if i_scores else None,
        avg_chunk_score=(sum(c_scores) / len(c_scores)) if c_scores else None,
        avg_image_score=(sum(i_scores) / len(i_scores)) if i_scores else None,
    )


def verify_pre_generation(
    *,
    route: str,
    chunks: List[Dict[str, Any]],
    images: List[Dict[str, Any]],
    min_chunks_text: int = 1,
    min_images_image: int = 1,
) -> MetaVerifierResult:
    stats = build_evidence_stats(chunks, images)
    reasons: List[str] = []

    if route == "text":
        if stats.chunk_count < max(0, int(min_chunks_text)):
            reasons.append("LOW_TEXT_EVIDENCE")
    elif route in ("image", "person"):
        if stats.image_count < max(0, int(min_images_image)):
            reasons.append("LOW_IMAGE_EVIDENCE")
    elif route == "mixed":
        if (stats.chunk_count + stats.image_count) <= 0:
            reasons.append("NO_EVIDENCE")

    ok = len(reasons) == 0
    confidence = 0.85 if ok else 0.25
    msg = "Evidence is sufficient." if ok else "Evidence is insufficient before generation."

    return MetaVerifierResult(
        ok=ok,
        confidence=confidence,
        reason_codes=reasons,
        message=msg,
    )


def verify_post_generation(
    *,
    route: str,
    answer: str,
    chunks: List[Dict[str, Any]],
    images: List[Dict[str, Any]],
) -> MetaVerifierResult:
    reasons: List[str] = []
    ans = (answer or "").strip()

    if not ans:
        reasons.append("EMPTY_ANSWER")
    elif len(ans) < 8:
        reasons.append("ANSWER_TOO_SHORT")

    # English: Enforce that the model actually cites provided evidence IDs.
    if chunks and not _CITE_CHUNK_RE.search(ans):
        reasons.append("MISSING_TEXT_CITATIONS")

    if route in ("image", "person", "mixed") and images and not _IMG_TOKEN_RE.search(ans):
        reasons.append("MISSING_IMAGE_TOKENS")

    if route in ("image", "person") and len(images or []) == 0:
        reasons.append("NO_IMAGE_EVIDENCE_POST")

    ok = len(reasons) == 0
    return MetaVerifierResult(
        ok=ok,
        confidence=0.8 if ok else 0.35,
        reason_codes=reasons,
        message="Post-generation verification passed." if ok else "Post-generation verification warning/fail.",
    )