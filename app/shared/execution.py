"""Traceable execution of the compiled LangGraph workflows.

This module is the bridge between LangGraph and the frontend:

* it exposes the graph structure (nodes/edges) for the visualiser,
* it runs a workflow with ``stream(stream_mode="updates")`` so every node
  execution and its state update is captured,
* it provides an async generator for Server-Sent Events (SSE),
* it keeps a small in-memory history of recent executions.

Every payload that leaves this module is sanitised: secret-looking keys
(``password``, ``token``, ...) are removed recursively.
"""

from __future__ import annotations

import asyncio
import json
import threading
import time
import uuid
from collections import deque
from datetime import datetime, timezone
from typing import Any, AsyncIterator

from pydantic import BaseModel, ValidationError

from app.authentication.workflow import authentication_graph
from app.question_answering.workflow import question_answering_graph
from app.shared.schemas import ExecutionRecord, ExecutionStep, GraphEdge, GraphNode, LoginRequest, QuestionRequest, WorkflowGraph, WorkflowSummary

SECRET_KEY_NAMES = {"password", "passwd", "secret", "token", "api_key", "apikey", "authorization"}
MAX_EXECUTIONS_IN_MEMORY = 25
START_LABEL = "START"
END_LABEL = "END"


def sanitize(value: Any) -> Any:
    """Recursively drop secret-looking keys and stringify the rest."""

    if isinstance(value, dict):
        return {
            key: sanitize(item)
            for key, item in value.items()
            if str(key).lower() not in SECRET_KEY_NAMES
        }
    if isinstance(value, (list, tuple)):
        return [sanitize(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


class WorkflowDefinition(BaseModel):
    """Everything needed to run and describe one workflow."""

    id: str
    name: str
    description: str
    graph: Any
    input_model: type[BaseModel]
    initial_state: Any

    model_config = {"arbitrary_types_allowed": True}


WORKFLOWS: dict[str, WorkflowDefinition] = {
    "authentication": WorkflowDefinition(
        id="authentication",
        name="Authentication Workflow",
        description=(
            "Stateful login graph: validate input, verify the hashed credential, "
            "then route to a success or error node with conditional edges."
        ),
        graph=authentication_graph,
        input_model=LoginRequest,
        initial_state=lambda payload: {
            "username": payload.username,
            "password": payload.password,
            "status": "pending",
        },
    ),
    "question_answering": WorkflowDefinition(
        id="question_answering",
        name="Question Answering Workflow",
        description=(
            "Retrieval graph over a local LangGraph knowledge base with an optional "
            "local Ollama model and a bounded refine/retrieve cycle."
        ),
        graph=question_answering_graph,
        input_model=QuestionRequest,
        initial_state=lambda payload: {
            "question": payload.question,
            "attempts": 0,
            "status": "pending",
        },
    ),
}


def get_workflow(workflow_id: str) -> WorkflowDefinition:
    if workflow_id not in WORKFLOWS:
        raise KeyError(workflow_id)
    return WORKFLOWS[workflow_id]


def validate_payload(workflow: WorkflowDefinition, payload: dict[str, Any]) -> BaseModel:
    """Validate a raw JSON body against the workflow's input model."""

    return workflow.input_model.model_validate(payload)


# ---------------------------------------------------------------------------
# Graph description for the React Flow visualiser
# ---------------------------------------------------------------------------
def _display_name(node_id: str) -> str:
    if node_id == "__start__":
        return START_LABEL
    if node_id == "__end__":
        return END_LABEL
    return node_id


def get_workflow_graph(workflow_id: str) -> WorkflowGraph:
    """Convert LangGraph's graph structure into frontend-friendly nodes/edges."""

    workflow = get_workflow(workflow_id)
    graph = workflow.graph.get_graph()

    nodes = [
        GraphNode(
            id=_display_name(node_id),
            label=_display_name(node_id),
            kind=(
                "start"
                if node_id == "__start__"
                else "end"
                if node_id == "__end__"
                else "node"
            ),
        )
        for node_id in graph.nodes
    ]

    edges: list[GraphEdge] = []
    for index, edge in enumerate(graph.edges):
        source = _display_name(edge.source)
        target = _display_name(edge.target)
        conditional = bool(getattr(edge, "conditional", False))
        edges.append(
            GraphEdge(
                id=f"e{index}-{source}-{target}",
                source=source,
                target=target,
                conditional=conditional,
                # The branch label is the destination in our routers.
                label=target if conditional else None,
            )
        )

    return WorkflowGraph(workflow_id=workflow.id, name=workflow.name, nodes=nodes, edges=edges)


def list_workflows() -> list[WorkflowSummary]:
    return [
        WorkflowSummary(id=w.id, name=w.name, description=w.description)
        for w in WORKFLOWS.values()
    ]


# ---------------------------------------------------------------------------
# Execution history (in memory, sanitised)
# ---------------------------------------------------------------------------
_executions: deque[ExecutionRecord] = deque(maxlen=MAX_EXECUTIONS_IN_MEMORY)
_executions_lock = threading.Lock()


def _store_execution(record: ExecutionRecord) -> None:
    with _executions_lock:
        _executions.appendleft(record)


def list_executions() -> list[ExecutionRecord]:
    with _executions_lock:
        return list(_executions)


def get_execution(execution_id: str) -> ExecutionRecord | None:
    with _executions_lock:
        return next((r for r in _executions if r.execution_id == execution_id), None)


def _new_execution_id() -> str:
    return f"exec-{uuid.uuid4().hex[:12]}"


# ---------------------------------------------------------------------------
# Synchronous execution with a full trace
# ---------------------------------------------------------------------------
def execute_workflow(workflow_id: str, payload: dict[str, Any]) -> ExecutionRecord:
    """Run a workflow, recording every node and its state update."""

    workflow = get_workflow(workflow_id)
    validated = validate_payload(workflow, payload)
    initial_state = workflow.initial_state(validated)

    execution_id = _new_execution_id()
    started_at = datetime.now(timezone.utc)
    started_perf = time.perf_counter()

    steps: list[ExecutionStep] = []
    final_state: dict[str, Any] = dict(initial_state)
    status: str = "success"
    error: str | None = None

    try:
        for index, step in enumerate(workflow.graph.stream(initial_state, stream_mode="updates")):
            node = next(iter(step))
            update = step[node] or {}
            final_state.update(update)
            steps.append(
                ExecutionStep(
                    index=index + 1,
                    node=node,
                    update=sanitize(update),
                    elapsed_ms=round((time.perf_counter() - started_perf) * 1000, 1),
                )
            )
    except Exception as exc:  # keep the trace even when the graph fails
        status = "error"
        error = f"{type(exc).__name__}: {exc}"

    finished_at = datetime.now(timezone.utc)
    record = ExecutionRecord(
        execution_id=execution_id,
        workflow_id=workflow.id,
        workflow_name=workflow.name,
        status=status,  # type: ignore[arg-type]
        started_at=started_at,
        finished_at=finished_at,
        duration_ms=round((time.perf_counter() - started_perf) * 1000, 1),
        input=sanitize(initial_state),
        steps=steps,
        node_order=[step.node for step in steps],
        final_state=sanitize(final_state),
        error=error,
    )
    _store_execution(record)
    return record


# ---------------------------------------------------------------------------
# Server-Sent Events
# ---------------------------------------------------------------------------
def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def stream_workflow(workflow_id: str, payload: dict[str, Any]) -> AsyncIterator[str]:
    """Yield real node events while the graph runs, then a final event.

    LangGraph's ``astream(stream_mode="updates")`` is the source of the events;
    nothing here is simulated.
    """

    workflow = get_workflow(workflow_id)
    validated = validate_payload(workflow, payload)
    initial_state = workflow.initial_state(validated)

    execution_id = _new_execution_id()
    started_at = datetime.now(timezone.utc)
    started_perf = time.perf_counter()

    steps: list[ExecutionStep] = []
    final_state: dict[str, Any] = dict(initial_state)
    status = "success"
    error: str | None = None

    yield _sse(
        "start",
        {
            "execution_id": execution_id,
            "workflow_id": workflow.id,
            "workflow_name": workflow.name,
            "input": sanitize(initial_state),
        },
    )

    try:
        async for step in workflow.graph.astream(initial_state, stream_mode="updates"):
            node = next(iter(step))
            update = step[node] or {}
            final_state.update(update)
            step_record = ExecutionStep(
                index=len(steps) + 1,
                node=node,
                update=sanitize(update),
                elapsed_ms=round((time.perf_counter() - started_perf) * 1000, 1),
            )
            steps.append(step_record)
            yield _sse("node", step_record.model_dump())
    except Exception as exc:
        status = "error"
        error = f"{type(exc).__name__}: {exc}"
        yield _sse("error", {"message": error})

    duration_ms = round((time.perf_counter() - started_perf) * 1000, 1)
    finished_at = datetime.now(timezone.utc)

    record = ExecutionRecord(
        execution_id=execution_id,
        workflow_id=workflow.id,
        workflow_name=workflow.name,
        status=status,  # type: ignore[arg-type]
        started_at=started_at,
        finished_at=finished_at,
        duration_ms=duration_ms,
        input=sanitize(initial_state),
        steps=steps,
        node_order=[step.node for step in steps],
        final_state=sanitize(final_state),
        error=error,
    )
    _store_execution(record)

    yield _sse(
        "final",
        {
            "execution_id": execution_id,
            "status": status,
            "duration_ms": duration_ms,
            "node_order": record.node_order,
            "final_state": record.final_state,
            "error": error,
        },
    )

    # Let the event loop flush the last chunk before closing the stream.
    await asyncio.sleep(0)
