"""Cross-cutting tests: graph structure, state transitions, checkpointing,
logging redaction and the FastAPI layer."""

import logging

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from app.authentication.workflow import authentication_graph, build_authentication_graph
from app.main import app
from app.question_answering.workflow import question_answering_graph
from app.shared.logging_config import SecretRedactionFilter

client = TestClient(app)


def node_order(graph, payload) -> list[str]:
    """Return the sequence of nodes executed by an invocation."""

    return [next(iter(step)) for step in graph.stream(payload, stream_mode="updates")]


# ---------------------------------------------------------------------------
# Graph structure and state transitions
# ---------------------------------------------------------------------------
def test_authentication_graph_structure():
    graph = authentication_graph.get_graph()
    for node in {"validate_input", "check_credentials", "success", "error"}:
        assert node in graph.nodes


def test_question_answering_graph_structure():
    graph = question_answering_graph.get_graph()
    for node in {
        "validate_question",
        "classify_intent",
        "retrieve_context",
        "generate_answer",
        "assess_answer",
        "refine_query",
    }:
        assert node in graph.nodes


def test_authentication_success_path_order():
    order = node_order(authentication_graph, {"username": "alice", "password": "lab-pass-alice"})
    assert order == ["validate_input", "check_credentials", "success"]


def test_authentication_missing_input_skips_credential_check():
    order = node_order(authentication_graph, {"username": "", "password": ""})
    assert order == ["validate_input", "error"]


def test_authentication_wrong_password_path_order():
    order = node_order(authentication_graph, {"username": "alice", "password": "nope"})
    assert order == ["validate_input", "check_credentials", "error"]


def test_qa_greeting_path(monkeypatch):
    monkeypatch.setenv("QA_MODE", "deterministic")
    order = node_order(question_answering_graph, {"question": "hello", "attempts": 0})
    assert order == ["validate_question", "classify_intent", "greeting"]


def test_qa_supported_path(monkeypatch):
    monkeypatch.setenv("QA_MODE", "deterministic")
    order = node_order(
        question_answering_graph, {"question": "What is a conditional edge?", "attempts": 0}
    )
    assert order == [
        "validate_question",
        "classify_intent",
        "retrieve_context",
        "generate_answer",
        "assess_answer",
    ]


def test_qa_invalid_path():
    order = node_order(question_answering_graph, {"question": "   ", "attempts": 0})
    assert order == ["validate_question", "invalid_question"]


def test_qa_cycle_runs_and_terminates(monkeypatch):
    monkeypatch.setenv("QA_MODE", "deterministic")
    order = node_order(
        question_answering_graph,
        {"question": "How does it remember things between runs?", "attempts": 0},
    )
    # The weak first retrieval triggers one refinement, then the budget stops it.
    assert order.count("retrieve_context") == 2
    assert "refine_query" in order
    assert order[-1] == "assess_answer"


# ---------------------------------------------------------------------------
# Checkpointing / persistence
# ---------------------------------------------------------------------------
def test_checkpointer_persists_every_step():
    graph = build_authentication_graph(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "thread-1"}}

    graph.invoke({"username": "alice", "password": "lab-pass-alice"}, config)

    snapshot = graph.get_state(config)
    assert snapshot.values["authenticated"] is True
    assert snapshot.values["password"] == ""

    history = list(graph.get_state_history(config))
    # One checkpoint per executed step plus the initial input snapshot.
    assert len(history) >= 4


# ---------------------------------------------------------------------------
# Logging redaction
# ---------------------------------------------------------------------------
def test_logging_filter_redacts_passwords():
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="login attempt password=%s token: %s",
        args=("super-secret", "abc123"),
        exc_info=None,
    )
    SecretRedactionFilter().filter(record)
    rendered = record.getMessage()
    assert "super-secret" not in rendered
    assert "abc123" not in rendered
    assert "<redacted>" in rendered


# ---------------------------------------------------------------------------
# API endpoints (they call the real compiled graphs)
# ---------------------------------------------------------------------------
def test_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["app"] == "langgraph-101-lab"
    assert body["status"] in {"ok", "degraded"}
    assert "reachable" in body["ollama"]


def test_login_endpoint_success():
    response = client.post(
        "/api/auth/login", json={"username": "alice", "password": "lab-pass-alice"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["authenticated"] is True
    assert body["outcome"] == "authenticated"
    assert "password" not in body
    assert "lab-pass-alice" not in response.text


def test_login_endpoint_rejects_bad_credentials():
    response = client.post(
        "/api/auth/login", json={"username": "alice", "password": "wrong"}
    )
    assert response.status_code == 200
    assert response.json()["authenticated"] is False


def test_login_endpoint_validates_payload():
    response = client.post("/api/auth/login", json={"username": "alice", "password": ""})
    assert response.status_code == 422


def test_ask_endpoint_supported(monkeypatch):
    monkeypatch.setenv("QA_MODE", "deterministic")
    response = client.post(
        "/api/questions/ask", json={"question": "What is a conditional edge?"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "answered"
    assert body["used_llm"] is False
    assert body["sources"]


def test_ask_endpoint_unsupported(monkeypatch):
    monkeypatch.setenv("QA_MODE", "deterministic")
    response = client.post(
        "/api/questions/ask", json={"question": "What is the capital of France?"}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "unsupported"


def test_ask_endpoint_validates_payload():
    response = client.post("/api/questions/ask", json={"question": ""})
    assert response.status_code == 422
