"""State definition for the question-answering workflow."""

from typing import Literal, TypedDict

QaStatus = Literal["pending", "answered", "unsupported", "invalid", "error"]


class RetrievedChunk(TypedDict):
    """One knowledge-base document selected by the retrieval node."""

    id: str
    title: str
    content: str
    score: float


class QaState(TypedDict, total=False):
    """Shared state of the question-answering graph.

    Every node returns a partial update; LangGraph merges it into this state.
    All values are JSON-serialisable primitives/containers so the state could be
    persisted by a checkpointer if one is added later.
    """

    question: str
    normalized_question: str
    is_valid: bool
    validation_error: str | None
    intent: str
    search_terms: list[str]
    retrieved: list[RetrievedChunk]
    attempts: int
    coverage: float
    answer: str
    sources: list[str]
    used_llm: bool
    llm_error: str | None
    status: QaStatus
