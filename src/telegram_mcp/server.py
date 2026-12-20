"""MCP server construction and transport runner."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from mcp.server import MCPServer

from . import __version__
from .client import TelegramClientManager
from .config import Settings
from .logging_utils import setup_logging
from .tools import register_all_tools

logger = logging.getLogger(__name__)

SERVER_NAME = "telegram-mcp"

INSTRUCTIONS = (
    "این سرور به حساب شخصی تلگرام کاربر وصل می‌شود. ابتدا telegram_status را صدا بزنید؛ "
    "اگر authorized=false بود، telegram_login را اجرا کنید. برای پیدا کردن chat_id از "
    "list_chats یا search_chats استفاده کنید. همه ابزارها JSON با فیلد ok برمی‌گردانند؛ "
    "در خطا ok=false و error.message فارسی است. ارسال پیام، حذف، خروج از گروه و "
    "خارج شدن از حساب اقدام‌های واقعی روی حساب کاربر هستند؛ قبل از کارهای پرخطر مطمئن شوید."
)


def build_server(manager: Any) -> tuple[MCPServer, dict[str, Any]]:
    """Create the MCP server and register every tool.

    Returns both the server and the name -> callable mapping, which is handy
    for tests and for in-process use.
    """

    server = MCPServer(
        name=SERVER_NAME,
        title="Telegram MCP",
        version=__version__,
        instructions=INSTRUCTIONS,
    )
    tools = register_all_tools(server, manager)
    return server, tools


def create_server(manager: Any = None) -> MCPServer:
    """Build the server from environment settings when no manager is given."""

    if manager is None:
        settings = Settings.from_env()
        setup_logging(settings.log_level, settings.secrets())
        manager = TelegramClientManager(settings)
    server, _ = build_server(manager)
    return server


def run_server(
    manager: TelegramClientManager,
    *,
    transport: str = "stdio",
    host: str | None = None,
    port: int | None = None,
    path: str | None = None,
) -> None:
    """Run the MCP server over stdio or streamable HTTP."""

    server, _ = build_server(manager)
    settings = manager.settings
    try:
        if transport == "streamable-http":
            logger.info(
                "Starting MCP server on http://%s:%s%s",
                host or settings.http_host,
                port or settings.http_port,
                path or settings.http_path,
            )
            server.run(
                transport="streamable-http",
                host=host or settings.http_host,
                port=port or settings.http_port,
                streamable_http_path=path or settings.http_path,
            )
        else:
            logger.info("Starting MCP server on stdio")
            server.run(transport="stdio")
    finally:
        try:
            asyncio.run(manager.close())
        except RuntimeError:  # pragma: no cover - an event loop may still be active
            logger.debug("Could not close Telegram client from a new event loop")
        except Exception as exc:  # pragma: no cover - shutdown best effort
            logger.warning("Shutdown cleanup failed: %s", type(exc).__name__)
