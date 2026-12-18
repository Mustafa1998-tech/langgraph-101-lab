"""HTTP routes.

This layer is intentionally thin: it validates the payload with Pydantic and
delegates to the compiled LangGraph workflows. No business logic lives here.

Besides the three original endpoints, the frontend needs:

* workflow discovery and graph structure (React Flow visualiser),
* traceable execution with per-node state updates,
* a real SSE stream for live node status,
* an in-memory execution history,
* an Ollama status endpoint.
"""

from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import ValidationError

from app.authentication.workflow import authenticate
from app.question_answering import llm_service
from app.question_answering.workflow import answer_question
from app.shared import execution
from app.shared.schemas import (
    AnswerResponse,
    ExecutionRecord,
    HealthResponse,
    LoginRequest,
    LoginResponse,
    OllamaStatus,
    QuestionRequest,
    WorkflowGraph,
    WorkflowSummary,
)

router = APIRouter(prefix="/api", tags=["langgraph-101"])


@router.get("/health", response_model=HealthResponse, summary="Service and Ollama health")
def health() -> HealthResponse:
    """Report the app status and whether Ollama is reachable and ready.

    A missing Ollama never fails the endpoint: the question-answering workflow
    simply runs in deterministic fallback mode.
    """

    ollama = llm_service.check_connectivity(timeout=1.0)
    ready = ollama.reachable and ollama.model_installed
    return HealthResponse(
        status="ok" if ready else "degraded",
        app="langgraph-101-lab",
        ollama=ollama,
    )


@router.get("/ollama/status", response_model=OllamaStatus, summary="Local Ollama status")
def ollama_status() -> OllamaStatus:
    """Reachability, configured model and installed models of the local Ollama."""

    return llm_service.check_connectivity(timeout=1.5)


@router.post("/auth/login", response_model=LoginResponse, summary="Run the authentication graph")
def login(payload: LoginRequest) -> LoginResponse:
    return authenticate(payload.username, payload.password)


@router.post("/questions/ask", response_model=AnswerResponse, summary="Run the question-answering graph")
def ask(payload: QuestionRequest) -> AnswerResponse:
    return answer_question(payload.question)


# ---------------------------------------------------------------------------
# Workflow inspection
# ---------------------------------------------------------------------------
@router.get("/workflows", response_model=list[WorkflowSummary], summary="List the workflows")
def workflows() -> list[WorkflowSummary]:
    return execution.list_workflows()


@router.get(
    "/workflows/{workflow_id}/graph",
    response_model=WorkflowGraph,
    summary="Nodes and edges of a compiled workflow",
)
def workflow_graph(workflow_id: str) -> WorkflowGraph:
    try:
        return execution.get_workflow_graph(workflow_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown workflow '{workflow_id}'.")


# ---------------------------------------------------------------------------
# Traceable execution
# ---------------------------------------------------------------------------
def _validated_payload(workflow_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """404 for unknown workflows, 422 for payloads that do not fit."""

    try:
        workflow = execution.get_workflow(workflow_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown workflow '{workflow_id}'.")

    try:
        execution.validate_payload(workflow, payload)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=[
                {"loc": list(error["loc"]), "msg": error["msg"], "type": error["type"]}
                for error in exc.errors(include_url=False, include_context=False, include_input=False)
            ],
        )
    return payload


@router.post(
    "/workflows/{workflow_id}/execute",
    response_model=ExecutionRecord,
    summary="Run a workflow and return the full node trace",
)
def execute_workflow(workflow_id: str, payload: dict[str, Any]) -> ExecutionRecord:
    _validated_payload(workflow_id, payload)
    return execution.execute_workflow(workflow_id, payload)


@router.post(
    "/workflows/{workflow_id}/stream",
    summary="Run a workflow and stream node events (SSE)",
    response_class=StreamingResponse,
)
async def stream_workflow(workflow_id: str, payload: dict[str, Any]) -> StreamingResponse:
    """Server-Sent Events: ``start``, one ``node`` event per executed node, then ``final``."""

    _validated_payload(workflow_id, payload)
    return StreamingResponse(
        execution.stream_workflow(workflow_id, payload),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------------------
# Execution history
# ---------------------------------------------------------------------------
@router.get("/executions", response_model=list[ExecutionRecord], summary="Recent executions")
def executions() -> list[ExecutionRecord]:
    return execution.list_executions()


@router.get(
    "/executions/{execution_id}",
    response_model=ExecutionRecord,
    summary="One execution by id",
)
def execution_detail(execution_id: str) -> ExecutionRecord:
    record = execution.get_execution(execution_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Unknown execution '{execution_id}'.")
    return record
