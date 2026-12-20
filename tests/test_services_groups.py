import pytest
from telethon import functions, types

from telegram_mcp.errors import ValidationError
from telegram_mcp.services.groups import GroupsService
from tests.fakes import (
    ChannelParticipant,
    ChannelParticipantAdmin,
    ChannelParticipantCreator,
    FakeParticipantUser,
    make_channel,
    make_chat,
    make_user,
)


def setup_entities(client):
    user1 = make_user(user_id=1, first_name="Ali", username="ali")
    user2 = make_user(user_id=2, first_name="Sara", username="sara")
    user3 = make_user(user_id=3, first_name="Reza", username="reza")
    group = make_chat(chat_id=5, title="Family")
    channel = make_channel(10, "News", username="news", broadcast=True)
    supergroup = make_channel(11, "Talk", username="talkgroup", broadcast=False, megagroup=True)
    for entity, *aliases in (
        (user1, "ali"),
        (user2, "sara"),
        (user3, "reza"),
        (group, "family"),
        (channel, "news"),
        (supergroup, "talk"),
    ):
        client.add_entity(entity, *aliases)

    client.participants[10] = [
        FakeParticipantUser(user1, ChannelParticipantCreator("Owner")),
        FakeParticipantUser(user2, ChannelParticipantAdmin("Moderator")),
        FakeParticipantUser(user3, ChannelParticipant()),
    ]
    client.participants[5] = [
        FakeParticipantUser(user1, ChannelParticipantCreator("Owner")),
        FakeParticipantUser(user2, ChannelParticipantAdmin("Moderator")),
        FakeParticipantUser(user3, ChannelParticipant()),
    ]
    return user1, user2, user3, group, channel, supergroup


async def test_create_group(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = GroupsService(fake_manager)
    result = await service.create_group(title="New Group", user_ids=["ali", "sara"])
    assert result["chat"]["id"] == 77
    assert result["chat"]["title"] == "New Group"
    assert result["requested_members"] == 2

    request = fake_client.requests[-1]
    assert isinstance(request, functions.messages.CreateChatRequest)
    assert request.title == "New Group"
    assert [user.user_id for user in request.users] == [1, 2]
    assert all(isinstance(user, types.InputUser) for user in request.users)

    with pytest.raises(ValidationError):
        await service.create_group(title="  ", user_ids=["ali"])
    with pytest.raises(ValidationError):
        await service.create_group(title="x" * 129, user_ids=["ali"])
    with pytest.raises(ValidationError):
        await service.create_group(title="ok", user_ids=[])
    with pytest.raises(ValidationError):
        await service.create_group(title="ok", user_ids=["news"])


async def test_create_channel_broadcast_and_public_username(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = GroupsService(fake_manager)
    result = await service.create_channel(title="My Channel", about="About", username="@my_channel")
    assert result["chat"]["id"] == 88
    assert result["chat"]["type"] == "channel"
    assert result["chat"]["username"] == "my_channel"

    create_request, username_request = fake_client.requests[-2:]
    assert isinstance(create_request, functions.channels.CreateChannelRequest)
    assert create_request.broadcast is True
    assert create_request.megagroup is False
    assert create_request.about == "About"
    assert isinstance(username_request, functions.channels.UpdateUsernameRequest)
    assert username_request.username == "my_channel"
    assert username_request.channel.channel_id == 88


async def test_create_supergroup(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = GroupsService(fake_manager)
    result = await service.create_channel(title="My Group", megagroup=True)
    assert result["chat"]["type"] == "supergroup"
    request = fake_client.requests[-1]
    assert isinstance(request, functions.channels.CreateChannelRequest)
    assert request.megagroup is True
    assert request.broadcast is False

    with pytest.raises(ValidationError):
        await service.create_channel(title="x", username="bad username")
    with pytest.raises(ValidationError):
        await service.create_channel(title="x", about="a" * 256)


async def test_add_members_to_channel_and_group(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = GroupsService(fake_manager)

    result = await service.add_members(chat="news", user_ids=["ali", "2"])
    assert result["added_count"] == 2
    request = fake_client.requests[-1]
    assert isinstance(request, functions.channels.InviteToChannelRequest)
    assert isinstance(request.channel, types.InputChannel)
    assert request.channel.channel_id == 10
    assert [user.user_id for user in request.users] == [1, 2]

    result = await service.add_members(chat="family", user_ids=["sara", "reza"])
    assert result["added_count"] == 2
    add_requests = [r for r in fake_client.requests[-2:] if isinstance(r, functions.messages.AddChatUserRequest)]
    assert len(add_requests) == 2
    assert [r.chat_id for r in add_requests] == [5, 5]
    assert [r.user_id.user_id for r in add_requests] == [2, 3]

    with pytest.raises(ValidationError):
        await service.add_members(chat="ali", user_ids=["sara"])
    with pytest.raises(ValidationError):
        await service.add_members(chat="news", user_ids=[])


async def test_remove_member(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = GroupsService(fake_manager)
    result = await service.remove_member(chat="news", user_id="2")
    assert result["removed"] is True
    kick = [c for c in fake_client.calls if c[0] == "kick_participant"][-1]
    assert kick[1][1] == 2


async def test_promote_member_broadcast_supergroup_and_group(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = GroupsService(fake_manager)

    result = await service.promote_member(chat="news", user_id="sara", rank="Editor")
    assert result["promoted"] is True
    assert result["rank"] == "Editor"
    request = fake_client.requests[-1]
    assert isinstance(request, functions.channels.EditAdminRequest)
    assert request.rank == "Editor"
    assert request.user_id.user_id == 2
    assert request.channel.channel_id == 10
    assert request.admin_rights.post_messages is True
    assert request.admin_rights.edit_messages is True
    assert request.admin_rights.change_info is True
    assert request.admin_rights.add_admins is False

    await service.promote_member(chat="talk", user_id="reza", pin_messages=False)
    request = fake_client.requests[-1]
    assert isinstance(request, functions.channels.EditAdminRequest)
    assert request.admin_rights.post_messages is None
    assert request.admin_rights.edit_messages is None
    assert request.admin_rights.pin_messages is False

    await service.promote_member(chat="family", user_id="reza", rank="Helper")
    edit_admin = [c for c in fake_client.calls if c[0] == "edit_admin"][-1]
    assert edit_admin[1][1] == "reza"
    assert edit_admin[2] == {"is_admin": True, "title": "Helper"}

    with pytest.raises(ValidationError):
        await service.promote_member(chat="news", user_id="sara", rank="x" * 17)
    with pytest.raises(ValidationError):
        await service.promote_member(chat="ali", user_id="sara")


async def test_demote_member(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = GroupsService(fake_manager)

    result = await service.demote_member(chat="news", user_id="sara")
    assert result["demoted"] is True
    request = fake_client.requests[-1]
    assert isinstance(request, functions.channels.EditAdminRequest)
    assert request.admin_rights.delete_messages is None
    assert request.admin_rights.pin_messages is None
    assert request.rank == ""

    await service.demote_member(chat="family", user_id="sara")
    request = fake_client.requests[-1]
    assert isinstance(request, functions.messages.EditChatAdminRequest)
    assert request.chat_id == 5
    assert request.user_id.user_id == 2
    assert request.is_admin is False

    with pytest.raises(ValidationError):
        await service.demote_member(chat="ali", user_id="sara")


async def test_leave_chat_variants(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = GroupsService(fake_manager)

    result = await service.leave_chat(chat="news")
    assert result["left"] is True
    request = fake_client.requests[-1]
    assert isinstance(request, functions.channels.LeaveChannelRequest)
    assert request.channel.channel_id == 10

    result = await service.leave_chat(chat="family")
    assert result["left"] is True
    request = fake_client.requests[-1]
    assert isinstance(request, functions.messages.DeleteChatUserRequest)
    assert request.chat_id == 5
    assert isinstance(request.user_id, types.InputUserSelf)

    with pytest.raises(ValidationError) as info:
        await service.leave_chat(chat="ali")
    assert "خصوصی" in info.value.message


async def test_join_chat_private_and_public_links(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = GroupsService(fake_manager)

    result = await service.join_chat(invite_link="https://t.me/+AbCdEfGh12")
    assert result["joined"] is True
    assert result["already_member"] is False
    assert result["chat"]["id"] == 300
    request = fake_client.requests[-1]
    assert isinstance(request, functions.messages.ImportChatInviteRequest)
    assert request.hash == "AbCdEfGh12"

    await service.join_chat(invite_link="t.me/joinchat/AbCdEfGh12")
    assert fake_client.requests[-1].hash == "AbCdEfGh12"

    await service.join_chat(invite_link="AbCdEfGh12")
    assert fake_client.requests[-1].hash == "AbCdEfGh12"

    fake_client.join_result_chat = make_channel(301, "Public Chat", username="public_chat")
    fake_client.add_entity(fake_client.join_result_chat, "public_chat")
    result = await service.join_chat(invite_link="https://t.me/public_chat")
    assert result["chat"]["id"] == 301
    request = fake_client.requests[-1]
    assert isinstance(request, functions.channels.JoinChannelRequest)
    assert request.channel.channel_id == 301

    result = await service.join_chat(invite_link="@public_chat")
    assert result["already_member"] is False
    assert isinstance(fake_client.requests[-1], functions.channels.JoinChannelRequest)


async def test_join_chat_already_member_and_invalid_links(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = GroupsService(fake_manager)
    fake_client.already_participant = True
    fake_client.join_result_chat = make_channel(301, "Public Chat", username="public_chat")
    fake_client.add_entity(fake_client.join_result_chat, "public_chat")

    result = await service.join_chat(invite_link="https://t.me/+AbCdEfGh12")
    assert result["joined"] is True
    assert result["already_member"] is True
    assert result["chat"]["id"] == 301
    assert isinstance(fake_client.requests[-1], functions.messages.CheckChatInviteRequest)

    result = await service.join_chat(invite_link="https://t.me/public_chat")
    assert result["already_member"] is True
    assert result["chat"]["id"] == 301

    for bad in (
        "",
        "https://example.com/+AbCdEfGh12",
        "https://t.me/",
        "not a valid link",
        "https://t.me/+bad hash!",
    ):
        with pytest.raises(ValidationError):
            await service.join_chat(invite_link=bad)

    fake_client.add_entity(make_user(user_id=4, username="ali_user"), "ali_user")
    with pytest.raises(ValidationError) as info:
        await service.join_chat(invite_link="@ali_user")  # a user, not a channel or group
    assert "کانال یا گروه" in info.value.message


async def test_list_and_search_members(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = GroupsService(fake_manager)

    result = await service.list_members(chat="news", limit=10)
    assert result["count"] == 3
    assert [m["role"] for m in result["members"]] == ["creator", "admin", "member"]
    assert result["members"][0]["rank"] == "Owner"
    assert result["members"][1]["admin_rights"]["delete_messages"] is True

    admins = await service.list_members(chat="news", only_admins=True)
    assert [m["id"] for m in admins["members"]] == [1, 2]
    call = [c for c in fake_client.calls if c[0] == "get_participants"][-1]
    assert isinstance(call[2]["filter"], types.ChannelParticipantsAdmins)

    found = await service.search_members(chat="news", query="sara", limit=5)
    assert found["count"] == 1
    assert found["members"][0]["username"] == "sara"
    assert found["query"] == "sara"

    chat_admins = await service.list_members(chat="family", limit=1, only_admins=True)
    assert len(chat_admins["members"]) == 1
    assert chat_admins["members"][0]["role"] == "creator"

    filtered = await service.list_members(chat="news", search="sara")
    assert [m["id"] for m in filtered["members"]] == [2]

    with pytest.raises(ValidationError):
        await service.list_members(chat="ali")
    with pytest.raises(ValidationError):
        await service.search_members(chat="news", query=" ")
    with pytest.raises(ValidationError):
        await service.list_members(chat="news", limit=0)
