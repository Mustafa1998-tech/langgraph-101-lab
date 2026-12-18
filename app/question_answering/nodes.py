"""LangGraph nodes of the question-answering workflow.

The workflow shows three things a stateful graph is good at:

* sharing state between steps (validation -> classification -> retrieval -> answer),
* branching with conditional edges (greeting / supported / unsupported),
* a bounded cycle: if the retrieved context does not cover the question, the
  query is refined and retrieval runs once more (``MAX_RETRIEVAL_ATTEMPTS``).

The Ollama call happens *inside* the ``generate_answer`` node. If the model is
unavailable the node catches the typed error and stores a deterministic answer
plus the reason in the state -- the graph keeps running normally.
"""

import logging

from app.question_answering import llm_service
from app.question_answering.knowledge_base import (
    matches_token,
    retrieve,
    significant_tokens,
)
from app.question_answering.state import QaState

logger = logging.getLogger(__name__)

MAX_RETRIEVAL_ATTEMPTS = 2
COVERAGE_THRESHOLD = 0.75
MAX_QUESTION_LENGTH = 1000

GREETING_TOKENS = {"hi", "hello", "hey", "salam", "مرحبا", "السلام", "أهلا", "اهلا", "صباح"}

# Used by the refine_query node to widen a weak search before the second attempt.
SYNONYM_EXPANSION = {
    "remember": ["memory", "checkpoint"],
    "memory": ["checkpoint", "persistence"],
    "save": ["checkpoint", "persistence"],
    "resume": ["checkpoint", "thread"],
    "loop": ["cycle", "termination"],
    "repeat": ["cycle"],
    "branch": ["conditional", "router"],
    "decide": ["router", "conditional"],
    "build": ["compile", "stategraph"],
    "run": ["invoke", "execution"],
    "تذكر": ["memory", "checkpoint"],
    "ذاكرة": ["memory", "checkpoint"],
    "حفظ": ["checkpoint", "persistence"],
    "تكرار": ["cycle"],
    "فرع": ["conditional", "router"],
    "تشغيل": ["invoke", "execution"],
}


def _coverage(question: str, chunks: list[dict]) -> float:
    """Share of the question's meaningful tokens found in the retrieved text."""

    question_tokens = significant_tokens(question)
    if not question_tokens:
        return 1.0

    context_tokens = [
        token
        for chunk in chunks
        for token in significant_tokens(f"{chunk['title']} {chunk['content']}")
    ]
    covered = sum(
        1 for token in question_tokens if any(matches_token(token, k) for k in context_tokens)
    )
    return covered / len(question_tokens)


def validate_question(state: QaState) -> dict:
    """Node 1 -- normalise and validate the input."""

    raw = state.get("question") or ""
    normalized = " ".join(raw.split())

    if not normalized:
        return {
            "normalized_question": "",
            "is_valid": False,
            "validation_error": "السؤال مطلوب.",
            "status": "invalid",
            "intent": "invalid",
        }

    if len(normalized) > MAX_QUESTION_LENGTH:
        return {
            "normalized_question": normalized,
            "is_valid": False,
            "validation_error": f"السؤال أطول من الحد المسموح ({MAX_QUESTION_LENGTH} حرفاً).",
            "status": "invalid",
            "intent": "invalid",
        }

    return {
        "question": raw.strip(),
        "normalized_question": normalized,
        "is_valid": True,
        "validation_error": None,
        "status": "pending",
        "attempts": 0,
        "search_terms": [],
    }


def classify_intent(state: QaState) -> dict:
    """Node 2 -- cheap deterministic intent classification."""

    tokens = significant_tokens(state["normalized_question"])
    if tokens and tokens[0] in GREETING_TOKENS and len(tokens) <= 4:
        return {"intent": "greeting"}
    return {"intent": "langgraph_question"}


def invalid_question(state: QaState) -> dict:
    """Terminal node for invalid input."""

    return {
        "status": "invalid",
        "answer": state.get("validation_error") or "السؤال غير صالح.",
        "sources": [],
        "used_llm": False,
        "llm_error": None,
    }


def greeting_node(state: QaState) -> dict:
    """Terminal node for a simple greeting (no retrieval needed)."""

    return {
        "status": "answered",
        "answer": "مرحباً! اسألني عن مفاهيم LangGraph: الحالة، العقد، الحواف الشرطية، التجميع، الذاكرة (checkpointing) وغيرها.",
        "sources": [],
        "used_llm": False,
        "llm_error": None,
    }


def retrieve_context(state: QaState) -> dict:
    """Node 3 -- query the local knowledge base and update the state."""

    attempts = int(state.get("attempts", 0)) + 1
    chunks = retrieve(state["normalized_question"], state.get("search_terms"))
    logger.info("Retrieval attempt %s found %s document(s)", attempts, len(chunks))
    return {"retrieved": chunks, "attempts": attempts}


def unsupported_node(state: QaState) -> dict:
    """Terminal node when the knowledge base has nothing relevant."""

    return {
        "status": "unsupported",
        "answer": "لا توجد معلومات لدي عن هذا السؤال في قاعدة المعرفة المحلية. جرّب سؤالاً عن مفاهيم LangGraph مثل الحالة أو الحواف الشرطية أو الذاكرة.",
        "sources": [],
        "used_llm": False,
        "llm_error": None,
    }


def _deterministic_answer(chunks: list[dict]) -> str:
    """Compose an answer from the retrieved documents without any model."""

    if not chunks:
        return "لا توجد معلومات متاحة للإجابة."
    lines = [f"{chunk['title']}: {chunk['content']}" for chunk in chunks[:2]]
    return "\n\n".join(lines)


def generate_answer(state: QaState) -> dict:
    """Node 4 -- generate the answer, with Ollama and a deterministic fallback."""

    chunks = state.get("retrieved", [])
    sources = [chunk["id"] for chunk in chunks]
    fallback = _deterministic_answer(chunks)
    settings = llm_service.load_settings()

    if not settings.llm_allowed:
        reason = (
            "QA_MODE=deterministic"
            if settings.mode == "deterministic"
            else "OLLAMA_MODEL is not configured"
        )
        logger.info("Deterministic answer mode (%s)", reason)
        return {
            "answer": fallback,
            "sources": sources,
            "used_llm": False,
            "llm_error": None,
            "status": "answered",
        }

    try:
        answer = llm_service.generate_answer(
            question=state["normalized_question"],
            context_chunks=[chunk["content"] for chunk in chunks],
            settings=settings,
        )
        return {
            "answer": answer,
            "sources": sources,
            "used_llm": True,
            "llm_error": None,
            "status": "answered",
        }
    except llm_service.LLMServiceError as exc:
        # Expected failure: keep the workflow alive and explain the fallback.
        logger.warning("Ollama unavailable, using deterministic fallback: %s", exc)
        return {
            "answer": fallback,
            "sources": sources,
            "used_llm": False,
            "llm_error": str(exc),
            "status": "answered",
        }


def assess_answer(state: QaState) -> dict:
    """Node 5 -- measure how well the retrieved context covers the question."""

    coverage = _coverage(state["normalized_question"], state.get("retrieved", []))
    return {"coverage": round(coverage, 3)}


def refine_query(state: QaState) -> dict:
    """Node 6 -- widen the search terms before the next (and last) attempt."""

    existing = list(state.get("search_terms", []))
    additions: list[str] = []
    for token in significant_tokens(state["normalized_question"]):
        for synonym in SYNONYM_EXPANSION.get(token, []):
            if synonym not in existing and synonym not in additions:
                additions.append(synonym)

    logger.info("Refining query with terms: %s", additions or "none")
    return {"search_terms": existing + additions}
