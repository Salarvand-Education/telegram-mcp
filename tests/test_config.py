from pathlib import Path

import pytest

from telegram_mcp.config import Settings
from telegram_mcp.errors import ConfigError

ENV_KEYS = [
    "TELEGRAM_API_ID",
    "TELEGRAM_API_HASH",
    "TELEGRAM_SESSION_PATH",
    "TELEGRAM_PHONE",
    "TELEGRAM_CODE_FILE",
    "TELEGRAM_PASSWORD_FILE",
    "TELEGRAM_PASSWORD",
    "TELEGRAM_DOWNLOAD_DIR",
    "TELEGRAM_LOG_LEVEL",
    "TELEGRAM_HTTP_HOST",
    "TELEGRAM_HTTP_PORT",
    "TELEGRAM_HTTP_PATH",
    "TELEGRAM_FLOOD_SLEEP_THRESHOLD",
    "TELEGRAM_PROXY_URL",
    "TELEGRAM_PROXY_HOST",
    "TELEGRAM_PROXY_PORT",
    "TELEGRAM_PROXY_TYPE",
    "TELEGRAM_PROXY_USERNAME",
    "TELEGRAM_PROXY_PASSWORD",
    "TELEGRAM_PROXY_RDNS",
]


def clear_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def test_missing_api_id_raises_persian_error(monkeypatch: pytest.MonkeyPatch) -> None:
    clear_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_API_HASH", "hash-value")
    with pytest.raises(ConfigError) as info:
        Settings.from_env(load_dotenv_file=False)
    assert "TELEGRAM_API_ID" in info.value.message
    assert info.value.code == "CONFIG_ERROR"
    assert info.value.hint


def test_missing_api_hash_raises_persian_error(monkeypatch: pytest.MonkeyPatch) -> None:
    clear_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_API_ID", "123")
    with pytest.raises(ConfigError) as info:
        Settings.from_env(load_dotenv_file=False)
    assert "TELEGRAM_API_HASH" in info.value.message


@pytest.mark.parametrize("value", ["abc", "0", "-5", "1.5"])
def test_invalid_api_id_raises(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    clear_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_API_ID", value)
    monkeypatch.setenv("TELEGRAM_API_HASH", "hash-value")
    with pytest.raises(ConfigError):
        Settings.from_env(load_dotenv_file=False)


def test_valid_settings_from_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    clear_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_API_ID", "1234567")
    monkeypatch.setenv("TELEGRAM_API_HASH", "hash-value")
    monkeypatch.setenv("TELEGRAM_SESSION_PATH", str(tmp_path / "my_session"))
    monkeypatch.setenv("TELEGRAM_PHONE", "+989120000000")
    monkeypatch.setenv("TELEGRAM_DOWNLOAD_DIR", str(tmp_path / "dl"))
    monkeypatch.setenv("TELEGRAM_HTTP_PORT", "9000")
    monkeypatch.setenv("TELEGRAM_HTTP_PATH", "custom-mcp")
    monkeypatch.setenv("TELEGRAM_LOG_LEVEL", "debug")

    settings = Settings.from_env(load_dotenv_file=False)
    assert settings.api_id == 1234567
    assert settings.api_hash == "hash-value"
    assert settings.session_path == tmp_path / "my_session"
    assert settings.phone == "+989120000000"
    assert settings.code_file == Path(".telegram_code")
    assert settings.download_dir == tmp_path / "dl"
    assert settings.http_port == 9000
    assert settings.http_path == "/custom-mcp"
    assert settings.log_level == "DEBUG"
    assert "hash-value" in settings.secrets()
    assert "+989120000000" in settings.secrets()


def test_invalid_http_port(monkeypatch: pytest.MonkeyPatch) -> None:
    clear_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_API_ID", "123")
    monkeypatch.setenv("TELEGRAM_API_HASH", "hash-value")
    monkeypatch.setenv("TELEGRAM_HTTP_PORT", "70000")
    with pytest.raises(ConfigError):
        Settings.from_env(load_dotenv_file=False)


def test_dotenv_file_is_loaded(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    clear_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "TELEGRAM_API_ID=7654321\nTELEGRAM_API_HASH=from-dotenv\n", encoding="utf-8"
    )
    settings = Settings.from_env(load_dotenv_file=True)
    assert settings.api_id == 7654321
    assert settings.api_hash == "from-dotenv"
