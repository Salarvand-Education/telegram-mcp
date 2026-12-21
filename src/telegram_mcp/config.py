"""Environment-based configuration.

No credential is stored in source code. All secrets come from environment
variables (or a local ``.env`` file that is never committed).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlparse

from dotenv import find_dotenv, load_dotenv

from .errors import ConfigError


def _env(name: str) -> str | None:
    value = os.getenv(name)
    if value is None:
        return None
    value = value.strip()
    return value or None


def _env_path(name: str, default: str | None = None) -> Path | None:
    value = _env(name)
    if value is None:
        value = default
    if value is None:
        return None
    return Path(value).expanduser()


@dataclass(frozen=True)
class Settings:
    """Runtime settings read from the environment."""

    api_id: int
    api_hash: str
    session_path: Path
    phone: str | None = None
    code_file: Path | None = None
    password_file: Path | None = None
    password: str | None = None
    download_dir: Path = Path("downloads")
    log_level: str = "INFO"
    http_host: str = "127.0.0.1"
    http_port: int = 8765
    http_path: str = "/mcp"
    proxy_type: str | None = None
    proxy_host: str | None = None
    proxy_port: int | None = None
    proxy_username: str | None = None
    proxy_password: str | None = None
    proxy_rdns: bool = True
    flood_sleep_threshold: int = 60
    cache_ttl_seconds: int = 30
    send_rate_per_second: float = 20.0

    @classmethod
    def from_env(cls, *, load_dotenv_file: bool = True) -> "Settings":
        """Build settings from environment variables.

        Raises:
            ConfigError: if API credentials are missing or invalid.
        """

        if load_dotenv_file:
            # Load .env from the current working directory (the user's project),
            # not from the installed package directory.
            dotenv_path = find_dotenv(usecwd=True)
            if dotenv_path:
                load_dotenv(dotenv_path, override=False)

        raw_api_id = _env("TELEGRAM_API_ID")
        api_hash = _env("TELEGRAM_API_HASH")

        if not raw_api_id:
            raise ConfigError(
                "متغیر محیطی TELEGRAM_API_ID تنظیم نشده است.",
                hint="مقدار آن را از my.telegram.org بگیرید و در فایل .env بگذارید.",
            )
        try:
            api_id = int(raw_api_id)
        except ValueError as exc:
            raise ConfigError(
                "مقدار TELEGRAM_API_ID باید یک عدد صحیح مثبت باشد.",
                hint="مثلاً TELEGRAM_API_ID=1234567",
            ) from exc
        if api_id <= 0:
            raise ConfigError("مقدار TELEGRAM_API_ID باید بزرگ‌تر از صفر باشد.")

        if not api_hash:
            raise ConfigError(
                "متغیر محیطی TELEGRAM_API_HASH تنظیم نشده است.",
                hint="مقدار آن را از my.telegram.org بگیرید و در فایل .env بگذارید.",
            )

        session_path = _env_path("TELEGRAM_SESSION_PATH", ".telegram_session")
        assert session_path is not None

        raw_port = _env("TELEGRAM_HTTP_PORT") or "8765"
        try:
            http_port = int(raw_port)
        except ValueError as exc:
            raise ConfigError("مقدار TELEGRAM_HTTP_PORT باید عدد باشد.") from exc
        if not 1 <= http_port <= 65535:
            raise ConfigError("مقدار TELEGRAM_HTTP_PORT باید بین 1 تا 65535 باشد.")

        http_path = _env("TELEGRAM_HTTP_PATH") or "/mcp"
        if not http_path.startswith("/"):
            http_path = "/" + http_path

        raw_flood = _env("TELEGRAM_FLOOD_SLEEP_THRESHOLD") or "60"
        try:
            flood_sleep_threshold = int(raw_flood)
        except ValueError as exc:
            raise ConfigError("مقدار TELEGRAM_FLOOD_SLEEP_THRESHOLD باید عدد صحیح باشد.") from exc
        if flood_sleep_threshold < 0:
            raise ConfigError("مقدار TELEGRAM_FLOOD_SLEEP_THRESHOLD نمی‌تواند منفی باشد.")

        raw_cache = _env("TELEGRAM_CACHE_TTL_SECONDS") or "30"
        try:
            cache_ttl_seconds = int(raw_cache)
        except ValueError as exc:
            raise ConfigError("مقدار TELEGRAM_CACHE_TTL_SECONDS باید عدد صحیح باشد.") from exc
        if not 0 <= cache_ttl_seconds <= 3600:
            raise ConfigError("مقدار TELEGRAM_CACHE_TTL_SECONDS باید بین 0 تا 3600 باشد.")

        raw_rate = _env("TELEGRAM_SEND_RATE_PER_SECOND") or "20"
        try:
            send_rate_per_second = float(raw_rate)
        except ValueError as exc:
            raise ConfigError("مقدار TELEGRAM_SEND_RATE_PER_SECOND باید عدد باشد.") from exc
        if not 0 <= send_rate_per_second <= 1000:
            raise ConfigError("مقدار TELEGRAM_SEND_RATE_PER_SECOND باید بین 0 تا 1000 باشد.")

        proxy_type: str | None = None
        proxy_host: str | None = None
        proxy_port: int | None = None
        proxy_username: str | None = None
        proxy_password: str | None = None
        proxy_rdns = (_env("TELEGRAM_PROXY_RDNS") or "true").lower() not in {"0", "false", "no", "off"}

        proxy_url = _env("TELEGRAM_PROXY_URL")
        if proxy_url:
            parsed = urlparse(proxy_url)
            scheme = (parsed.scheme or "").lower()
            if scheme not in {"socks5", "socks5h"}:
                raise ConfigError(
                    "پروتکل TELEGRAM_PROXY_URL پشتیبانی نمی‌شود.",
                    hint="فقط پروکسی SOCKS5 مجاز است؛ نمونه: socks5://user:pass@127.0.0.1:1080",
                )
            proxy_type = "socks5"
            proxy_host = parsed.hostname
            try:
                proxy_port = parsed.port
            except ValueError as exc:
                raise ConfigError("پورت پروکسی در TELEGRAM_PROXY_URL نامعتبر است.") from exc
            proxy_username = unquote(parsed.username) if parsed.username else None
            proxy_password = unquote(parsed.password) if parsed.password else None
        else:
            proxy_host = _env("TELEGRAM_PROXY_HOST")
            if proxy_host:
                proxy_type = (_env("TELEGRAM_PROXY_TYPE") or "socks5").lower()
                if proxy_type not in {"socks5", "socks5h"}:
                    raise ConfigError(
                        "نوع پروکسی پشتیبانی نمی‌شود.",
                        hint="TELEGRAM_PROXY_TYPE فقط می‌تواند socks5 باشد.",
                    )
                proxy_type = "socks5"
                raw_proxy_port = _env("TELEGRAM_PROXY_PORT")
                if not raw_proxy_port:
                    raise ConfigError("متغیر TELEGRAM_PROXY_PORT برای پروکسی لازم است.")
                try:
                    proxy_port = int(raw_proxy_port)
                except ValueError as exc:
                    raise ConfigError("مقدار TELEGRAM_PROXY_PORT باید عدد باشد.") from exc
                proxy_username = _env("TELEGRAM_PROXY_USERNAME")
                proxy_password = _env("TELEGRAM_PROXY_PASSWORD")

        if proxy_host:
            if proxy_port is None:
                raise ConfigError("پورت پروکسی لازم است.", hint="نمونه: TELEGRAM_PROXY_PORT=1080")
            if not 1 <= proxy_port <= 65535:
                raise ConfigError("پورت پروکسی باید بین 1 تا 65535 باشد.")
            if not proxy_type:
                proxy_type = "socks5"

        return cls(
            api_id=api_id,
            api_hash=api_hash,
            session_path=session_path,
            phone=_env("TELEGRAM_PHONE"),
            code_file=_env_path("TELEGRAM_CODE_FILE", ".telegram_code"),
            password_file=_env_path("TELEGRAM_PASSWORD_FILE", ".telegram_password"),
            password=_env("TELEGRAM_PASSWORD"),
            download_dir=_env_path("TELEGRAM_DOWNLOAD_DIR", "downloads") or Path("downloads"),
            log_level=(_env("TELEGRAM_LOG_LEVEL") or "INFO").upper(),
            http_host=_env("TELEGRAM_HTTP_HOST") or "127.0.0.1",
            http_port=http_port,
            http_path=http_path,
            proxy_type=proxy_type,
            proxy_host=proxy_host,
            proxy_port=proxy_port,
            proxy_username=proxy_username,
            proxy_password=proxy_password,
            proxy_rdns=proxy_rdns,
            flood_sleep_threshold=flood_sleep_threshold,
            cache_ttl_seconds=cache_ttl_seconds,
            send_rate_per_second=send_rate_per_second,
        )

    def secrets(self) -> tuple[str, ...]:
        """Return values that must never appear in logs."""

        values = [self.api_hash, self.phone, self.password, self.proxy_password]
        return tuple(value for value in values if value)
