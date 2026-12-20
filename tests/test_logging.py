import io
import logging
from contextlib import redirect_stderr, redirect_stdout

from telegram_mcp.logging_utils import (
    SecretRedactingFilter,
    redact,
    register_secret,
    setup_logging,
)


def _cleanup_handlers() -> None:
    root = logging.getLogger()
    for handler in list(root.handlers):
        if getattr(handler, "_telegram_mcp_handler", False):
            handler.flush()
            handler.close()
            root.removeHandler(handler)


def test_redact_registered_secret_and_patterns() -> None:
    register_secret("super-secret-api-hash")
    text = redact(
        "api_hash=super-secret-api-hash phone=+989120000000 code=12345 login code 777777"
    )
    assert "super-secret-api-hash" not in text
    assert "+989120000000" not in text
    assert "12345" not in text
    assert "777777" not in text
    assert "***" in text


def test_filter_rewrites_record_before_formatting() -> None:
    register_secret("hash-abc-123")
    record = logging.LogRecord(
        "telegram_mcp.test",
        logging.INFO,
        __file__,
        1,
        "login with api_hash=hash-abc-123 phone=%s",
        ("+989120000000",),
        None,
    )
    assert SecretRedactingFilter().filter(record) is True
    message = record.getMessage()
    assert "hash-abc-123" not in message
    assert "+989120000000" not in message
    assert "api_hash=***" in message


def test_setup_logging_writes_to_stderr_only() -> None:
    stdout = io.StringIO()
    stderr = io.StringIO()
    try:
        with redirect_stdout(stdout), redirect_stderr(stderr):
            setup_logging("INFO", ["hash-xyz-987"])
            logging.getLogger("telegram_mcp.test").info(
                "login with api_hash=hash-xyz-987 phone=+989120000000"
            )
            _cleanup_handlers()
    finally:
        _cleanup_handlers()

    assert stdout.getvalue() == ""
    output = stderr.getvalue()
    assert "api_hash=***" in output
    assert "hash-xyz-987" not in output
    assert "+989120000000" not in output
