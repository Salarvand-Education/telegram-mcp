from datetime import timedelta
from types import SimpleNamespace

from telethon import types

from telegram_mcp.serializers import (
    serialize_admin_rights,
    serialize_chat,
    serialize_dialog,
    serialize_document,
    serialize_keyboard,
    serialize_media,
    serialize_message,
    serialize_poll,
    serialize_reactions,
    serialize_sticker_set,
    serialize_user,
)
from tests.fakes import (
    FakeDialog,
    FakeMessage,
    MessageMediaDocument,
    MessageMediaPhoto,
    MessageMediaPoll,
    make_channel,
    make_chat,
    make_user,
    now_utc,
)


def test_serialize_user_with_full_info() -> None:
    user = make_user(user_id=7, first_name="Sara", last_name="Ahmadi", username="sara")
    full = SimpleNamespace(
        about="Hello bio",
        common_chats_count=2,
        phone_calls_available=True,
        phone_calls_private=False,
        blocked=False,
        can_pin_message=True,
    )
    data = serialize_user(user, full)
    assert data["id"] == 7
    assert data["type"] == "private"
    assert data["name"] == "Sara Ahmadi"
    assert data["username"] == "sara"
    assert data["phone"] == "+989120000001"
    assert data["status"]["type"] == "online"
    assert data["about"] == "Hello bio"
    assert data["common_chats_count"] == 2
    assert data["is_self"] is False


def test_serialize_chat_kinds_and_full_channel() -> None:
    channel = make_channel(10, "News", username="news")
    full = SimpleNamespace(
        full_chat=SimpleNamespace(about="Channel about", participants_count=123, linked_chat_id=55)
    )
    data = serialize_chat(channel, full)
    assert data["id"] == 10
    assert data["type"] == "channel"
    assert data["title"] == "News"
    assert data["username"] == "news"
    assert data["about"] == "Channel about"
    assert data["participants_count"] == 123
    assert data["linked_chat_id"] == 55
    assert data["access_hash"] == "999"
    assert data["is_broadcast"] is True

    supergroup = make_channel(11, "Talk", username=None, broadcast=False, megagroup=True)
    assert serialize_chat(supergroup)["type"] == "supergroup"

    group = serialize_chat(make_chat(12, "Family"))
    assert group["type"] == "group"
    assert group["title"] == "Family"
    assert group["participants_count"] == 3

    private = serialize_chat(make_user(user_id=13, username="solo"))
    assert private["type"] == "private"


def test_serialize_document_kinds() -> None:
    video_doc = SimpleNamespace(
        id=50,
        access_hash=123456789012345,
        file_reference=b"ref-bytes",
        mime_type="video/mp4",
        size=1500,
        dc_id=2,
        date=now_utc(),
        attributes=[
            types.DocumentAttributeFilename(file_name="clip.mp4"),
            types.DocumentAttributeVideo(duration=5, w=640, h=480, supports_streaming=True),
        ],
    )
    data = serialize_document(video_doc)
    assert data["kind"] == "video"
    assert data["file_name"] == "clip.mp4"
    assert data["width"] == 640
    assert data["height"] == 480
    assert data["duration"] == 5
    assert data["supports_streaming"] is True
    assert data["access_hash"] == "123456789012345"
    assert data["file_reference"]

    gif_doc = SimpleNamespace(
        id=51,
        access_hash=2,
        file_reference=b"",
        mime_type="image/gif",
        size=10,
        dc_id=2,
        date=now_utc(),
        attributes=[types.DocumentAttributeAnimated(), types.DocumentAttributeImageSize(w=100, h=80)],
    )
    gif = serialize_document(gif_doc)
    assert gif["kind"] == "gif"
    assert gif["is_animated"] is True
    assert gif["width"] == 100

    voice_doc = SimpleNamespace(
        id=52,
        access_hash=3,
        file_reference=b"",
        mime_type="audio/ogg",
        size=10,
        dc_id=2,
        date=now_utc(),
        attributes=[types.DocumentAttributeAudio(duration=7, voice=True)],
    )
    voice = serialize_document(voice_doc)
    assert voice["kind"] == "voice"
    assert voice["voice"] is True

    sticker_doc = SimpleNamespace(
        id=53,
        access_hash=4,
        file_reference=b"",
        mime_type="image/webp",
        size=10,
        dc_id=2,
        date=now_utc(),
        attributes=[types.DocumentAttributeSticker(alt="😀", stickerset=types.InputStickerSetEmpty())],
    )
    sticker = serialize_document(sticker_doc, emoji=["😀", "😁"])
    assert sticker["kind"] == "sticker"
    assert sticker["emoji"] == ["😀", "😁"]

    assert serialize_document(None) is None


def test_serialize_media_photo_document_poll() -> None:
    photo = SimpleNamespace(id=9, access_hash=8, file_reference=b"x", dc_id=2, date=now_utc(), sizes=[])
    data = serialize_media(MessageMediaPhoto(photo))
    assert data["type"] == "photo"
    assert data["photo"]["id"] == "9"

    doc = SimpleNamespace(
        id=60,
        access_hash=61,
        file_reference=b"r",
        mime_type="image/jpeg",
        size=123,
        dc_id=2,
        date=now_utc(),
        attributes=[types.DocumentAttributeFilename(file_name="photo.jpg")],
    )
    data = serialize_media(MessageMediaDocument(doc))
    assert data["type"] == "document"
    assert data["kind"] == "file"
    assert data["document"]["file_name"] == "photo.jpg"
    assert data["document"]["emoji"] == []

    answers = [
        types.PollAnswer(text=types.TextWithEntities(text="Yes", entities=[]), option=b"\x00"),
        types.PollAnswer(text=types.TextWithEntities(text="No", entities=[]), option=b"\x01"),
    ]
    poll = types.Poll(
        id=77,
        question=types.TextWithEntities(text="Lunch?", entities=[]),
        answers=answers,
        hash=0,
        public_voters=False,
        multiple_choice=False,
        quiz=True,
        closed=False,
    )
    results = types.PollResults(
        results=[
            types.PollAnswerVoters(option=b"\x00", voters=3, chosen=True),
            types.PollAnswerVoters(option=b"\x01", voters=1, chosen=False),
        ],
        total_voters=4,
    )
    data = serialize_media(MessageMediaPoll(poll, results, [0]))
    assert data["type"] == "poll"
    assert data["poll"]["question"] == "Lunch?"
    assert data["poll"]["is_anonymous"] is True
    assert data["poll"]["is_quiz"] is True
    assert data["poll"]["correct_option_indices"] == [0]
    assert data["poll"]["answers"][0] == {"index": 0, "text": "Yes", "voters": 3, "chosen": True}
    assert data["poll"]["total_voters"] == 4

    assert serialize_poll(None) is None


def test_serialize_keyboard_inline_and_reply() -> None:
    markup = types.ReplyInlineMarkup(
        rows=[
            types.KeyboardInlineButtonRow(
                buttons=[
                    types.KeyboardInlineButton(
                        text="Site", type=types.InlineButtonTypeUrl(url="https://example.com")
                    ),
                    types.KeyboardInlineButton(
                        text="Yes", type=types.InlineButtonTypeCallback(data=b"yes")
                    ),
                ]
            )
        ]
    )
    rows = serialize_keyboard(markup)
    assert rows == [
        [
            {"text": "Site", "type": "InlineButtonTypeUrl", "url": "https://example.com"},
            {"text": "Yes", "type": "InlineButtonTypeCallback", "data": "yes"},
        ]
    ]
    assert serialize_keyboard(None) == []


def test_serialize_reactions() -> None:
    reactions = types.MessageReactions(
        results=[
            types.ReactionCount(reaction=types.ReactionEmoji(emoticon="👍"), count=2, chosen_order=0),
            types.ReactionCount(reaction=types.ReactionPaid(), count=1),
        ]
    )
    data = serialize_reactions(reactions)
    assert data[0] == {"emoji": "👍", "count": 2, "chosen": True, "type": "ReactionEmoji"}
    assert data[1]["type"] == "ReactionPaid"
    assert data[1]["chosen"] is False
    assert serialize_reactions(None) == []


def test_serialize_message_with_reply_forward_media_buttons() -> None:
    poster = make_user(user_id=30, first_name="Original", last_name="Poster", username="orig")
    forwarded = types.MessageFwdHeader(
        date=now_utc() - timedelta(hours=2),
        from_id=types.PeerUser(user_id=30),
        from_name="Original Poster",
    )
    doc = SimpleNamespace(
        id=60,
        access_hash=61,
        file_reference=b"r",
        mime_type="image/jpeg",
        size=123,
        dc_id=2,
        date=now_utc(),
        attributes=[types.DocumentAttributeFilename(file_name="photo.jpg")],
    )
    markup = types.ReplyInlineMarkup(
        rows=[
            types.KeyboardInlineButtonRow(
                buttons=[
                    types.KeyboardInlineButton(text="Site", type=types.InlineButtonTypeUrl(url="https://example.com"))
                ]
            )
        ]
    )
    reactions = types.MessageReactions(
        results=[types.ReactionCount(reaction=types.ReactionEmoji(emoticon="🔥"), count=1)]
    )
    message = FakeMessage(
        42,
        text="Hello world",
        sender=poster,
        out=True,
        is_read=True,
        reply_to=7,
        forward_from=forwarded,
        media=MessageMediaDocument(doc),
        reply_markup=markup,
        reactions=reactions,
        views=100,
        pinned=True,
        edit_date=now_utc(),
    )
    data = serialize_message(message, chat=make_channel(10, "News"))
    assert data["id"] == 42
    assert data["text"] == "Hello world"
    assert data["sender_id"] == 30
    assert data["sender_name"] == "Original Poster"
    assert data["is_outgoing"] is True
    assert data["is_read"] is True
    assert data["reply_to_message_id"] == 7
    assert data["forward"]["from_id"] == 30
    assert data["forward"]["from_name"] == "Original Poster"
    assert data["media"]["type"] == "document"
    assert data["buttons"][0][0]["url"] == "https://example.com"
    assert data["reactions"][0]["emoji"] == "🔥"
    assert data["views"] == 100
    assert data["is_pinned"] is True
    assert data["edit_date"] is not None
    assert data["chat"]["id"] == 10


def test_serialize_message_defaults_for_incoming_and_outgoing() -> None:
    incoming = FakeMessage(1, sender=make_user(user_id=31))
    data = serialize_message(incoming)
    assert data["is_read"] is True
    assert data["is_outgoing"] is False
    assert data["media"] is None
    assert data["buttons"] == []
    assert data["reactions"] == []
    assert data["forward"] is None

    outgoing = FakeMessage(2, out=True, sender=make_user(user_id=999))
    assert serialize_message(outgoing)["is_read"] is None


def test_serialize_dialog_fields() -> None:
    channel = make_channel(10, "News")
    last = FakeMessage(50, chat_id=-1000000000010, text="latest", sender=make_user(user_id=1))
    dialog = FakeDialog(
        channel,
        last_message=last,
        unread_count=3,
        unread_mentions_count=1,
        pinned=True,
        archived=True,
        muted=True,
    )
    data = serialize_dialog(dialog)
    assert data["id"] == 10
    assert data["type"] == "channel"
    assert data["name"] == "News"
    assert data["unread_count"] == 3
    assert data["unread_mentions_count"] == 1
    assert data["pinned"] is True
    assert data["archived"] is True
    assert data["muted"] is True
    assert data["top_message_id"] == 50
    assert data["last_message"]["text"] == "latest"


def test_serialize_sticker_set_and_admin_rights() -> None:
    sticker_set = SimpleNamespace(
        id=123,
        access_hash=4567890123456,
        title="Cats",
        short_name="cats",
        count=12,
        official=True,
        masks=False,
        emojis=False,
        archived=False,
        installed_date=now_utc(),
    )
    data = serialize_sticker_set(sticker_set)
    assert data["id"] == "123"
    assert data["access_hash"] == "4567890123456"
    assert data["short_name"] == "cats"
    assert data["official"] is True

    rights = serialize_admin_rights(types.ChatAdminRights(delete_messages=True, pin_messages=False))
    assert rights == {"delete_messages": True, "pin_messages": False}
    assert serialize_admin_rights(None) is None
