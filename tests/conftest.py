from __future__ import annotations

from pathlib import Path

import pytest

from telegram_mcp.config import Settings
from tests.fakes import FakeClient, FakeManager


@pytest.fixture
def fake_client() -> FakeClient:
    return FakeClient()


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        api_id=12345,
        api_hash="test-api-hash-secret",
        session_path=tmp_path / "telegram_session",
        phone="+989120000000",
        code_file=tmp_path / "code.txt",
        password_file=tmp_path / "password.txt",
        password=None,
        download_dir=tmp_path / "downloads",
        log_level="INFO",
    )


@pytest.fixture
def fake_manager(fake_client: FakeClient, settings: Settings) -> FakeManager:
    return FakeManager(fake_client, settings=settings)
