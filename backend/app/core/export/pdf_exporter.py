# app/core/export/pdf_exporter.py
from __future__ import annotations

import io
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Set

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.export.image_resolver import resolve_image_from_descriptor


_IMG_TOKEN_RE = re.compile(r"\[img:(?P<id>[^\]]+)\]", re.IGNORECASE)
_CITE_TOKEN_RE = re.compile(r"(\[[^\[\]]+\])")

THEME_DARK = colors.HexColor("#18322c")
THEME_ACCENT = colors.HexColor("#2f7d68")
THEME_ACCENT_SOFT = colors.HexColor("#e7f4ef")
THEME_SURFACE = colors.HexColor("#f8faf8")
THEME_BORDER = colors.HexColor("#dbe7e1")
TEXT_MAIN = colors.HexColor("#22302c")
TEXT_MUTED = colors.HexColor("#64746d")
TEXT_LIGHT = colors.HexColor("#ffffff")


def _ensure_cjk_font_registered() -> str:
    """
    English: Register a built-in CID font that supports Chinese/Japanese/Korean.
    This avoids bundling a font file and keeps the project easy to deploy.
    """
    font_name = "STSong-Light"
    try:
        pdfmetrics.getFont(font_name)
    except Exception:
        pdfmetrics.registerFont(UnicodeCIDFont(font_name))
    return font_name


def _esc(s: Any) -> str:
    # ReportLab Paragraph uses a subset of HTML/XML markup.
    return (
        str(s or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _compact(s: Any, limit: int = 900) -> str:
    text = str(s or "").strip()
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 3)].rstrip() + "..."


def _normalize_ws(s: Any) -> str:
    return re.sub(r"\s+", " ", str(s or "").strip())


def _raw_from_canon(value: str) -> str:
    value = str(value or "").strip()
    if "::" in value:
        return value.split("::", 1)[1]
    return value


def _looks_like_img_token(text: str) -> bool:
    return bool(_IMG_TOKEN_RE.search(text or ""))


def _style_citation_tokens(html: str) -> str:
    """English: Make text citations visually distinct without changing the text."""
    def repl(match: re.Match[str]) -> str:
        token = match.group(1)
        if token.lower().startswith("[img:"):
            return token
        return f'<font color="#2f7d68">{token}</font>'

    return _CITE_TOKEN_RE.sub(repl, html)


def _add_text_block(story: list, text: str, style_body: ParagraphStyle, style_bullet: ParagraphStyle) -> None:
    """
    English:
    Add answer text as readable paragraphs.
    - Preserve blank lines as paragraph breaks.
    - Preserve normal line breaks using <br/>.
    - Keep citation tokens visible and lightly themed.
    """
    if text is None:
        return
    raw = str(text).strip("\n")
    if not raw.strip():
        return

    paras = re.split(r"\n\s*\n", raw)
    for p in paras:
        p = p.strip("\n")
        if not p.strip():
            continue

        stripped = p.strip()
        is_bullet_block = all(
            (not line.strip()) or line.lstrip().startswith(("- ", "* ", "• "))
            for line in stripped.splitlines()
        )
        style = style_bullet if is_bullet_block else style_body

        html = "<br/>".join(_esc(p).splitlines())
        html = _style_citation_tokens(html)
        story.append(Paragraph(html, style))
        story.append(Spacer(1, 5))


def _section_heading(text: str, style: ParagraphStyle) -> List[Any]:
    return [Spacer(1, 8), Paragraph(_esc(text), style), HRFlowable(width="100%", thickness=0.7, color=THEME_BORDER), Spacer(1, 7)]


def _descriptor_keys(desc: Dict[str, Any], *, space_id: str) -> Set[str]:
    """English: Build raw/canonical lookup keys for one image descriptor."""
    keys: Set[str] = set()
    for key in ("asset_id_canon", "canonical_id", "canonicalAssetId", "id", "asset_id", "assetId"):
        v = str(desc.get(key) or "").strip()
        if not v:
            continue
        keys.add(v)
        raw = _raw_from_canon(v)
        if raw:
            keys.add(raw)
            if space_id:
                keys.add(f"{space_id}::{raw}")
    return keys


def _canon_from_desc(desc: Dict[str, Any], *, space_id: str) -> str:
    """English: Best-effort canonical id extraction for de-duplication."""
    for key in ("asset_id_canon", "canonical_id", "canonicalAssetId"):
        v = str(desc.get(key) or "").strip()
        if v:
            return v
    raw = str(desc.get("asset_id") or desc.get("assetId") or desc.get("id") or "").strip()
    if not raw:
        return ""
    if "::" in raw:
        return raw
    return f"{space_id}::{raw}" if space_id else raw


def _make_minimal_descriptor(token: str, *, space_id: str) -> Dict[str, Any]:
    token = str(token or "").strip()
    if "::" in token:
        return {"asset_id_canon": token, "asset_id": _raw_from_canon(token)}
    return {"asset_id": token, "asset_id_canon": f"{space_id}::{token}" if space_id else token}


def _caption_text(resolved_caption: str, desc: Dict[str, Any], figure_no: int, inline: bool) -> str:
    cap = _normalize_ws(resolved_caption or desc.get("caption") or "")
    asset_id = _raw_from_canon(str(desc.get("asset_id") or desc.get("asset_id_canon") or desc.get("id") or ""))
    score = desc.get("score")
    bits: List[str] = []
    label = f"Figure {figure_no}"
    if inline:
        bits.append(f"{label} - cited visual evidence")
    else:
        bits.append(f"{label} - related visual reference")
    if cap:
        bits.append(cap)
    if asset_id:
        bits.append(f"Asset: {asset_id}")
    if isinstance(score, (int, float)):
        bits.append(f"score {float(score):.3f}")
    return " | ".join(bits)


def _add_missing_image_note(story: list, token: str, style_caption: ParagraphStyle) -> None:
    msg = f"Image reference could not be resolved: [img:{token}]"
    table = Table([[Paragraph(_esc(msg), style_caption)]], colWidths=[None])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fff7ed")),
                ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#fed7aa")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 8))


def _add_image_block(
    story: list,
    *,
    space_id: str,
    desc: Dict[str, Any],
    figure_no: int,
    inline: bool,
    max_width_pt: float,
    max_height_pt: float,
    max_image_bytes: int,
    style_caption: ParagraphStyle,
) -> bool:
    """
    English:
    Resolve image bytes and embed into the PDF as a themed figure block.
    Returns True if an image is embedded, False otherwise.
    """
    try:
        resolved = resolve_image_from_descriptor(space_id=space_id, desc=desc, max_bytes=max_image_bytes)
        if resolved is None:
            return False
        if not (resolved.mime or "").startswith("image/"):
            return False

        bio = io.BytesIO(resolved.data)
        ir = ImageReader(bio)
        iw, ih = ir.getSize()
        if not iw or not ih:
            return False

        # Compute scale to fit within bounds.
        scale = min(max_width_pt / float(iw), max_height_pt / float(ih), 1.0)
        display_w = float(iw) * scale
        display_h = float(ih) * scale

        img = RLImage(io.BytesIO(resolved.data), width=display_w, height=display_h)
        img.hAlign = "CENTER"

        caption = _caption_text(resolved.caption, desc, figure_no, inline=inline)
        caption_para = Paragraph(_esc(caption), style_caption)

        # Use a one-column table to create a subtle card around the figure.
        card = Table([[img], [caption_para]], colWidths=[max_width_pt])
        card.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                    ("BOX", (0, 0), (-1, -1), 0.7, THEME_BORDER),
                    ("LINEBELOW", (0, 0), (0, 0), 0.4, THEME_BORDER),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )

        story.append(Spacer(1, 6))
        story.append(card)
        story.append(Spacer(1, 9))
        return True
    except Exception:
        return False


def _chunk_preview(chunk: Dict[str, Any]) -> str:
    for key in ("preview_text", "snippet", "text", "content", "excerpt", "passage"):
        v = chunk.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def _chunk_title(chunk: Dict[str, Any], idx: int) -> str:
    for key in ("document_title", "title", "file_name", "filename", "name"):
        v = chunk.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    doc_id = str(chunk.get("document_id") or chunk.get("document_id_canon") or "").strip()
    if doc_id:
        return f"Source from {doc_id}"
    return f"Retrieved source {idx}"


def _add_source_card(
    story: list,
    *,
    idx: int,
    chunk: Dict[str, Any],
    max_width_pt: float,
    style_source_title: ParagraphStyle,
    style_source_meta: ParagraphStyle,
    style_source_body: ParagraphStyle,
) -> None:
    title = _chunk_title(chunk, idx)
    cid = str(chunk.get("chunk_id") or chunk.get("chunk_id_canon") or "").strip()
    did = str(chunk.get("document_id") or chunk.get("document_id_canon") or "").strip()
    score = chunk.get("score")

    meta_parts = []
    if cid:
        meta_parts.append(f"Chunk: {cid}")
    if did:
        meta_parts.append(f"Document: {did}")
    if isinstance(score, (int, float)):
        meta_parts.append(f"Similarity: {float(score):.3f}")

    preview = _compact(_chunk_preview(chunk), 900)
    body_text = preview if preview else "No source preview text was included in the export payload."

    rows = [
        [Paragraph(_esc(f"Source {idx}: {title}"), style_source_title)],
        [Paragraph(_esc(" | ".join(meta_parts) if meta_parts else "Retrieved text evidence"), style_source_meta)],
        [Paragraph(_style_citation_tokens(_esc(body_text).replace("\n", "<br/>")), style_source_body)],
    ]
    card = Table(rows, colWidths=[max_width_pt])
    card.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("BOX", (0, 0), (-1, -1), 0.7, THEME_BORDER),
                ("BACKGROUND", (0, 0), (0, 0), THEME_ACCENT_SOFT),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(card)
    story.append(Spacer(1, 8))


def _build_image_lookup(images: Sequence[Dict[str, Any]], *, space_id: str) -> Dict[str, Dict[str, Any]]:
    lookup: Dict[str, Dict[str, Any]] = {}
    for desc in images:
        if not isinstance(desc, dict):
            continue
        for key in _descriptor_keys(desc, space_id=space_id):
            lookup.setdefault(key, desc)
    return lookup


def build_pdf_bytes(
    *,
    title: str,
    content: str,
    query: Optional[str] = None,
    space_id: Optional[str] = None,
    created_at: Optional[datetime] = None,
    images: Optional[List[Dict[str, Any]]] = None,
    chunks: Optional[List[Dict[str, Any]]] = None,
    include_images: bool = True,
    max_images: int = 10,
    max_image_bytes: int = 8 * 1024 * 1024,
) -> bytes:
    """
    English: Build a themed PDF (bytes) from answer content, text sources, and optional image descriptors.

    Image placement behavior:
    - If the answer contains inline tokens like [img:asset-xxxx], the corresponding figure is inserted there.
    - If no image tokens exist, images are rendered as visual reference cards after the answer.
    - Remaining retrieved images that were not cited inline are included as additional visual references.
    """
    created_at = created_at or datetime.utcnow()
    font = _ensure_cjk_font_registered()
    sid = space_id or ""

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=17 * mm,
        rightMargin=17 * mm,
        topMargin=24 * mm,
        bottomMargin=18 * mm,
        title=title,
        author="TimeMark RAG Export",
    )
    content_width = A4[0] - doc.leftMargin - doc.rightMargin

    styles = getSampleStyleSheet()
    style_title = ParagraphStyle(
        "TMTitle",
        parent=styles["Title"],
        fontName=font,
        fontSize=20,
        leading=25,
        alignment=TA_CENTER,
        textColor=THEME_DARK,
        spaceAfter=6,
    )
    style_subtitle = ParagraphStyle(
        "TMSubtitle",
        parent=styles["Normal"],
        fontName=font,
        fontSize=9.2,
        leading=12.5,
        alignment=TA_CENTER,
        textColor=TEXT_MUTED,
        spaceAfter=9,
    )
    style_h2 = ParagraphStyle(
        "TMHeading2",
        parent=styles["Heading2"],
        fontName=font,
        fontSize=13.5,
        leading=17,
        textColor=THEME_DARK,
        spaceBefore=3,
        spaceAfter=4,
    )
    style_body = ParagraphStyle(
        "TMBody",
        parent=styles["Normal"],
        fontName=font,
        fontSize=10.8,
        leading=16.2,
        textColor=TEXT_MAIN,
        alignment=TA_LEFT,
    )
    style_bullet = ParagraphStyle(
        "TMBullet",
        parent=style_body,
        leftIndent=8,
        firstLineIndent=0,
    )
    style_query = ParagraphStyle(
        "TMQuery",
        parent=styles["Normal"],
        fontName=font,
        fontSize=10,
        leading=14,
        textColor=THEME_DARK,
    )
    style_caption = ParagraphStyle(
        "TMCaption",
        parent=styles["Normal"],
        fontName=font,
        fontSize=8.8,
        leading=11.5,
        textColor=TEXT_MUTED,
        alignment=TA_CENTER,
    )
    style_note = ParagraphStyle(
        "TMNote",
        parent=styles["Normal"],
        fontName=font,
        fontSize=9.2,
        leading=12.8,
        textColor=TEXT_MUTED,
    )
    style_source_title = ParagraphStyle(
        "TMSourceTitle",
        parent=styles["Normal"],
        fontName=font,
        fontSize=9.8,
        leading=13,
        textColor=THEME_DARK,
    )
    style_source_meta = ParagraphStyle(
        "TMSourceMeta",
        parent=styles["Normal"],
        fontName=font,
        fontSize=8.4,
        leading=11.2,
        textColor=TEXT_MUTED,
    )
    style_source_body = ParagraphStyle(
        "TMSourceBody",
        parent=styles["Normal"],
        fontName=font,
        fontSize=9.2,
        leading=13.2,
        textColor=TEXT_MAIN,
    )

    def _draw_page(canvas, doc_obj) -> None:  # pragma: no cover - visual PDF layout
        canvas.saveState()
        width, height = A4
        canvas.setFillColor(THEME_DARK)
        canvas.rect(0, height - 13 * mm, width, 13 * mm, fill=1, stroke=0)
        canvas.setFillColor(THEME_ACCENT)
        canvas.rect(0, height - 13 * mm, 58 * mm, 13 * mm, fill=1, stroke=0)
        canvas.setFillColor(TEXT_LIGHT)
        canvas.setFont(font, 9)
        canvas.drawString(doc_obj.leftMargin, height - 8.2 * mm, "TimeMark Memory Export")
        canvas.setFillColor(colors.HexColor("#7a8b84"))
        canvas.setFont(font, 8)
        canvas.drawRightString(width - doc_obj.rightMargin, 8 * mm, f"Page {doc_obj.page}")
        canvas.drawString(doc_obj.leftMargin, 8 * mm, "Evidence-backed RAG answer")
        canvas.restoreState()

    story: list = []
    story.append(Paragraph(_esc(title or "RAG Export"), style_title))

    meta_parts = [f"Exported at UTC {created_at.strftime('%Y-%m-%d %H:%M:%S')}"]
    if sid:
        meta_parts.append(f"Space {sid}")
    story.append(Paragraph(_esc(" | ".join(meta_parts)), style_subtitle))

    if query:
        query_card = Table(
            [[Paragraph(f"<b>Question</b><br/>{_esc(query)}", style_query)]],
            colWidths=[content_width],
        )
        query_card.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), THEME_SURFACE),
                    ("BOX", (0, 0), (-1, -1), 0.7, THEME_BORDER),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(query_card)
        story.append(Spacer(1, 10))

    story.extend(_section_heading("Answer", style_h2))

    img_list: List[Dict[str, Any]] = [it for it in list(images or []) if isinstance(it, dict)]
    chunk_list: List[Dict[str, Any]] = [it for it in list(chunks or []) if isinstance(it, dict)]
    lookup = _build_image_lookup(img_list, space_id=sid)
    embedded_canons: Set[str] = set()
    used = 0
    figure_no = 1
    has_inline = False

    if include_images and sid and content and max_images > 0 and _looks_like_img_token(content):
        cursor = 0
        for m in _IMG_TOKEN_RE.finditer(content):
            has_inline = True
            before = content[cursor:m.start()]
            token = (m.group("id") or "").strip()
            cursor = m.end()

            _add_text_block(story, before, style_body, style_bullet)

            if used >= max_images:
                story.append(Paragraph(_esc(f"[image skipped: max_images={max_images}]"), style_note))
                story.append(Spacer(1, 6))
                continue

            desc = lookup.get(token) or lookup.get(_raw_from_canon(token)) or _make_minimal_descriptor(token, space_id=sid)
            ok = _add_image_block(
                story,
                space_id=sid,
                desc=desc,
                figure_no=figure_no,
                inline=True,
                max_width_pt=content_width,
                max_height_pt=A4[1] * 0.46,
                max_image_bytes=max_image_bytes,
                style_caption=style_caption,
            )
            if ok:
                used += 1
                figure_no += 1
                canon = _canon_from_desc(desc, space_id=sid)
                if canon:
                    embedded_canons.add(canon)
            else:
                _add_missing_image_note(story, token, style_note)

        _add_text_block(story, content[cursor:], style_body, style_bullet)
    else:
        _add_text_block(story, content or "", style_body, style_bullet)

    # Add visual references when the model did not use exact inline tokens, or when extra images were retrieved.
    if include_images and sid and img_list and max_images > 0:
        remaining: List[Dict[str, Any]] = []
        for it in img_list:
            canon = _canon_from_desc(it, space_id=sid)
            if canon and canon in embedded_canons:
                continue
            remaining.append(it)

        if remaining and used < max_images:
            heading = "Additional visual references" if has_inline else "Visual references"
            story.extend(_section_heading(heading, style_h2))
            if not has_inline:
                story.append(
                    Paragraph(
                        _esc(
                            "The exported answer did not contain exact inline image tokens, "
                            "so the retrieved images are shown here as figure references."
                        ),
                        style_note,
                    )
                )
                story.append(Spacer(1, 6))

            for it in remaining:
                if used >= max_images:
                    story.append(Paragraph(_esc(f"[image skipped: max_images={max_images}]"), style_note))
                    break
                ok = _add_image_block(
                    story,
                    space_id=sid,
                    desc=it,
                    figure_no=figure_no,
                    inline=False,
                    max_width_pt=content_width,
                    max_height_pt=A4[1] * 0.46,
                    max_image_bytes=max_image_bytes,
                    style_caption=style_caption,
                )
                if ok:
                    used += 1
                    figure_no += 1
                    canon = _canon_from_desc(it, space_id=sid)
                    if canon:
                        embedded_canons.add(canon)

    if chunk_list:
        story.extend(_section_heading("Text evidence", style_h2))
        for idx, chunk in enumerate(chunk_list, start=1):
            _add_source_card(
                story,
                idx=idx,
                chunk=chunk,
                max_width_pt=content_width,
                style_source_title=style_source_title,
                style_source_meta=style_source_meta,
                style_source_body=style_source_body,
            )

    doc.build(story, onFirstPage=_draw_page, onLaterPages=_draw_page)
    return buf.getvalue()
