import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest
from telethon import errors, functions, types

from telegram_mcp.config import Settings
from telegram_mcp.errors import ConfigError, MediaError, ValidationError, translate_error
from telegram_mcp.services.account_extra import AccountExtraService
from telegram_mcp.services.cache import TTLCache
from telegram_mcp.services.chats import ChatsService
from telegram_mcp.services.interactions import InteractionsService
from telegram_mcp.services.messages import MessagesService
from telegram_mcp.services.rate_limit import SendRateLimiter, wait_for_send_slot
from telegram_mcp.services.users import UsersService
from tests.fakes import FakeDialog, FakeMessage, make_channel, make_user, now_utc


def setup_entities(client):
    me = make_user(user_id=999, first_name="Me", username="me_user", is_self=True)
    user = make_user(user_id=2, first_name="Sara", username="sara")
    channel = make_channel(10, "News", username="news", broadcast=True)
    for entity, *aliases in ((me, "me"), (user, "sara"), (channel, "news")):
        client.add_entity(entity, *aliases)
    client.me = me
    return me, user, channel


def last_request(client, cls):
    matches = [request for request in client.requests if isinstance(request, cls)]
    assert matches, f"no request of type {cls.__name__}"
    return matches[-1]


def make_photo(photo_id: int):
    return SimpleNamespace(
        id=photo_id,
        access_hash=700 + photo_id,
        file_reference=b"ref",
        dc_id=2,
        date=now_utc(),
        sizes=[],
    )


async def test_reaction_users_and_remove(fake_client, fake_manager) -> None:
    _, user, _ = setup_entities(fake_client)
    service = InteractionsService(fake_manager)
    fake_client.reaction_list = SimpleNamespace(
        count=2,
        reactions=[
            types.MessagePeerReaction(
                peer_id=types.PeerUser(user_id=2),
                date=now_utc(),
                reaction=types.ReactionEmoji(emoticon="👍"),
                big=True,
                unread=False,
                my=False,
            ),
            SimpleNamespace(
                peer_id=types.PeerUser(user_id=999),
                date=now_utc(),
                reaction=types.ReactionEmoji(emoticon="❤️"),
                big=False,
                unread=False,
                my=True,
            ),
        ],
        users=[user],
        chats=[],
        next_offset="next-cursor",
    )
    result = await service.get_reaction_users(
        chat="news", message_id=7, reaction="👍", limit=50, offset="prev"
    )
    assert result["count"] == 2
    assert result["total"] == 2
    assert result["has_more"] is True
    assert result["next_offset"] == "next-cursor"
    assert result["reactions"][0]["reaction"] == "👍"
    assert result["reactions"][0]["user"]["id"] == 2
    assert result["reactions"][0]["big"] is True
    assert result["reactions"][1]["my"] is True
    request = last_request(fake_client, functions.messages.GetMessageReactionsListRequest)
    assert request.id == 7
    assert isinstance(request.reaction, types.ReactionEmoji)
    assert request.reaction.emoticon == "👍"
    assert request.offset == "prev"

    removed = await service.remove_reaction(chat="news", message_id=7)
    assert removed["removed"] is True
    request = last_request(fake_client, functions.messages.SendReactionRequest)
    assert request.reaction == []
    with pytest.raises(ValidationError):
        await service.get_reaction_users(chat="news", message_id=7, limit=0)


async def test_profile_photo_and_2fa_status(fake_client, fake_manager, tmp_path: Path) -> None:
    setup_entities(fake_client)
    service = AccountExtraService(fake_manager)
    image = tmp_path / "avatar.jpg"
    image.write_bytes(b"avatar-bytes")

    fake_client.profile_photos = [make_photo(601), make_photo(602)]
    updated = await service.set_profile_photo(file_path=str(image))
    assert updated["updated"] is True
    assert updated["photo"]["id"] == "601"
    assert any(item.endswith("avatar.jpg") for item in fake_client.uploaded_files)
    assert isinstance(
        last_request(fake_client, functions.photos.UploadProfilePhotoRequest),
        functions.photos.UploadProfilePhotoRequest,
    )
    with pytest.raises(MediaError):
        await service.set_profile_photo(file_path=str(tmp_path / "missing.jpg"))

    deleted = await service.delete_profile_photo(photo_id="602")
    assert deleted["deleted"] is True
    assert deleted["photo_id"] == "602"
    request = last_request(fake_client, functions.photos.DeletePhotosRequest)
    assert len(request.id) == 1
    assert request.id[0].id == 602
    assert request.id[0].access_hash == 1302

    latest = await service.delete_profile_photo()
    assert latest["photo_id"] == "601"
    with pytest.raises(ValidationError):
        await service.delete_profile_photo(photo_id="999")
    fake_client.profile_photos = []
    with pytest.raises(MediaError):
        await service.delete_profile_photo()

    status = await service.get_2fa_status()
    assert status["enabled"] is True
    assert status["hint"] == "my hint"
    assert status["has_recovery"] is True
    assert status["read_only"] is True
    assert "srp" not in str(status).lower() and "secure_random" not in str(status).lower()

    fake_client.password_info = SimpleNamespace(
        has_password=False,
        hint=None,
        has_recovery=False,
        has_secure_values=False,
        email_unconfirmed_pattern=None,
        pending_reset_date=None,
    )
    disabled = await service.get_2fa_status()
    assert disabled["enabled"] is False

    info = await service.get_account_info()
    assert info["account"]["username"] == "me_user"
    assert info["account"]["security"]["two_factor_enabled"] is False
    assert info["account"]["first_name"] == "Me"


async def test_short_term_cache_hit_expiry_and_invalidation(fake_client, fake_manager) -> None:
    user, channel, _ = setup_entities(fake_client)
    dialogs = [
        FakeDialog(channel, last_message=FakeMessage(90, text="news", sender=channel)),
        FakeDialog(user, last_message=FakeMessage(80, text="hello", sender=user)),
    ]
    fake_client.dialogs = dialogs
    service = ChatsService(fake_manager)

    first = await service.list_chats(limit=1)
    calls_after_first = len([c for c in fake_client.calls if c[0] == "iter_dialogs"])
    second = await service.list_chats(limit=1)
    calls_after_second = len([c for c in fake_client.calls if c[0] == "iter_dialogs"])
    assert calls_after_second == calls_after_first
    assert second == first

    await service.archive_chat(chat="sara", archived=True)
    await service.list_chats(limit=1)
    assert len([c for c in fake_client.calls if c[0] == "iter_dialogs"]) > calls_after_second

    fake_client.search_users_result = [user]
    users = UsersService(fake_manager)
    await users.search_users(query="sara", limit=5)
    await users.search_users(query="sara", limit=5)
    assert len([r for r in fake_client.requests if isinstance(r, functions.contacts.SearchRequest)]) == 1

    now = [100.0]
    cache = TTLCache(5, clock=lambda: now[0])
    cache.set("k", {"value": 1})
    assert cache.get("k") == {"value": 1}
    now[0] = 106.0
    from telegram_mcp.services.cache import is_cache_miss

    assert is_cache_miss(cache.get("k"))
    cache.set("chats:x", 1)
    cache.invalidate("chats:")
    assert is_cache_miss(cache.get("chats:x"))
    disabled = TTLCache(0)
    disabled.set("a", 1)
    assert is_cache_miss(disabled.get("a"))


async def test_send_rate_limiter_queue_and_integration(fake_client, fake_manager) -> None:
    now = [0.0]
    waits: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        waits.append(seconds)
        now[0] += seconds

    limiter = SendRateLimiter(2.0, clock=lambda: now[0], sleep=fake_sleep)
    assert await limiter.acquire() == 0.0
    assert await limiter.acquire() == pytest.approx(0.5)
    assert await limiter.acquire() == pytest.approx(0.5)
    assert waits == [0.5, 0.5]

    async def fake_sleep_clock(seconds: float) -> None:
        await asyncio.sleep(seconds)

    fast = SendRateLimiter(100.0, sleep=fake_sleep_clock)
    results = await asyncio.gather(*(fast.acquire() for _ in range(3)))
    assert len(results) == 3
    disabled = SendRateLimiter(0)
    assert await disabled.acquire() == 0.0
    assert await wait_for_send_slot(SimpleNamespace()) == 0.0

    setup_entities(fake_client)
    acquired: list[int] = []

    class DummyLimiter:
        async def acquire(self) -> float:
            acquired.append(1)
            return 0.0

    fake_manager.send_rate_limiter = DummyLimiter()
    messages = MessagesService(fake_manager)
    sent = await messages.send_message(chat="news", text="queued", noforwards=True)
    assert sent["message"]["text"] == "queued"
    assert acquired == [1]
    call = [c for c in fake_client.calls if c[0] == "send_message"][-1]
    assert call[2]["noforwards"] is True


async def test_config_cache_and_rate_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in (
        "TELEGRAM_CACHE_TTL_SECONDS",
        "TELEGRAM_SEND_RATE_PER_SECOND",
        "TELEGRAM_FLOOD_SLEEP_THRESHOLD",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("TELEGRAM_API_ID", "12345")
    monkeypatch.setenv("TELEGRAM_API_HASH", "hash")
    settings = Settings.from_env(load_dotenv_file=False)
    assert settings.cache_ttl_seconds == 30
    assert settings.send_rate_per_second == 20.0

    monkeypatch.setenv("TELEGRAM_CACHE_TTL_SECONDS", "0")
    monkeypatch.setenv("TELEGRAM_SEND_RATE_PER_SECOND", "0")
    settings = Settings.from_env(load_dotenv_file=False)
    assert settings.cache_ttl_seconds == 0
    assert settings.send_rate_per_second == 0.0

    monkeypatch.setenv("TELEGRAM_CACHE_TTL_SECONDS", "bad")
    with pytest.raises(ConfigError):
        Settings.from_env(load_dotenv_file=False)
    monkeypatch.setenv("TELEGRAM_CACHE_TTL_SECONDS", "30")
    monkeypatch.setenv("TELEGRAM_SEND_RATE_PER_SECOND", "-1")
    with pytest.raises(ConfigError):
        Settings.from_env(load_dotenv_file=False)
    monkeypatch.setenv("TELEGRAM_SEND_RATE_PER_SECOND", "5000")
    with pytest.raises(ConfigError):
        Settings.from_env(load_dotenv_file=False)


def test_new_common_errors_have_persian_messages() -> None:
    blocked = translate_error(errors.UserBlockedError(request=None))
    assert blocked.code == "USER_BLOCKED"
    assert "مسدود" in blocked.message
    caption = translate_error(errors.MediaCaptionTooLongError(request=None))
    assert caption.code == "CAPTION_TOO_LONG"
    assert caption.hint
    admin = translate_error(errors.AdminRankInvalidError(request=None))
    assert admin.code == "ADMIN_RANK_INVALID"
    invite = translate_error(errors.InviteHashExpiredError(request=None))
    assert invite.code == "INVITE_EXPIRED"
