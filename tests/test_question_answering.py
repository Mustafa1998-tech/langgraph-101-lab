"""Unit tests for the question-answering nodes, routing and retrieval."""

import pytest

from app.question_answering import llm_service, nodes
from app.question_answering.knowledge_base import retrieve
from app.question_answering.llm_service import OllamaSettings, OllamaUnavailableError
from app.question_answering.routing import (
    route_after_assessment,
    route_after_intent,
    route_after_retrieval,
    route_after_validation,
)


# ---------------------------------------------------------------------------
# Validation and intent
# ---------------------------------------------------------------------------
def test_validate_question_normalises_whitespace():
    update = nodes.validate_question({"question": "  What   is a node?  "})
    assert update["is_valid"] is True
    assert update["normalized_question"] == "What is a node?"
    assert update["attempts"] == 0


@pytest.mark.parametrize("question", ["", "    "])
def test_validate_question_rejects_empty(question):
    update = nodes.validate_question({"question": question})
    assert update["is_valid"] is False
    assert update["status"] == "invalid"


def test_validate_question_rejects_too_long():
    update = nodes.validate_question({"question": "x" * 1001})
    assert update["is_valid"] is False
    assert "1000" in update["validation_error"]


def test_classify_intent():
    assert nodes.classify_intent({"normalized_question": "hello there"})["intent"] == "greeting"
    assert (
        nodes.classify_intent({"normalized_question": "What is a conditional edge?"})["intent"]
        == "langgraph_question"
    )


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------
def test_retrieval_finds_the_checkpointing_document():
    chunks = retrieve("How do I persist memory between runs with a thread id?")
    assert chunks
    assert chunks[0]["id"] == "checkpointing"


def test_retrieval_returns_nothing_for_unrelated_questions():
    assert retrieve("What is the capital of France?") == []


def test_retrieve_context_increments_attempts():
    update = nodes.retrieve_context(
        {"normalized_question": "What is a conditional edge?", "attempts": 1}
    )
    assert update["attempts"] == 2
    assert update["retrieved"]


# ---------------------------------------------------------------------------
# Answer generation with and without the LLM
# ---------------------------------------------------------------------------
def _chunks():
    return [
        {
            "id": "nodes",
            "title": "Nodes",
            "content": "A node is a function that updates the state.",
            "score": 3.0,
        }
    ]


def test_generate_answer_is_deterministic_by_default(monkeypatch):
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    update = nodes.generate_answer(
        {"normalized_question": "What is a node?", "retrieved": _chunks()}
    )
    assert update["used_llm"] is False
    assert update["llm_error"] is None
    assert "Nodes" in update["answer"]
    assert update["status"] == "answered"


def test_generate_answer_uses_the_llm_when_it_works(monkeypatch):
    monkeypatch.setattr(
        llm_service, "load_settings", lambda: OllamaSettings(model="qwen2.5:1.5b")
    )
    monkeypatch.setattr(
        llm_service, "generate_answer", lambda **_: "إجابة من النموذج المحلي."
    )
    update = nodes.generate_answer(
        {"normalized_question": "What is a node?", "retrieved": _chunks()}
    )
    assert update["used_llm"] is True
    assert update["answer"] == "إجابة من النموذج المحلي."


def test_generate_answer_falls_back_when_ollama_fails(monkeypatch):
    monkeypatch.setattr(
        llm_service, "load_settings", lambda: OllamaSettings(model="qwen2.5:1.5b")
    )

    def unavailable(**_kwargs):
        raise OllamaUnavailableError("Ollama is not reachable")

    monkeypatch.setattr(llm_service, "generate_answer", unavailable)
    update = nodes.generate_answer(
        {"normalized_question": "What is a node?", "retrieved": _chunks()}
    )
    assert update["used_llm"] is False
    assert "not reachable" in update["llm_error"]
    assert update["answer"]  # deterministic fallback is never empty
    assert update["status"] == "answered"


def test_generate_answer_respects_deterministic_mode(monkeypatch):
    monkeypatch.setattr(
        llm_service,
        "load_settings",
        lambda: OllamaSettings(model="qwen2.5:1.5b", mode="deterministic"),
    )
    update = nodes.generate_answer(
        {"normalized_question": "What is a node?", "retrieved": _chunks()}
    )
    assert update["used_llm"] is False


# ---------------------------------------------------------------------------
# Cycle assessment and termination
# ---------------------------------------------------------------------------
def test_assess_answer_computes_coverage():
    update = nodes.assess_answer(
        {
            "normalized_question": "What is a node?",
            "retrieved": _chunks(),
        }
    )
    assert 0.0 <= update["coverage"] <= 1.0


def test_route_after_assessment_stops_when_attempt_budget_is_spent():
    state = {"retrieved": _chunks(), "attempts": nodes.MAX_RETRIEVAL_ATTEMPTS, "coverage": 0.1}
    assert route_after_assessment(state) == "done"


def test_route_after_assessment_refines_weak_coverage():
    state = {"retrieved": _chunks(), "attempts": 1, "coverage": 0.2}
    assert route_after_assessment(state) == "refine_query"


def test_route_after_assessment_stops_on_good_coverage():
    state = {"retrieved": _chunks(), "attempts": 1, "coverage": 1.0}
    assert route_after_assessment(state) == "done"


def test_route_after_assessment_stops_without_context():
    assert route_after_assessment({"retrieved": [], "attempts": 1, "coverage": 0.0}) == "done"


def test_refine_query_expands_synonyms():
    update = nodes.refine_query({"normalized_question": "How does it remember?", "search_terms": []})
    assert "memory" in update["search_terms"]
    assert "checkpoint" in update["search_terms"]


# ---------------------------------------------------------------------------
# Other conditional edges
# ---------------------------------------------------------------------------
def test_simple_routers():
    assert route_after_validation({"is_valid": True}) == "classify_intent"
    assert route_after_validation({"is_valid": False}) == "invalid_question"
    assert route_after_intent({"intent": "greeting"}) == "greeting"
    assert route_after_intent({"intent": "langgraph_question"}) == "retrieve_context"
    assert route_after_retrieval({"retrieved": _chunks()}) == "generate_answer"
    assert route_after_retrieval({"retrieved": []}) == "unsupported"
