import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.chunk import DocumentChunk
from app.models.document import Document
from app.schemas.chat import Citation
from app.services.embeddings import EmbeddingProvider
from app.services.vector_store import VectorStoreProvider

_TERM_RE = re.compile(r"[a-z0-9-]+")
_STOP_WORDS = {
    "the", "and", "for", "with", "what", "which", "who", "how", "from", "are",
    "that", "this", "into", "about", "our", "all", "can", "you", "me", "of", "to", "in", "a", "an", "is",
}


@dataclass
class RetrievedChunk:
    document_id: str
    filename: str
    folder_prefix: str
    location_label: str
    content: str
    score: float
    part_tags: List[str]

    def to_citation(self) -> Citation:
        return Citation(
            document_id=self.document_id,
            filename=self.filename,
            folder_prefix=self.folder_prefix,
            location_label=self.location_label,
            excerpt=self.content[:280],
            score=self.score,
        )


class RagContextPort(Protocol):
    """Port reused directly by Wave 4 AI agents (BL-007, BL-008)."""

    def retrieve(
        self,
        db: Session,
        query: str,
        role: str,
        folder_filter: Optional[str] = None,
        part_filter: Optional[str] = None,
        top_k: int = 8,
    ) -> List[RetrievedChunk]: ...


def _query_terms(query: str) -> List[str]:
    return [
        t
        for t in _TERM_RE.findall((query or "").lower())
        if len(t) >= 2 and t not in _STOP_WORDS
    ]


class HybridRagRetriever:
    """Combines 768-dim RETRIEVAL_QUERY vector similarity with exact keyword/part matching."""

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        vector_store: VectorStoreProvider,
    ) -> None:
        self._embedder = embedding_provider
        self._store = vector_store

    def retrieve(
        self,
        db: Session,
        query: str,
        role: str,
        folder_filter: Optional[str] = None,
        part_filter: Optional[str] = None,
        top_k: int = 8,
    ) -> List[RetrievedChunk]:
        query_vec = self._embedder.embed_texts([query], task_type="RETRIEVAL_QUERY")[0]
        vec_hits = self._store.similarity_search(
            db=db,
            query_embedding=query_vec,
            role=role,
            folder_filter=folder_filter,
            part_filter=part_filter,
            top_k=max(top_k * 2, 12),
        )

        # Also boost exact keyword/part-number matches across authorized active chunks
        terms = _query_terms(query)
        score_map: Dict[str, tuple[DocumentChunk, float]] = {
            h.chunk.id: (h.chunk, max(0.0, h.score)) for h in vec_hits
        }

        if terms:
            stmt = (
                select(DocumentChunk, Document)
                .join(Document, Document.id == DocumentChunk.document_id)
                .where(
                    Document.is_deleted.is_(False),
                    Document.ingestion_status == "INDEXED",
                )
            )
            if folder_filter:
                stmt = stmt.where(Document.folder_prefix == folder_filter.strip().lower())
            part_q = (part_filter or "").strip().upper()
            for chunk, doc in db.execute(stmt).all():
                allowed = doc.allowed_roles or []
                if allowed and role not in allowed:
                    continue
                if part_q and part_q != "ALL":
                    tags = [str(t).upper() for t in (doc.part_tags or [])]
                    meta_part = str((chunk.metadata_json or {}).get("part_id") or "").upper()
                    if "ALL" not in tags and part_q not in tags and meta_part != part_q:
                        continue
                low = chunk.content.lower()
                hits = sum(1 for t in terms if t in low)
                if hits > 0:
                    lexical_boost = min(0.65, hits * 0.22)
                    prev = score_map.get(chunk.id, (chunk, 0.0))[1]
                    score_map[chunk.id] = (chunk, round(prev + lexical_boost, 4))

        ranked = sorted(score_map.values(), key=lambda x: x[1], reverse=True)
        out: List[RetrievedChunk] = []
        for chunk, score in ranked[:top_k]:
            meta = chunk.metadata_json or {}
            out.append(
                RetrievedChunk(
                    document_id=chunk.document_id,
                    filename=str(meta.get("filename", "unknown")),
                    folder_prefix=str(meta.get("folder_prefix", "")),
                    location_label=str(meta.get("location_label", f"chunk {chunk.chunk_index}")),
                    content=chunk.content,
                    score=score,
                    part_tags=list(meta.get("part_tags", [])),
                )
            )
        return out
