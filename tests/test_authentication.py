"""Unit and workflow tests for the authentication application."""

import pytest

from app.authentication import nodes
from app.authentication.nodes import (
    DEMO_USER_STORE,
    check_credentials,
    error_node,
    success_node,
    validate_input,
)
from app.authentication.routing import route_after_credentials, route_after_validation
from app.authentication.workflow import authenticate, authentication_graph

VALID_PASSWORD = "lab-pass-alice"


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------
def test_validate_input_accepts_complete_credentials():
    update = validate_input({"username": "  alice  ", "password": VALID_PASSWORD})
    assert update["username"] == "alice"
    assert update["status"] == "pending"
    assert update["error_code"] is None


@pytest.mark.parametrize(
    ("username", "password"),
    [("", VALID_PASSWORD), ("alice", ""), ("   ", "   ")],
)
def test_validate_input_rejects_missing_fields(username, password):
    update = validate_input({"username": username, "password": password})
    assert update["status"] == "invalid_input"
    assert update["authenticated"] is False
    assert update["error_code"] == "MISSING_CREDENTIALS"


def test_check_credentials_success_clears_password():
    update = check_credentials({"username": "alice", "password": VALID_PASSWORD})
    assert update["authenticated"] is True
    assert update["status"] == "authenticated"
    assert update["password"] == ""
    assert update["display_name"] == "Alice"


def test_check_credentials_wrong_password():
    update = check_credentials({"username": "alice", "password": "wrong-password"})
    assert update["authenticated"] is False
    assert update["status"] == "rejected"
    assert update["error_code"] == "INVALID_CREDENTIALS"
    assert update["password"] == ""


def test_check_credentials_unknown_user_returns_same_public_message():
    unknown = check_credentials({"username": "mallory", "password": "whatever"})
    wrong = check_credentials({"username": "alice", "password": "wrong-password"})
    assert unknown["authenticated"] is False
    assert unknown["status"] == "rejected"
    # No user enumeration through the response.
    assert unknown["message"] == wrong["message"]


def test_check_credentials_unexpected_error_is_contained(monkeypatch):
    def boom(*_args, **_kwargs):
        raise RuntimeError("hash backend exploded")

    monkeypatch.setattr(nodes, "_verify", boom)
    update = check_credentials({"username": "alice", "password": VALID_PASSWORD})
    assert update["status"] == "error"
    assert update["error_code"] == "INTERNAL_ERROR"
    assert update["authenticated"] is False
    assert update["password"] == ""


def test_terminal_nodes():
    success = success_node({"message": "ok"})
    assert success["authenticated"] is True
    assert success["password"] == ""

    error = error_node({"status": "rejected", "message": "bad"})
    assert error["status"] == "rejected"
    assert error["authenticated"] is False
    assert error["password"] == ""


# ---------------------------------------------------------------------------
# Conditional routing
# ---------------------------------------------------------------------------
def test_route_after_validation():
    assert route_after_validation({"status": "pending"}) == "check_credentials"
    assert route_after_validation({"status": "invalid_input"}) == "error"


def test_route_after_credentials():
    assert route_after_credentials({"authenticated": True}) == "success"
    assert route_after_credentials({"authenticated": False}) == "error"
    assert route_after_credentials({}) == "error"


# ---------------------------------------------------------------------------
# Compiled graph / invocation
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("username", "password", "expected"),
    [
        ("alice", VALID_PASSWORD, "authenticated"),
        ("alice", "wrong-password", "rejected"),
        ("mallory", "whatever", "rejected"),
        ("", "", "invalid_input"),
    ],
)
def test_authenticate_end_to_end(username, password, expected):
    response = authenticate(username, password)
    assert response.outcome == expected
    assert response.authenticated is (expected == "authenticated")


def test_final_state_never_contains_the_password():
    final_state = authentication_graph.invoke(
        {"username": "alice", "password": VALID_PASSWORD, "status": "pending"}
    )
    assert final_state["password"] == ""
    assert VALID_PASSWORD not in str(final_state)


def test_demo_store_contains_no_plain_text_passwords():
    for credential in DEMO_USER_STORE.values():
        assert isinstance(credential.password_hash, bytes)
        assert VALID_PASSWORD not in repr(credential)
