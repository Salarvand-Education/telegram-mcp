from telethon.errors import RPCError

from telegram_mcp.errors import (
    AuthCodeRequiredError,
    NotAuthorizedError,
    TelegramMCPError,
    ValidationError,
    translate_error,
)
from tests.fakes import now_utc


class FloodWaitError(Exception):
    seconds = 17


class SessionPasswordNeededError(Exception):
    pass


class PhoneCodeInvalidError(Exception):
    pass


class ChannelPrivateError(Exception):
    pass


class UserAlreadyParticipantError(Exception):
    pass


class CustomRPCError(RPCError):
    def __init__(self) -> None:
        Exception.__init__(self, "raw server detail that must stay hidden")


def test_domain_error_to_dict() -> None:
    error = TelegramMCPError("پیام خطا", code="X", hint="راهنما")
    assert error.to_dict() == {"code": "X", "message": "پیام خطا", "hint": "راهنما"}

    plain = TelegramMCPError("بدون راهنما")
    assert "hint" not in plain.to_dict()


def test_error_passthrough() -> None:
    original = ValidationError("ورودی بد")
    assert translate_error(original) is original


def test_flood_wait_includes_seconds() -> None:
    error = translate_error(FloodWaitError())
    assert error.code == "FLOOD_WAIT"
    assert "17" in error.message
    assert "تلگرام" in error.message


def test_known_telethon_error_names_are_translated() -> None:
    two_factor = translate_error(SessionPasswordNeededError())
    assert two_factor.code == "AUTH_2FA_REQUIRED"
    assert "دو مرحله" in two_factor.message

    invalid_code = translate_error(PhoneCodeInvalidError())
    assert invalid_code.code == "AUTH_CODE_INVALID"

    private = translate_error(ChannelPrivateError())
    assert private.code == "CHANNEL_PRIVATE"

    already = translate_error(UserAlreadyParticipantError())
    assert already.code == "ALREADY_MEMBER"


def test_unknown_rpc_error_hides_raw_detail() -> None:
    error = translate_error(CustomRPCError())
    assert error.code == "TELEGRAM_RPC_ERROR"
    assert "CustomRPCError" in error.message
    assert "raw server detail" not in error.message


def test_value_error_becomes_validation_error() -> None:
    error = translate_error(ValueError("english detail"))
    assert isinstance(error, ValidationError)
    assert error.code == "VALIDATION_ERROR"
    assert "انگلیسی" not in error.message


def test_unexpected_error_is_internal_and_persian() -> None:
    error = translate_error(RuntimeError("secret token abc"))
    assert error.code == "INTERNAL_ERROR"
    assert "خطای داخلی" in error.message
    assert "secret" not in error.message


def test_timeout_and_connection_errors() -> None:
    assert translate_error(TimeoutError()).code == "TIMEOUT"
    assert translate_error(ConnectionError("x")).code == "CONNECTION_ERROR"


def test_auth_errors_have_helpful_hints(tmp_path) -> None:
    not_authorized = NotAuthorizedError("نشست نیست")
    assert not_authorized.to_dict()["hint"]
    required = AuthCodeRequiredError(tmp_path / "code.txt")
    assert "AUTH_CODE_REQUIRED" == required.code
    assert str(tmp_path / "code.txt") in required.message
