import os
from pathlib import Path
from typing import Generator, Mapping, Optional

from fastapi import Request
from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session, sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_LOCAL_SQLITE = REPO_ROOT / "backend" / "local_dev.db"


def build_database_url(
    env: Optional[Mapping[str, str]] = None,
    allow_sqlite_default: bool = False,
) -> URL:
    """Build SQLAlchemy URL from DATABASE_URL or DB_* env vars without logging secrets."""
    source = env if env is not None else os.environ

    explicit = (source.get("DATABASE_URL") or "").strip()
    if explicit:
        return make_url(explicit)

    host = (source.get("DB_HOST") or "").strip()
    port_raw = (source.get("DB_PORT") or "5432").strip()
    name = (source.get("DB_NAME") or "").strip()
    user = (source.get("DB_USER") or "").strip()
    password = source.get("DB_PASSWORD") or ""

    if not host and allow_sqlite_default:
        DEFAULT_LOCAL_SQLITE.parent.mkdir(parents=True, exist_ok=True)
        return make_url(f"sqlite:///{DEFAULT_LOCAL_SQLITE.as_posix()}")

    missing = []
    if not host:
        missing.append("DB_HOST")
    if not name:
        missing.append("DB_NAME")
    if not user:
        missing.append("DB_USER")
    if not password:
        missing.append("DB_PASSWORD")

    if missing:
        raise RuntimeError(
            f"Missing required database environment variables: {', '.join(missing)}"
        )

    try:
        port = int(port_raw)
    except ValueError as exc:
        raise RuntimeError("DB_PORT must be a valid integer.") from exc

    if not (1 <= port <= 65535):
        raise RuntimeError("DB_PORT must be between 1 and 65535.")

    return URL.create(
        drivername="postgresql+psycopg",
        username=user,
        password=password,
        host=host,
        port=port,
        database=name,
    )


def mask_database_url(url: URL) -> str:
    """Return DSN safe for logs (password always masked)."""
    return url.render_as_string(hide_password=True)


def create_db_engine(
    env: Optional[Mapping[str, str]] = None,
    allow_sqlite_default: bool = False,
    url: Optional[URL] = None,
) -> Engine:
    resolved = url or build_database_url(env, allow_sqlite_default=allow_sqlite_default)
    connect_args = {"check_same_thread": False} if resolved.get_backend_name() == "sqlite" else {}
    return create_engine(resolved, pool_pre_ping=True, connect_args=connect_args, future=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db(request: Request) -> Generator[Session, None, None]:
    session_factory: sessionmaker[Session] = request.app.state.db_session_factory
    db = session_factory()
    try:
        yield db
    finally:
        db.close()
