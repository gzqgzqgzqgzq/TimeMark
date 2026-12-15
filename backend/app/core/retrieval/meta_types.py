# app/core/retrieval/meta_types.py
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Literal

MetaRoute = Literal["text", "image", "person", "mixed", "voice"]


@dataclass
class MetaRouteDecision:
    route: MetaRoute
    reason: str = ""


@dataclass
class MetaRewriteDecision:
    original_query: str
    rewritten_query: str
    changed: bool = False
    rewrite_type: str = "noop"  # noop | intent_cleanup | entity_focus
    reason: str = ""


# English: Image rerank weight profile used by Meta-RAG to steer retrieve_images().
@dataclass
class MetaImageWeightProfile:
    w_vec: float = 0.80
    w_face: float = 0.20
    w_cap: float = 0.15
    w_capvec: float = 0.25


@dataclass
class MetaRetrievalPlan:

    policy: str = "balanced"  # balanced | text_only | text_grounded | image_heavy | person_boost | balanced
    top_k_text: int = 5
    top_k_images: int = 5
    use_vlm: bool = True
    image_weight_profile: Optional[MetaImageWeightProfile] = None


@dataclass
class MetaVerifierResult:
    ok: bool
    confidence: float = 0.5
    reason_codes: List[str] = field(default_factory=list)
    message: str = ""


@dataclass
class MetaEvidenceStats:
    chunk_count: int = 0
    image_count: int = 0
    max_chunk_score: Optional[float] = None
    max_image_score: Optional[float] = None
    avg_chunk_score: Optional[float] = None
    avg_image_score: Optional[float] = None


@dataclass
class MetaTrace:
    route: Optional[str] = None
    route_reason: str = ""
    original_query: str = ""
    rewritten_query: str = ""
    rewrite_changed: bool = False
    rewrite_type: str = "noop"
    rewrite_reason: str = ""
    retrieval_plan: Dict[str, Any] = field(default_factory=dict)
    verifier_pre: Dict[str, Any] = field(default_factory=dict)
    verifier_post: Dict[str, Any] = field(default_factory=dict)
    retry_count: int = 0
    retry_trigger: Optional[str] = None
    retry_action: Optional[str] = None
    timings_ms: Dict[str, int] = field(default_factory=dict)
    evidence_stats: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable dict for UI/debug output."""
        return asdict(self)


@dataclass
class MetaQueryResult:
    payload: Dict[str, Any]  # final response payload (compatible with /query/answer)
    trace: Optional[MetaTrace] = None