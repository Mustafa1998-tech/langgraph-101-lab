"""State definition for the authentication workflow.

In LangGraph the state is the shared memory that every node reads and updates.
Here it is a ``TypedDict`` -- LangGraph merges each node's returned dictionary
into this state as the graph executes.
"""

from typing import Literal, TypedDict

AuthStatus = Literal["pending", "authenticated", "rejected", "invalid_input", "error"]


class AuthState(TypedDict, total=False):
    """Shared state of the authentication graph.

    ``total=False`` lets nodes return partial updates: a node only returns the
    keys it changes, and LangGraph merges them into the running state.

    Fields
    ------
    username:
        Normalised user name.
    password:
        The submitted credential. It is required to verify the hash, but it is
        cleared by the credential-checking node and never logged or returned.
    status:
        Machine-readable stage of the workflow.
    authenticated:
        Final boolean outcome.
    message:
        Human-readable message that is safe to show to the end user.
    display_name:
        Friendly name of the authenticated user (only on success).
    error_code:
        Stable code for the UI/tests (``MISSING_CREDENTIALS``, ``INVALID_CREDENTIALS``,
        ``INTERNAL_ERROR``).
    """

    username: str
    password: str
    status: AuthStatus
    authenticated: bool
    message: str
    display_name: str | None
    error_code: str | None
