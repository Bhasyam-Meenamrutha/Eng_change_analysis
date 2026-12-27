import json
import re
from typing import List, Optional, Protocol, Tuple

from app.core.config import Settings
from app.schemas.chat import EcrPatchSuggestion
from app.services.rag_retriever import RetrievedChunk

IN_SCOPE_PART_LIST = (
    "Air Intake Duct, Rear Spoiler, Front Splitter, Splash Shield, Front Grille, Side Skirt"
)

_CHANGE_RE = re.compile(
    r"(?:from|change)\s+([^\s,;]+(?:\s+mm)?)\s+to\s+([^\s,;]+(?:\s+mm)?)",
    re.IGNORECASE,
)


class ChatGenerator(Protocol):
    def generate(
        self,
        question: str,
        mode: str,
        chunks: List[RetrievedChunk],
        active_ecr_doc_id: Optional[str] = None,
        active_ecr_filename: Optional[str] = None,
    ) -> Tuple[str, Optional[EcrPatchSuggestion]]: ...


class LocalGroundedGenerator:
    """Deterministic grounded responder for offline APP_ENV=dev (zero GCP calls)."""

    def generate(
        self,
        question: str,
        mode: str,
        chunks: List[RetrievedChunk],
        active_ecr_doc_id: Optional[str] = None,
        active_ecr_filename: Optional[str] = None,
    ) -> Tuple[str, Optional[EcrPatchSuggestion]]:
        if not chunks or max(c.score for c in chunks) < 0.08:
            msg = (
                "I could not find relevant information for that request in the uploaded "
                f"BOM, supplier, or ECR files. Supported in-scope parts are: {IN_SCOPE_PART_LIST}."
            )
            return msg, None

        top = chunks[:4]
        bullet_lines = [
            f"- {c.content} [{c.filename} {c.location_label}]" for c in top
        ]
        answer = "Based on the uploaded engineering files:\n\n" + "\n".join(bullet_lines)

        patch: Optional[EcrPatchSuggestion] = None
        if mode == "ecr_assist":
            m = _CHANGE_RE.search(question)
            before_txt = m.group(1) if m else "Current baseline specification in ECR"
            after_txt = m.group(2) if m else question.strip()
            target_chunk = next(
                (c for c in chunks if c.folder_prefix == "ecr"), top[0]
            )
            patch = EcrPatchSuggestion(
                target_document_id=active_ecr_doc_id or target_chunk.document_id,
                target_filename=active_ecr_filename or target_chunk.filename,
                section="Proposed Change",
                before=before_txt,
                after=after_txt,
                rationale=(
                    f"Proposed revision derived from your request and grounded in "
                    f"[{target_chunk.filename} {target_chunk.location_label}]."
                ),
            )
            answer += (
                "\n\nI drafted a reviewable **Before vs After** ECR change card below. "
                "Nothing is modified until a Design Engineer confirms **Apply to Draft ECR**."
            )
        return answer, patch


class VertexGeminiGenerator:
    """Vertex AI Gemini generator (gemini-3-flash-preview) with strict citation rules."""

    def __init__(self, model_name: str, project: str, location: str, client=None) -> None:
        self._model_name = model_name
        self._project = project
        self._location = location
        self._client = client

    def _get_client(self):
        if self._client is None:
            from google import genai  # lazy import

            self._client = genai.Client(
                vertexai=True,
                project=self._project,
                location=self._location,
            )
        return self._client

    def generate(
        self,
        question: str,
        mode: str,
        chunks: List[RetrievedChunk],
        active_ecr_doc_id: Optional[str] = None,
        active_ecr_filename: Optional[str] = None,
    ) -> Tuple[str, Optional[EcrPatchSuggestion]]:
        if not chunks:
            return (
                "I could not find relevant information in the uploaded files. "
                f"Supported parts: {IN_SCOPE_PART_LIST}.",
                None,
            )

        context_block = "\n".join(
            f"[{i+1}] ({c.filename} {c.location_label}): {c.content}"
            for i, c in enumerate(chunks[:6])
        )
        system_rules = (
            "You are an automotive Engineering Change Impact Assistant. "
            "Answer ONLY using the provided Context. Cite every factual claim as [filename location]. "
            "If the context lacks the answer, explicitly say it was not found in uploaded files. "
            f"Only these 6 parts are in scope: {IN_SCOPE_PART_LIST}."
        )

        if mode == "ecr_assist":
            prompt = (
                f"{system_rules}\n\n"
                "Return valid JSON with keys: answer (markdown string), "
                "patch (object with section, before, after, rationale, or null).\n\n"
                f"Context:\n{context_block}\n\nUser request:\n{question}"
            )
        else:
            prompt = (
                f"{system_rules}\n\nContext:\n{context_block}\n\nQuestion:\n{question}"
            )

        client = self._get_client()
        response = client.models.generate_content(model=self._model_name, contents=prompt)
        raw_text = (response.text or "").strip()

        if mode == "ecr_assist":
            try:
                parsed = json.loads(raw_text)
                patch_data = parsed.get("patch")
                patch = (
                    EcrPatchSuggestion(
                        target_document_id=active_ecr_doc_id,
                        target_filename=active_ecr_filename,
                        section=str(patch_data.get("section", "Proposed Change")),
                        before=str(patch_data.get("before", "")),
                        after=str(patch_data.get("after", "")),
                        rationale=str(patch_data.get("rationale", "")),
                    )
                    if isinstance(patch_data, dict)
                    else None
                )
                return str(parsed.get("answer", raw_text)), patch
            except Exception:
                return raw_text, None

        return raw_text, None


def build_chat_generator(settings: Settings) -> ChatGenerator:
    if settings.APP_ENV == "dev":
        return LocalGroundedGenerator()
    return VertexGeminiGenerator(
        model_name=settings.RAG_GENERATION_MODEL,
        project=settings.GOOGLE_CLOUD_PROJECT,
        location=settings.VERTEX_AI_LOCATION,
    )
