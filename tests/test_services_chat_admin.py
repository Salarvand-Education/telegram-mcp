from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from telethon import functions, types

from telegram_mcp.errors import MediaError, ValidationError
from telegram_mcp.services.chat_admin import ChatAdminService
from tests.fakes import FakeMessage, make_channel, make_chat, make_user, now_utc


def setup_entities(client):
    me = make_user(user_id=999, first_name="Me", username="me_user", is_self=True)
    user = make_user(user_id=2, first_name="Sara", username="sara")
    channel = make_channel(10, "News", username="news", broadcast=False, megagroup=True)
    group = make_chat(5, "Family")
    for entity, *aliases in ((me, "me"), (user, "sara"), (channel, "news"), (group, "family")):
        client.add_entity(entity, *aliases)
    client.me = me
    return me, user, channel, group


def last_request(client, cls):
    matches = [request for request in client.requests if isinstance(request, cls)]
    assert matches, f"no request of type {cls.__name__}"
    return matches[-1]


def make_invite(link="https://t.me/+abc", *, date=None, revoked=False, usage=0):
    return types.ChatInviteExported(
        link=link,
        admin_id=999,
        date=date or now_utc(),
        revoked=revoked,
        permanent=False,
        usage_limit=10,
        usage=usage,
        requested=1,
    )


async def test_notifications_get_mute_unmute(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = ChatAdminService(fake_manager)
    fake_client.notify_settings = SimpleNamespace(
        mute_until=now_utc() + timedelta(days=2), silent=True, show_previews=False
    )
    info = await service.get_chat_notifications(chat="news")
    assert info["muted"] is True
    assert info["silent"] is True
    assert info["show_previews"] is False

    until = (now_utc() + timedelta(days=5)).isoformat()
    muted = await service.set_chat_mute(chat="news", muted=True, until=until, silent=True)
    assert muted["muted"] is True
    assert muted["silent"] is True
    request = last_request(fake_client, functions.account.UpdateNotifySettingsRequest)
    assert request.settings.mute_until is not None
    assert request.peer.peer.channel_id == 10

    unmuted = await service.set_chat_mute(chat="news", muted=False)
    assert unmuted["muted"] is False
    request = last_request(fake_client, functions.account.UpdateNotifySettingsRequest)
    assert request.settings.mute_until.year == 1970

    long_mute = await service.set_chat_mute(chat="news", muted=True)
    assert long_mute["mute_until"] == "forever"

    with pytest.raises(ValidationError):
        await service.set_chat_mute(
            chat="news", muted=True, until="2020-01-01T00:00:00Z"
        )


async def test_admin_log_and_pagination(fake_client, fake_manager) -> None:
    _, user, _, _ = setup_entities(fake_client)
    service = ChatAdminService(fake_manager)
    fake_client.admin_log_users = [user]
    fake_client.admin_log_events = [
        SimpleNamespace(
            id=50,
            date=now_utc(),
            user_id=2,
            action=types.ChannelAdminLogEventActionChangeTitle(prev_value="A", new_value="B"),
        ),
        SimpleNamespace(
            id=49,
            date=now_utc() - timedelta(hours=1),
            user_id=2,
            action=types.ChannelAdminLogEventActionParticipantJoin(),
        ),
    ]
    result = await service.get_admin_log(
        chat="news",
        limit=1,
        query="title",
        admins=["sara"],
        events=["info", "join"],
    )
    assert result["count"] == 1
    assert result["has_more"] is True
    assert result["next_max_id"] == 50
    assert result["events"][0]["action_type"] == "ChannelAdminLogEventActionChangeTitle"
    assert result["events"][0]["action"]["new_value"] == "B"
    assert result["events"][0]["user"]["id"] == 2
    request = last_request(fake_client, functions.channels.GetAdminLogRequest)
    assert request.q == "title"
    assert isinstance(request.events_filter, types.ChannelAdminLogEventsFilter)
    assert request.events_filter.info is True
    assert request.admins and request.admins[0].user_id == 2

    with pytest.raises(ValidationError):
        await service.get_admin_log(chat="news", events=["not-an-event"])
    with pytest.raises(ValidationError):
        await service.get_admin_log(chat="news", limit=0)


async def test_invite_link_management(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = ChatAdminService(fake_manager)
    future = (now_utc() + timedelta(days=10)).isoformat()
    created = await service.create_invite_link(
        chat="news",
        title="Campaign",
        expire_date=future,
        usage_limit=5,
        request_needed=True,
    )
    assert created["created"] is True
    assert created["invite"]["link"] == "https://t.me/+invite123"
    request = last_request(fake_client, functions.messages.ExportChatInviteRequest)
    assert request.title == "Campaign"
    assert request.usage_limit == 5
    assert request.request_needed is True

    with pytest.raises(ValidationError):
        await service.create_invite_link(chat="news", expire_date="2020-01-01T00:00:00Z")
    with pytest.raises(ValidationError):
        await service.create_invite_link(chat="news", usage_limit=0)
    with pytest.raises(ValidationError):
        await service.create_invite_link(chat="news", title="x" * 33)

    fake_client.exported_invites = [
        make_invite("https://t.me/+one"),
        make_invite("https://t.me/+two", date=now_utc() - timedelta(days=1)),
        make_invite("https://t.me/+three", date=now_utc() - timedelta(days=2)),
    ]
    listed = await service.list_invite_links(chat="news", limit=2)
    assert listed["count"] == 2
    assert listed["has_more"] is True
    assert listed["next_offset_link"] == "https://t.me/+two"
    assert listed["next_offset_date"] is not None
    request = last_request(fake_client, functions.messages.GetExportedChatInvitesRequest)
    assert request.limit == 3
    assert isinstance(request.admin_id, types.InputUserSelf)

    revoked = await service.revoke_invite_link(chat="news", link="https://t.me/+one")
    assert revoked["revoked"] is True
    request = last_request(fake_client, functions.messages.EditExportedChatInviteRequest)
    assert request.revoked is True

    deleted = await service.delete_invite_link(chat="news", link="https://t.me/+one")
    assert deleted["deleted"] is True
    assert isinstance(
        last_request(fake_client, functions.messages.DeleteExportedChatInviteRequest),
        functions.messages.DeleteExportedChatInviteRequest,
    )
    with pytest.raises(ValidationError):
        await service.revoke_invite_link(chat="news", link=" ")


async def test_join_requests_and_ban_management(fake_client, fake_manager) -> None:
    _, user, _, _ = setup_entities(fake_client)
    service = ChatAdminService(fake_manager)

    approved = await service.approve_join_request(chat="news", user="sara")
    assert approved["approved"] is True
    request = last_request(fake_client, functions.messages.HideChatJoinRequestRequest)
    assert request.approved is True
    assert request.user_id.user_id == 2

    rejected = await service.reject_join_request(chat="news", user="sara")
    assert rejected["approved"] is False
    request = last_request(fake_client, functions.messages.HideChatJoinRequestRequest)
    assert request.approved is False

    all_approved = await service.approve_all_join_requests(chat="news", link="https://t.me/+x")
    assert all_approved["approved_all"] is True
    request = last_request(fake_client, functions.messages.HideAllChatJoinRequestsRequest)
    assert request.approved is True
    assert request.link == "https://t.me/+x"

    rights = types.ChatBannedRights(until_date=None, view_messages=True, send_messages=True)
    banned_participant = types.ChannelParticipantBanned(
        peer=types.PeerUser(user_id=2),
        kicked_by=999,
        date=now_utc(),
        banned_rights=rights,
    )
    fake_client.banned_participants = [banned_participant]
    fake_client.banned_users = [user]
    banned = await service.list_banned_members(chat="news", mode="banned", limit=10)
    assert banned["count"] == 1
    assert banned["members"][0]["role"] == "kicked"
    assert banned["members"][0]["user"]["id"] == 2
    assert banned["members"][0]["restrictions"]["view_messages"] is True
    request = last_request(fake_client, functions.channels.GetParticipantsRequest)
    assert isinstance(request.filter, types.ChannelParticipantsBanned)

    await service.list_banned_members(chat="news", mode="kicked")
    request = last_request(fake_client, functions.channels.GetParticipantsRequest)
    assert isinstance(request.filter, types.ChannelParticipantsKicked)
    with pytest.raises(ValidationError):
        await service.list_banned_members(chat="news", mode="unknown")

    until = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    result = await service.ban_member(chat="news", user="sara", until_date=until)
    assert result["banned"] is True
    request = last_request(fake_client, functions.channels.EditBannedRequest)
    assert request.banned_rights.view_messages is True
    assert request.banned_rights.send_messages is True
    assert request.banned_rights.until_date is not None

    unbanned = await service.unban_member(chat="news", user="sara")
    assert unbanned["unbanned"] is True
    request = last_request(fake_client, functions.channels.EditBannedRequest)
    assert request.banned_rights.view_messages is False
    with pytest.raises(ValidationError):
        await service.ban_member(chat="news", user="sara", until_date="2020-01-01T00:00:00Z")


async def test_chat_photo_and_supergroup_info(fake_client, fake_manager, tmp_path: Path) -> None:
    _, _, channel, group = setup_entities(fake_client)
    service = ChatAdminService(fake_manager)
    image = tmp_path / "photo.jpg"
    image.write_bytes(b"fake-photo")

    updated = await service.set_chat_photo(chat="news", file_path=str(image))
    assert updated["updated"] is True
    assert updated["chat_type"] == "supergroup"
    request = last_request(fake_client, functions.channels.EditPhotoRequest)
    assert isinstance(request.photo, types.InputChatUploadedPhoto)
    assert request.photo.file is not None

    updated_group = await service.set_chat_photo(chat="family", file_path=str(image))
    assert updated_group["updated"] is True
    assert isinstance(
        last_request(fake_client, functions.messages.EditChatPhotoRequest),
        functions.messages.EditChatPhotoRequest,
    )
    with pytest.raises(ValidationError):
        await service.set_chat_photo(chat="sara", file_path=str(image))
    with pytest.raises(MediaError):
        await service.set_chat_photo(chat="news", file_path=str(tmp_path / "missing.jpg"))

    fake_client.group_call_ref = types.InputGroupCall(id=77, access_hash=88)
    info = await service.get_supergroup_info(chat="news")
    assert info["chat"]["about"] == "Channel about"
    assert info["supergroup"]["participants_count"] == 123
    assert info["supergroup"]["is_megagroup"] == 1 or info["supergroup"]["is_megagroup"] is True
    assert info["supergroup"]["call"]["id"] == 77
    with pytest.raises(ValidationError):
        await service.get_supergroup_info(chat="sara")
