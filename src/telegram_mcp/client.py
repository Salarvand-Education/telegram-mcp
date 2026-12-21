"""Telegram client lifecycle and first-login flow."""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from telethon import TelegramClient
from telethon.errors import (
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    SessionPasswordNeededError,
)

from . import __version__
from .config import Settings
from .errors import (
    AuthCodeRequiredError,
    AuthTwoFactorRequiredError,
    NotAuthorizedError,
    TelegramMCPError,
    ValidationError,
)
from .logging_utils import register_secrets
from .serializers import serialize_user
from .services.cache import TTLCache
from .services.rate_limit import SendRateLimiter

logger = logging.getLogger(__name__)

CodeProvider = Callable[[str], str]
ClientFactory = Callable[[Settings, Path], TelegramClient]

_PHONE_RE = re.compile(r"^\+?\d{7,15}$")


def normalize_phone(phone: str) -> str:
    """Remove formatting characters and validate an international phone number."""

    cleaned = re.sub(r"[\s\-()]", "", phone or "")
    if not _PHONE_RE.match(cleaned):
        raise ValidationError(
            "شماره تلفن نامعتبر است.",
            hint="شماره را با پیش‌شماره کشور بفرستید؛ مثلاً +989120000000.",
        )
    return cleaned


def mask_phone(phone: str | None) -> str | None:
    """Hide the middle digits of a phone number for hints and logs."""

    if not phone:
        return None
    if len(phone) <= 4:
        return "***"
    return f"{phone[:3]}***{phone[-2:]}"


def session_file_for(path: Path) -> Path:
    """Telethon's SQLite session always ends in ``.session``."""

    text = str(path)
    return path if text.endswith(".session") else Path(text + ".session")


def proxy_config(settings: Settings) -> dict[str, Any] | None:
    """Build the Telethon proxy dictionary for a configured SOCKS5 proxy."""

    if not settings.proxy_host or not settings.proxy_port:
        return None
    config: dict[str, Any] = {
        "proxy_type": "socks5",
        "addr": settings.proxy_host,
        "port": settings.proxy_port,
        "rdns": bool(settings.proxy_rdns),
    }
    if settings.proxy_username:
        config["username"] = settings.proxy_username
    if settings.proxy_password:
        config["password"] = settings.proxy_password
    return config


def build_telegram_client(settings: Settings, session_file: Path) -> TelegramClient:
    """Create the Telethon client without connecting."""

    return TelegramClient(
        str(session_file),
        settings.api_id,
        settings.api_hash,
        proxy=proxy_config(settings),
        flood_sleep_threshold=settings.flood_sleep_threshold,
        device_model="Telegram MCP",
        system_version="1.0",
        app_version=__version__,
        lang_code="en",
        system_lang_code="en",
    )


class TelegramClientManager:
    """Own one Telethon client and keep the login flow in one place.

    The client connects lazily on the first tool call. The saved session makes
    later runs silent: no phone code or password is needed after the first login.
    """

    def __init__(
        self,
        settings: Settings,
        *,
        client_factory: ClientFactory | None = None,
    ) -> None:
        self.settings = settings
        self.session_file = session_file_for(settings.session_path)
        self._client_factory = client_factory or build_telegram_client
        self._client: TelegramClient | None = None
        self._authorized = False
        self._lock = asyncio.Lock()
        self._pending_phone: str | None = None
        self._pending_hash: str | None = None
        self.cache = TTLCache(getattr(settings, "cache_ttl_seconds", 30))
        self.send_rate_limiter = SendRateLimiter(
            getattr(settings, "send_rate_per_second", 20.0)
        )
        register_secrets(settings.secrets())

    # ------------------------------------------------------------------
    # Connection helpers
    # ------------------------------------------------------------------
    async def _ensure_connected_unlocked(self) -> TelegramClient:
        if self._client is None:
            self.session_file.parent.mkdir(parents=True, exist_ok=True)
            self._client = self._client_factory(self.settings, self.session_file)
            logger.info("Telegram client created; connecting")
            await self._client.connect()
        elif not self._client.is_connected():
            logger.info("Telegram client reconnecting")
            await self._client.connect()
        return self._client

    async def ensure_connected(self) -> TelegramClient:
        async with self._lock:
            return await self._ensure_connected_unlocked()

    async def get_client(self) -> TelegramClient:
        """Return an authorized client or raise a Persian error."""

        client = await self.ensure_connected()
        if self._authorized:
            return client
        if not await client.is_user_authorized():
            raise NotAuthorizedError(
                "نشست تلگرام معتبر نیست یا هنوز وارد حساب نشده‌اید."
            )
        self._authorized = True
        return client

    async def status(self) -> dict[str, Any]:
        """Return login state without exposing any credential."""

        client = await self.ensure_connected()
        authorized = bool(await client.is_user_authorized())
        data: dict[str, Any] = {
            "authorized": authorized,
            "session_file": str(self.session_file),
            "session_exists": self.session_file.exists(),
        }
        if authorized:
            self._authorized = True
            me = await client.get_me()
            data["user"] = serialize_user(me) if me is not None else None
        return data

    # ------------------------------------------------------------------
    # Login
    # ------------------------------------------------------------------
    @staticmethod
    def _read_secret_file(path: Path | None) -> str | None:
        if path is None:
            return None
        try:
            value = path.read_text(encoding="utf-8").strip()
        except OSError:
            return None
        return value or None

    def _clear_pending(self) -> None:
        self._pending_phone = None
        self._pending_hash = None

    async def login(
        self,
        *,
        phone: str | None = None,
        code: str | None = None,
        password: str | None = None,
        interactive: bool = False,
        code_provider: CodeProvider | None = None,
        password_provider: CodeProvider | None = None,
        force_new_code: bool = False,
    ) -> dict[str, Any]:
        """Log in with phone + code (+ 2FA password if needed).

        The code comes from the ``code`` argument, then ``TELEGRAM_CODE_FILE``,
        then the interactive terminal prompt. The 2FA password comes from the
        ``password`` argument, ``TELEGRAM_PASSWORD``, ``TELEGRAM_PASSWORD_FILE``,
        then the interactive prompt.
        """

        async with self._lock:
            client = await self._ensure_connected_unlocked()

            if await client.is_user_authorized():
                self._authorized = True
                me = await client.get_me()
                return {
                    "authorized": True,
                    "already_authorized": True,
                    "user": serialize_user(me) if me is not None else None,
                }

            raw_phone = phone or self.settings.phone
            if not raw_phone:
                raise ValidationError(
                    "شماره تلفن برای ورود لازم است.",
                    hint="فیلد phone را بفرستید یا متغیر TELEGRAM_PHONE را تنظیم کنید.",
                )
            normalized_phone = normalize_phone(raw_phone)
            register_secrets([normalized_phone])

            if force_new_code or self._pending_hash is None or self._pending_phone != normalized_phone:
                logger.info("Requesting Telegram login code for %s", mask_phone(normalized_phone))
                sent = await client.send_code_request(normalized_phone)
                self._pending_phone = normalized_phone
                self._pending_hash = getattr(sent, "phone_code_hash", None)
                if not self._pending_hash:
                    self._clear_pending()
                    raise TelegramMCPError(
                        "ارسال کد تایید ناموفق بود.",
                        code="AUTH_CODE_SEND_FAILED",
                    )

            resolved_code = (code or "").strip() or None
            if resolved_code is None:
                resolved_code = self._read_secret_file(self.settings.code_file)
            if resolved_code is None and interactive and code_provider is not None:
                resolved_code = code_provider("کد تایید تلگرام: ").strip() or None
            if resolved_code is None:
                raise AuthCodeRequiredError(self.settings.code_file, mask_phone(normalized_phone))
            register_secrets([resolved_code])

            try:
                user = await client.sign_in(
                    phone=normalized_phone,
                    code=resolved_code,
                    phone_code_hash=self._pending_hash,
                )
            except SessionPasswordNeededError:
                user = await self._complete_two_factor(
                    client,
                    password=password,
                    interactive=interactive,
                    password_provider=password_provider,
                )
            except PhoneCodeExpiredError:
                self._clear_pending()
                raise
            except PhoneCodeInvalidError:
                # Keep the pending hash so the user can retry the code.
                raise

            if not await client.is_user_authorized():
                raise TelegramMCPError(
                    "ورود کامل نشد. دوباره تلاش کنید.",
                    code="LOGIN_FAILED",
                )

            self._clear_pending()
            self._authorized = True
            if user is None:
                user = await client.get_me()
            logger.info("Telegram login successful")
            return {
                "authorized": True,
                "already_authorized": False,
                "user": serialize_user(user) if user is not None else None,
            }

    async def _complete_two_factor(
        self,
        client: TelegramClient,
        *,
        password: str | None,
        interactive: bool,
        password_provider: CodeProvider | None,
    ) -> Any:
        resolved = password or self.settings.password
        if not resolved:
            resolved = self._read_secret_file(self.settings.password_file)
        if not resolved and interactive and password_provider is not None:
            resolved = password_provider("رمز تایید دو مرحله‌ای (2FA): ").strip() or None
        if not resolved:
            raise AuthTwoFactorRequiredError()
        register_secrets([resolved])
        try:
            return await client.sign_in(password=resolved)
        except PasswordHashInvalidError:
            raise

    async def logout(self) -> dict[str, Any]:
        """Log out on the server, disconnect and clear the in-memory client."""

        async with self._lock:
            was_connected = self._client is not None and self._client.is_connected()
            logged_out = False
            if self._client is not None:
                try:
                    if was_connected and await self._client.is_user_authorized():
                        logged_out = bool(await self._client.log_out())
                    elif was_connected:
                        await self._client.disconnect()
                finally:
                    self._client = None
                    self._authorized = False
                    self._clear_pending()
            logger.info("Telegram logout finished; logged_out=%s", logged_out)
            return {"logged_out": logged_out, "was_connected": was_connected}

    async def close(self) -> None:
        """Disconnect quietly. Used on server shutdown."""

        client = self._client
        self._client = None
        self._authorized = False
        if client is not None:
            try:
                if client.is_connected():
                    await client.disconnect()
            except Exception as exc:  # pragma: no cover - shutdown best effort
                logger.warning("Disconnect failed: %s", type(exc).__name__)

