import time
import uuid
from collections import defaultdict
from dataclasses import dataclass
from threading import Lock
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import HTTPException, Request, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.core.config import Settings
from app.core.roles import Role

SESSION_COOKIE_NAME = "eca_session"
_hasher = PasswordHasher()


def hash_password(plain_password: str) -> str:
    return _hasher.hash(plain_password)


def verify_password(password_hash: str, plain_password: str) -> bool:
    try:
        return _hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError, ValueError):
        return False


class SessionManager:
    """Signs HttpOnly session cookies and tracks revoked session IDs in memory."""

    def __init__(self, secret_key: str, ttl_seconds: int) -> None:
        self._serializer = URLSafeTimedSerializer(secret_key, salt="eca-session-v1")
        self._ttl_seconds = ttl_seconds
        self._revoked_jtis: Set[str] = set()
        self._lock = Lock()

    def create_token(self, username: str, role: Role) -> Tuple[str, int]:
        now = int(time.time())
        exp = now + self._ttl_seconds
        payload = {
            "jti": str(uuid.uuid4()),
            "sub": username,
            "role": role.value,
            "iat": now,
            "exp": exp,
        }
        return self._serializer.dumps(payload), exp

    def verify_token(self, token: str) -> Optional[dict]:
        try:
            payload = self._serializer.loads(token, max_age=self._ttl_seconds)
        except (BadSignature, SignatureExpired):
            return None

        jti = payload.get("jti")
        if not jti:
            return None
        with self._lock:
            if jti in self._revoked_jtis:
                return None
        exp = payload.get("exp")
        if not isinstance(exp, int) or int(time.time()) >= exp:
            return None
        return payload

    def revoke_token(self, token: str) -> None:
        try:
            payload = self._serializer.loads(token, max_age=self._ttl_seconds)
        except (BadSignature, SignatureExpired):
            return
        jti = payload.get("jti")
        if jti:
            with self._lock:
                self._revoked_jtis.add(jti)


@dataclass
class _AttemptWindow:
    failures: List[float]
    cooldown_until: Optional[float] = None


class LoginThrottler:
    """Sliding-window login throttler: 5 failed attempts in 5 min -> 60s cooldown."""

    def __init__(
        self,
        max_failures: int = 5,
        window_seconds: int = 300,
        cooldown_seconds: int = 60,
    ) -> None:
        self._max_failures = max_failures
        self._window_seconds = window_seconds
        self._cooldown_seconds = cooldown_seconds
        self._entries: Dict[Tuple[str, str], _AttemptWindow] = defaultdict(
            lambda: _AttemptWindow(failures=[])
        )
        self._lock = Lock()

    def _key(self, username: str, client_ip: str) -> Tuple[str, str]:
        return (username.strip().lower(), client_ip or "unknown")

    def check_allowed(self, username: str, client_ip: str) -> None:
        key = self._key(username, client_ip)
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(key)
            if not entry:
                return
            if entry.cooldown_until is not None:
                if now < entry.cooldown_until:
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="Too many failed attempts. Please try again shortly.",
                    )
                entry.cooldown_until = None
                entry.failures.clear()

    def record_failure(self, username: str, client_ip: str) -> None:
        key = self._key(username, client_ip)
        now = time.monotonic()
        cutoff = now - self._window_seconds
        with self._lock:
            entry = self._entries[key]
            entry.failures = [ts for ts in entry.failures if ts >= cutoff]
            entry.failures.append(now)
            if len(entry.failures) >= self._max_failures:
                entry.cooldown_until = now + self._cooldown_seconds
                entry.failures.clear()

    def reset(self, username: str, client_ip: str) -> None:
        key = self._key(username, client_ip)
        with self._lock:
            self._entries.pop(key, None)


def _extract_origin(header_value: str) -> str:
    parsed = urlparse(header_value.strip())
    if not parsed.scheme or not parsed.netloc:
        return ""
    return f"{parsed.scheme}://{parsed.netloc}".rstrip("/").lower()


def validate_request_origin(request: Request, settings: Settings) -> None:
    """Enforce Origin/Referer same-origin validation on mutating requests."""
    if request.method.upper() in {"GET", "HEAD", "OPTIONS"}:
        return

    allowed = settings.AUTH_ALLOWED_ORIGIN.strip().rstrip("/").lower()
    origin = request.headers.get("origin")
    referer = request.headers.get("referer")

    candidate = ""
    if origin:
        candidate = _extract_origin(origin)
    elif referer:
        candidate = _extract_origin(referer)

    if settings.APP_ENV == "development":
        if not candidate or candidate != allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-origin request forbidden.",
            )
    else:
        if candidate and candidate != allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-origin request forbidden.",
            )
