from pathlib import Path

import pytest
from telethon import errors

from telegram_mcp import client as client_module
from telegram_mcp.config import Settings
from telegram_mcp.errors import ConfigError, translate_error
from telegram_mcp.logging_utils import redact


def base_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in (
        "TELEGRAM_API_ID",
        "TELEGRAM_API_HASH",
        "TELEGRAM_FLOOD_SLEEP_THRESHOLD",
        "TELEGRAM_PROXY_URL",
        "TELEGRAM_PROXY_HOST",
        "TELEGRAM_PROXY_PORT",
        "TELEGRAM_PROXY_TYPE",
        "TELEGRAM_PROXY_USERNAME",
        "TELEGRAM_PROXY_PASSWORD",
        "TELEGRAM_PROXY_RDNS",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("TELEGRAM_API_ID", "12345")
    monkeypatch.setenv("TELEGRAM_API_HASH", "hash-value")


def test_proxy_url_parsing_and_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    base_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_PROXY_URL", "socks5://user%40name:p%40ss@127.0.0.1:1080")
    settings = Settings.from_env(load_dotenv_file=False)
    assert settings.proxy_type == "socks5"
    assert settings.proxy_host == "127.0.0.1"
    assert settings.proxy_port == 1080
    assert settings.proxy_username == "user@name"
    assert settings.proxy_password == "p@ss"
    assert settings.proxy_rdns is True
    assert "p@ss" in settings.secrets()
    assert "p@ss" not in redact("proxy password=p@ss") or "***" in redact("proxy password=p@ss")


def test_proxy_separate_fields_and_invalid(monkeypatch: pytest.MonkeyPatch) -> None:
    base_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_PROXY_HOST", "10.0.0.1")
    monkeypatch.setenv("TELEGRAM_PROXY_PORT", "1081")
    monkeypatch.setenv("TELEGRAM_PROXY_USERNAME", "u")
    monkeypatch.setenv("TELEGRAM_PROXY_PASSWORD", "p")
    monkeypatch.setenv("TELEGRAM_PROXY_RDNS", "false")
    settings = Settings.from_env(load_dotenv_file=False)
    assert (settings.proxy_type, settings.proxy_host, settings.proxy_port) == ("socks5", "10.0.0.1", 1081)
    assert settings.proxy_username == "u"
    assert settings.proxy_password == "p"
    assert settings.proxy_rdns is False

    base_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_PROXY_URL", "http://127.0.0.1:8080")
    with pytest.raises(ConfigError):
        Settings.from_env(load_dotenv_file=False)

    base_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_PROXY_HOST", "10.0.0.1")
    with pytest.raises(ConfigError):
        Settings.from_env(load_dotenv_file=False)

    base_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_PROXY_HOST", "10.0.0.1")
    monkeypatch.setenv("TELEGRAM_PROXY_PORT", "70000")
    with pytest.raises(ConfigError):
        Settings.from_env(load_dotenv_file=False)


def test_flood_threshold_parsing(monkeypatch: pytest.MonkeyPatch) -> None:
    base_env(monkeypatch)
    settings = Settings.from_env(load_dotenv_file=False)
    assert settings.flood_sleep_threshold == 60
    monkeypatch.setenv("TELEGRAM_FLOOD_SLEEP_THRESHOLD", "0")
    assert Settings.from_env(load_dotenv_file=False).flood_sleep_threshold == 0
    monkeypatch.setenv("TELEGRAM_FLOOD_SLEEP_THRESHOLD", "-1")
    with pytest.raises(ConfigError):
        Settings.from_env(load_dotenv_file=False)
    monkeypatch.setenv("TELEGRAM_FLOOD_SLEEP_THRESHOLD", "abc")
    with pytest.raises(ConfigError):
        Settings.from_env(load_dotenv_file=False)


def test_build_client_passes_proxy_and_flood_threshold(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    settings = Settings(
        api_id=12345,
        api_hash="hash-value",
        session_path=tmp_path / "session",
        proxy_host="127.0.0.1",
        proxy_port=1080,
        proxy_username="user",
        proxy_password="secret-pass",
        flood_sleep_threshold=15,
    )
    captured: dict = {}

    def fake_client(*args, **kwargs):
        captured["args"] = args
        captured["kwargs"] = kwargs
        return object()

    monkeypatch.setattr(client_module, "TelegramClient", fake_client)
    built = client_module.build_telegram_client(settings, tmp_path / "s.session")
    assert built is not None
    kwargs = captured["kwargs"]
    assert kwargs["flood_sleep_threshold"] == 15
    assert kwargs["proxy"] == {
        "proxy_type": "socks5",
        "addr": "127.0.0.1",
        "port": 1080,
        "rdns": True,
        "username": "user",
        "password": "secret-pass",
    }
    assert client_module.proxy_config(Settings(api_id=1, api_hash="h", session_path=tmp_path / "s")) is None


def test_flood_wait_errors_are_translated_with_seconds() -> None:
    wait = errors.FloodWaitError(request=None, capture=42)
    translated = translate_error(wait)
    assert translated.code == "FLOOD_WAIT"
    assert "42" in translated.message
    assert translated.hint

    premium = errors.FloodPremiumWaitError(request=None, capture=17)
    translated_premium = translate_error(premium)
    assert translated_premium.code == "FLOOD_WAIT"
    assert "17" in translated_premium.message
