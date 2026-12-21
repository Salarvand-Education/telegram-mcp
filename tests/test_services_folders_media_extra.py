from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from telethon import functions, types

from telegram_mcp.errors import MediaError, ValidationError
from telegram_mcp.services.folders import FoldersService
from telegram_mcp.services.media import MediaService
from tests.fakes import (
    FakeDialog,
    FakeMessage,
    MessageMediaDocument,
    make_channel,
    make_user,
    now_utc,
)


def last_call(client, name: str):
    matches = [call for call in client.calls if call[0] == name]
    assert matches, f"no call named {name}"
    return matches[-1]


def last_request(client, cls):
    matches = [request for request in client.requests if isinstance(request, cls)]
    assert matches, f"no request of type {cls.__name__}"
    return matches[-1]


async def test_folders_chats_messages_and_unarchive(fake_client, fake_manager) -> None:
    channel = make_channel(10, "Work Chat", username="workchat", broadcast=False, megagroup=True)
    other = make_channel(11, "Other Chat", username="otherchat", broadcast=False, megagroup=True)
    fake_client.add_entity(channel, "work")
    fake_client.add_entity(other, "other")
    folder = SimpleNamespace(
        id=2,
        title=types.TextWithEntities(text="Work", entities=[]),
        emoticon="💼",
        pinned_peers=[types.PeerChannel(10)],
        include_peers=[types.PeerChannel(10), types.PeerChannel(11)],
        exclude_peers=[],
        contacts=False,
        non_contacts=True,
        groups=True,
        broadcasts=False,
        bots=False,
        exclude_muted=True,
        exclude_read=False,
        exclude_archived=True,
    )
    fake_client.dialog_filters = [folder, SimpleNamespace(id=3, title="Personal")]
    service = FoldersService(fake_manager)

    folders = await service.list_folders(limit=1)
    assert folders["count"] == 1
    assert folders["total"] == 2
    assert folders["has_more"] is True
    assert folders["next_offset"] == 1
    assert folders["folders"][0]["title"] == "Work"
    assert folders["folders"][0]["include_peer_count"] == 2
    assert folders["folders"][0]["pinned_peer_ids"] == [-1000000000010]

    msg1 = FakeMessage(1, text="older", date=now_utc() - timedelta(hours=2))
    msg2 = FakeMessage(2, text="newer", date=now_utc())
    fake_client.dialogs = [
        FakeDialog(channel, last_message=msg1, archived=True),
        FakeDialog(other, last_message=msg2, archived=True),
    ]
    chats = await service.get_folder_chats(folder_id=1, limit=5)
    assert chats["folder_id"] == 1
    assert [chat["id"] for chat in chats["chats"]] == [10, 11]
    call = last_call(fake_client, "iter_dialogs")
    assert call[2]["folder"] == 1

    messages = await service.get_folder_messages(folder_id=1, limit=1)
    assert messages["folder_id"] == 1
    assert messages["count"] == 1
    assert messages["total"] == 2
    assert messages["has_more"] is True
    assert messages["next_offset"] == 1
    assert messages["messages"][0]["text"] == "newer"
    assert messages["messages"][0]["folder_id"] == 1

    unarchived = await service.unarchive_chat(chat="work")
    assert unarchived["archived"] is False
    call = last_call(fake_client, "edit_folder")
    assert call[1][1] == 0

    with pytest.raises(ValidationError):
        await service.get_folder_chats(folder_id=-1)
    with pytest.raises(ValidationError):
        await service.get_folder_messages(folder_id=1, offset=-1)


@pytest.fixture
def files(tmp_path: Path):
    paths = []
    for name, data in (("a.jpg", b"photo-a"), ("b.jpg", b"photo-b"), ("song.mp3", b"audio"), ("fun.gif", b"gif")):
        path = tmp_path / name
        path.write_bytes(data)
        paths.append(path)
    return paths


async def test_send_audio_album_gif_location_contact(fake_client, fake_manager, files) -> None:
    user = make_user(user_id=1, username="ali")
    fake_client.add_entity(user, "ali")
    service = MediaService(fake_manager)
    a, b, song, gif = files

    audio = await service.send_audio(
        chat="ali",
        file_path=str(song),
        caption="listen",
        title="My Song",
        performer="My Band",
        duration=125,
        reply_to=5,
    )
    assert audio["file_name"] == "song.mp3"
    assert audio["audio"] == {"title": "My Song", "performer": "My Band", "duration": 125}
    call = last_call(fake_client, "send_file")
    attrs = call[2]["attributes"]
    assert isinstance(attrs[0], types.DocumentAttributeAudio)
    assert attrs[0].title == "My Song"
    assert attrs[0].performer == "My Band"
    assert attrs[0].duration == 125
    assert call[2]["reply_to"] == 5
    assert call[2]["caption"] == "listen"

    album = await service.send_album(
        chat="ali",
        file_paths=[str(a), str(b)],
        caption="album caption",
        reply_to=6,
        silent=True,
    )
    assert album["count"] == 2
    assert [m["text"] for m in album["messages"]] == ["album caption", ""]
    call = last_call(fake_client, "send_file")
    assert call[1][1] == [str(a.resolve()), str(b.resolve())]
    assert call[2]["caption"] == ["album caption", None]
    assert call[2]["silent"] is True

    per_file = await service.send_album(
        chat="ali",
        file_paths=[str(a), str(b)],
        captions=["first", "second"],
    )
    assert per_file["count"] == 2
    call = last_call(fake_client, "send_file")
    assert call[2]["caption"] == ["first", "second"]

    gif_result = await service.send_gif_file(chat="ali", file_path=str(gif), caption="lol", reply_to=7)
    assert gif_result["gif"] is True
    call = last_call(fake_client, "send_file")
    assert isinstance(call[2]["attributes"][0], types.DocumentAttributeAnimated)
    assert call[2]["caption"] == "lol"
    assert call[2]["reply_to"] == 7

    location = await service.send_location(
        chat="ali", latitude=35.7, longitude=51.4, reply_to=8, silent=True
    )
    assert location["location"] == {"latitude": 35.7, "longitude": 51.4}
    request = last_request(fake_client, functions.messages.SendMediaRequest)
    assert isinstance(request.media, types.InputMediaGeoPoint)
    assert request.media.geo_point.lat == 35.7
    assert request.media.geo_point.long == 51.4
    assert request.reply_to.reply_to_msg_id == 8
    assert request.silent is True

    contact = await service.send_contact(
        chat="ali",
        phone_number="+98 912 000 0000",
        first_name="Sara",
        last_name="Ahmadi",
    )
    assert contact["contact"]["phone_number"] == "+989120000000"
    request = last_request(fake_client, functions.messages.SendMediaRequest)
    assert isinstance(request.media, types.InputMediaContact)
    assert request.media.first_name == "Sara"
    assert request.media.last_name == "Ahmadi"

    with pytest.raises(ValidationError):
        await service.send_audio(chat="ali", file_path=str(song), duration=-1)
    with pytest.raises(ValidationError):
        await service.send_album(chat="ali", file_paths=[str(a)])
    with pytest.raises(ValidationError):
        await service.send_album(chat="ali", file_paths=[str(a), str(b)], captions=["only"])
    with pytest.raises(ValidationError):
        await service.send_location(chat="ali", latitude=91, longitude=0)
    with pytest.raises(ValidationError):
        await service.send_contact(chat="ali", phone_number="bad", first_name="Sara")


async def test_download_media_type_selection(fake_client, fake_manager) -> None:
    voice_doc = SimpleNamespace(
        id=1,
        access_hash=2,
        file_reference=b"",
        mime_type="audio/ogg",
        size=3,
        dc_id=2,
        date=None,
        attributes=[types.DocumentAttributeAudio(duration=3, voice=True)],
    )
    fake_client.messages_by_chat["c"] = [FakeMessage(5, media=MessageMediaDocument(voice_doc))]
    service = MediaService(fake_manager)

    result = await service.download_media(chat="c", message_id=5, media_type="voice")
    assert result["media_type"] == "voice"
    saved = Path(result["path"])
    assert saved.exists()

    with pytest.raises(MediaError):
        await service.download_media(chat="c", message_id=5, media_type="photo")
    with pytest.raises(ValidationError):
        await service.download_media(chat="c", message_id=5, media_type="unknown")
    all_result = await service.download_media(chat="c", message_id=5)
    assert all_result["media_type"] == "voice"
