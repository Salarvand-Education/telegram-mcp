from pathlib import Path
from types import SimpleNamespace

import pytest
from telethon import functions, types

from telegram_mcp.errors import ValidationError
from telegram_mcp.services.messages_extra import MessagesExtraService
from telegram_mcp.services.users import UsersService
from tests.fakes import FakeDialog, FakeMessage, make_channel, make_user, now_utc


class MessageMediaWebPage:
    def __init__(self, webpage):
        self.webpage = webpage


def setup_entities(client):
    user = make_user(user_id=1, username="ali")
    channel = make_channel(10, "News", username="news", broadcast=True)
    group = make_channel(11, "Talk", username="talk", broadcast=False, megagroup=True)
    for entity, alias in ((user, "ali"), (channel, "news"), (group, "talk")):
        client.add_entity(entity, alias)
    return user, channel, group


def last_request(client, cls):
    matches = [request for request in client.requests if isinstance(request, cls)]
    assert matches, f"no request of type {cls.__name__}"
    return matches[-1]


async def test_search_public_combines_chats_and_users(fake_client, fake_manager) -> None:
    user, channel, group = setup_entities(fake_client)
    fake_client.search_users_result = [user]
    fake_client.search_public_chats = [channel, group]
    service = UsersService(fake_manager)

    result = await service.search_public(query="news", limit=2)
    assert result["total"] == 3
    assert result["chats_count"] == 2
    assert result["users_count"] == 1
    assert result["count"] == 2
    assert result["has_more"] is True
    assert result["next_offset"] == 2
    request = last_request(fake_client, functions.contacts.SearchRequest)
    assert request.q == "news"
    assert request.limit == 3

    page2 = await service.search_public(query="news", limit=2, offset=2)
    assert page2["count"] == 1
    assert page2["has_more"] is False
    assert page2["results"][0]["kind"] == "user"

    with pytest.raises(ValidationError):
        await service.search_public(query=" ")


async def test_search_chat_messages_with_filters(fake_client, fake_manager) -> None:
    _, channel, _ = setup_entities(fake_client)
    fake_client.search_messages_result = [
        FakeMessage(5, text="video 5", chat_id=channel.id),
        FakeMessage(4, text="video 4", chat_id=channel.id),
        FakeMessage(3, text="video 3", chat_id=channel.id),
    ]
    service = MessagesExtraService(fake_manager)

    page = await service.search_chat_messages(
        chat="news",
        query="video",
        media_type="video",
        min_date="2026-12-01T00:00:00Z",
        max_date="2026-12-31T00:00:00Z",
        from_user="ali",
        limit=2,
    )
    assert [item["id"] for item in page["messages"]] == [5, 4]
    assert page["has_more"] is True
    assert page["next_offset_id"] == 4
    assert page["media_type"] == "video"
    request = last_request(fake_client, functions.messages.SearchRequest)
    assert request.q == "video"
    assert isinstance(request.filter, types.InputMessagesFilterVideo)
    assert request.min_date is not None and request.max_date is not None
    assert request.from_id is not None
    assert request.limit == 3

    page2 = await service.search_chat_messages(
        chat="news", media_type="video", limit=2, offset_id=4
    )
    assert [item["id"] for item in page2["messages"]] == [3]
    assert page2["has_more"] is False

    with pytest.raises(ValidationError):
        await service.search_chat_messages(chat="news", media_type="unknown")
    with pytest.raises(ValidationError):
        await service.search_chat_messages(
            chat="news",
            min_date="2026-12-21T00:00:00Z",
            max_date="2026-12-20T00:00:00Z",
        )


async def test_global_search_filters_and_only_my_chats(fake_client, fake_manager) -> None:
    user, channel, group = setup_entities(fake_client)
    fake_client.dialogs = [FakeDialog(channel), FakeDialog(group)]
    owned = FakeMessage(9, text="owned hit", chat_id=channel.id)
    owned.peer_id = types.PeerChannel(channel_id=channel.id)
    foreign = FakeMessage(8, text="foreign hit", chat_id=999)
    foreign.peer_id = types.PeerChannel(channel_id=999)
    fake_client.global_messages_result = [owned, foreign]
    service = MessagesExtraService(fake_manager)

    result = await service.search_global_messages(
        query="hit",
        limit=10,
        media_type="link",
        only_my_chats=True,
    )
    assert result["count"] == 1
    assert result["messages"][0]["text"] == "owned hit"
    assert result["media_type"] == "link"
    assert result["only_my_chats"] is True
    request = last_request(fake_client, functions.messages.SearchGlobalRequest)
    assert isinstance(request.filter, types.InputMessagesFilterUrl)

    all_results = await service.search_global_messages(query="hit", limit=10)
    assert all_results["count"] == 2

    with pytest.raises(ValidationError):
        await service.search_global_messages(query="hit", media_type="bad")


async def test_link_preview_translate_and_export(fake_client, fake_manager, tmp_path: Path) -> None:
    user, channel, _ = setup_entities(fake_client)
    service = MessagesExtraService(fake_manager)
    webpage = MessageMediaWebPage(
        SimpleNamespace(
            url="https://example.com/page",
            display_url="example.com/page",
            title="Example",
            description="A page",
            site_name="Example",
        )
    )
    fake_client.messages_by_chat["news"] = [
        FakeMessage(7, text="https://example.com/page", media=webpage, sender=user),
        FakeMessage(6, text="plain"),
    ]
    preview = await service.get_link_preview(chat="news", message_id=7)
    assert preview["has_preview"] is True
    assert preview["preview"]["url"] == "https://example.com/page"
    plain = await service.get_link_preview(chat="news", message_id=6)
    assert plain["has_preview"] is False
    assert plain["preview"] is None

    fake_client.translate_text = "سلام"
    translated = await service.translate_message(chat="news", message_id=7, to_lang="fa")
    assert translated["translated_text"] == "سلام"
    request = last_request(fake_client, functions.messages.TranslateTextRequest)
    assert request.to_lang == "fa"
    assert request.id == [7]
    with pytest.raises(ValidationError):
        await service.translate_message(chat="news", message_id=7, to_lang=" ")

    history = [FakeMessage(i, text=f"msg {i}", sender=user) for i in range(12, 5, -1)]
    fake_client.messages_by_chat["history"] = history
    fake_client.add_entity(channel, "history")
    exported = await service.export_chat_history(chat="history", limit=4, filename="chat.json")
    assert exported["exported"] is True
    assert exported["count"] == 4
    assert exported["filename"] == "chat.json"
    path = Path(exported["path"])
    assert path.exists()
    assert path.parent == (tmp_path / "downloads" / "exports").resolve()
    text = path.read_text(encoding="utf-8")
    assert "msg 12" in text and "msg 9" in text and "msg 8" not in text

    with pytest.raises(ValidationError):
        await service.export_chat_history(chat="history", limit=0)
    with pytest.raises(ValidationError):
        await service.export_chat_history(chat="history", filename="../evil.json")
