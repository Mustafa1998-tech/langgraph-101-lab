"""Conditional-edge functions of the authentication workflow.

A *conditional edge* is a function that reads the state and returns the name of
the next node (or ``END``). It contains no business logic of its own -- it only
decides where the graph goes next -- which keeps the routing easy to test.
"""

from typing import Literal

from app.authentication.state import AuthState


def route_after_validation(state: AuthState) -> Literal["check_credentials", "error"]:
    """Only check credentials when validation succeeded."""

    if state.get("status") == "pending":
        return "check_credentials"
    return "error"


def route_after_credentials(state: AuthState) -> Literal["success", "error"]:
    """Route to the success node only for an authenticated state."""

    if state.get("authenticated") is True:
        return "success"
    return "error"
