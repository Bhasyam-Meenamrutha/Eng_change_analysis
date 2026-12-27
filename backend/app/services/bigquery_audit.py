import logging
from datetime import datetime, timezone
from typing import Dict, Optional, Protocol

from app.core.config import Settings

logger = logging.getLogger(__name__)


def build_chat_audit_row(
    username: str,
    question: str,
    answer: str,
    conversation_id: str,
    session_id: str,
    created_at: Optional[datetime] = None,
) -> Dict[str, str]:
    """Exact 6-column payload matching infra/backend_app.tf tarun_chat.messages."""
    ts = created_at or datetime.now(timezone.utc)
    return {
        "created_at": ts.isoformat(),
        "username": username,
        "question": question,
        "answer": answer,
        "conversation_id": conversation_id,
        "session_id": session_id,
    }


class ChatAuditLogger(Protocol):
    def log_turn(
        self,
        username: str,
        question: str,
        answer: str,
        conversation_id: str,
        session_id: str,
    ) -> None: ...


class NoOpAuditLogger:
    def log_turn(
        self,
        username: str,
        question: str,
        answer: str,
        conversation_id: str,
        session_id: str,
    ) -> None:
        return None


class BigQueryChatAuditLogger:
    """Best-effort writer for tarun_chat.messages; never raises into request flow."""

    def __init__(self, table_id: str, client=None) -> None:
        self._table_id = (table_id or "").strip()
        self._client = client

    def _get_client(self):
        if self._client is None:
            from google.cloud import bigquery  # lazy import

            self._client = bigquery.Client()
        return self._client

    def log_turn(
        self,
        username: str,
        question: str,
        answer: str,
        conversation_id: str,
        session_id: str,
    ) -> None:
        if not self._table_id:
            logger.warning("BIGQUERY_CHAT_TABLE not configured; skipping chat audit row.")
            return
        row = build_chat_audit_row(
            username=username,
            question=question,
            answer=answer,
            conversation_id=conversation_id,
            session_id=session_id,
        )
        try:
            errors = self._get_client().insert_rows_json(self._table_id, [row])
            if errors:
                logger.warning("BigQuery chat audit returned errors: %s", errors)
        except Exception as exc:
            logger.warning("BigQuery chat audit failed (non-fatal): %s", exc)


def build_chat_audit_logger(settings: Settings) -> ChatAuditLogger:
    if settings.APP_ENV == "dev":
        return NoOpAuditLogger()
    table = settings.BIGQUERY_CHAT_TABLE.strip()
    if not table and settings.GOOGLE_CLOUD_PROJECT.strip():
        table = f"{settings.GOOGLE_CLOUD_PROJECT.strip()}.tarun_chat.messages"
    return BigQueryChatAuditLogger(table_id=table)
