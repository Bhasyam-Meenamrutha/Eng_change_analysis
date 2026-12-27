import json
import time
from dataclasses import dataclass
from threading import Lock
from typing import Dict, List, Optional, Protocol

from app.core.config import Settings
from app.core.roles import Role, get_role_label
from app.core.security import hash_password


@dataclass(frozen=True)
class AccountRecord:
    username: str
    password_hash: str
    role: Role
    display_name: str


class AccountProvider(Protocol):
    def get_account(self, username: str) -> Optional[AccountRecord]: ...
    def list_dev_hints(self) -> List[Dict[str, str]]: ...
    def warm_up(self) -> None: ...


def _default_display_name(username: str, role: Role) -> str:
    return get_role_label(role) if username else role.value


class EnvDevAccountProvider:
    """Loads the 3 local sample accounts from .env (used ONLY when APP_ENV=dev)."""

    def __init__(self, settings: Settings) -> None:
        self._accounts: Dict[str, AccountRecord] = {}
        pairs = [
            (
                settings.DEV_USER_DESIGN_ENGINEER_USERNAME,
                settings.DEV_USER_DESIGN_ENGINEER_PASSWORD,
                Role.DESIGN_ENGINEER,
            ),
            (
                settings.DEV_USER_ENGINEERING_MANAGER_USERNAME,
                settings.DEV_USER_ENGINEERING_MANAGER_PASSWORD,
                Role.ENGINEERING_MANAGER,
            ),
            (
                settings.DEV_USER_CHIEF_ENGINEER_USERNAME,
                settings.DEV_USER_CHIEF_ENGINEER_PASSWORD,
                Role.CHIEF_ENGINEER,
            ),
        ]
        for username, password, role in pairs:
            if username and password:
                normalized = username.strip().lower()
                self._accounts[normalized] = AccountRecord(
                    username=username.strip(),
                    password_hash=hash_password(password),
                    role=role,
                    display_name=_default_display_name(username.strip(), role),
                )

    def warm_up(self) -> None:
        if not self._accounts:
            raise RuntimeError(
                "No DEV_USER_* accounts configured in .env for APP_ENV=dev."
            )

    def get_account(self, username: str) -> Optional[AccountRecord]:
        return self._accounts.get(username.strip().lower())

    def list_dev_hints(self) -> List[Dict[str, str]]:
        return [
            {"username": acc.username, "role_label": get_role_label(acc.role)}
            for acc in self._accounts.values()
        ]


def parse_accounts_secret_payload(raw_json: str) -> Dict[str, AccountRecord]:
    """Parses BL-010 tarun-accounts JSON payload strictly."""
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid accounts secret JSON: {exc}") from exc

    if not isinstance(data, dict) or not isinstance(data.get("accounts"), list):
        raise RuntimeError(
            'Accounts secret must be a JSON object with an "accounts" list.'
        )

    parsed: Dict[str, AccountRecord] = {}
    for idx, item in enumerate(data["accounts"]):
        if not isinstance(item, dict):
            raise RuntimeError(f"Account entry {idx} must be an object.")
        username = str(item.get("username", "")).strip()
        password_hash = str(item.get("password_hash", "")).strip()
        role_raw = str(item.get("role", "")).strip()

        if not username or not password_hash or not role_raw:
            raise RuntimeError(
                f"Account entry {idx} missing username, password_hash, or role."
            )
        if not password_hash.startswith("$argon2id$"):
            raise RuntimeError(
                f"Account entry '{username}' password_hash must use Argon2id."
            )
        try:
            role = Role(role_raw)
        except ValueError as exc:
            raise RuntimeError(
                f"Account entry '{username}' has unsupported role '{role_raw}'."
            ) from exc

        display_name = str(item.get("display_name") or "").strip() or _default_display_name(
            username, role
        )
        normalized = username.lower()
        if normalized in parsed:
            raise RuntimeError(f"Duplicate username '{username}' in accounts secret.")
        parsed[normalized] = AccountRecord(
            username=username,
            password_hash=password_hash,
            role=role,
            display_name=display_name,
        )

    if not parsed:
        raise RuntimeError("Accounts secret contains zero valid accounts.")
    return parsed


class SecretManagerAccountProvider:
    """Loads Argon2id accounts from GCP Secret Manager (APP_ENV=development)."""

    def __init__(
        self,
        secret_version: str,
        cache_ttl_seconds: int = 300,
        fetcher=None,
    ) -> None:
        if not secret_version or not secret_version.strip():
            raise RuntimeError("AUTH_ACCOUNT_SECRET_VERSION must not be empty.")
        self._secret_version = secret_version.strip()
        self._cache_ttl_seconds = cache_ttl_seconds
        self._fetcher = fetcher or self._fetch_from_gcp
        self._cache: Optional[Dict[str, AccountRecord]] = None
        self._expires_at: float = 0.0
        self._lock = Lock()

    def _fetch_from_gcp(self) -> str:
        from google.cloud import secretmanager  # lazy import for local dev

        client = secretmanager.SecretManagerServiceClient()
        response = client.access_secret_version(request={"name": self._secret_version})
        return response.payload.data.decode("utf-8")

    def _load(self, force: bool = False) -> Dict[str, AccountRecord]:
        now = time.monotonic()
        with self._lock:
            if not force and self._cache is not None and now < self._expires_at:
                return self._cache
            raw_json = self._fetcher()
            parsed = parse_accounts_secret_payload(raw_json)
            self._cache = parsed
            self._expires_at = now + self._cache_ttl_seconds
            return parsed

    def warm_up(self) -> None:
        self._load(force=True)

    def get_account(self, username: str) -> Optional[AccountRecord]:
        accounts = self._load(force=False)
        return accounts.get(username.strip().lower())

    def list_dev_hints(self) -> List[Dict[str, str]]:
        return []


def build_account_provider(settings: Settings, secret_fetcher=None) -> AccountProvider:
    if settings.APP_ENV == "dev":
        return EnvDevAccountProvider(settings)
    return SecretManagerAccountProvider(
        secret_version=settings.AUTH_ACCOUNT_SECRET_VERSION,
        cache_ttl_seconds=settings.AUTH_SECRET_CACHE_TTL_SECONDS,
        fetcher=secret_fetcher,
    )
