"""Isolated integration with the local Ollama service.

Design goals
------------
* The rest of the application never imports ``langchain_ollama`` directly --
  only this module does. Swapping the provider means editing this file only.
* All configuration comes from environment variables:
  ``OLLAMA_BASE_URL``, ``OLLAMA_MODEL``, ``OLLAMA_TIMEOUT_SECONDS``, ``QA_MODE``.
* Every failure mode is mapped to a typed exception so the LangGraph node can
  fall back to a deterministic answer instead of crashing the workflow.

Ollama is the *model provider* here. LangGraph remains the orchestrator: this
module has no idea that a graph exists.
"""

import os
from dataclasses import dataclass
from typing import Literal

import httpx

from app.shared.schemas import OllamaStatus

Mode = Literal["auto", "llm", "deterministic"]

DEFAULT_BASE_URL = "http://localhost:11434"
DEFAULT_TIMEOUT_SECONDS = 60.0

# Kept short: this prompt must stay a single, cheap generation on a small model.
SYSTEM_PROMPT = (
    "You are a concise teaching assistant for a LangGraph 101 lab. "
    "Answer using ONLY the provided context. If the context does not contain "
    "the answer, say that you do not know. Answer in the same language as the "
    "question. Keep the answer under 120 words."
)


@dataclass(frozen=True)
class OllamaSettings:
    """Configuration snapshot read from the environment."""

    base_url: str = DEFAULT_BASE_URL
    model: str = ""
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    mode: Mode = "auto"

    @property
    def llm_allowed(self) -> bool:
        return self.mode != "deterministic" and bool(self.model)


class LLMServiceError(RuntimeError):
    """Base class for every model-integration failure."""


class OllamaUnavailableError(LLMServiceError):
    """The Ollama HTTP service cannot be reached."""


class OllamaModelMissingError(LLMServiceError):
    """Ollama is running but the configured model is not installed."""


class OllamaGenerationError(LLMServiceError):
    """The model was reached but generation failed."""


def load_settings() -> OllamaSettings:
    """Read settings from the environment on every call (easy to test/monkeypatch)."""

    mode = os.getenv("QA_MODE", "auto").strip().lower()
    if mode not in {"auto", "llm", "deterministic"}:
        mode = "auto"

    try:
        timeout = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS)))
    except ValueError:
        timeout = DEFAULT_TIMEOUT_SECONDS

    return OllamaSettings(
        base_url=os.getenv("OLLAMA_BASE_URL", DEFAULT_BASE_URL).rstrip("/"),
        model=os.getenv("OLLAMA_MODEL", "").strip(),
        timeout_seconds=timeout,
        mode=mode,  # type: ignore[arg-type]
    )


def list_installed_models(
    settings: OllamaSettings | None = None, timeout: float = 1.5
) -> list[str] | None:
    """Return the model names reported by ``/api/tags`` or ``None`` if unreachable."""

    settings = settings or load_settings()
    try:
        response = httpx.get(f"{settings.base_url}/api/tags", timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError):
        return None

    return [str(model.get("name", "")) for model in payload.get("models", [])]


def _model_is_installed(model: str, installed: list[str]) -> bool:
    """Ollama reports names with a tag (``qwen2.5:1.5b``); accept a bare name too."""

    if model in installed:
        return True
    return any(name.split(":")[0] == model for name in installed)


def check_connectivity(
    settings: OllamaSettings | None = None, timeout: float = 1.5
) -> OllamaStatus:
    """Fast, side-effect-free check used by ``/api/health`` and before generation."""

    settings = settings or load_settings()
    installed = list_installed_models(settings, timeout=timeout)

    if installed is None:
        return OllamaStatus(
            reachable=False,
            model=settings.model,
            model_installed=False,
            installed_models=[],
            detail=f"Cannot reach Ollama at {settings.base_url}.",
        )

    if not settings.model:
        return OllamaStatus(
            reachable=True,
            model="",
            model_installed=False,
            installed_models=installed,
            detail="Ollama is running, but OLLAMA_MODEL is not configured.",
        )

    model_installed = _model_is_installed(settings.model, installed)
    detail = (
        f"Model '{settings.model}' is ready."
        if model_installed
        else f"Model '{settings.model}' is not installed. Run: ollama pull {settings.model}"
    )
    return OllamaStatus(
        reachable=True,
        model=settings.model,
        model_installed=model_installed,
        installed_models=installed,
        detail=detail,
    )


def generate_answer(
    question: str, context_chunks: list[str], settings: OllamaSettings | None = None
) -> str:
    """Ask the local model to answer ``question`` from ``context_chunks``.

    Raises one of the typed ``LLMServiceError`` subclasses on failure; the
    calling LangGraph node decides how to recover.
    """

    settings = settings or load_settings()

    if not settings.model:
        raise OllamaModelMissingError("OLLAMA_MODEL is not configured.")

    installed = list_installed_models(settings)
    if installed is None:
        raise OllamaUnavailableError(f"Ollama is not reachable at {settings.base_url}.")
    if not _model_is_installed(settings.model, installed):
        raise OllamaModelMissingError(
            f"Model '{settings.model}' is not installed. Available: {', '.join(installed) or 'none'}."
        )

    try:
        # Imported lazily: the deterministic mode works even if the package is absent.
        from langchain_core.messages import HumanMessage, SystemMessage
        from langchain_ollama import ChatOllama
    except ImportError as exc:  # pragma: no cover - dependency is declared
        raise OllamaGenerationError("langchain-ollama is not installed.") from exc

    context = "\n\n".join(f"- {chunk}" for chunk in context_chunks)
    llm = ChatOllama(
        model=settings.model,
        base_url=settings.base_url,
        temperature=0,
        num_predict=400,
        client_kwargs={"timeout": settings.timeout_seconds},
    )

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=f"Context:\n{context}\n\nQuestion: {question}"),
    ]

    try:
        response = llm.invoke(messages)
    except Exception as exc:  # the provider raises several unrelated types
        message = str(exc).lower()
        if "connect" in message or "connection" in message or isinstance(exc, httpx.ConnectError):
            raise OllamaUnavailableError("Could not connect to Ollama.") from exc
        if "not found" in message or getattr(exc, "status_code", None) == 404:
            raise OllamaModelMissingError(f"Model '{settings.model}' was not found.") from exc
        if "timed out" in message or "timeout" in message:
            raise OllamaGenerationError("Ollama generation timed out.") from exc
        raise OllamaGenerationError(f"Ollama generation failed: {exc}") from exc

    answer = response.content
    if not isinstance(answer, str) or not answer.strip():
        raise OllamaGenerationError("Ollama returned an empty answer.")

    return answer.strip()
