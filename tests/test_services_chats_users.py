import pytest
from telethon import functions, types

from telegram_mcp.errors import ChatNotFoundError, ValidationError
from telegram_mcp.services.chats import ChatsService
from telegram_mcp.services.users import UsersService
from tests.fakes import (
    FakeDialog,
    FakeMessage,
    make_channel,
    make_chat,
    make_user,
)


def build_dialogs(client):
    user1 = make_user(user_id=1, first_name="Ali", username="ali")
    user2 = make_user(user_id=2, first_name="Sara", username="sara")
    group = make_chat(chat_id=5, title="Family")
    channel = make_channel(10, "News", username="news")
    archived_channel = make_channel(11, "Old News", username="old", broadcast=True)
    for entity, *aliases in (
        (user1, "ali"),
        (user2, "sara"),
        (group, "family"),
        (channel, "news"),
        (archived_channel, "old"),
    ):
        client.add_entity(entity, *aliases)

    dialogs = [
        FakeDialog(user1, last_message=FakeMessage(100, text="hi", sender=user1), unread_count=2),
        FakeDialog(
            group,
            last_message=FakeMessage(90, text="dinner?", sender=user2),
            pinned=True,
            archived=True,
        ),
        FakeDialog(channel, last_message=FakeMessage(80, text="post", sender=channel)),
        FakeDialog(user2, last_message=FakeMessage(70, text="hello", sender=user2), archived=True),
        FakeDialog(archived_channel, last_message=FakeMessage(60, text="old post", sender=archived_channel), archived=True),
    ]
    client.dialogs = dialogs
    return user1, user2, group, channel, archived_channel


async def test_list_chats_pagination_and_filters(fake_client, fake_manager) -> None:
    build_dialogs(fake_client)
    service = ChatsService(fake_manager)

    page1 = await service.list_chats(limit=2)
    assert [c["id"] for c in page1["chats"]] == [1, 5]
    assert page1["has_more"] is True
    assert page1["next_offset_id"] == 90

    page2 = await service.list_chats(limit=2, offset_id=90)
    assert [c["id"] for c in page2["chats"]] == [10, 2]

    channels = await service.list_chats(chat_type="channel")
    assert [c["id"] for c in channels["chats"]] == [10, 11]
    assert all(c["type"] == "channel" for c in channels["chats"])

    private = await service.list_chats(chat_type="private")
    assert [c["id"] for c in private["chats"]] == [1, 2]

    archived = await service.list_chats(archived=True)
    assert [c["id"] for c in archived["chats"]] == [5, 2, 11]
    not_archived = await service.list_chats(archived=False)
    assert [c["id"] for c in not_archived["chats"]] == [1, 10]

    pinned = await service.list_chats(pinned_only=True)
    assert [c["id"] for c in pinned["chats"]] == [5]
    unread = await service.list_chats(unread_only=True)
    assert [c["id"] for c in unread["chats"]] == [1]

    dialog_calls = [c for c in fake_client.calls if c[0] == "iter_dialogs"]
    assert any(call[2].get("archived") is True for call in dialog_calls)
    assert any(call[2].get("archived") is False for call in dialog_calls)


async def test_list_chats_folder_and_validation(fake_client, fake_manager) -> None:
    build_dialogs(fake_client)
    service = ChatsService(fake_manager)
    archived = await service.list_chats(folder_id=1)
    assert {c["id"] for c in archived["chats"]} == {5, 2, 11}
    call = [c for c in fake_client.calls if c[0] == "iter_dialogs"][-1]
    assert call[2]["folder"] == 1
    assert "archived" not in call[2]

    with pytest.raises(ValidationError):
        await service.list_chats(chat_type="unknown")
    with pytest.raises(ValidationError):
        await service.list_chats(limit=0)
    with pytest.raises(ValidationError):
        await service.list_chats(offset_id=-1)
    with pytest.raises(ValidationError):
        await service.list_chats(folder_id=-1)


async def test_search_chats_by_name_and_username(fake_client, fake_manager) -> None:
    build_dialogs(fake_client)
    service = ChatsService(fake_manager)

    assert [c["id"] for c in (await service.search_chats(query="NEWS"))["chats"]] == [10, 11]
    assert [c["id"] for c in (await service.search_chats(query="sara"))["chats"]] == [2]
    assert [c["id"] for c in (await service.search_chats(query="family"))["chats"]] == [5]
    assert (await service.search_chats(query="does-not-exist"))["count"] == 0
    with pytest.raises(ValidationError):
        await service.search_chats(query="  ")


async def test_get_chat_info_for_channel_user_and_group(fake_client, fake_manager) -> None:
    user1, user2, group, channel, _ = build_dialogs(fake_client)
    service = ChatsService(fake_manager)

    info = await service.get_chat_info(chat="@news")
    assert info["chat"]["type"] == "channel"
    assert info["chat"]["about"] == "Channel about"
    assert info["chat"]["participants_count"] == 123
    assert isinstance(fake_client.requests[-1], functions.channels.GetFullChannelRequest)

    group_info = await service.get_chat_info(chat="family")
    assert group_info["chat"]["type"] == "group"
    assert group_info["chat"]["about"] == "Group about"
    assert isinstance(fake_client.requests[-1], functions.messages.GetFullChatRequest)

    user_info = await service.get_chat_info(chat="ali")
    assert user_info["chat"]["type"] == "private"
    assert user_info["chat"]["about"] == "Bio text"
    assert isinstance(fake_client.requests[-1], functions.users.GetFullUserRequest)

    with pytest.raises(ChatNotFoundError):
        await service.get_chat_info(chat="@missing")


async def test_archive_pin_and_mark_unread(fake_client, fake_manager) -> None:
    build_dialogs(fake_client)
    service = ChatsService(fake_manager)

    result = await service.archive_chat(chat="family", archived=True)
    assert result == {"chat_id": 5, "archived": True}
    assert [c for c in fake_client.calls if c[0] == "edit_folder"][-1][1][1] == 1

    result = await service.archive_chat(chat="family", archived=False)
    assert result["archived"] is False
    assert [c for c in fake_client.calls if c[0] == "edit_folder"][-1][1][1] == 0

    await service.pin_chat(chat="family", pinned=True)
    request = fake_client.requests[-1]
    assert isinstance(request, functions.messages.ToggleDialogPinRequest)
    assert request.pinned is True
    assert isinstance(request.peer, types.InputDialogPeer)

    await service.mark_chat_unread(chat="family", unread=True)
    request = fake_client.requests[-1]
    assert isinstance(request, functions.messages.MarkDialogUnreadRequest)
    assert request.unread is True


async def test_search_users_and_get_user_info(fake_client, fake_manager) -> None:
    user1, user2, _, _, _ = build_dialogs(fake_client)
    fake_client.search_users_result = [user1, user2]
    service = UsersService(fake_manager)

    result = await service.search_users(query="ali", limit=5)
    assert result["count"] == 2
    assert result["users"][0]["name"] == "Ali Rezaei"
    request = fake_client.requests[-1]
    assert isinstance(request, functions.contacts.SearchRequest)
    assert request.q == "ali"
    assert request.limit == 5

    info = await service.get_user_info(user="ali")
    assert info["user"]["about"] == "Bio text"
    assert info["user"]["common_chats_count"] == 4
    assert info["user"]["id"] == 1

    with pytest.raises(ValidationError):
        await service.search_users(query=" ")
    with pytest.raises(ChatNotFoundError):
        await service.get_user_info(user="@missing")
    with pytest.raises(ValidationError) as error:
        await service.get_user_info(user="news")
    assert "کاربر" in error.value.message


async def test_get_me(fake_manager, fake_client) -> None:
    service = UsersService(fake_manager)
    result = await service.get_me()
    assert result["user"]["id"] == fake_client.me.id
    assert result["user"]["is_self"] is True
