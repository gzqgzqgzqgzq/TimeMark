from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import json
import re

from app.core.storage.db import get_session
from app.core.storage.models import PersonRelationRow, PersonRow, SpaceMemberRow
from app.core.utils.space import normalize_space_id
from app.core.face.person_edit import resolve_merged_person_id, list_merged_member_person_ids


_RELATION_ALIASES: Dict[str, List[str]] = {
    "father": ["father", "dad", "my dad", "my father", "爸爸", "父亲", "老爸", "爸"],
    "mother": ["mother", "mom", "mum", "my mom", "my mother", "妈妈", "母亲", "老妈", "妈"],
    "husband": ["husband", "my husband", "丈夫", "老公"],
    "wife": ["wife", "my wife", "妻子", "老婆"],
    "son": ["son", "my son", "儿子"],
    "daughter": ["daughter", "my daughter", "女儿"],
    "brother": ["brother", "my brother", "哥哥", "弟弟", "兄弟"],
    "sister": ["sister", "my sister", "姐姐", "妹妹", "姐妹"],
    "grandfather": ["grandfather", "grandpa", "爷爷", "外公", "祖父"],
    "grandmother": ["grandmother", "grandma", "奶奶", "外婆", "祖母"],
    "grandson": ["grandson", "my grandson", "孙子", "外孙"],
    "granddaughter": ["granddaughter", "my granddaughter", "孙女", "外孙女"],
    "uncle": ["uncle", "my uncle", "叔叔", "舅舅", "伯伯", "姑父", "姨父"],
    "aunt": ["aunt", "my aunt", "阿姨", "姑姑", "婶婶", "舅妈", "姨妈"],
    "nephew": ["nephew", "my nephew", "侄子", "外甥"],
    "niece": ["niece", "my niece", "侄女", "外甥女"],
    "cousin": ["cousin", "my cousin", "表亲", "堂兄弟", "表兄弟", "堂姐妹", "表姐妹"],
}

_RELATION_STOPWORDS = sorted({alias.lower() for vals in _RELATION_ALIASES.values() for alias in vals}, key=len, reverse=True)


@dataclass
class RetrievalContext:
    space_id: str
    user_id: Optional[str]
    query_original: str
    query_for_retrieval: str
    query_focus_text: str = ""
    self_person_id: Optional[str] = None
    explicit_person_ids: List[str] = field(default_factory=list)
    relation_types: List[str] = field(default_factory=list)
    relation_person_ids: List[str] = field(default_factory=list)
    resolved_person_ids: List[str] = field(default_factory=list)
    resolved_person_names: List[str] = field(default_factory=list)
    relation_context_text: str = ""
    debug: Dict[str, Any] = field(default_factory=dict)

    def to_debug_dict(self) -> Dict[str, Any]:
        return {
            "space_id": self.space_id,
            "user_id": self.user_id,
            "self_person_id": self.self_person_id,
            "query_original": self.query_original,
            "query_for_retrieval": self.query_for_retrieval,
            "query_focus_text": self.query_focus_text,
            "explicit_person_ids": list(self.explicit_person_ids),
            "relation_types": list(self.relation_types),
            "relation_person_ids": list(self.relation_person_ids),
            "resolved_person_ids": list(self.resolved_person_ids),
            "resolved_person_names": list(self.resolved_person_names),
            "relation_context_text": self.relation_context_text,
            **dict(self.debug or {}),
        }


def _contains_cjk(text: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", text or ""))


_RELATION_LABELS_ZH: Dict[str, str] = {
    "father": "爸爸/父亲",
    "mother": "妈妈/母亲",
    "husband": "丈夫/老公",
    "wife": "妻子/老婆",
    "son": "儿子",
    "daughter": "女儿",
    "brother": "兄弟",
    "sister": "姐妹",
    "grandfather": "爷爷/外公/祖父",
    "grandmother": "奶奶/外婆/祖母",
    "grandson": "孙子/外孙",
    "granddaughter": "孙女/外孙女",
    "uncle": "叔叔/舅舅/伯伯",
    "aunt": "阿姨/姑姑/婶婶",
    "nephew": "侄子/外甥",
    "niece": "侄女/外甥女",
    "cousin": "表亲/堂兄弟/表兄弟",
    "relative_senior": "叔叔/阿姨/伯伯/姑姑/舅舅",
    "relative_junior": "侄子/侄女/外甥/外甥女",
}


def _relation_label(rel: str, *, zh: bool) -> str:
    rel = str(rel or "").strip()
    if not rel:
        return ""
    return _RELATION_LABELS_ZH.get(rel, rel) if zh else rel


def _build_relation_context_text(ctx: RetrievalContext) -> str:
    """English: Build relation semantics for generation without exposing raw person ids.

    Retrieval already uses person ids internally. The generation prompt should only receive
    human-readable names, otherwise the LLM may copy internal ids into the final answer.
    """
    relation_types = list(ctx.relation_types or [])
    target_root_ids = list(ctx.relation_person_ids or [])
    if not relation_types or not target_root_ids:
        return ""

    zh = _contains_cjk(ctx.query_original)
    rel_text = ", ".join([_relation_label(r, zh=zh) for r in relation_types if r])

    names = list(ctx.resolved_person_names or [])
    display_items: List[str] = []
    for idx, pid in enumerate(target_root_ids):
        name = names[idx] if idx < len(names) else ""
        # English: Never expose raw person ids in the generation prompt.
        # The id is still kept in ctx/debug and used by retrieval, but the model only needs names.
        if name and name != pid:
            display_items.append(name)
        else:
            display_items.append(("目标人物" if zh else "the resolved person") + f" {idx + 1}")
    target_text = ", ".join(display_items)

    if zh:
        return (
            "人物关系上下文：\n"
            f"- 用户原始问题是：{ctx.query_original}\n"
            f"- 用户问题中的关系词/关系类型是：{rel_text}。\n"
            f"- 在当前 space 中，该关系已解析为具体人物：{target_text}。\n"
            "- 检索阶段已经使用内部 person_id 完成匹配；最终回答不要展示、引用或编造任何内部 person_id。\n"
            "- 回答时，请把用户问题中的关系词理解为这些具体人物，不要把它泛化成年龄、性别、外貌或普通人物类别。\n"
            "- 不要改写用户原始问题的意图；该上下文只用于说明用户指的是谁。"
        )

    return (
        "Relationship context:\n"
        f"- Original user query: {ctx.query_original}\n"
        f"- Relation term/type in the query: {rel_text}.\n"
        f"- In this space, that relation resolves to concrete person(s): {target_text}.\n"
        "- Internal person ids have already been used during retrieval; do not show, quote, or invent any internal person id in the final answer.\n"
        "- When answering, interpret the relation word in the user query as these concrete person(s); do not generalize it to age, gender, appearance, or a generic person category.\n"
        "- Do not rewrite the user's intent; this context only explains who the user means."
    )


def _compact_text(s: str) -> str:
    return re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "", (s or "").lower())


def _build_people_name_index(people_rows: List[PersonRow]) -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    for p in people_rows:
        names: List[str] = []
        if (p.display_name or "").strip():
            names.append(str(p.display_name).strip())
        try:
            aliases = json.loads(p.aliases_json or "[]") or []
        except Exception:
            aliases = []
        for a in aliases:
            aa = str(a or "").strip()
            if aa:
                names.append(aa)
        for nm in dict.fromkeys(names):
            out.append((nm, str(p.id)))
    out.sort(key=lambda x: len(x[0]), reverse=True)
    return out


def _detect_explicit_people(query: str, people_rows: List[PersonRow]) -> List[str]:
    q = (query or "").strip()
    q_lower = q.lower()
    q_compact = _compact_text(q)
    matched: List[str] = []
    for nm, pid in _build_people_name_index(people_rows):
        nm_s = (nm or "").strip()
        if len(nm_s) < 2:
            continue
        if nm_s.lower() in q_lower or _compact_text(nm_s) in q_compact:
            matched.append(pid)
    return list(dict.fromkeys(matched))


def _detect_relation_types(query: str) -> List[str]:
    q = (query or "").strip().lower()
    hits: List[str] = []
    for rel, aliases in _RELATION_ALIASES.items():
        for alias in aliases:
            a = alias.lower()
            if a and a in q:
                hits.append(rel)
                break
    return list(dict.fromkeys(hits))


def _strip_relation_words(query: str) -> str:
    q = (query or "").strip()
    if not q:
        return ""
    out = q
    for tok in _RELATION_STOPWORDS:
        out = re.sub(re.escape(tok), " ", out, flags=re.IGNORECASE)
    out = re.sub(r"\b(my|mine|our|ours)\b", " ", out, flags=re.IGNORECASE)
    out = re.sub(r"\s+", " ", out).strip(" ，,。.!?、")
    return out.strip()


def build_retrieval_context(*, space_id: str, user_id: Optional[str], query: str) -> RetrievalContext:
    sid = normalize_space_id(space_id)
    q = (query or "").strip()
    ctx = RetrievalContext(
        space_id=sid,
        user_id=(str(user_id).strip() if user_id else None),
        query_original=q,
        query_for_retrieval=q,
    )
    if not q:
        return ctx

    with get_session() as db:
        people_rows: List[PersonRow] = db.query(PersonRow).filter(PersonRow.space_id == sid).all()
        explicit_ids = _detect_explicit_people(q, people_rows)
        explicit_roots = [resolve_merged_person_id(db, space_id=sid, person_id=pid) for pid in explicit_ids]
        explicit_roots = [x for x in dict.fromkeys(explicit_roots) if x]

        self_person_id = None
        if ctx.user_id:
            member = (
                db.query(SpaceMemberRow)
                .filter(SpaceMemberRow.space_id == sid, SpaceMemberRow.user_id == ctx.user_id)
                .one_or_none()
            )
            self_person_id = str(getattr(member, "self_person_id", "") or "").strip() or None
            if self_person_id:
                self_person_id = resolve_merged_person_id(db, space_id=sid, person_id=self_person_id)
        ctx.self_person_id = self_person_id
        ctx.explicit_person_ids = explicit_roots

        relation_types = _detect_relation_types(q)
        ctx.relation_types = relation_types

        relation_roots: List[str] = []
        if self_person_id and relation_types and not explicit_roots:
            self_members = sorted(list(list_merged_member_person_ids(db, space_id=sid, root_person_id=self_person_id)) or [self_person_id])
            rel_rows = (
                db.query(PersonRelationRow)
                .filter(
                    PersonRelationRow.space_id == sid,
                    PersonRelationRow.src_person_id.in_(self_members),
                    PersonRelationRow.relation_type.in_(relation_types),
                )
                .all()
            )
            relation_roots = [resolve_merged_person_id(db, space_id=sid, person_id=str(r.dst_person_id)) for r in rel_rows]
            relation_roots = [x for x in dict.fromkeys(relation_roots) if x]
        ctx.relation_person_ids = relation_roots

        resolved_roots = explicit_roots or relation_roots
        expanded_ids: List[str] = []
        for root in resolved_roots:
            members = sorted(list(list_merged_member_person_ids(db, space_id=sid, root_person_id=root)) or [root])
            expanded_ids.extend(members)
        ctx.resolved_person_ids = list(dict.fromkeys(expanded_ids or resolved_roots))

        if resolved_roots:
            rows = db.query(PersonRow).filter(PersonRow.space_id == sid, PersonRow.id.in_(resolved_roots)).all()
            id_to_name = {str(r.id): ((r.display_name or "").strip() or str(r.id)) for r in rows}
            ctx.resolved_person_names = [id_to_name.get(pid, pid) for pid in resolved_roots]

    focus = _strip_relation_words(q)
    for nm in ctx.resolved_person_names:
        if nm:
            focus = re.sub(re.escape(nm), " ", focus, flags=re.IGNORECASE)
    focus = re.sub(r"\s+", " ", focus).strip()
    ctx.query_focus_text = focus or q

    # English: Keep the original query for semantic retrieval and generation.
    # Relation resolution is carried separately through person ids and relation_context_text.
    ctx.query_for_retrieval = q
    ctx.relation_context_text = _build_relation_context_text(ctx)

    ctx.debug = {
        "relation_mode": "explicit_person" if ctx.explicit_person_ids else ("relative_relation" if ctx.relation_person_ids else "none"),
    }
    return ctx
