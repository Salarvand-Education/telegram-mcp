import json
import re

import pytest
from mcp import Client

from telegram_mcp.cli import build_parser
from telegram_mcp.errors import AuthCodeRequiredError
from telegram_mcp.server import build_server
from tests.fakes import FakeClient, FakeManager, FakeMessage

PERSIAN_RE = re.compile(r"[\u0600-\u06FF]")

EXPECTED_TOOLS = {
    "add_contact",
    "add_members",
    "approve_all_join_requests",
    "approve_join_request",
    "archive_chat",
    "ban_member",
    "block_contact",
    "bookmark_messages",
    "clear_all_drafts",
    "clear_draft",
    "click_callback_button",
    "click_message_button",
    "copy_message",
    "create_channel",
    "create_forum_topic",
    "create_group",
    "create_invite_link",
    "create_poll",
    "delete_contact",
    "delete_invite_link",
    "delete_messages",
    "delete_profile_photo",
    "delete_scheduled_messages",
    "demote_member",
    "download_media",
    "download_profile_photo",
    "download_story",
    "edit_forum_topic",
    "edit_message",
    "export_chat_history",
    "forward_messages",
    "forward_messages_bulk",
    "get_2fa_status",
    "get_account_info",
    "get_admin_log",
    "get_bot_commands",
    "get_channel_feed",
    "get_chat_info",
    "get_chat_notifications",
    "get_folder_chats",
    "get_folder_messages",
    "get_group_call_info",
    "get_link_preview",
    "get_me",
    "get_message",
    "get_message_buttons",
    "get_message_link",
    "get_message_read_participants",
    "get_outbox_read_date",
    "get_pinned_messages",
    "get_reaction_users",
    "get_reactions",
    "get_saved_messages",
    "get_supergroup_info",
    "get_user_info",
    "get_user_stories",
    "hide_stories",
    "inline_query_bot",
    "join_chat",
    "join_group_call",
    "leave_chat",
    "leave_group_call",
    "list_active_sessions",
    "list_available_reactions",
    "list_banned_members",
    "list_blocked_contacts",
    "list_chat_photos",
    "list_chats",
    "list_contacts",
    "list_deleted_accounts",
    "list_drafts",
    "list_emojis",
    "list_folders",
    "list_forum_topics",
    "list_group_call_participants",
    "list_invite_links",
    "list_members",
    "list_messages",
    "list_nearby_users",
    "list_profile_photos",
    "list_saved_gifs",
    "list_scheduled_messages",
    "list_sticker_sets",
    "list_stickers",
    "list_stories",
    "logout_other_sessions",
    "logout_session",
    "mark_channel_read",
    "mark_chat_unread",
    "mark_read",
    "mark_stories_read",
    "pin_chat",
    "pin_message",
    "play_game",
    "post_story",
    "promote_member",
    "react_to_message",
    "reject_join_request",
    "remove_member",
    "remove_reaction",
    "reply_to_message",
    "revoke_invite_link",
    "save_draft",
    "search_chat_messages",
    "search_chats",
    "search_global_messages",
    "search_members",
    "search_public",
    "search_users",
    "send_album",
    "send_audio",
    "send_buttons",
    "send_contact",
    "send_dice",
    "send_emojis",
    "send_file",
    "send_gif",
    "send_gif_file",
    "send_live_location",
    "send_location",
    "send_message",
    "send_photo",
    "send_scheduled_now",
    "send_spoiler_media",
    "send_sticker",
    "send_to_saved",
    "send_topic_message",
    "send_typing",
    "send_video",
    "send_voice",
    "set_chat_mute",
    "set_chat_photo",
    "set_online",
    "set_profile_photo",
    "stop_live_location",
    "telegram_login",
    "telegram_logout",
    "telegram_status",
    "translate_message",
    "unarchive_chat",
    "unban_member",
    "unblock_contact",
    "update_profile",
    "vote_poll",
}


@pytest.fixture
def server_and_tools(fake_manager):
    server, tools = build_server(fake_manager)
    return server, tools


def parse(text: str) -> dict:
    data = json.loads(text)
    assert set(data) == {"ok", "data"} if data["ok"] else {"ok", "error"}
    return data


async def test_all_tools_registered_with_persian_descriptions(server_and_tools) -> None:
    server, tools = server_and_tools
    assert set(tools) == EXPECTED_TOOLS
    assert len(tools) == 144

    listed = await server.list_tools()
    assert len(listed) == 144
    names = {tool.name for tool in listed}
    assert names == EXPECTED_TOOLS

    for tool in listed:
        assert tool.description and PERSIAN_RE.search(tool.description), tool.name
        assert tool.input_schema["type"] == "object"
        for param_name, schema in tool.input_schema.get("properties", {}).items():
            assert schema.get("description"), f"{tool.name}.{param_name} has no description"
            assert PERSIAN_RE.search(schema["description"]), f"{tool.name}.{param_name} description is not Persian"


async def test_schema_has_expected_constraints(server_and_tools) -> None:
    server, _ = server_and_tools
    listed = {tool.name: tool for tool in await server.list_tools()}

    send = listed["send_message"].input_schema
    assert send["required"] == ["chat", "text"]
    assert send["properties"]["text"]["maxLength"] == 4096
    assert "schedule_date" in send["properties"]
    assert "reply_to" in send["properties"]

    chats = listed["list_chats"].input_schema
    assert chats["properties"]["chat_type"]["enum"] == ["all", "private", "group", "supergroup", "channel"]
    assert chats["properties"]["archived"]["anyOf"][0]["type"] == "boolean"

    poll = listed["create_poll"].input_schema
    assert poll["properties"]["options"]["minItems"] == 2
    assert poll["properties"]["options"]["maxItems"] == 10
    assert set(poll["required"]) == {"chat", "question", "options"}

    sticker = listed["send_sticker"].input_schema
    assert set(sticker["required"]) == {"chat", "sticker_id", "access_hash"}

    typing = listed["send_typing"].input_schema
    assert "upload_photo" in typing["properties"]["action"]["enum"]


async def test_direct_tool_success_envelopes(server_and_tools, fake_manager) -> None:
    _, tools = server_and_tools

    status = parse(await tools["telegram_status"]())
    assert status["ok"] is True
    assert status["data"]["authorized"] is True

    me = parse(await tools["get_me"]())
    assert me["ok"] is True
    assert me["data"]["user"]["id"] == 999

    sent = parse(await tools["send_message"](chat="somechat", text="سلام"))
    assert sent["ok"] is True
    assert sent["data"]["message"]["text"] == "سلام"
    call = [c for c in fake_manager.client.calls if c[0] == "send_message"][-1]
    assert call[1] == ("somechat", "سلام")

    login = parse(await tools["telegram_login"](phone="+989120000000", code="12345"))
    assert login["ok"] is True
    login_call = [c for c in fake_manager.client.calls if c[0] == "manager.login"][-1]
    assert login_call[2] == {"phone": "+989120000000", "code": "12345", "password": None}

    logout = parse(await tools["telegram_logout"]())
    assert logout["ok"] is True
    assert logout["data"]["logged_out"] is True


async def test_tool_validation_errors_are_persian(server_and_tools, fake_manager) -> None:
    _, tools = server_and_tools

    result = parse(await tools["send_message"](chat="c", text="hello", parse_mode="xml"))
    assert result["ok"] is False
    assert result["error"]["code"] == "VALIDATION_ERROR"
    assert PERSIAN_RE.search(result["error"]["message"])

    result = parse(await tools["create_poll"](chat="c", question="Q?", options=["only one"]))
    assert result["ok"] is False
    assert result["error"]["code"] == "VALIDATION_ERROR"
    assert "2 تا 10" in result["error"]["message"]

    fake_manager.client.messages_by_chat["c"] = [FakeMessage(1, media=object())]
    result = parse(await tools["download_media"](chat="c", message_id=1, filename="../evil"))
    assert result["ok"] is False
    assert result["error"]["code"] == "VALIDATION_ERROR"


async def test_login_required_error_envelope(server_and_tools, fake_manager, settings) -> None:
    _, tools = server_and_tools
    fake_manager.login_error = AuthCodeRequiredError(settings.code_file)
    result = parse(await tools["telegram_login"](phone="+989120000000"))
    assert result["ok"] is False
    assert result["error"]["code"] == "AUTH_CODE_REQUIRED"
    assert "کد تایید" in result["error"]["message"]
    assert str(settings.code_file) in result["error"]["message"]
    assert result["error"]["hint"]

    fake_manager.login_error = None
    result = parse(await tools["telegram_login"](phone="+989120000000"))
    assert result["ok"] is True


async def test_unexpected_error_hides_details(server_and_tools, fake_manager) -> None:
    _, tools = server_and_tools
    fake_manager.client.raise_on_send = RuntimeError("secret-token-should-not-leak")
    result = parse(await tools["send_message"](chat="c", text="hello"))
    assert result["ok"] is False
    assert result["error"]["code"] == "INTERNAL_ERROR"
    assert "secret-token-should-not-leak" not in json.dumps(result, ensure_ascii=False)
    assert PERSIAN_RE.search(result["error"]["message"])


async def test_mcp_protocol_call_tool_in_memory() -> None:
    client = FakeClient()
    manager = FakeManager(client)
    server, _ = build_server(manager)

    async with Client(server) as mcp_client:
        listed = await mcp_client.list_tools()
        assert len(listed.tools) == 144

        result = await mcp_client.call_tool("telegram_status", {})
        assert result.is_error is False
        assert result.structured_content is None
        payload = json.loads(result.content[0].text)
        assert payload == {"ok": True, "data": manager.status_result}

        result = await mcp_client.call_tool("get_me", {})
        payload = json.loads(result.content[0].text)
        assert payload["ok"] is True
        assert payload["data"]["user"]["id"] == 999

        result = await mcp_client.call_tool(
            "send_message", {"chat": "c", "text": "hello", "parse_mode": "bad"}
        )
        payload = json.loads(result.content[0].text)
        assert payload["ok"] is False
        assert payload["error"]["code"] == "VALIDATION_ERROR"
        assert PERSIAN_RE.search(payload["error"]["message"])

        result = await mcp_client.call_tool("get_message", {"chat": "c", "message_id": 5})
        payload = json.loads(result.content[0].text)
        assert payload["ok"] is False
        assert payload["error"]["code"] == "MESSAGE_NOT_FOUND"


def test_cli_parser_basics(capsys) -> None:
    parser = build_parser()
    args = parser.parse_args([])
    assert args.command is None

    args = parser.parse_args(["login", "--phone", "+989120000000"])
    assert args.command == "login"
    assert args.phone == "+989120000000"

    args = parser.parse_args(["serve", "--transport", "streamable-http", "--port", "9000"])
    assert args.command == "serve"
    assert args.transport == "streamable-http"
    assert args.port == 9000
