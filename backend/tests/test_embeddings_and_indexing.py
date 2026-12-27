from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import Settings
from app.main import create_app
from app.models.chunk import DocumentChunk
from app.services.chunker import chunk_text_with_overlap
from app.services.embeddings import (
    EMBEDDING_DIM,
    LocalEmbeddingProvider,
    VertexAIEmbeddingProvider,
)


def test_vertex_embedding_provider_requests_768_dims_and_task_types():
    calls = []

    def fake_embed_content(model, contents, config):
        calls.append(
            {
                "model": model,
                "contents": contents,
                "task_type": config.task_type,
                "output_dimensionality": config.output_dimensionality,
            }
        )
        return SimpleNamespace(
            embeddings=[SimpleNamespace(values=[0.01] * EMBEDDING_DIM) for _ in contents]
        )

    mock_client = MagicMock()
    mock_client.models.embed_content.side_effect = fake_embed_content

    provider = VertexAIEmbeddingProvider(
        model_name="gemini-embedding-001",
        project="test-proj",
        location="global",
        client=mock_client,
    )
    doc_vecs = provider.embed_texts(["Front Splitter BOM"], task_type="RETRIEVAL_DOCUMENT")
    query_vecs = provider.embed_texts(["splitter supplier"], task_type="RETRIEVAL_QUERY")

    assert len(doc_vecs[0]) == 768
    assert len(query_vecs[0]) == 768
    assert calls[0]["model"] == "gemini-embedding-001"
    assert calls[0]["task_type"] == "RETRIEVAL_DOCUMENT"
    assert calls[0]["output_dimensionality"] == 768
    assert calls[1]["task_type"] == "RETRIEVAL_QUERY"
    assert calls[1]["output_dimensionality"] == 768


def test_local_embedder_is_deterministic_768_dim_and_chunker_overlaps():
    emb = LocalEmbeddingProvider()
    v1 = emb.embed_texts(["Air Intake Duct"], task_type="RETRIEVAL_DOCUMENT")[0]
    v2 = emb.embed_texts(["Air Intake Duct"], task_type="RETRIEVAL_DOCUMENT")[0]
    assert len(v1) == 768
    assert v1 == v2

    slices = chunk_text_with_overlap("word " * 400, chunk_size=300, overlap=50)
    assert len(slices) > 3


def test_reindex_replaces_chunks_atomically_without_duplicates(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        APP_ENV="dev",
        AUTH_ALLOWED_ORIGIN="http://localhost:5173",
        AUTH_SESSION_SECRET="idx-test-secret",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'idx.db').as_posix()}",
        LOCAL_STORAGE_DIR=str(tmp_path / "storage"),
        DEV_USER_DESIGN_ENGINEER_USERNAME="design_engineer",
        DEV_USER_DESIGN_ENGINEER_PASSWORD="DesignPassword123!",
    )
    app = create_app(settings=settings, seed_on_startup=True)
    with TestClient(app) as client:
        client.post(
            "/api/auth/login",
            json={"username": "design_engineer", "password": "DesignPassword123!"},
        )
        r1 = client.post("/api/documents/seed-ecr-001/reindex")
        assert r1.status_code == 200
        count1 = r1.json()["indexed_chunks"]

        r2 = client.post("/api/documents/seed-ecr-001/reindex")
        assert r2.status_code == 200
        count2 = r2.json()["indexed_chunks"]
        assert count1 == count2 and count1 > 0

        with app.state.db_session_factory() as db:
            rows = list(
                db.scalars(
                    select(DocumentChunk).where(DocumentChunk.document_id == "seed-ecr-001")
                ).all()
            )
            assert len(rows) == count1
