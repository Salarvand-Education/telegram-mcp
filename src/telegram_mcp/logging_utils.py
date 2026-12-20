"""Safe logging: stderr only, with secret redaction."""

from __future__ import annotations

import logging
import re
import sys
import threading
from collections.abc import Iterable

_LOCK = threading.Lock()
_SECRETS: set[str] = set()

_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    # key=value or key: value for well-known sensitive keys
    (
        re.compile(
            r"(?i)\b(api_hash|TELEGRAM_API_HASH|password|TELEGRAM_PASSWORD|"
            r"code|TELEGRAM_CODE|phone|TELEGRAM_PHONE|session|session_path)\b"
            r"(\s*[=:]\s*)(\"[^\"]*\"|'[^']*'|\S+)"
        ),
        r"\1\2***",
    ),
    # International phone numbers (at least 8 digits)
    (re.compile(r"(?<!\w)\+\d[\d\s\-()]{7,}\d"), "+***"),
    # Telegram login codes written near a label
    (re.compile(r"(?i)\b(login code|کد تایید|کد ورود)\D{0,12}(\d{4,8})\b"), r"\1 ***"),
)


def register_secret(value: str | None) -> None:
    """Remember a secret value so that it is masked in every log line."""

    if not value or len(value) < 3:
        return
    with _LOCK:
        _SECRETS.add(value)


def register_secrets(values: Iterable[str | None]) -> None:
    for value in values:
        register_secret(value)


def redact(text: str) -> str:
    """Mask registered secrets and common secret patterns in ``text``."""

    result = text
    with _LOCK:
        secrets = sorted(_SECRETS, key=len, reverse=True)
    for secret in secrets:
        if secret:
            result = result.replace(secret, "***")
    for pattern, replacement in _PATTERNS:
        result = pattern.sub(replacement, result)
    return result


class SecretRedactingFilter(logging.Filter):
    """Logging filter that redacts secrets from the final message."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:  # pragma: no cover - defensive
            message = str(record.msg)
        record.msg = redact(message)
        record.args = ()
        return True


def setup_logging(level: str = "INFO", secrets: Iterable[str | None] = ()) -> None:
    """Configure root logging to stderr.

    stdout belongs to the MCP stdio transport, so no handler may write there.
    """

    register_secrets(secrets)
    numeric_level = getattr(logging, str(level).upper(), logging.INFO)
    root = logging.getLogger()
    root.setLevel(numeric_level)

    handler = logging.StreamHandler(sys.stderr)
    handler.setLevel(numeric_level)
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s %(levelname)s %(name)s: %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S%z",
        )
    )
    handler.addFilter(SecretRedactingFilter())

    # Replace handlers installed by the MCP SDK or previous calls, but never
    # touch pytest's capture handlers.
    for existing in list(root.handlers):
        if getattr(existing, "_telegram_mcp_handler", False):
            root.removeHandler(existing)
    setattr(handler, "_telegram_mcp_handler", True)
    root.addHandler(handler)
