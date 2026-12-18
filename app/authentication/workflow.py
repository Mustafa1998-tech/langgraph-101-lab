"""Compilation and invocation of the authentication graph.

This module is where the pieces come together::

    START -> validate_input --(conditional)--> check_credentials --(conditional)--> success -> END
                    |                                  |
                    +--------------> error <------------+--------> END

The graph is compiled once at import time and then reused: compiling validates
the structure (for example that every node referenced by an edge exists).
"""

from typing import Any

from langgraph.graph import END, START, StateGraph

from app.authentication.nodes import (
    check_credentials,
    error_node,
    success_node,
    validate_input,
)
from app.authentication.routing import route_after_credentials, route_after_validation
from app.authentication.state import AuthState
from app.shared.schemas import LoginResponse


def build_authentication_graph(checkpointer: Any = None):
    """Build and compile the authentication graph.

    ``checkpointer`` is optional: passing ``InMemorySaver()`` makes every step
    persist, which enables inspecting or resuming the state of a run. The
    default (``None``) keeps runs completely independent.
    """

    builder = StateGraph(AuthState)

    # Nodes: each name becomes a vertex of the graph.
    builder.add_node("validate_input", validate_input)
    builder.add_node("check_credentials", check_credentials)
    builder.add_node("success", success_node)
    builder.add_node("error", error_node)

    # Entry point: a normal (unconditional) edge.
    builder.add_edge(START, "validate_input")

    # Conditional edges: the routing functions decide the next node.
    builder.add_conditional_edges(
        "validate_input",
        route_after_validation,
        {"check_credentials": "check_credentials", "error": "error"},
    )
    builder.add_conditional_edges(
        "check_credentials",
        route_after_credentials,
        {"success": "success", "error": "error"},
    )

    # Both terminal nodes finish the workflow.
    builder.add_edge("success", END)
    builder.add_edge("error", END)

    return builder.compile(checkpointer=checkpointer)


# Compiled once and shared by the API and the CLI examples.
authentication_graph = build_authentication_graph()


def authenticate(username: str, password: str) -> LoginResponse:
    """Invoke the graph and map its final state to the public response schema.

    The raw final state is intentionally not returned: it contains internal
    fields (and, during execution, the password) that must never leave the
    workflow.
    """

    final_state = authentication_graph.invoke(
        {"username": username, "password": password, "status": "pending"}
    )

    outcome = final_state.get("status", "error")
    if outcome not in {"authenticated", "rejected", "invalid_input", "error"}:
        outcome = "error"

    return LoginResponse(
        authenticated=bool(final_state.get("authenticated")),
        username=final_state.get("username", username),
        outcome=outcome,
        message=final_state.get("message", "تعذر إتمام تسجيل الدخول."),
    )
