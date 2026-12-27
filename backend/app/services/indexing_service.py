from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.bom import BomItem
from app.models.document import Document
from app.models.supplier import Supplier
from app.services.chunker import build_document_chunks
from app.services.embeddings import EmbeddingProvider
from app.services.vector_store import VectorStoreProvider


class IndexingService:
    """Indexes or atomically re-indexes documents with 768-dim RETRIEVAL_DOCUMENT vectors."""

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        vector_store: VectorStoreProvider,
    ) -> None:
        self._embedder = embedding_provider
        self._store = vector_store

    def index_document(self, db: Session, document_id: str) -> int:
        doc = db.get(Document, document_id)
        if not doc or doc.is_deleted or doc.ingestion_status == "FAILED":
            return 0

        bom_rows = list(
            db.scalars(
                select(BomItem).where(BomItem.source_document_id == document_id)
            ).all()
        )
        supplier_rows = list(
            db.scalars(
                select(Supplier).where(Supplier.source_document_id == document_id)
            ).all()
        )
        chunks = build_document_chunks(doc, bom_rows, supplier_rows)
        if not chunks:
            self._store.delete_by_document(db, document_id)
            db.commit()
            return 0

        texts = [c["content"] for c in chunks]
        embeddings = self._embedder.embed_texts(texts, task_type="RETRIEVAL_DOCUMENT")
        count = self._store.upsert_chunks(db, document_id, chunks, embeddings)
        db.commit()
        return count

    def index_all_active(self, db: Session) -> int:
        docs = list(
            db.scalars(
                select(Document).where(
                    Document.is_deleted.is_(False),
                    Document.ingestion_status == "INDEXED",
                )
            ).all()
        )
        total = 0
        for doc in docs:
            total += self.index_document(db, doc.id)
        return total
