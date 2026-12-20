import base64
from types import SimpleNamespace

import pytest
from telethon import functions, types

from telegram_mcp.errors import MessageNotFoundError, ValidationError
from telegram_mcp.services.feed import FeedService
from telegram_mcp.services.interactions import InteractionsService
from telegram_mcp.services.presence import PresenceService
from telegram_mcp.services.stickers import EMOJI_CATEGORIES, StickersService
from tests.fakes import FakeMessage, make_channel, make_user, now_utc


def last_request(client, cls):
    matches = [request for request in client.requests if isinstance(request, cls)]
    assert matches, f"no request of type {cls.__name__}"
    return matches[-1]


def setup_chat(client, alias: str = "c"):
    channel = make_channel(10, "Target Chat", username="target", broadcast=False, megagroup=True)
    client.add_entity(channel, alias)
    return channel


def sticker_doc(doc_id: int = 70, access_hash: int = 999999999999, mime: str = "image/webp"):
    return SimpleNamespace(
        id=doc_id,
        access_hash=access_hash,
        file_reference=b"ref",
        mime_type=mime,
        size=100,
        dc_id=2,
        date=now_utc(),
        attributes=[
            types.DocumentAttributeSticker(alt="😀", stickerset=types.InputStickerSetEmpty()),
            types.DocumentAttributeFilename(file_name=f"{doc_id}.webp"),
        ],
    )


def gif_doc(doc_id: int = 80, access_hash: int = 12345678901234):
    return SimpleNamespace(
        id=doc_id,
        access_hash=access_hash,
        file_reference=b"gifref",
        mime_type="video/mp4",
        size=500,
        dc_id=2,
        date=now_utc(),
        attributes=[
            types.DocumentAttributeAnimated(),
            types.DocumentAttributeFilename(file_name="fun.gif"),
            types.DocumentAttributeVideo(duration=2, w=200, h=150),
        ],
    )


async def test_list_sticker_sets_and_stickers(fake_client, fake_manager) -> None:
    sticker_set = SimpleNamespace(
        id=123,
        access_hash=4567890123456,
        title="Cats",
        short_name="cats",
        count=2,
        official=False,
        masks=False,
        emojis=False,
        archived=False,
        installed_date=None,
    )
    fake_client.sticker_sets = [sticker_set]
    docs = [sticker_doc(70), sticker_doc(71)]
    fake_client.sticker_result = SimpleNamespace(
        set=sticker_set,
        documents=docs,
        packs=[
            SimpleNamespace(emoticon="😀", documents=[70]),
            SimpleNamespace(emoticon="😁", documents=[70]),
        ],
    )
    service = StickersService(fake_manager)

    sets = await service.list_sticker_sets()
    assert sets["count"] == 1
    assert sets["sticker_sets"][0]["short_name"] == "cats"
    assert isinstance(last_request(fake_client, functions.messages.GetAllStickersRequest), object)

    page1 = await service.list_stickers(set_name="@cats", limit=1)
    assert page1["set"]["short_name"] == "cats"
    assert page1["count"] == 1
    assert page1["total"] == 2
    assert page1["has_more"] is True
    assert page1["stickers"][0]["kind"] == "sticker"
    assert page1["stickers"][0]["emoji"] == ["😀", "😁"]
    assert page1["stickers"][0]["access_hash"] == "999999999999"
    request = last_request(fake_client, functions.messages.GetStickerSetRequest)
    assert request.stickerset.short_name == "cats"

    page2 = await service.list_stickers(set_name="cats", limit=1, offset=1)
    assert page2["stickers"][0]["id"] == "71"
    assert page2["has_more"] is False

    with pytest.raises(ValidationError):
        await service.list_stickers(set_name=" ")
    with pytest.raises(ValidationError):
        await service.list_stickers(set_name="cats", offset=-1)
    with pytest.raises(ValidationError):
        await service.list_stickers(set_name="cats", limit=0)


async def test_send_sticker(fake_client, fake_manager) -> None:
    setup_chat(fake_client)
    service = StickersService(fake_manager)
    ref = base64.b64encode(b"ref").decode("ascii")

    result = await service.send_sticker(
        chat="c", sticker_id="70", access_hash="999999999999", file_reference=ref, reply_to=3
    )
    assert result["scheduled"] is False
    assert result["message"]["id"] >= 500
    request = last_request(fake_client, functions.messages.SendMediaRequest)
    assert isinstance(request.media, types.InputMediaDocument)
    assert request.media.id.id == 70
    assert request.media.id.access_hash == 999999999999
    assert request.media.id.file_reference == b"ref"
    assert request.reply_to.reply_to_msg_id == 3
    assert request.message == ""

    with pytest.raises(ValidationError):
        await service.send_sticker(chat="c", sticker_id="abc", access_hash="1")
    with pytest.raises(ValidationError):
        await service.send_sticker(chat="c", sticker_id="70", access_hash="1", file_reference="not base64!!")
    with pytest.raises(ValidationError):
        await service.send_sticker(chat="c", sticker_id="70", access_hash="1", reply_to=0)


async def test_saved_gifs_and_send_gif(fake_client, fake_manager) -> None:
    setup_chat(fake_client)
    fake_client.saved_gifs = [gif_doc()]
    service = StickersService(fake_manager)

    gifs = await service.list_saved_gifs()
    assert gifs["count"] == 1
    assert gifs["gifs"][0]["kind"] == "gif"
    assert gifs["gifs"][0]["is_animated"] is True

    ref = base64.b64encode(b"gifref").decode("ascii")
    result = await service.send_gif(
        chat="c", document_id=80, access_hash="12345678901234", file_reference=ref, caption="fun"
    )
    assert result["message"]["id"] >= 500
    request = last_request(fake_client, functions.messages.SendMediaRequest)
    assert request.message == "fun"
    assert request.media.id.id == 80
    assert isinstance(request.media.id.file_reference, bytes)

    with pytest.raises(ValidationError):
        await service.send_gif(chat="c", document_id=80, access_hash="1", caption="x" * 1025)


async def test_emojis_and_reactions(fake_client, fake_manager) -> None:
    setup_chat(fake_client)
    service = StickersService(fake_manager)

    all_emojis = await service.list_emojis()
    assert all_emojis["category"] == "all"
    assert all_emojis["count"] == sum(len(v) for v in EMOJI_CATEGORIES.values())
    assert set(all_emojis["emojis"]) == set(EMOJI_CATEGORIES)

    smileys = await service.list_emojis(category="smileys")
    assert smileys["category"] == "smileys"
    assert smileys["emojis"]["smileys"][0] == "😀"

    with pytest.raises(ValidationError):
        await service.list_emojis(category="unknown")

    result = await service.send_emojis(chat="c", emoji="🔥", repeat=3)
    assert result["text"] == "🔥🔥🔥"
    call = [c for c in fake_client.calls if c[0] == "send_message"][-1]
    assert call[1] == ("c", "🔥🔥🔥")
    assert call[2]["parse_mode"] == ()

    with pytest.raises(ValidationError):
        await service.send_emojis(chat="c", emoji=" ")
    with pytest.raises(ValidationError):
        await service.send_emojis(chat="c", emoji="🔥", repeat=11)

    fake_client.available_reactions = [
        SimpleNamespace(reaction="👍", title="Like", inactive=False, premium=False),
        SimpleNamespace(reaction="⭐", title="Star", inactive=True, premium=True),
    ]
    reactions = await service.list_available_reactions()
    assert reactions["count"] == 2
    assert reactions["reactions"][0] == {
        "emoji": "👍",
        "title": "Like",
        "is_active": True,
        "is_premium": False,
    }
    assert reactions["reactions"][1]["is_active"] is False
    assert reactions["reactions"][1]["is_premium"] is True


async def test_create_poll_and_validation(fake_client, fake_manager) -> None:
    setup_chat(fake_client)
    service = InteractionsService(fake_manager)

    result = await service.create_poll(
        chat="c",
        question="Best?",
        options=["A", "B", "C"],
        is_anonymous=False,
        quiz_mode=True,
        correct_option_index=1,
        reply_to=5,
    )
    assert result["poll"] == {
        "question": "Best?",
        "options": ["A", "B", "C"],
        "is_anonymous": False,
        "allows_multiple_answers": False,
        "is_quiz": True,
        "correct_option_index": 1,
    }
    assert result["message"]["id"] >= 500

    request = last_request(fake_client, functions.messages.SendMediaRequest)
    assert isinstance(request.media, types.InputMediaPoll)
    poll = request.media.poll
    assert poll.question.text == "Best?"
    assert [answer.text.text for answer in poll.answers] == ["A", "B", "C"]
    assert [answer.option for answer in poll.answers] == [b"\x00", b"\x01", b"\x02"]
    assert poll.quiz is True
    assert poll.public_voters is True  # is_anonymous=False means voters are public
    assert poll.multiple_choice is False
    assert poll.closed is False
    assert request.media.correct_answers == [1]
    assert request.reply_to.reply_to_msg_id == 5
    assert request.message == ""

    with pytest.raises(ValidationError):
        await service.create_poll(chat="c", question="", options=["A", "B"])
    with pytest.raises(ValidationError):
        await service.create_poll(chat="c", question="Q", options=["A"])
    with pytest.raises(ValidationError):
        await service.create_poll(chat="c", question="Q", options=[str(i) for i in range(11)])
    with pytest.raises(ValidationError):
        await service.create_poll(chat="c", question="Q", options=["A", "a"])
    with pytest.raises(ValidationError):
        await service.create_poll(chat="c", question="Q", options=["A", " "])
    with pytest.raises(ValidationError):
        await service.create_poll(chat="c", question="Q", options=["A", "B"], quiz_mode=True)
    with pytest.raises(ValidationError):
        await service.create_poll(
            chat="c", question="Q", options=["A", "B"], quiz_mode=True, correct_option_index=2
        )
    with pytest.raises(ValidationError):
        await service.create_poll(chat="c", question="Q", options=["A", "B"], correct_option_index=0)
    with pytest.raises(ValidationError):
        await service.create_poll(chat="c", question="Q", options=["A", "B"], is_closed=True)
    with pytest.raises(ValidationError):
        await service.create_poll(chat="c", question="Q" * 301, options=["A", "B"])


async def test_vote_poll(fake_client, fake_manager) -> None:
    setup_chat(fake_client)
    service = InteractionsService(fake_manager)

    result = await service.vote_poll(chat="c", message_id=77, options=[0, 2])
    assert result["voted"] is True
    assert result["options"] == [0, 2]
    request = last_request(fake_client, functions.messages.SendVoteRequest)
    assert request.msg_id == 77
    assert request.options == [b"\x00", b"\x02"]

    retract = await service.vote_poll(chat="c", message_id=77, options=[])
    assert retract["voted"] is False
    assert last_request(fake_client, functions.messages.SendVoteRequest).options == []

    for bad in ([-1], [10], [0, 0], [True], "0"):
        with pytest.raises(ValidationError):
            await service.vote_poll(chat="c", message_id=77, options=bad)


async def test_react_and_get_reactions(fake_client, fake_manager) -> None:
    setup_chat(fake_client)
    service = InteractionsService(fake_manager)

    result = await service.react_to_message(chat="c", message_id=9, emoji="👍", big=True)
    assert result == {"chat": "c", "message_id": 9, "reaction": "👍", "removed": False}
    request = last_request(fake_client, functions.messages.SendReactionRequest)
    assert request.msg_id == 9
    assert request.big is True
    assert len(request.reaction) == 1
    assert request.reaction[0].emoticon == "👍"

    removed = await service.react_to_message(chat="c", message_id=9, emoji=None)
    assert removed["removed"] is True
    request = last_request(fake_client, functions.messages.SendReactionRequest)
    assert request.reaction == []

    fake_client.messages_by_chat["c"] = [
        FakeMessage(
            9,
            reactions=types.MessageReactions(
                results=[types.ReactionCount(reaction=types.ReactionEmoji(emoticon="🔥"), count=2)]
            ),
        )
    ]
    reactions = await service.get_reactions(chat="c", message_id=9)
    assert reactions["count"] == 1
    assert reactions["reactions"][0]["emoji"] == "🔥"

    with pytest.raises(MessageNotFoundError):
        await service.get_reactions(chat="c", message_id=404)
    with pytest.raises(ValidationError):
        await service.react_to_message(chat="c", message_id=9, emoji="x" * 33)


async def test_presence(fake_client, fake_manager) -> None:
    setup_chat(fake_client)
    service = PresenceService(fake_manager)

    await service.set_online(online=False)
    request = last_request(fake_client, functions.account.UpdateStatusRequest)
    assert request.offline is True

    await service.set_online(online=True)
    assert last_request(fake_client, functions.account.UpdateStatusRequest).offline is False

    result = await service.send_typing(chat="c", action="upload_photo")
    assert result == {"chat": "c", "action": "upload_photo", "sent": True}
    request = last_request(fake_client, functions.messages.SetTypingRequest)
    assert isinstance(request.action, types.SendMessageUploadPhotoAction)
    assert request.peer.channel_id == 10

    await service.send_typing(chat="c", action="typing")
    assert isinstance(last_request(fake_client, functions.messages.SetTypingRequest).action, types.SendMessageTypingAction)

    with pytest.raises(ValidationError):
        await service.send_typing(chat="c", action="dancing")


async def test_channel_feed_and_mark_read(fake_client, fake_manager) -> None:
    channel = make_channel(10, "News", username="news", broadcast=True)
    supergroup = make_channel(11, "Talk", username="talk", broadcast=False, megagroup=True)
    user = make_user(user_id=1, username="ali")
    fake_client.add_entity(channel, "news")
    fake_client.add_entity(supergroup, "talk")
    fake_client.add_entity(user, "ali")
    fake_client.messages_by_chat["news"] = [
        FakeMessage(3, text="post 3", sender=channel),
        FakeMessage(2, text="post 2", sender=channel),
        FakeMessage(1, text="post 1", sender=channel),
    ]
    service = FeedService(fake_manager)

    feed = await service.get_channel_feed(channel="news", limit=2)
    assert feed["channel"]["title"] == "News"
    assert [post["id"] for post in feed["posts"]] == [3, 2]
    assert feed["count"] == 2
    assert feed["has_more"] is True
    assert feed["next_offset_id"] == 2

    page2 = await service.get_channel_feed(channel="news", limit=2, offset_id=2)
    assert [post["id"] for post in page2["posts"]] == [1]
    assert page2["has_more"] is False

    marked = await service.mark_channel_read(channel="news", message_id=2, clear_mentions=True)
    assert marked["channel"] == "news"
    assert marked["up_to_message_id"] == 2
    call = [c for c in fake_client.calls if c[0] == "send_read_acknowledge"][-1]
    assert call[2] == {"clear_mentions": True, "clear_reactions": False, "message": 2}

    for bad in ("talk", "ali", "missing"):
        with pytest.raises(Exception):
            await service.get_channel_feed(channel=bad)
