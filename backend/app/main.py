from contextlib import asynccontextmanager
from typing import Callable, Optional

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.config import Settings, load_settings
from app.core.security import LoginThrottler, SessionManager
from app.db.base import Base
from app.db.session import create_db_engine, create_session_factory
from app import models  # noqa: F401 - register SQLAlchemy metadata
from app.agents.orchestrator import AgentOrchestrator
from app.routes import auth, cad, ccb, chat, documents, ecrs, health
from app.services.account_provider import AccountProvider, build_account_provider
from app.services.bigquery_audit import ChatAuditLogger, build_chat_audit_logger
from app.services.cad_service import CadService
from app.services.chat_generator import ChatGenerator, build_chat_generator
from app.services.embeddings import EmbeddingProvider, build_embedding_provider
from app.services.indexing_service import IndexingService
from app.services.rag_retriever import HybridRagRetriever
from app.services.seed_service import seed_parts_and_mock_data
from app.services.storage import StorageProvider, build_storage_provider
from app.services.vector_store import SqlVectorStore, VectorStoreProvider


def _build_env_map(settings: Settings) -> dict:
    return {
        "DATABASE_URL": settings.DATABASE_URL,
        "DB_HOST": settings.DB_HOST,
        "DB_PORT": str(settings.DB_PORT),
        "DB_NAME": settings.DB_NAME,
        "DB_USER": settings.DB_USER,
        "DB_PASSWORD": settings.DB_PASSWORD,
    }


def create_app(
    settings: Optional[Settings] = None,
    secret_fetcher: Optional[Callable[[], str]] = None,
    storage_provider: Optional[StorageProvider] = None,
    db_engine=None,
    seed_on_startup: Optional[bool] = None,
    embedding_provider: Optional[EmbeddingProvider] = None,
    vector_store: Optional[VectorStoreProvider] = None,
    chat_generator: Optional[ChatGenerator] = None,
    chat_audit_logger: Optional[ChatAuditLogger] = None,
) -> FastAPI:
    active_settings = settings or load_settings()
    provider: AccountProvider = build_account_provider(
        active_settings, secret_fetcher=secret_fetcher
    )
    active_storage: StorageProvider = storage_provider or build_storage_provider(
        active_settings
    )
    cad_service = CadService(active_storage)
    engine = db_engine or create_db_engine(
        env=_build_env_map(active_settings),
        allow_sqlite_default=active_settings.is_dev,
    )
    session_factory = create_session_factory(engine)
    should_seed = active_settings.is_dev if seed_on_startup is None else seed_on_startup

    active_embedder: EmbeddingProvider = embedding_provider or build_embedding_provider(
        active_settings
    )
    active_vector_store: VectorStoreProvider = vector_store or SqlVectorStore()
    indexing_service = IndexingService(active_embedder, active_vector_store)
    rag_retriever = HybridRagRetriever(active_embedder, active_vector_store)
    active_generator: ChatGenerator = chat_generator or build_chat_generator(
        active_settings
    )
    active_audit: ChatAuditLogger = chat_audit_logger or build_chat_audit_logger(
        active_settings
    )
    agent_orchestrator = AgentOrchestrator(
        settings=active_settings,
        cad_service=cad_service,
        rag_retriever=rag_retriever,
    )

    session_manager = SessionManager(
        secret_key=active_settings.AUTH_SESSION_SECRET,
        ttl_seconds=active_settings.AUTH_SESSION_TTL_SECONDS,
    )
    throttler = LoginThrottler(
        max_failures=5,
        window_seconds=300,
        cooldown_seconds=60,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        provider.warm_up()
        if active_settings.is_dev and engine.dialect.name == "sqlite":
            Base.metadata.create_all(bind=engine)
        if should_seed:
            with session_factory() as db:
                seed_parts_and_mock_data(db, active_storage)
                indexing_service.index_all_active(db)
        yield

    app = FastAPI(
        title="Agentic Engineering Change Impact Analyzer API",
        version="0.3.0",
        lifespan=lifespan,
    )
    app.state.settings = active_settings
    app.state.account_provider = provider
    app.state.storage_provider = active_storage
    app.state.cad_service = cad_service
    app.state.db_engine = engine
    app.state.db_session_factory = session_factory
    app.state.embedding_provider = active_embedder
    app.state.vector_store = active_vector_store
    app.state.indexing_service = indexing_service
    app.state.rag_retriever = rag_retriever
    app.state.chat_generator = active_generator
    app.state.chat_audit_logger = active_audit
    app.state.agent_orchestrator = agent_orchestrator
    app.state.session_manager = session_manager
    app.state.throttler = throttler

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        return response

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error."},
        )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(documents.router)
    app.include_router(chat.router)
    app.include_router(cad.router)
    app.include_router(ecrs.router)
    app.include_router(ccb.router)
    return app


app = create_app()
