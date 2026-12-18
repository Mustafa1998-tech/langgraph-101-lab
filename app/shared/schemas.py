"""Pydantic schemas for the public boundaries of the project.

The graphs use ``TypedDict`` states internally (that is what LangGraph expects),
but everything that leaves the system -- API request/response bodies and the
return values of the workflow helper functions -- is validated here with
Pydantic. Keeping the two representations separate means a password can live in
the graph state (needed to verify credentials) while it can never appear in a
response schema.
"""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

AuthOutcome = Literal["authenticated", "rejected", "invalid_input", "error"]


class LoginRequest(BaseModel):
    """Input accepted by ``POST /api/auth/login``."""

    username: str = Field(..., min_length=1, max_length=64, examples=["alice"])
    password: str = Field(..., min_length=1, max_length=256, examples=["********"])


class LoginResponse(BaseModel):
    """Structured authentication result.

    Note that there is deliberately no ``password`` field: the credential is
    consumed inside the graph and cleared from the state, and this schema is the
    only shape returned to callers.
    """

    authenticated: bool
    username: str
    outcome: AuthOutcome
    message: str


class QuestionRequest(BaseModel):
    """Input accepted by ``POST /api/questions/ask``."""

    question: str = Field(..., min_length=1, max_length=1000, examples=["What is a conditional edge?"])


class SourceReference(BaseModel):
    """A knowledge-base document that contributed to an answer."""

    id: str
    title: str


class AnswerResponse(BaseModel):
    """Structured answer produced by the question-answering graph."""

    question: str
    answer: str
    intent: str
    status: Literal["answered", "unsupported", "invalid", "error"]
    sources: list[SourceReference] = Field(default_factory=list)
    used_llm: bool = False
    llm_error: str | None = None
    attempts: int = 1


class OllamaStatus(BaseModel):
    """Result of the Ollama connectivity check."""

    reachable: bool
    model: str
    model_installed: bool
    installed_models: list[str] = Field(default_factory=list)
    detail: str


class HealthResponse(BaseModel):
    """Payload of ``GET /api/health``."""

    status: Literal["ok", "degraded"]
    app: str
    ollama: OllamaStatus


# ---------------------------------------------------------------------------
# Workflow inspection and execution (used by the frontend)
# ---------------------------------------------------------------------------
class WorkflowSummary(BaseModel):
    """One entry of ``GET /api/workflows``."""

    id: str
    name: str
    description: str


class GraphNode(BaseModel):
    """A node of the compiled LangGraph graph, as shown in the visualiser."""

    id: str
    label: str
    kind: Literal["start", "node", "end"]


class GraphEdge(BaseModel):
    """An edge; conditional edges carry the branch label."""

    id: str
    source: str
    target: str
    conditional: bool
    label: str | None = None


class WorkflowGraph(BaseModel):
    """Graph structure returned by ``GET /api/workflows/{id}/graph``."""

    workflow_id: str
    name: str
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class ExecutionStep(BaseModel):
    """One executed node and the state update it returned."""

    index: int
    node: str
    update: dict[str, Any]
    elapsed_ms: float


class ExecutionRecord(BaseModel):
    """Full trace of one workflow run (never contains secrets)."""

    execution_id: str
    workflow_id: str
    workflow_name: str
    status: Literal["success", "error"]
    started_at: datetime
    finished_at: datetime
    duration_ms: float
    input: dict[str, Any]
    steps: list[ExecutionStep]
    node_order: list[str]
    final_state: dict[str, Any]
    error: str | None = None
