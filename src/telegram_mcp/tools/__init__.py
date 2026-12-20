"""MCP tool registration."""

from typing import Any

from mcp.server import MCPServer

from .account import register_account_tools
from .chats import register_chat_tools
from .extras import register_extra_tools
from .groups import register_group_tools
from .messages import register_message_tools

REGISTRARS = (
    register_account_tools,
    register_chat_tools,
    register_message_tools,
    register_group_tools,
    register_extra_tools,
)


def register_all_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    """Register every tool and return a name -> callable mapping."""

    tools: dict[str, Any] = {}
    for register in REGISTRARS:
        registered = register(server, manager)
        overlap = set(tools) & set(registered)
        if overlap:
            raise RuntimeError(f"Duplicate tool names: {sorted(overlap)}")
        tools.update(registered)
    return tools
