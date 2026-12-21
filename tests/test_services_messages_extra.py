from datetime import timedelta
from types import SimpleNamespace

import pytest
from telethon import functions, types

from telegram_mcp.errors import MessageNotFoundError, ValidationError
from telegram_mcp.services.messages_extra import MessagesExtraService
from tests.fakes import (
    FakeMessage,
    MessageMediaDocument,
    make_channel,
    make_user,
    now_utc,
)


def setup_entities(client):
    user = make_user(user_id=1, username="ali")
    reader = make_user(user_id=2, username="sara", first_name="Sara")
    channel = make_channel(10, "News", username="news", broadcast=True)
    private_group = make_channel(11, "Private Talk", username=None, broadcast=False, megagroup=True)
    for entity, *aliases in (
        (user, "ali"),
        (reader, "sara"),
        (channel, "news"),
        (private_group, "private"),
    ):
        client.add_entity(entity, *aliases)
    return user, reader, channel, private_group


def last_request(client, cls):
    matches = [request for request in client.requests if isinstance(request, cls)]
    assert matches, f"no request of type {cls.__name__}"
    return matches[-1]


async def test_pinned_and_global_search(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = MessagesExtraService(fake_manager)
    fake_client.search_messages_result = [
        FakeMessage(5, text="pin5", pinned=True),
        FakeMessage(4, text="pin4", pinned=True),
        FakeMessage(3, text="pin3", pinned=True),
    ]

    page = await service.get_pinned_messages(chat="news", limit=2)
    assert [m["id"] for m in page["messages"]] == [5, 4]
    assert page["has_more"] is True
    assert page["next_offset_id"] == 4
    request = last_request(fake_client, functions.messages.SearchRequest)
    assert isinstance(request.filter, types.InputMessagesFilterPinned)
    assert request.limit == 3

    page2 = await service.get_pinned_messages(chat="news", limit=2, offset_id=4)
    assert [m["id"] for m in page2["messages"]] == [3]
    assert page2["has_more"] is False
    with pytest.raises(ValidationError):
        await service.get_pinned_messages(chat="news", limit=0)

    fake_client.global_messages_result = [FakeMessage(9, text="global hit")]
    fake_client.global_next_rate = 12345
    result = await service.search_global_messages(query="hit", limit=10)
    assert result["count"] == 1
    assert result["messages"][0]["text"] == "global hit"
    assert result["has_more"] is True
    assert result["next_offset_rate"] == 12345
    assert result["next_offset_id"] == 9
    request = last_request(fake_client, functions.messages.SearchGlobalRequest)
    assert request.q == "hit"
    assert isinstance(request.offset_peer, types.InputPeerEmpty)

    with pytest.raises(ValidationError):
        await service.search_global_messages(query="   ")
    with pytest.raises(ValidationError):
        await service.search_global_messages(
            query="x",
            min_date="2026-12-21T00:00:00Z",
            max_date="2026-12-20T00:00:00Z",
        )


async def test_read_participants_and_links(fake_client, fake_manager) -> None:
    user, reader, channel, private_group = setup_entities(fake_client)
    service = MessagesExtraService(fake_manager)
    fake_client.read_participants = [
        types.ReadParticipantDate(user_id=2, date=now_utc()),
        SimpleNamespace(user_id=1, date=now_utc() - timedelta(minutes=3)),
    ]
    result = await service.get_message_read_participants(chat="news", message_id=7, limit=1)
    assert result["count"] == 1
    assert result["total"] == 2
    assert result["has_more"] is True
    assert result["next_offset"] == 1
    assert result["readers"][0]["user_id"] == 2
    assert result["readers"][0]["user"]["id"] == 2
    request = last_request(fake_client, functions.messages.GetMessageReadParticipantsRequest)
    assert request.msg_id == 7

    public = await service.get_message_link(chat="news", message_id=7)
    assert public["link"] == "https://t.me/news/7"
    assert public["kind"] == "public_link"

    private = await service.get_message_link(chat="private", message_id=8)
    assert private["link"] == "https://t.me/c/11/8"
    assert private["kind"] == "private_link"

    user_link = await service.get_message_link(chat="ali", message_id=9)
    assert user_link["link"] == "tg://openmessage?user_id=1&message_id=9"
    assert user_link["kind"] == "deep_link"


async def test_copy_message_and_bulk_forward(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = MessagesExtraService(fake_manager)
    fake_client.messages_by_chat["news"] = [
        FakeMessage(3, text="hello copy", sender=make_user(user_id=1)),
        FakeMessage(
            4,
            text="",
            sender=make_user(user_id=1),
            media=MessageMediaDocument(
                SimpleNamespace(
                    id=1,
                    access_hash=2,
                    file_reference=b"",
                    mime_type="image/jpeg",
                    size=3,
                    dc_id=2,
                    date=None,
                    attributes=[],
                )
            ),
        ),
    ]

    copied = await service.copy_message(from_chat="news", message_id=3, to_chat="private")
    assert copied["copied"] is True
    assert copied["has_media"] is False
    call = [c for c in fake_client.calls if c[0] == "send_message"][-1]
    assert call[1] == ("private", "hello copy")
    assert copied["message"]["text"] == "hello copy"

    media_copy = await service.copy_message(
        from_chat="news", message_id=4, to_chat="private", caption="new caption"
    )
    assert media_copy["has_media"] is True
    send_file = [c for c in fake_client.calls if c[0] == "send_file"][-1]
    assert send_file[1][0] == "private"
    assert send_file[2]["caption"] == "new caption"

    with pytest.raises(MessageNotFoundError):
        await service.copy_message(from_chat="news", message_id=99, to_chat="private")

    bulk = await service.forward_messages_bulk(
        to_chat="private",
        items=[
            {"from_chat": "news", "message_ids": [3, 4]},
            {"from_chat": "ali", "message_ids": [5]},
        ],
    )
    assert bulk["count"] == 3
    assert len(bulk["groups"]) == 2
    assert bulk["groups"][0]["message_ids"] == [3, 4]
    forwards = [c for c in fake_client.calls if c[0] == "forward_messages"]
    assert forwards[-2][2]["from_peer"] == "news"
    assert forwards[-1][2]["from_peer"] == "ali"

    with pytest.raises(ValidationError):
        await service.forward_messages_bulk(to_chat="private", items=[])
    with pytest.raises(ValidationError):
        await service.forward_messages_bulk(
            to_chat="private", items=[{"from_chat": "news", "message_ids": [0]}]
        )


async def test_drafts_management(fake_client, fake_manager) -> None:
    user, _, channel, _ = setup_entities(fake_client)
    service = MessagesExtraService(fake_manager)
    fake_client.drafts = [
        SimpleNamespace(entity=channel, text="draft one", date=now_utc(), reply_to_msg_id=4, link_preview=True),
        SimpleNamespace(entity=user, text="draft two", date=now_utc(), reply_to_msg_id=None, link_preview=False),
    ]
    page = await service.list_drafts(limit=1)
    assert page["count"] == 1
    assert page["total"] == 2
    assert page["has_more"] is True
    assert page["next_offset"] == 1
    assert page["drafts"][0]["text"] == "draft one"
    assert page["drafts"][0]["reply_to_message_id"] == 4

    saved = await service.save_draft(chat="news", text=" new draft ", reply_to=4, link_preview=False)
    assert saved["saved"] is True
    assert saved["text"] == "new draft"
    request = last_request(fake_client, functions.messages.SaveDraftRequest)
    assert request.message == "new draft"
    assert request.no_webpage is True
    assert request.reply_to.reply_to_msg_id == 4
    assert request.peer.channel_id == 10

    cleared = await service.clear_draft(chat="news")
    assert cleared["cleared"] is True
    request = last_request(fake_client, functions.messages.SaveDraftRequest)
    assert request.message == ""

    result = await service.clear_all_drafts()
    assert result["cleared_all"] is True
    assert isinstance(last_request(fake_client, functions.messages.ClearAllDraftsRequest), object)

    with pytest.raises(ValidationError):
        await service.save_draft(chat="news", text="x" * 4097)


async def test_scheduled_messages(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = MessagesExtraService(fake_manager)
    fake_client.scheduled_messages = [
        FakeMessage(20, text="later 2", date=now_utc() + timedelta(hours=2)),
        FakeMessage(19, text="later 1", date=now_utc() + timedelta(hours=1)),
    ]
    page = await service.list_scheduled_messages(chat="news", limit=1)
    assert page["count"] == 1
    assert page["total"] == 2
    assert page["has_more"] is True
    assert page["next_offset"] == 1
    assert page["messages"][0]["id"] == 20
    request = last_request(fake_client, functions.messages.GetScheduledHistoryRequest)
    assert request.peer.channel_id == 10

    deleted = await service.delete_scheduled_messages(chat="news", message_ids=[20, 19])
    assert deleted["deleted"] is True
    request = last_request(fake_client, functions.messages.DeleteScheduledMessagesRequest)
    assert request.id == [20, 19]

    sent = await service.send_scheduled_now(chat="news", message_ids=20)
    assert sent["sent_now"] is True
    request = last_request(fake_client, functions.messages.SendScheduledMessagesRequest)
    assert request.id == [20]


async def test_click_callback_button(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = MessagesExtraService(fake_manager)
    fake_client.callback_answer = SimpleNamespace(message="Done!", url=None, alert=True)
    markup = types.ReplyInlineMarkup(
        rows=[
            types.KeyboardInlineButtonRow(
                buttons=[
                    types.KeyboardInlineButton(
                        text="Yes", type=types.InlineButtonTypeCallback(data=b"yes")
                    ),
                    types.KeyboardInlineButton(
                        text="Site", type=types.InlineButtonTypeUrl(url="https://example.com")
                    ),
                ]
            )
        ]
    )
    fake_client.messages_by_chat["news"] = [FakeMessage(12, reply_markup=markup)]

    result = await service.click_callback_button(chat="news", message_id=12, row=0, column=0)
    assert result["answer"] == "Done!"
    assert result["alert"] is True
    assert result["callback_data"] == "yes"
    request = last_request(fake_client, functions.messages.GetBotCallbackAnswerRequest)
    assert request.data == b"yes"
    assert request.msg_id == 12

    direct = await service.click_callback_button(chat="news", message_id=12, data="go")
    assert direct["callback_data"] == "go"

    with pytest.raises(ValidationError):
        await service.click_callback_button(chat="news", message_id=12, row=0, column=1)
    with pytest.raises(ValidationError):
        await service.click_callback_button(chat="news", message_id=12, row=2, column=0)
    with pytest.raises(ValidationError):
        await service.click_callback_button(chat="news", message_id=12, data="x" * 65)
    with pytest.raises(MessageNotFoundError):
        await service.click_callback_button(chat="news", message_id=404, row=0, column=0)
