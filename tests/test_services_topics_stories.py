from pathlib import Path
from types import SimpleNamespace

import pytest
from telethon import functions, types

from telegram_mcp.errors import MediaError, ValidationError
from telegram_mcp.services.stories import StoriesService
from telegram_mcp.services.topics import TopicsService
from tests.fakes import (
    FakeMessage,
    MessageMediaDocument,
    make_channel,
    make_user,
    now_utc,
)


def setup_forum(client):
    forum = make_channel(20, "Forum", username=None, broadcast=False, megagroup=True)
    forum.forum = True
    user = make_user(user_id=1, username="ali", first_name="Ali")
    client.add_entity(forum, "forum")
    client.add_entity(user, "ali")
    return forum, user


def last_request(client, cls):
    matches = [request for request in client.requests if isinstance(request, cls)]
    assert matches, f"no request of type {cls.__name__}"
    return matches[-1]


def make_topic(topic_id: int = 11, title: str = "Tech", pinned: bool = False):
    return SimpleNamespace(
        id=topic_id,
        title=title,
        icon_color=123,
        icon_emoji_id=None,
        date=now_utc(),
        top_message=topic_id,
        read_inbox_max_id=0,
        read_outbox_max_id=0,
        unread_count=2,
        unread_mentions_count=0,
        unread_reactions_count=0,
        closed=False,
        pinned=pinned,
        hidden=False,
        short=False,
        peer=types.PeerChannel(20),
    )


async def test_list_create_edit_and_send_topics(fake_client, fake_manager) -> None:
    setup_forum(fake_client)
    service = TopicsService(fake_manager)
    fake_client.forum_topics = [make_topic(11, "Tech", True), make_topic(12, "News")]
    fake_client.forum_topic_messages = [FakeMessage(11, text="topic root")]

    page = await service.list_forum_topics(chat="forum", limit=1)
    assert page["count"] == 1
    assert page["has_more"] is True
    assert page["next_offset_topic"] == 11
    assert page["topics"][0]["title"] == "Tech"
    assert page["topics"][0]["pinned"] is True
    assert page["topics"][0]["root_message"]["id"] == 11
    request = last_request(fake_client, functions.messages.GetForumTopicsRequest)
    assert request.limit == 2
    assert request.peer.channel_id == 20

    created = await service.create_forum_topic(chat="forum", title="New Topic", icon_color=42)
    assert created["created"] is True
    assert created["topic_id"] == 55
    assert created["title"] == "New Topic"
    assert created["root_message"]["id"] == 55
    request = last_request(fake_client, functions.messages.CreateForumTopicRequest)
    assert request.title == "New Topic"
    assert request.icon_color == 42

    edited = await service.edit_forum_topic(
        chat="forum", topic_id=55, title="Renamed", closed=True, hidden=False
    )
    assert edited["edited"] is True
    request = last_request(fake_client, functions.messages.EditForumTopicRequest)
    assert request.topic_id == 55
    assert request.title == "Renamed"
    assert request.closed is True
    assert request.hidden is False

    sent = await service.send_topic_message(chat="forum", topic_id=11, text="hello topic")
    assert sent["topic_id"] == 11
    call = [c for c in fake_client.calls if c[0] == "send_message"][-1]
    assert call[2]["reply_to"].reply_to_msg_id == 11
    assert call[2]["reply_to"].top_msg_id is None

    reply = await service.send_topic_message(chat="forum", topic_id=11, text="reply", reply_to=5)
    assert reply["reply_to_message_id"] == 5
    call = [c for c in fake_client.calls if c[0] == "send_message"][-1]
    assert call[2]["reply_to"].reply_to_msg_id == 5
    assert call[2]["reply_to"].top_msg_id == 11

    with pytest.raises(ValidationError):
        await service.list_forum_topics(chat="ali")
    with pytest.raises(ValidationError):
        await service.create_forum_topic(chat="forum", title=" ")
    with pytest.raises(ValidationError):
        await service.edit_forum_topic(chat="forum", topic_id=11)
    with pytest.raises(ValidationError):
        await service.send_topic_message(chat="forum", topic_id=11, text="")


def make_story(story_id: int = 7, caption: str = "my story", out: bool = False):
    return SimpleNamespace(
        id=story_id,
        date=now_utc(),
        expire_date=now_utc(),
        caption=caption,
        media=None,
        views=SimpleNamespace(views_count=3),
        pinned=False,
        public=False,
        close_friends=False,
        contacts=False,
        selected_contacts=False,
        out=out,
        edited=False,
        noforwards=True,
        from_id=types.PeerUser(1),
    )


DOC = SimpleNamespace(
    id=1,
    access_hash=2,
    file_reference=b"",
    mime_type="image/jpeg",
    size=3,
    dc_id=2,
    date=None,
    attributes=[],
)


async def test_list_and_read_stories(fake_client, fake_manager) -> None:
    setup_forum(fake_client)
    service = StoriesService(fake_manager)
    fake_client.peer_stories = [
        SimpleNamespace(peer=types.PeerUser(1), stories=[make_story(7)], max_read_id=7),
        SimpleNamespace(peer=types.PeerUser(2), stories=[make_story(8)], max_read_id=8),
    ]
    result = await service.list_stories(limit=1)
    assert result["count"] == 1
    assert result["total"] == 2
    assert result["has_more"] is True
    assert result["next_offset"] == 1
    assert result["stories"][0]["peer"]["id"] == 1
    assert result["stories"][0]["stories"][0]["caption"] == "my story"
    assert result["stories"][0]["stories"][0]["views_count"] == 3

    fake_client.user_stories = [make_story(5), make_story(6)]
    stories = await service.get_user_stories(user="ali", limit=1)
    assert stories["count"] == 1
    assert stories["total"] == 2
    assert stories["has_more"] is True
    assert stories["user"]["id"] == 1
    request = last_request(fake_client, functions.stories.GetPeerStoriesRequest)
    assert request.peer.user_id == 1

    read = await service.mark_stories_read(user="ali", max_id=6)
    assert read["read"] is True
    assert read["max_id"] == 6
    request = last_request(fake_client, functions.stories.ReadStoriesRequest)
    assert request.max_id == 6

    auto = await service.mark_stories_read(user="ali")
    assert auto["max_id"] == 6
    request = last_request(fake_client, functions.stories.ReadStoriesRequest)
    assert request.max_id == 6

    hidden = await service.hide_stories(user="ali", hidden=True)
    assert hidden["hidden"] is True
    request = last_request(fake_client, functions.stories.TogglePeerStoriesHiddenRequest)
    assert request.hidden is True
    assert request.peer.user_id == 1

    with pytest.raises(ValidationError):
        await service.get_user_stories(user="ali", offset=-1)
    with pytest.raises(ValidationError):
        await service.mark_stories_read(user="ali", max_id=0)


async def test_download_and_post_story(fake_client, fake_manager, tmp_path: Path) -> None:
    setup_forum(fake_client)
    service = StoriesService(fake_manager)
    story = make_story(7)
    story.media = MessageMediaDocument(DOC)
    fake_client.stories_by_id = [story]

    downloaded = await service.download_story(user="ali", story_id=7, filename="story.jpg")
    saved = Path(downloaded["path"])
    assert saved.exists()
    assert saved.name == "story.jpg"
    request = last_request(fake_client, functions.stories.GetStoriesByIDRequest)
    assert request.id == [7]
    with pytest.raises(ValidationError):
        await service.download_story(user="ali", story_id=7, filename="../evil.jpg")
    fake_client.stories_by_id = []
    with pytest.raises(Exception):
        await service.download_story(user="ali", story_id=404)

    photo = tmp_path / "photo.jpg"
    photo.write_bytes(b"fake-photo")
    posted = await service.post_story(
        file_path=str(photo), caption="hello story", period=21600, privacy="close_friends", pinned=True
    )
    assert posted["posted"] is True
    assert posted["file_name"] == "photo.jpg"
    assert posted["period"] == 21600
    assert posted["privacy"] == "close_friends"
    assert posted["pinned"] is True
    assert fake_client.uploaded_files == [str(photo.resolve())]
    request = last_request(fake_client, functions.stories.SendStoryRequest)
    assert isinstance(request.media, types.InputMediaUploadedPhoto)
    assert request.caption == "hello story"
    assert request.period == 21600
    assert isinstance(request.privacy_rules[0], types.InputPrivacyValueAllowCloseFriends)

    with pytest.raises(ValidationError):
        await service.post_story(file_path=str(photo), period=60)
    with pytest.raises(ValidationError):
        await service.post_story(file_path=str(photo), privacy="bad")
    with pytest.raises(MediaError):
        await service.post_story(file_path=str(tmp_path / "missing.jpg"))


async def test_list_nearby_users(fake_client, fake_manager) -> None:
    _, user1 = setup_forum(fake_client)
    user2 = make_user(user_id=2, username="sara", first_name="Sara")
    user2.status = types.UserStatusOffline(was_online=now_utc())
    fake_client.add_entity(user2, "sara")
    fake_client.located_peers = [
        types.PeerLocated(peer=types.PeerUser(1), expires=now_utc(), distance=5),
        types.PeerLocated(peer=types.PeerUser(2), expires=now_utc(), distance=12),
    ]
    service = StoriesService(fake_manager)
    result = await service.list_nearby_users(latitude=35.7, longitude=51.4)
    assert result["count"] == 1
    assert result["users"][0]["user"]["id"] == user1.id
    assert result["users"][0]["is_online"] is True
    assert result["users"][0]["distance"] == 5
    request = last_request(fake_client, functions.contacts.GetLocatedRequest)
    assert request.geo_point.lat == 35.7
    assert request.geo_point.long == 51.4

    all_users = await service.list_nearby_users(latitude=35.7, longitude=51.4, online_only=False)
    assert all_users["count"] == 2
    with pytest.raises(ValidationError):
        await service.list_nearby_users(latitude=100, longitude=0)
