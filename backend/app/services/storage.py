import re
from pathlib import Path
from typing import List, Protocol, Tuple

from fastapi import HTTPException, status

from app.core.config import Settings

DOC_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".csv", ".xlsx", ".json"}
CAD_EXTENSIONS = {".step", ".stp", ".stl", ".glb"}
ALLOWED_EXTENSIONS = DOC_EXTENSIONS | CAD_EXTENSIONS

_SAFE_CHAR_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(raw_filename: str) -> str:
    if not raw_filename or not raw_filename.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename must not be empty.",
        )
    if "\x00" in raw_filename or "/" in raw_filename or "\\" in raw_filename or ".." in raw_filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename: path traversal characters are not allowed.",
        )
    cleaned = _SAFE_CHAR_RE.sub("_", raw_filename.strip()).strip("._")
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename contains no valid characters.",
        )
    return cleaned[:200]


def validate_upload_constraints(
    filename: str,
    size_bytes: int,
    max_doc_mb: int,
    max_cad_mb: int,
) -> Tuple[str, str]:
    sanitized = sanitize_filename(filename)
    ext = Path(sanitized).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file type '{ext or 'unknown'}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )
    if size_bytes <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must not be empty (0 bytes).",
        )
    is_cad = ext in CAD_EXTENSIONS
    max_bytes = (max_cad_mb if is_cad else max_doc_mb) * 1024 * 1024
    if size_bytes > max_bytes:
        limit_mb = max_cad_mb if is_cad else max_doc_mb
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {limit_mb} MB limit for {'CAD' if is_cad else 'document'} uploads.",
        )
    return sanitized, ext


def build_object_key(folder_prefix: str, document_id: str, sanitized_filename: str) -> str:
    return f"{folder_prefix}/{document_id}/{sanitized_filename}"


class StorageProvider(Protocol):
    def put_bytes(self, object_key: str, data: bytes, content_type: str) -> str: ...
    def get_bytes(self, object_key: str) -> bytes: ...
    def exists(self, object_key: str) -> bool: ...
    def list_keys(self, prefix: str) -> List[str]: ...


class LocalDiskStorage:
    """Local object store under backend/local_storage/ (APP_ENV=dev)."""

    def __init__(self, root_dir: str) -> None:
        self._root = Path(root_dir).resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def _resolve_safe(self, object_key: str) -> Path:
        if "\x00" in object_key or ".." in object_key.split("/"):
            raise ValueError("Unsafe object key rejected.")
        target = (self._root / object_key).resolve()
        if not str(target).startswith(str(self._root)):
            raise ValueError("Resolved storage path escapes root directory.")
        return target

    def put_bytes(self, object_key: str, data: bytes, content_type: str) -> str:
        target = self._resolve_safe(object_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return f"local://{object_key}"

    def get_bytes(self, object_key: str) -> bytes:
        target = self._resolve_safe(object_key)
        if not target.exists():
            raise FileNotFoundError(f"Stored object not found: {object_key}")
        return target.read_bytes()

    def exists(self, object_key: str) -> bool:
        return self._resolve_safe(object_key).exists()

    def list_keys(self, prefix: str) -> List[str]:
        normalized = prefix.strip("/")
        if "\x00" in normalized or ".." in normalized.split("/"):
            raise ValueError("Unsafe storage prefix rejected.")
        base = self._resolve_safe(normalized) if normalized else self._root
        if not base.exists():
            return []
        if base.is_file():
            return [base.relative_to(self._root).as_posix()]
        return sorted(
            p.relative_to(self._root).as_posix()
            for p in base.rglob("*")
            if p.is_file()
        )


class GCSStorage:
    """Google Cloud Storage adapter targeting infra/product_storage.tf managed folders."""

    def __init__(self, bucket_name: str, client=None) -> None:
        if not bucket_name or not bucket_name.strip():
            raise RuntimeError("GCS_BUCKET must not be empty.")
        self._bucket_name = bucket_name.strip()
        self._client = client

    def _get_bucket(self):
        if self._client is None:
            from google.cloud import storage  # lazy import for local dev

            self._client = storage.Client()
        return self._client.bucket(self._bucket_name)

    def put_bytes(self, object_key: str, data: bytes, content_type: str) -> str:
        blob = self._get_bucket().blob(object_key)
        blob.upload_from_string(data, content_type=content_type)
        return f"gs://{self._bucket_name}/{object_key}"

    def get_bytes(self, object_key: str) -> bytes:
        blob = self._get_bucket().blob(object_key)
        return blob.download_as_bytes()

    def exists(self, object_key: str) -> bool:
        blob = self._get_bucket().blob(object_key)
        return bool(blob.exists())

    def list_keys(self, prefix: str) -> List[str]:
        normalized = prefix.strip("/")
        if "\x00" in normalized or ".." in normalized.split("/"):
            raise ValueError("Unsafe storage prefix rejected.")
        blobs = self._get_bucket().list_blobs(prefix=normalized)
        return sorted(blob.name for blob in blobs)


def build_storage_provider(settings: Settings) -> StorageProvider:
    if settings.APP_ENV == "dev":
        return LocalDiskStorage(settings.LOCAL_STORAGE_DIR)
    return GCSStorage(settings.GCS_BUCKET)
