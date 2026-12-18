"""Tests for the workflow inspection / execution API used by the frontend."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


# ---------------------------------------------------------------------------
# Discovery and graph structure
# ---------------------------------------------------------------------------
def test_list_workflows():
    response = client.get("/api/workflows")
    assert response.status_code == 200
    ids = {item["id"] for item in response.json()}
    assert ids == {"authentication", "question_answering"}


def test_authentication_graph_structure():
    response = client.get("/api/workflows/authentication/graph")
    assert response.status_code == 200
    body = response.json()
    node_ids = {node["id"] for node in body["nodes"]}
    assert {"START", "END", "validate_input", "check_credentials", "success", "error"} <= node_ids

    conditional = [
        (edge["source"], edge["target"]) for edge in body["edges"] if edge["conditional"]
    ]
    assert ("validate_input", "check_credentials") in conditional
    assert ("check_credentials", "success") in conditional


def test_question_answering_graph_contains_the_cycle():
    response = client.get("/api/workflows/question_answering/graph")
    assert response.status_code == 200
    edges = [(edge["source"], edge["target"]) for edge in response.json()["edges"]]
    assert ("refine_query", "retrieve_context") in edges


def test_unknown_workflow_returns_404():
    assert client.get("/api/workflows/nope/graph").status_code == 404


# ---------------------------------------------------------------------------
# Traceable execution
# ---------------------------------------------------------------------------
def test_execute_authentication_success():
    response = client.post(
        "/api/workflows/authentication/execute",
        json={"username": "alice", "password": "lab-pass-alice"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert body["node_order"] == ["validate_input", "check_credentials", "success"]
    assert body["final_state"]["authenticated"] is True
    assert body["steps"][1]["update"]["display_name"] == "Alice"
    # The credential never appears in any part of the trace.
    assert "password" not in body["input"]
    assert "lab-pass-alice" not in response.text
    assert body["duration_ms"] >= 0


def test_execute_authentication_rejected():
    response = client.post(
        "/api/workflows/authentication/execute",
        json={"username": "alice", "password": "wrong"},
    )
    body = response.json()
    assert body["node_order"] == ["validate_input", "check_credentials", "error"]
    assert body["final_state"]["authenticated"] is False


def test_execute_authentication_missing_input_is_422():
    response = client.post("/api/workflows/authentication/execute", json={})
    assert response.status_code == 422


def test_execute_question_answering_deterministic(monkeypatch):
    monkeypatch.setenv("QA_MODE", "deterministic")
    response = client.post(
        "/api/workflows/question_answering/execute",
        json={"question": "What is a conditional edge?"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["final_state"]["status"] == "answered"
    assert "assess_answer" in body["node_order"]
    assert body["steps"][0]["node"] == "validate_question"


def test_execute_question_answering_cycle(monkeypatch):
    monkeypatch.setenv("QA_MODE", "deterministic")
    response = client.post(
        "/api/workflows/question_answering/execute",
        json={"question": "How does it remember things between runs?"},
    )
    body = response.json()
    assert body["node_order"].count("retrieve_context") == 2
    assert "refine_query" in body["node_order"]


# ---------------------------------------------------------------------------
# Execution history
# ---------------------------------------------------------------------------
def test_execution_history_and_detail():
    created = client.post(
        "/api/workflows/authentication/execute",
        json={"username": "bob", "password": "lab-pass-bob"},
    ).json()

    history = client.get("/api/executions").json()
    assert any(item["execution_id"] == created["execution_id"] for item in history)

    detail = client.get(f"/api/executions/{created['execution_id']}")
    assert detail.status_code == 200
    assert detail.json()["workflow_id"] == "authentication"


def test_unknown_execution_returns_404():
    assert client.get("/api/executions/exec-does-not-exist").status_code == 404


# ---------------------------------------------------------------------------
# SSE streaming
# ---------------------------------------------------------------------------
def test_stream_endpoint_emits_real_node_events():
    with client.stream(
        "POST",
        "/api/workflows/authentication/stream",
        json={"username": "alice", "password": "lab-pass-alice"},
    ) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        text = "".join(response.iter_text())

    assert "event: start" in text
    assert text.count("event: node") == 3
    assert "event: final" in text
    assert '\\"node\\": \\"validate_input\\"' in text or '"node": "validate_input"' in text
    assert "lab-pass-alice" not in text
    assert "password" not in text


def test_stream_unknown_workflow_404():
    with client.stream("POST", "/api/workflows/nope/stream", json={}) as response:
        assert response.status_code == 404


# ---------------------------------------------------------------------------
# Ollama status + CORS
# ---------------------------------------------------------------------------
def test_ollama_status_endpoint():
    response = client.get("/api/ollama/status")
    assert response.status_code == 200
    body = response.json()
    assert {"reachable", "model", "model_installed", "installed_models", "detail"} <= set(body)


def test_cors_allows_the_vite_dev_server():
    response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
