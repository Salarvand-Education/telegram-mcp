"""Environment-based configuration.

No credential is stored in source code. All secrets come from environment
variables (or a local ``.env`` file that is never committed).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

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
        )

    def secrets(self) -> tuple[str, ...]:
        """Return values that must never appear in logs."""

        values = [self.api_hash, self.phone, self.password]
        return tuple(value for value in values if value)
