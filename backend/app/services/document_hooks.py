from typing import Callable, List

_listeners: List[Callable[[str], None]] = []


def register_document_uploaded_listener(fn: Callable[[str], None]) -> None:
    if fn not in _listeners:
        _listeners.append(fn)


def on_document_uploaded(document_id: str) -> None:
    """Stable post-upload hook wired to RAG chunking/embedding in BL-004."""
    for listener in list(_listeners):
        listener(document_id)
