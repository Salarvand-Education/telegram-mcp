from datetime import datetime, timedelta, timezone

import pytest
from telethon import functions, types

from telegram_mcp.errors import MessageNotFoundError, ValidationError
from telegram_mcp.services.messages import MessagesService, build_inline_buttons
from telegram_mcp.services.common import parse_iso_datetime, parse_schedule
from tests.fakes import FakeMessage, make_user, now_utc

BASE = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


def seed_messages(client, chat: str = "testchat") -> list[FakeMessage]:
    sender = make_user(user_id=10, username="ali")
    messages = [
        FakeMessage(i, text=f"message {i}", date=BASE + timedelta(hours=i), sender=sender)
        for i in range(5, 0, -1)
    ]
    client.messages_by_chat[chat] = messages
    return messages


def last_call(client, name: str):
    matches = [call for call in client.calls if call[0] == name]
    assert matches, f"no call named {name}"
    return matches[-1]


async def test_list_messages_pagination(fake_client, fake_manager) -> None:
    seed_messages(fake_client)
    service = MessagesService(fake_manager)

    page1 = await service.list_messages(chat="testchat", limit=2)
    assert [m["id"] for m in page1["messages"]] == [5, 4]
    assert page1["has_more"] is True
    assert page1["next_offset_id"] == 4
    call = last_call(fake_client, "get_messages")
    assert call[2]["limit"] == 3

    page2 = await service.list_messages(chat="testchat", limit=2, offset_id=4)
    assert [m["id"] for m in page2["messages"]] == [3, 2]
    assert page2["has_more"] is True

    page3 = await service.list_messages(chat="testchat", limit=2, offset_id=2)
    assert [m["id"] for m in page3["messages"]] == [1]
    assert page3["has_more"] is False
    assert page3["next_offset_id"] is None


async def test_list_messages_date_filter(fake_client, fake_manager) -> None:
    seed_messages(fake_client)
    service = MessagesService(fake_manager)
    min_date = (BASE + timedelta(hours=2)).isoformat()
    max_date = (BASE + timedelta(hours=4)).isoformat()
    result = await service.list_messages(
        chat="testchat", limit=10, min_date=min_date, max_date=max_date
    )
    assert [m["id"] for m in result["messages"]] == [4, 3, 2]
    assert result["has_more"] is False

    with pytest.raises(ValidationError):
        await service.list_messages(chat="testchat", min_date=max_date, max_date=min_date)


async def test_list_messages_search_from_user_and_reverse(fake_client, fake_manager) -> None:
    sender_a = make_user(user_id=10, username="ali")
    sender_b = make_user(user_id=20, username="sara", first_name="Sara")
    fake_client.messages_by_chat["testchat"] = [
        FakeMessage(3, text="needle one", date=BASE + timedelta(hours=3), sender=sender_a),
        FakeMessage(2, text="other", date=BASE + timedelta(hours=2), sender=sender_b),
        FakeMessage(1, text="needle two", date=BASE + timedelta(hours=1), sender=sender_a),
    ]
    service = MessagesService(fake_manager)

    by_text = await service.list_messages(chat="testchat", search="needle")
    assert [m["id"] for m in by_text["messages"]] == [3, 1]

    by_user = await service.list_messages(chat="testchat", from_user="sara")
    assert [m["id"] for m in by_user["messages"]] == [2]

    reverse = await service.list_messages(chat="testchat", reverse=True, limit=2)
    assert [m["id"] for m in reverse["messages"]] == [1, 2]
    assert reverse["has_more"] is True


@pytest.mark.parametrize("limit", [0, 101, -1, True])
async def test_list_messages_limit_validation(fake_manager, limit) -> None:
    service = MessagesService(fake_manager)
    with pytest.raises(ValidationError):
        await service.list_messages(chat="testchat", limit=limit)


async def test_get_message_and_missing(fake_client, fake_manager) -> None:
    seed_messages(fake_client)
    service = MessagesService(fake_manager)
    result = await service.get_message(chat="testchat", message_id=3)
    assert result["message"]["id"] == 3
    assert result["message"]["text"] == "message 3"

    with pytest.raises(MessageNotFoundError):
        await service.get_message(chat="testchat", message_id=999)

    with pytest.raises(ValidationError):
        await service.get_message(chat="testchat", message_id=0)


async def test_get_outbox_read_date(fake_client, fake_manager) -> None:
    fake_client.add_entity(make_user(user_id=4, username="ali"))
    service = MessagesService(fake_manager)
    result = await service.get_outbox_read_date(chat="ali", message_id=12)
    assert result["is_read"] is True
    assert result["message_id"] == 12
    assert result["read_date"].startswith(now_utc().date().isoformat())
    request = fake_client.requests[-1]
    assert isinstance(request, functions.messages.GetOutboxReadDateRequest)
    assert request.msg_id == 12


async def test_send_message_builds_correct_kwargs(fake_client, fake_manager) -> None:
    service = MessagesService(fake_manager)
    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    result = await service.send_message(
        chat="@target",
        text="<b>hello</b>",
        reply_to=9,
        parse_mode="html",
        schedule_date=future,
        silent=True,
        link_preview=False,
    )
    assert result["scheduled"] is True
    assert result["message"]["text"] == "<b>hello</b>"
    call = last_call(fake_client, "send_message")
    assert call[1] == ("@target", "<b>hello</b>")
    kwargs = call[2]
    assert kwargs["reply_to"] == 9
    assert kwargs["parse_mode"] == "html"
    assert kwargs["silent"] is True
    assert kwargs["link_preview"] is False
    assert isinstance(kwargs["schedule"], datetime)
    assert kwargs["schedule"].tzinfo is not None
    assert "buttons" not in kwargs


async def test_send_message_validation(fake_manager) -> None:
    service = MessagesService(fake_manager)
    with pytest.raises(ValidationError):
        await service.send_message(chat="c", text="")
    with pytest.raises(ValidationError):
        await service.send_message(chat="c", text="x" * 4097)
    with pytest.raises(ValidationError):
        await service.send_message(chat="c", text="hi", parse_mode="xml")
    with pytest.raises(ValidationError):
        await service.send_message(chat="c", text="hi", reply_to=0)
    with pytest.raises(ValidationError) as info:
        await service.send_message(chat="c", text="hi", schedule_date="2020-01-01T00:00:00Z")
    assert "آینده" in info.value.message
    with pytest.raises(ValidationError):
        await service.send_message(chat="c", text="hi", schedule_date="not-a-date")


async def test_send_buttons_valid(fake_client, fake_manager) -> None:
    service = MessagesService(fake_manager)
    await service.send_buttons(
        chat="c",
        text="Choose",
        buttons=[
            [{"text": "Site", "url": "https://example.com"}],
            [{"text": "Yes", "data": "yes"}, {"text": "No", "data": "no"}],
        ],
        reply_to=3,
    )
    kwargs = last_call(fake_client, "send_message")[2]
    rows = kwargs["buttons"]
    assert len(rows) == 2
    assert rows[0][0].text == "Site"
    assert rows[0][0].type.url == "https://example.com"
    assert rows[1][0].type.data == b"yes"
    assert kwargs["reply_to"] == 3


@pytest.mark.parametrize(
    "buttons",
    [
        [],
        [[]],
        [[{"text": "", "data": "x"}]],
        [[{"text": "No target"}]],
        [[{"text": "Both", "url": "https://example.com", "data": "x"}]],
        [[{"text": "Bad URL", "url": "javascript:alert(1)"}]],
        [[{"text": "Too big", "data": "x" * 65}]],
        [[{"text": "x"}] * 9],
    ],
)
def test_inline_button_validation(buttons) -> None:
    with pytest.raises(ValidationError):
        build_inline_buttons(buttons)


async def test_reply_edit_delete_forward_pin_mark_read(fake_client, fake_manager) -> None:
    service = MessagesService(fake_manager)

    reply = await service.reply_to_message(chat="c", message_id=4, text="reply")
    assert reply["message"]["id"] >= 500
    assert last_call(fake_client, "send_message")[2]["reply_to"] == 4

    edited = await service.edit_message(chat="c", message_id=4, text="new")
    assert edited["edited"] is True
    assert edited["message"]["text"] == "new"
    edit_call = last_call(fake_client, "edit_message")
    assert edit_call[1] == ("c", 4, "new")

    deleted = await service.delete_messages(chat="c", message_ids=[1, 2], revoke=False)
    assert deleted["deleted_message_ids"] == [1, 2]
    assert deleted["revoked_for_everyone"] is False
    assert last_call(fake_client, "delete_messages")[2] == {"revoke": False}

    forwarded = await service.forward_messages(from_chat="src", message_ids=[7, 8], to_chat="dst", silent=True)
    assert forwarded["count"] == 2
    fwd_call = last_call(fake_client, "forward_messages")
    assert fwd_call[1] == ("dst", [7, 8])
    assert fwd_call[2]["from_peer"] == "src"
    assert fwd_call[2]["silent"] is True

    pinned = await service.pin_message(chat="c", message_id=9, notify=True)
    assert pinned["pinned"] is True
    assert last_call(fake_client, "pin_message")[2] == {"notify": True}

    unpinned = await service.pin_message(chat="c", unpin=True)
    assert unpinned["pinned"] is False
    assert last_call(fake_client, "unpin_message")[1] == ("c", None)

    marked = await service.mark_read(chat="c", message_id=10, clear_mentions=True)
    assert marked["marked_read"] is True
    assert last_call(fake_client, "send_read_acknowledge")[2] == {
        "clear_mentions": True,
        "clear_reactions": False,
        "message": 10,
    }

    marked_all = await service.mark_read(chat="c")
    assert marked_all["up_to_message_id"] is None
    assert "message" not in last_call(fake_client, "send_read_acknowledge")[2]


async def test_mark_read_requires_positive_message_id(fake_manager) -> None:
    service = MessagesService(fake_manager)
    with pytest.raises(ValidationError):
        await service.mark_read(chat="c", message_id=0)
    with pytest.raises(ValidationError):
        await service.delete_messages(chat="c", message_ids=[])


async def test_get_message_buttons(fake_client, fake_manager) -> None:
    markup = types.ReplyInlineMarkup(
        rows=[
            types.KeyboardInlineButtonRow(
                buttons=[
                    types.KeyboardInlineButton(text="Open", type=types.InlineButtonTypeUrl(url="https://example.com"))
                ]
            )
        ]
    )
    fake_client.messages_by_chat["c"] = [FakeMessage(5, reply_markup=markup)]
    service = MessagesService(fake_manager)
    result = await service.get_message_buttons(chat="c", message_id=5)
    assert result["has_buttons"] is True
    assert result["markup_type"] == "ReplyInlineMarkup"
    assert result["buttons"][0][0]["url"] == "https://example.com"

    no_buttons = await service.get_message(chat="c", message_id=5)
    assert no_buttons["message"]["buttons"][0][0]["text"] == "Open"


def test_parse_iso_and_schedule_helpers() -> None:
    parsed = parse_iso_datetime("2026-12-20T12:00:00Z", field_name="x")
    assert parsed == BASE
    naive = parse_iso_datetime("2026-12-20 12:00:00", field_name="x")
    assert naive == BASE
    with pytest.raises(ValidationError):
        parse_iso_datetime("bad", field_name="x")
    assert parse_schedule(None) is None
