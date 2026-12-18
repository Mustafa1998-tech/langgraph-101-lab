"""LangGraph nodes of the authentication workflow.

Each node is a plain function ``AuthState -> dict`` that returns only the state
keys it wants to update. LangGraph takes care of merging the updates into the
shared state, so nodes stay small and independently testable.

Security notes
--------------
* The demonstration user store contains PBKDF2-HMAC-SHA256 hashes with a random
  per-user salt -- never plain-text passwords.
* The submitted password is never logged. It is cleared from the state as soon
  as the credentials have been checked.
* Unknown users and wrong passwords produce the same public message, so an
  attacker cannot enumerate valid user names.
"""

import hashlib
import hmac
import logging
from dataclasses import dataclass

from app.authentication.state import AuthState

logger = logging.getLogger(__name__)

# Educational only. A real system would keep users in a database, enforce
# password policies, rate-limit attempts and issue short-lived session tokens.
PBKDF2_ITERATIONS = 240_000
_SALT_BYTES = 16


@dataclass(frozen=True)
class StoredCredential:
    """A salted password hash, as a real user table would store it."""

    salt: bytes
    password_hash: bytes
    display_name: str


def hash_password(password: str, salt: bytes) -> bytes:
    """Derive a password hash. The same function is used for storage and checks."""

    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)


# Demo accounts. The hashes below were generated with PBKDF2-HMAC-SHA256 and a
# random salt; the passwords themselves exist only in the README of this lab.
DEMO_USER_STORE: dict[str, StoredCredential] = {
    "alice": StoredCredential(
        salt=bytes.fromhex("8bd56c63f9092de2701a8ee956851d99"),
        password_hash=bytes.fromhex(
            "0db575f3830abf67e7398f90190e606bb59b46df957d3a1eb8deac061a4b50a8"
        ),
        display_name="Alice",
    ),
    "bob": StoredCredential(
        salt=bytes.fromhex("01e358e60c194ee20a3f3c066390d786"),
        password_hash=bytes.fromhex(
            "a89ed5f574365e6695918b70a6786adb84e5d257dbce067c80f0c9952fda44d3"
        ),
        display_name="Bob",
    ),
}

# Used when the user name does not exist, so that a failed lookup costs roughly
# the same time as a wrong password (avoids trivial user enumeration by timing).
_DUMMY_CREDENTIAL = StoredCredential(
    salt=b"\x00" * _SALT_BYTES,
    password_hash=b"\x00" * 32,
    display_name="",
)


def _verify(password: str, credential: StoredCredential) -> bool:
    """Constant-time hash comparison."""

    candidate = hash_password(password, credential.salt)
    return hmac.compare_digest(candidate, credential.password_hash)


def validate_input(state: AuthState) -> dict:
    """Node 1 -- validate that both fields are present."""

    username = (state.get("username") or "").strip()
    password = state.get("password") or ""

    if not username or not password:
        logger.info("Authentication input rejected: missing credentials")
        return {
            "username": username,
            "status": "invalid_input",
            "authenticated": False,
            "error_code": "MISSING_CREDENTIALS",
            "message": "اسم المستخدم وكلمة المرور مطلوبان.",
        }

    return {"username": username, "status": "pending", "error_code": None}


def check_credentials(state: AuthState) -> dict:
    """Node 2 -- compare against the hashed demonstration store.

    The node never raises for expected failures; unexpected exceptions are
    converted into an ``error`` state so the graph can still route to the error
    node and return a structured response.
    """

    password = state.get("password") or ""
    try:
        credential = DEMO_USER_STORE.get(state["username"])

        if credential is None:
            # Burn the same amount of work as a real verification.
            _verify(password, _DUMMY_CREDENTIAL)
            logger.info("Authentication rejected for unknown user")
            return {
                "status": "rejected",
                "authenticated": False,
                "error_code": "INVALID_CREDENTIALS",
                "message": "اسم المستخدم أو كلمة المرور غير صحيحة.",
                "password": "",
            }

        if _verify(password, credential):
            logger.info("Authentication succeeded for %s", state["username"])
            return {
                "status": "authenticated",
                "authenticated": True,
                "display_name": credential.display_name,
                "error_code": None,
                "message": f"مرحباً {credential.display_name}، تم تسجيل الدخول بنجاح.",
                "password": "",
            }

        logger.info("Authentication rejected for %s: wrong password", state["username"])
        return {
            "status": "rejected",
            "authenticated": False,
            "error_code": "INVALID_CREDENTIALS",
            "message": "اسم المستخدم أو كلمة المرور غير صحيحة.",
            "password": "",
        }
    except Exception:
        # logger.exception() logs the traceback, never the password.
        logger.exception("Unexpected error while checking credentials")
        return {
            "status": "error",
            "authenticated": False,
            "error_code": "INTERNAL_ERROR",
            "message": "حدث خطأ غير متوقع أثناء معالجة الطلب.",
            "password": "",
        }


def success_node(state: AuthState) -> dict:
    """Terminal node for a successful login."""

    return {
        "status": "authenticated",
        "authenticated": True,
        "error_code": None,
        "password": "",
        "message": state.get("message") or "تم تسجيل الدخول بنجاح.",
    }


def error_node(state: AuthState) -> dict:
    """Terminal node for every non-success path."""

    status = state.get("status")
    if status not in {"invalid_input", "rejected", "error"}:
        status = "error"
    return {
        "status": status,
        "authenticated": False,
        "password": "",
        "message": state.get("message") or "تعذر إتمام تسجيل الدخول.",
    }
