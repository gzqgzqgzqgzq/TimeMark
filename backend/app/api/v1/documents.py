from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
import json
from pydantic import BaseModel, Field

from app.core.auth import SpaceAuthContext, require_editor_strict, require_viewer
from app.core.storage.db import get_session
from app.core.storage.models import ChunkRow, DocumentRow
from app.core.utils.space import canon_id
from app.api.v1.openapi_models import DeleteDocumentResponse


router = APIRouter(tags=["documents"])


@router.get("/documents/{document_id}/chunks")
def get_document_chunks(
    document_id: str,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_viewer),
):
    """Return all chunks for a document, sorted by chunk_index. Used to display original text in Organize."""
    sid = sctx.space_id
    doc_id_canon = canon_id(sid, document_id)

    with get_session() as db:
        doc = db.query(DocumentRow).filter(
            DocumentRow.space_id == sid, DocumentRow.id == doc_id_canon
        ).one_or_none()
        if not doc:
            raise HTTPException(status_code=404, detail="document not found")

        chunks = (
            db.query(ChunkRow)
            .filter(ChunkRow.space_id == sid, ChunkRow.document_id == doc_id_canon)
            .order_by(ChunkRow.chunk_index.asc())
            .all()
        )

    return {
        "ok": True,
        "document_id": document_id,
        "chunks": [
            {
                "chunk_id": c.id,
                "chunk_index": c.chunk_index,
                "text": c.text or "",
            }
            for c in chunks
        ],
    }


class UpdateDocumentTextRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=500000)


@router.patch("/documents/{document_id}")
def update_document_text(
    document_id: str,
    body: UpdateDocumentTextRequest,
    request: Request,
    sctx: SpaceAuthContext = Depends(require_editor_strict),
):
    """Update the text content of a document. Re-chunks and re-embeds automatically."""
    from app.core.index.ingest import ingest_text

    sid = sctx.space_id
    doc_id_canon = canon_id(sid, document_id)

    with get_session() as db:
        doc = db.query(DocumentRow).filter(
            DocumentRow.space_id == sid, DocumentRow.id == doc_id_canon
        ).one_or_none()
        if not doc:
            raise HTTPException(status_code=404, detail="document not found")

        # English: This endpoint is the real document-edit path. Preserve the
        # original document source metadata, especially for audio ASR transcripts.
        try:
            existing_metadata = json.loads(doc.metadata_json or "{}")
            if not isinstance(existing_metadata, dict):
                existing_metadata = {}
        except Exception:
            existing_metadata = {}
        existing_metadata["source_type"] = doc.source_type or existing_metadata.get("source_type") or "manual_text"
        existing_metadata["edited_via"] = "documents_patch"

    # Re-ingest with new text — handles chunk deletion, re-chunking, re-embedding
    # while keeping the document's previous source metadata/link semantics.
    ingest_text(document_id=document_id, text=body.text, metadata=existing_metadata, space_id=sid)

    return {"ok": True, "document_id": document_id}


@router.delete("/documents/{document_id}", responses={200: {"model": DeleteDocumentResponse}})
def delete_document_api(
    document_id: str,
    request: Request,
    delete_assets: bool = Query(False),
    sctx: SpaceAuthContext = Depends(require_editor_strict),
):
    from app.core.index.delete_ops import delete_document

    sid = sctx.space_id
    try:
        return delete_document(document_id=document_id, delete_assets=delete_assets, space_id=sid)  # type: ignore
    except TypeError:
        return delete_document(document_id=document_id, delete_assets=delete_assets)
