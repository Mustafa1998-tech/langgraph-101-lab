"""Logging setup shared by the API and the workflows.

Two ideas are demonstrated here:

1. A single, consistent log format for the whole project.
2. Defence in depth: even if a future change accidentally logs a password or a
   token, the redaction filter scrubs common ``password=...`` / ``token: ...``
   patterns before the record reaches a handler.
"""

import logging
import os
import re
import sys

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"

_REDACTION_PATTERN = re.compile(
    r"\b(password|passwd|secret|token|api[_-]?key)\b\s*[=:]\s*\S+",
    re.IGNORECASE,
)

REDACTED = "<redacted>"


class SecretRedactionFilter(logging.Filter):
    """Replaces credential-looking values in log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        redacted = _REDACTION_PATTERN.sub(lambda m: f"{m.group(1)}={REDACTED}", message)
        if redacted != message:
            record.msg = redacted
            record.args = ()
        return True


def _ensure_utf8_console() -> None:
    """Windows consoles often default to cp1252, which cannot print Arabic.

    Reconfiguring the standard streams to UTF-8 keeps log messages in Arabic
    (and any other non-cp1252 text) from raising UnicodeEncodeError.
    """

    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):  # pragma: no cover - exotic streams
                pass


def configure_logging(level: str | None = None) -> None:
    """Configure the root logger once (idempotent)."""

    _ensure_utf8_console()
    resolved = (level or os.getenv("LOG_LEVEL", "INFO")).upper()
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    handler.addFilter(SecretRedactionFilter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(getattr(logging, resolved, logging.INFO))


def get_logger(name: str) -> logging.Logger:
    """Return a module logger; callers decide when to configure handlers."""

    return logging.getLogger(name)
