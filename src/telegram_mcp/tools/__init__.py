"""MCP tool registration."""

from typing import Any

from mcp.server import MCPServer

from .account import register_account_tools
from .account_extra import register_account_extra_tools
from .chats import register_chat_tools
from .contacts import register_contact_tools
from .extras import register_extra_tools
from .folders import register_folder_tools
from .groups import register_group_tools
from .media_extra import register_media_extra_tools
from .messages import register_message_tools
from .messages_extra import register_message_extra_tools
from .stories import register_story_tools
from .topics import register_topic_tools

REGISTRARS = (
    register_account_tools,
    register_account_extra_tools,
    register_chat_tools,
    register_contact_tools,
    register_folder_tools,
    register_message_tools,
    register_message_extra_tools,
    register_media_extra_tools,
    register_story_tools,
    register_topic_tools,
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
