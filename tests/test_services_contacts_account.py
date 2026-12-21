from types import SimpleNamespace

import pytest
from telethon import functions, types

from telegram_mcp.errors import ValidationError
from telegram_mcp.services.account_extra import AccountExtraService
from telegram_mcp.services.contacts import ContactsService
from tests.fakes import FakeDialog, make_channel, make_user, now_utc


def setup_entities(client):
    ali = make_user(user_id=1, username="ali", first_name="Ali", last_name="Rezaei")
    sara = make_user(user_id=2, username="sara", first_name="Sara", last_name="Ahmadi")
    channel = make_channel(10, "News", username="news", broadcast=True)
    for entity, *aliases in ((ali, "ali"), (sara, "sara"), (channel, "news")):
        client.add_entity(entity, *aliases)
    return ali, sara, channel


def last_request(client, cls):
    matches = [request for request in client.requests if isinstance(request, cls)]
    assert matches, f"no request of type {cls.__name__}"
    return matches[-1]


async def test_list_add_delete_contacts(fake_client, fake_manager) -> None:
    ali, sara, channel = setup_entities(fake_client)
    service = ContactsService(fake_manager)
    fake_client.contacts_users = [ali, sara]

    page = await service.list_contacts(limit=1)
    assert page["count"] == 1
    assert page["total"] == 2
    assert page["has_more"] is True
    assert page["next_offset"] == 1
    assert page["contacts"][0]["id"] == 1

    filtered = await service.list_contacts(search="SARA")
    assert filtered["count"] == 1
    assert filtered["contacts"][0]["id"] == 2

    fake_client.import_contacts_users = [sara]
    added_phone = await service.add_contact(
        phone="+98 912 000 0000", first_name="Sara", last_name="Ahmadi"
    )
    assert added_phone["added"] is True
    assert added_phone["method"] == "phone"
    assert added_phone["count"] == 1
    request = last_request(fake_client, functions.contacts.ImportContactsRequest)
    contact = request.contacts[0]
    assert contact.phone == "+989120000000"
    assert contact.first_name == "Sara"

    added_user = await service.add_contact(user="ali")
    assert added_user["added"] is True
    assert added_user["method"] == "user"
    assert added_user["first_name"] == "Ali"
    request = last_request(fake_client, functions.contacts.AddContactRequest)
    assert request.id.user_id == 1
    assert request.first_name == "Ali"
    assert request.last_name == "Rezaei"

    deleted = await service.delete_contact(user="ali")
    assert deleted["deleted"] is True
    request = last_request(fake_client, functions.contacts.DeleteContactsRequest)
    assert request.id[0].user_id == 1

    with pytest.raises(ValidationError):
        await service.add_contact()
    with pytest.raises(ValidationError):
        await service.add_contact(phone="+989120000000")
    with pytest.raises(ValidationError):
        await service.add_contact(user="news")
    with pytest.raises(ValidationError):
        await service.add_contact(phone="not-a-phone", first_name="X")


async def test_block_unblock_blocked_and_deleted(fake_client, fake_manager) -> None:
    ali, sara, channel = setup_entities(fake_client)
    service = ContactsService(fake_manager)

    blocked = await service.block_contact(user="ali")
    assert blocked["blocked"] is True
    assert last_request(fake_client, functions.contacts.BlockRequest).id.user_id == 1
    unblocked = await service.unblock_contact(user="ali")
    assert unblocked["unblocked"] is True
    assert last_request(fake_client, functions.contacts.UnblockRequest).id.user_id == 1
    with pytest.raises(ValidationError):
        await service.block_contact(user="news")

    fake_client.blocked_peers = [
        types.PeerBlocked(peer_id=types.PeerUser(1), date=now_utc()),
        types.PeerBlocked(peer_id=types.PeerUser(2), date=now_utc()),
    ]
    fake_client.blocked_users = [ali]
    page = await service.list_blocked_contacts(limit=1)
    assert page["count"] == 1
    assert page["has_more"] is True
    assert page["next_offset"] == 1
    assert page["blocked"][0]["user"]["id"] == 1
    request = last_request(fake_client, functions.contacts.GetBlockedRequest)
    assert request.limit == 2

    deleted_user = types.User(id=50, deleted=True, first_name="Deleted", access_hash=1)
    fake_client.add_entity(deleted_user)
    fake_client.dialogs = [
        FakeDialog(deleted_user),
        FakeDialog(ali),
        FakeDialog(sara, archived=True),
    ]
    accounts = await service.list_deleted_accounts()
    assert accounts["count"] == 1
    assert accounts["accounts"][0]["id"] == 50
    assert accounts["has_more"] is False
    with pytest.raises(ValidationError):
        await service.list_deleted_accounts(offset=-1)


async def test_account_info_sessions_and_profile(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = AccountExtraService(fake_manager)

    info = await service.get_account_info()
    assert info["user"]["id"] == 999
    assert info["user"]["about"] == "Bio text"
    assert info["account"]["username"] == "me_user"

    current = SimpleNamespace(
        hash=111,
        device_model="Phone",
        platform="Android",
        system_version="14",
        api_id=12345,
        app_name="Telegram",
        app_version="10",
        date_created=now_utc(),
        date_active=now_utc(),
        ip="1.2.3.4",
        country="IR",
        region="Tehran",
        current=True,
        official_app=True,
        password_pending=False,
        call_requests_disabled=False,
        encrypted_requests_disabled=False,
    )
    other = SimpleNamespace(**{**vars(current), "hash": 222, "device_model": "Desktop", "current": False})
    fake_client.authorizations = [current, other]

    sessions = await service.list_active_sessions(limit=1)
    assert sessions["count"] == 1
    assert sessions["total"] == 2
    assert sessions["has_more"] is True
    assert sessions["sessions"][0]["hash"] == "111"
    assert sessions["sessions"][0]["current"] is True

    logged_out = await service.logout_session(session_hash="222")
    assert logged_out["logged_out"] is True
    request = last_request(fake_client, functions.account.ResetAuthorizationRequest)
    assert request.hash == 222
    with pytest.raises(ValidationError):
        await service.logout_session(session_hash="abc")
    with pytest.raises(ValidationError):
        await service.logout_session(session_hash="0")

    others = await service.logout_other_sessions()
    assert others["logged_out_others"] is True
    assert others["terminated_hashes"] == ["222"]
    assert others["terminated_count"] == 1

    updated = await service.update_profile(first_name="New Name", about="New bio")
    assert updated["updated"] is True
    assert updated["user"]["first_name"] == "New Name"
    request = last_request(fake_client, functions.account.UpdateProfileRequest)
    assert request.first_name == "New Name"
    assert request.about == "New bio"
    assert request.last_name is None

    with pytest.raises(ValidationError):
        await service.update_profile()
    with pytest.raises(ValidationError):
        await service.update_profile(first_name=" ")
    with pytest.raises(ValidationError):
        await service.update_profile(about="x" * 71)
