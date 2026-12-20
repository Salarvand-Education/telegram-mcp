from pathlib import Path
from types import SimpleNamespace

import pytest
from telethon.errors import (
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    SessionPasswordNeededError,
)

from telegram_mcp.client import (
    TelegramClientManager,
    mask_phone,
    normalize_phone,
    session_file_for,
)
from telegram_mcp.config import Settings
from telegram_mcp.errors import (
    AuthCodeRequiredError,
    AuthTwoFactorRequiredError,
    NotAuthorizedError,
    ValidationError,
)
from tests.fakes import make_user


class FakeAuthClient:
    def __init__(self) -> None:
        self.connected = False
        self.authorized = False
        self.need_password = False
        self.expire_code = False
        self.calls: list[tuple[str, dict]] = []
        self.user = make_user(user_id=999, first_name="Me", username="me_user", is_self=True)

    async def connect(self) -> None:
        self.connected = True
        self.calls.append(("connect", {}))

    def is_connected(self) -> bool:
        return self.connected

    async def disconnect(self) -> None:
        self.connected = False
        self.calls.append(("disconnect", {}))

    async def is_user_authorized(self) -> bool:
        return self.authorized

    async def get_me(self):
        self.calls.append(("get_me", {}))
        return self.user

    async def send_code_request(self, phone: str):
        self.calls.append(("send_code_request", {"phone": phone}))
        return SimpleNamespace(phone_code_hash="hash-1")

    async def sign_in(self, phone=None, code=None, *, password=None, phone_code_hash=None):
        self.calls.append(
            ("sign_in", {"phone": phone, "code": code, "password": password, "phone_code_hash": phone_code_hash})
        )
        if password is not None:
            if password != "good-password":
                raise PasswordHashInvalidError(None)
            self.authorized = True
            return self.user
        if self.expire_code:
            raise PhoneCodeExpiredError(None)
        if code != "12345":
            raise PhoneCodeInvalidError(None)
        if self.need_password:
            raise SessionPasswordNeededError(None)
        self.authorized = True
        return self.user

    async def log_out(self) -> bool:
        self.calls.append(("log_out", {}))
        self.authorized = False
        self.connected = False
        return True

    def calls_named(self, name: str) -> list[dict]:
        return [data for call_name, data in self.calls if call_name == name]


@pytest.fixture
def auth_client() -> FakeAuthClient:
    return FakeAuthClient()


@pytest.fixture
def manager(settings: Settings, auth_client: FakeAuthClient):
    created_paths: list[Path] = []

    def factory(_settings: Settings, session_file: Path) -> FakeAuthClient:
        created_paths.append(session_file)
        return auth_client

    mgr = TelegramClientManager(settings, client_factory=factory)
    mgr.created_paths = created_paths  # type: ignore[attr-defined]
    return mgr


def test_session_file_always_ends_with_session(tmp_path: Path) -> None:
    assert session_file_for(tmp_path / "abc") == tmp_path / "abc.session"
    assert session_file_for(tmp_path / "abc.session") == tmp_path / "abc.session"


def test_phone_helpers() -> None:
    assert normalize_phone("+98 912-000-0000") == "+989120000000"
    assert normalize_phone("09120000000") == "09120000000"
    with pytest.raises(ValidationError):
        normalize_phone("abc")
    with pytest.raises(ValidationError):
        normalize_phone("")
    assert mask_phone("+989120000000") == "+98***00"
    assert mask_phone(None) is None
    assert mask_phone("1234") == "***"


async def test_get_client_requires_login(manager: TelegramClientManager, auth_client: FakeAuthClient) -> None:
    with pytest.raises(NotAuthorizedError) as info:
        await manager.get_client()
    assert "نشست تلگرام" in info.value.message
    assert info.value.code == "NOT_AUTHORIZED"
    assert auth_client.connected is True
    assert manager.created_paths == [manager.session_file]


async def test_login_requires_code_and_reads_code_file(
    manager: TelegramClientManager, auth_client: FakeAuthClient, settings: Settings
) -> None:
    with pytest.raises(AuthCodeRequiredError) as info:
        await manager.login()
    assert auth_client.calls_named("send_code_request")[0]["phone"] == "+989120000000"
    assert str(settings.code_file) in info.value.message
    assert auth_client.calls_named("sign_in") == []

    settings.code_file.write_text("12345\n", encoding="utf-8")
    result = await manager.login()
    assert result["authorized"] is True
    assert result["already_authorized"] is False
    assert result["user"]["id"] == 999
    sign_in = auth_client.calls_named("sign_in")
    assert sign_in[0]["code"] == "12345"
    assert sign_in[0]["phone_code_hash"] == "hash-1"
    assert len(auth_client.calls_named("send_code_request")) == 1

    # The saved session avoids a new code request.
    again = await manager.login()
    assert again["already_authorized"] is True
    assert len(auth_client.calls_named("send_code_request")) == 1

    client = await manager.get_client()
    assert client is auth_client


async def test_login_code_argument_overrides_file(
    manager: TelegramClientManager, auth_client: FakeAuthClient, settings: Settings
) -> None:
    settings.code_file.write_text("00000", encoding="utf-8")
    result = await manager.login(phone="+98 912 000 0000", code="12345")
    assert result["authorized"] is True
    sign_in = auth_client.calls_named("sign_in")[0]
    assert sign_in["phone"] == "+989120000000"
    assert sign_in["code"] == "12345"


async def test_login_with_two_factor_password_file(
    manager: TelegramClientManager, auth_client: FakeAuthClient, settings: Settings
) -> None:
    auth_client.need_password = True
    settings.code_file.write_text("12345", encoding="utf-8")

    with pytest.raises(AuthTwoFactorRequiredError) as info:
        await manager.login()
    assert info.value.code == "AUTH_2FA_REQUIRED"
    assert auth_client.authorized is False

    settings.password_file.write_text("good-password", encoding="utf-8")
    result = await manager.login()
    assert result["authorized"] is True
    assert auth_client.calls_named("sign_in")[-1]["password"] == "good-password"


async def test_login_wrong_password_raises_telethon_error(
    manager: TelegramClientManager, auth_client: FakeAuthClient, settings: Settings
) -> None:
    auth_client.need_password = True
    settings.code_file.write_text("12345", encoding="utf-8")
    settings.password_file.write_text("wrong-password", encoding="utf-8")
    with pytest.raises(PasswordHashInvalidError):
        await manager.login()
    assert auth_client.authorized is False


async def test_invalid_code_keeps_pending_hash(
    manager: TelegramClientManager, auth_client: FakeAuthClient, settings: Settings
) -> None:
    settings.code_file.write_text("99999", encoding="utf-8")
    with pytest.raises(PhoneCodeInvalidError):
        await manager.login()
    assert len(auth_client.calls_named("send_code_request")) == 1

    settings.code_file.write_text("12345", encoding="utf-8")
    result = await manager.login()
    assert result["authorized"] is True
    assert len(auth_client.calls_named("send_code_request")) == 1


async def test_expired_code_requests_new_code_next_time(
    manager: TelegramClientManager, auth_client: FakeAuthClient, settings: Settings
) -> None:
    auth_client.expire_code = True
    settings.code_file.write_text("12345", encoding="utf-8")
    with pytest.raises(PhoneCodeExpiredError):
        await manager.login()
    auth_client.expire_code = False
    await manager.login()
    assert len(auth_client.calls_named("send_code_request")) == 2


async def test_login_without_phone_raises(settings: Settings, auth_client: FakeAuthClient) -> None:
    no_phone = Settings(
        api_id=1,
        api_hash="hash",
        session_path=settings.session_path,
        phone=None,
        code_file=settings.code_file,
        download_dir=settings.download_dir,
    )
    mgr = TelegramClientManager(no_phone, client_factory=lambda _s, _p: auth_client)
    with pytest.raises(ValidationError) as info:
        await mgr.login()
    assert "شماره تلفن" in info.value.message


async def test_status_and_logout(manager: TelegramClientManager, auth_client: FakeAuthClient, settings: Settings) -> None:
    status = await manager.status()
    assert status["authorized"] is False
    assert "user" not in status
    assert "api_hash" not in status

    settings.code_file.write_text("12345", encoding="utf-8")
    await manager.login()
    status = await manager.status()
    assert status["authorized"] is True
    assert status["user"]["id"] == 999
    assert "test-api-hash-secret" not in str(status)

    result = await manager.logout()
    assert result == {"logged_out": True, "was_connected": True}
    assert auth_client.authorized is False
    assert manager._client is None
    with pytest.raises(NotAuthorizedError):
        await manager.get_client()
