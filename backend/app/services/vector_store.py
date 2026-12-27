import math
import uuid
from dataclasses import dataclass
from typing import Dict, List, Optional, Protocol

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.chunk import DocumentChunk
from app.models.document import Document


@dataclass
class ScoredChunk:
    chunk: DocumentChunk
    score: float


def cosine_similarity(a: List[float], b: List[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


class VectorStoreProvider(Protocol):
    """Pluggable interface enabling future cutover to Vertex AI Vector Search."""

    def delete_by_document(self, db: Session, document_id: str) -> None: ...
    def upsert_chunks(
        self,
        db: Session,
        document_id: str,
        chunks: List[Dict],
        embeddings: List[List[float]],
    ) -> int: ...
    def similarity_search(
        self,
        db: Session,
        query_embedding: List[float],
        role: str,
        folder_filter: Optional[str] = None,
        part_filter: Optional[str] = None,
        top_k: int = 8,
    ) -> List[ScoredChunk]: ...


class SqlVectorStore:
    """Portable vector store: uses pgvector <=> on PostgreSQL and exact cosine on SQLite."""

    def delete_by_document(self, db: Session, document_id: str) -> None:
        db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document_id))

    def upsert_chunks(
        self,
        db: Session,
        document_id: str,
        chunks: List[Dict],
        embeddings: List[List[float]],
    ) -> int:
        if len(chunks) != len(embeddings):
            raise ValueError("Chunks and embeddings length mismatch.")
        self.delete_by_document(db, document_id)
        for chunk, vec in zip(chunks, embeddings):
            db.add(
                DocumentChunk(
                    id=str(uuid.uuid4()),
                    document_id=document_id,
                    chunk_index=chunk["chunk_index"],
                    content=chunk["content"],
                    metadata_json=chunk["metadata_json"],
                    embedding=vec,
                    token_count=chunk["token_count"],
                )
            )
        db.flush()
        return len(chunks)

    def similarity_search(
        self,
        db: Session,
        query_embedding: List[float],
        role: str,
        folder_filter: Optional[str] = None,
        part_filter: Optional[str] = None,
        top_k: int = 8,
    ) -> List[ScoredChunk]:
        dialect = db.bind.dialect.name if db.bind is not None else "sqlite"

        if dialect == "postgresql":
            distance = DocumentChunk.embedding.cosine_distance(query_embedding)
            stmt = (
                select(DocumentChunk, Document, (1.0 - distance).label("score"))
                .join(Document, Document.id == DocumentChunk.document_id)
                .where(
                    Document.is_deleted.is_(False),
                    Document.ingestion_status == "INDEXED",
                )
                .order_by(distance)
                .limit(max(top_k * 4, 24))
            )
            if folder_filter:
                stmt = stmt.where(Document.folder_prefix == folder_filter.strip().lower())
            rows = db.execute(stmt).all()
            scored: List[ScoredChunk] = []
            part_q = (part_filter or "").strip().upper()
            for chunk, doc, score in rows:
                allowed = doc.allowed_roles or []
                if allowed and role not in allowed:
                    continue
                if part_q and part_q != "ALL":
                    tags = [str(t).upper() for t in (doc.part_tags or [])]
                    meta_part = str((chunk.metadata_json or {}).get("part_id") or "").upper()
                    if "ALL" not in tags and part_q not in tags and meta_part != part_q:
                        continue
                scored.append(ScoredChunk(chunk=chunk, score=round(float(score), 4)))
                if len(scored) >= top_k:
                    break
            return scored

        # SQLite exact cosine fallback (APP_ENV=dev)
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
        rows = db.execute(stmt).all()
        part_q = (part_filter or "").strip().upper()
        candidates: List[ScoredChunk] = []
        for chunk, doc in rows:
            allowed = doc.allowed_roles or []
            if allowed and role not in allowed:
                continue
            if part_q and part_q != "ALL":
                tags = [str(t).upper() for t in (doc.part_tags or [])]
                meta_part = str((chunk.metadata_json or {}).get("part_id") or "").upper()
                if "ALL" not in tags and part_q not in tags and meta_part != part_q:
                    continue
            sim = cosine_similarity(query_embedding, list(chunk.embedding))
            candidates.append(ScoredChunk(chunk=chunk, score=round(sim, 4)))
        candidates.sort(key=lambda item: item.score, reverse=True)
        return candidates[:top_k]
