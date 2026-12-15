# app/api/v1/export.py
from __future__ import annotations

import io
from urllib.parse import quote
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.core.auth import SpaceAuthContext, require_space_role
from app.core.export.pdf_exporter import build_pdf_bytes

router = APIRouter(tags=["export"])


class ExportPdfImage(BaseModel):
    asset_id: Optional[str] = Field(default=None, description="Raw asset id (e.g., asset-xxxx).")
    asset_id_canon: Optional[str] = Field(default=None, description="Canonical asset id (space_id::asset-xxxx). Preferred.")
    mime: Optional[str] = Field(default=None, description="MIME type hint, e.g., image/jpeg.")
    caption: Optional[str] = Field(default=None, description="Optional caption shown under the image.")
    captured_at: Optional[str] = Field(default=None, description="Optional capture time shown under the image.")
    score: Optional[float] = Field(default=None, description="Optional retrieval score.")
    vec_score_norm: Optional[float] = Field(default=None, description="Optional vector score.")
    face_score: Optional[float] = Field(default=None, description="Optional face match score.")
    caption_score: Optional[float] = Field(default=None, description="Optional lexical caption score.")
    caption_vec_score_norm: Optional[float] = Field(default=None, description="Optional caption vector score.")


class ExportPdfChunk(BaseModel):
    chunk_id: Optional[str] = Field(default=None, description="Text chunk id shown in citations.")
    chunk_id_canon: Optional[str] = Field(default=None, description="Canonical text chunk id, when available.")
    document_id: Optional[str] = Field(default=None, description="Raw document id.")
    document_id_canon: Optional[str] = Field(default=None, description="Canonical document id, when available.")
    title: Optional[str] = Field(default=None, description="Optional source title.")
    document_title: Optional[str] = Field(default=None, description="Optional document title.")
    text: Optional[str] = Field(default=None, description="Source text preview/excerpt.")
    snippet: Optional[str] = Field(default=None, description="Source snippet preview.")
    content: Optional[str] = Field(default=None, description="Alternate source content field.")
    excerpt: Optional[str] = Field(default=None, description="Alternate source excerpt field.")
    passage: Optional[str] = Field(default=None, description="Alternate source passage field.")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Optional source metadata.")
    score: Optional[float] = Field(default=None, description="Optional source retrieval score.")


class ExportPdfRequest(BaseModel):
    title: str = Field(default="RAG Export", description="PDF title shown on the first line.")
    query: Optional[str] = Field(default=None, description="Optional user query that produced the answer.")
    content: str = Field(..., description="Main text to export into the PDF.")
    filename: Optional[str] = Field(default=None, description="Optional suggested filename (without extension).")

    # Images (optional). If content includes tokens like [img:space_id::asset-xxxx], images can be embedded inline.
    include_images: bool = Field(default=True, description="If true, embed images into PDF when provided.")
    images: List[ExportPdfImage] = Field(default_factory=list, description="Image descriptors from the RAG response.")
    chunks: List[ExportPdfChunk] = Field(default_factory=list, description="Text evidence descriptors from the RAG response.")
    max_images: int = Field(default=10, ge=0, le=50, description="Maximum number of images to embed.")
    max_image_bytes: int = Field(
        default=8 * 1024 * 1024,
        ge=1024 * 64,
        le=50 * 1024 * 1024,
        description="Maximum bytes per image.",
    )


@router.post(
    "/export/pdf",
    response_class=StreamingResponse,
    responses={
        200: {
            "content": {
                "application/pdf": {"schema": {"type": "string", "format": "binary"}}
            },
            "description": "PDF bytes",
        }
    },
)
def export_pdf(req: ExportPdfRequest, sctx: SpaceAuthContext = Depends(require_space_role("viewer"))):
    """English:
    Export given text content into a PDF and return it as a browser download.
    - Does NOT store anything in DB.
    - Uses the current space context and auth (same as other viewer routes).
    """
    sid = sctx.space_id

    # Basic filename sanitize
    base = (req.filename or req.title or "rag_export").strip()
    base = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in base)
    if not base:
        base = "rag_export"
    filename = f"{base}.pdf"

    # Convert image models to plain dicts for the exporter
    img_dicts: List[Dict[str, Any]] = []
    try:
        img_dicts = [im.model_dump() for im in (req.images or [])]
    except Exception:
        img_dicts = []

    chunk_dicts: List[Dict[str, Any]] = []
    try:
        chunk_dicts = [ch.model_dump() for ch in (req.chunks or [])]
    except Exception:
        chunk_dicts = []

    pdf_bytes = build_pdf_bytes(
        title=req.title or "RAG Export",
        content=req.content or "",
        query=req.query,
        space_id=sid,
        images=img_dicts,
        chunks=chunk_dicts,
        include_images=bool(req.include_images),
        max_images=int(req.max_images or 0),
        max_image_bytes=int(req.max_image_bytes or (8 * 1024 * 1024)),
    )
    disposition = f'attachment; filename="{filename}"' if filename.isascii() else (
        f"attachment; filename=timemark.pdf; filename*=UTF-8''{quote(filename)}"
    )
    headers = {"Content-Disposition": disposition}
    return StreamingResponse(io.BytesIO(pdf_bytes), media_type="application/pdf", headers=headers)
