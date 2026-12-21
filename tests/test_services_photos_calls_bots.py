from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from telethon import functions, types

from telegram_mcp.errors import MediaError, MessageNotFoundError, ValidationError
from telegram_mcp.services.bots import BotsService
from telegram_mcp.services.calls import CallsService
from telegram_mcp.services.photos import PhotosService
from telegram_mcp.services.media import MediaService
from tests.fakes import FakeMessage, make_channel, make_user, now_utc


def setup_entities(client):
    user = make_user(user_id=2, first_name="Sara", username="sara")
    channel = make_channel(10, "News", username="news", broadcast=True)
    bot = make_user(user_id=50, first_name="Helper", username="helper_bot", bot=True)
    for entity, *aliases in ((user, "sara"), (channel, "news"), (bot, "helper_bot")):
        client.add_entity(entity, *aliases)
    return user, channel, bot


def make_photo(photo_id: int, date=None):
    return SimpleNamespace(
        id=photo_id,
        access_hash=900 + photo_id,
        file_reference=b"ref",
        dc_id=2,
        date=date or now_utc(),
        sizes=[SimpleNamespace(w=100, h=100, size=123)],
    )


def last_request(client, cls):
    matches = [request for request in client.requests if isinstance(request, cls)]
    assert matches, f"no request of type {cls.__name__}"
    return matches[-1]


async def test_profile_photos_list_download_and_chat_photos(
    fake_client, fake_manager, tmp_path: Path
) -> None:
    user, channel, _ = setup_entities(fake_client)
    service = PhotosService(fake_manager)
    photos = [
        make_photo(501),
        make_photo(502, now_utc() - timedelta(days=1)),
        make_photo(503, now_utc() - timedelta(days=2)),
    ]
    fake_client.profile_photos = photos

    page = await service.list_profile_photos(user="sara", limit=2)
    assert page["count"] == 2
    assert page["has_more"] is True
    assert page["next_offset"] == 2
    assert page["next_max_id"] == 502
    assert page["photos"][0]["photo_id"] == "501"
    assert page["photos"][0]["sizes"][0]["width"] == 100
    request = last_request(fake_client, functions.photos.GetUserPhotosRequest)
    assert request.user_id.user_id == 2
    assert request.limit == 3

    page2 = await service.list_profile_photos(user="sara", limit=2, offset=2)
    assert page2["count"] == 1
    assert page2["has_more"] is False
    with pytest.raises(ValidationError):
        await service.list_profile_photos(user="sara", limit=0)

    downloaded = await service.download_profile_photo(
        user="sara", photo_id="502", filename="avatar.jpg"
    )
    assert downloaded["photo_id"] == "502"
    assert downloaded["filename"] == "avatar.jpg"
    assert Path(downloaded["path"]).exists()
    assert Path(downloaded["path"]).parent == (tmp_path / "downloads").resolve()

    latest = await service.download_profile_photo(user="sara")
    assert latest["photo_id"] == "501"
    assert Path(latest["path"]).exists()
    with pytest.raises(ValidationError):
        await service.download_profile_photo(user="sara", photo_id="999")
    with pytest.raises(ValidationError):
        await service.download_profile_photo(user="sara", filename="../evil.jpg")
    fake_client.profile_photos = []
    with pytest.raises(MediaError):
        await service.download_profile_photo(user="sara")

    photo_message = FakeMessage(20, date=now_utc())
    photo_message.action = SimpleNamespace(photo=photos[0])
    old_photo_message = FakeMessage(19, date=now_utc() - timedelta(days=1))
    old_photo_message.action = SimpleNamespace(photo=photos[1])
    fake_client.search_messages_result = [photo_message, old_photo_message]
    images = await service.list_chat_photos(chat="news", limit=1)
    assert images["count"] == 1
    assert images["has_more"] is True
    assert images["next_offset"] == 1
    assert images["photos"][0]["photo_id"] == "501"
    request = last_request(fake_client, functions.messages.SearchRequest)
    assert isinstance(request.filter, types.InputMessagesFilterChatPhotos)
    assert request.limit == 2


async def test_group_calls_join_leave_and_participants(fake_client, fake_manager) -> None:
    _, channel, _ = setup_entities(fake_client)
    client = fake_client
    client.add_entity(make_user(user_id=999, first_name="Me", username="me_user", is_self=True), "me")
    client.me = client.entities["me"]
    service = CallsService(fake_manager)

    assert (await service.get_group_call_info(chat="news"))["active"] is False
    inactive = await service.list_group_call_participants(chat="news")
    assert inactive["active"] is False and inactive["participants"] == []
    with pytest.raises(ValidationError):
        await service.join_group_call(chat="news")
    with pytest.raises(ValidationError):
        await service.leave_group_call(chat="news")

    client.group_call_ref = types.InputGroupCall(id=77, access_hash=88)
    client.group_call_info = SimpleNamespace(
        id=77,
        access_hash=88,
        participants_count=5,
        title="Voice room",
        join_muted=True,
        can_start_video=True,
        record_video_active=False,
        rtmp_stream=False,
        schedule_date=None,
        version=3,
        unmuted_video_limit=1,
    )
    info = await service.get_group_call_info(chat="news")
    assert info["active"] is True
    assert info["call"]["id"] == 77
    assert info["call"]["title"] == "Voice room"
    assert info["call"]["participants_count"] == 5
    request = last_request(client, functions.phone.GetGroupCallRequest)
    assert request.call.id == 77

    participant_user = make_user(user_id=2, username="sara")
    client.group_call_users = [participant_user]
    client.group_call_participants = [
        SimpleNamespace(
            peer=types.PeerUser(user_id=2),
            source=11,
            date=now_utc(),
            muted=True,
            left=False,
            is_self=False,
            video_joined=False,
            can_self_unmute=False,
            raised_hand=False,
        )
    ]
    listed = await service.list_group_call_participants(chat="news", limit=100)
    assert listed["active"] is True
    assert listed["count"] == 1
    assert listed["has_more"] is False
    assert listed["participants"][0]["source"] == 11
    assert listed["participants"][0]["user"]["id"] == 2
    request = last_request(client, functions.phone.GetGroupParticipantsRequest)
    assert request.call.id == 77

    client.join_call_updates = [
        SimpleNamespace(participants=[SimpleNamespace(is_self=True, source=22)])
    ]
    joined = await service.join_group_call(chat="news", muted=True)
    assert joined["joined"] is True
    assert joined["source"] == 22
    request = last_request(client, functions.phone.JoinGroupCallRequest)
    assert request.muted is True
    assert isinstance(request.params, types.DataJSON)

    left = await service.leave_group_call(chat="news")
    assert left["left"] is True
    assert left["source"] == 22
    request = last_request(client, functions.phone.LeaveGroupCallRequest)
    assert request.source == 22

    left2 = await service.leave_group_call(chat="news", source=33)
    assert left2["source"] == 33
    with pytest.raises(ValidationError):
        await service.leave_group_call(chat="news", source=-1)


async def test_live_location_send_and_stop(fake_client, fake_manager) -> None:
    setup_entities(fake_client)
    service = CallsService(fake_manager)
    sent = await service.send_live_location(
        chat="news",
        latitude=35.7,
        longitude=51.4,
        period=1800,
        heading=90,
        proximity_alert_radius=50,
        silent=True,
    )
    assert sent["live"] is True
    assert sent["period"] == 1800
    assert sent["message"]["id"] is not None
    request = last_request(fake_client, functions.messages.SendMediaRequest)
    assert isinstance(request.media, types.InputMediaGeoLive)
    assert request.media.period == 1800
    assert request.media.heading == 90
    assert request.media.proximity_notification_radius == 50
    assert request.silent is True

    stopped = await service.stop_live_location(chat="news", message_id=500)
    assert stopped["stopped"] is True
    request = last_request(fake_client, functions.messages.EditMessageRequest)
    assert request.id == 500
    assert isinstance(request.media, types.InputMediaGeoLive)
    assert request.media.stopped is True
    assert isinstance(request.media.geo_point, types.InputGeoPointEmpty)

    with pytest.raises(ValidationError):
        await service.send_live_location(chat="news", latitude=10, longitude=10, period=10)
    with pytest.raises(ValidationError):
        await service.send_live_location(chat="news", latitude=10, longitude=10, heading=400)


async def test_bot_commands_and_inline_query(fake_client, fake_manager) -> None:
    _, _, bot = setup_entities(fake_client)
    service = BotsService(fake_manager)
    fake_client.bot_info = SimpleNamespace(
        description="Helper bot",
        commands=[
            types.BotCommand(command="start", description="Start the bot"),
            types.BotCommand(command="help", description="Show help"),
        ],
    )
    result = await service.get_bot_commands(bot="helper_bot")
    assert result["is_bot"] is True
    assert result["description"] == "Helper bot"
    assert result["count"] == 2
    assert result["commands"][0]["command"] == "start"
    with pytest.raises(ValidationError):
        await service.get_bot_commands(bot="news")

    fake_client.inline_results = SimpleNamespace(
        results=[
            SimpleNamespace(
                id="r1",
                type="article",
                title="Result 1",
                description="Desc",
                url="https://example.com",
                send_message=SimpleNamespace(message="Hello", reply_markup=None),
            )
        ],
        next_offset="next-page",
        query_id=55,
        cache_time=10,
        gallery=True,
        switch_pm=SimpleNamespace(text="Open bot", start_param="go"),
    )
    inline = await service.inline_query_bot(
        bot="helper_bot", query="hello", chat="news", offset="prev"
    )
    assert inline["count"] == 1
    assert inline["results"][0]["title"] == "Result 1"
    assert inline["results"][0]["send_message_text"] == "Hello"
    assert inline["next_offset"] == "next-page"
    assert inline["query_id"] == "55"
    assert inline["switch_pm"]["start_param"] == "go"
    request = last_request(fake_client, functions.messages.GetInlineBotResultsRequest)
    assert request.bot.user_id == 50
    assert request.peer.channel_id == 10
    assert request.query == "hello"
    assert request.offset == "prev"

    with pytest.raises(ValidationError):
        await service.inline_query_bot(bot="helper_bot", query="x" * 257)


async def test_click_various_buttons_dice_and_game(fake_client, fake_manager) -> None:
    _, _, bot = setup_entities(fake_client)
    service = BotsService(fake_manager)
    markup = types.ReplyInlineMarkup(
        rows=[
            types.KeyboardInlineButtonRow(
                buttons=[
                    types.KeyboardInlineButton(
                        text="Callback",
                        type=types.InlineButtonTypeCallback(data=b"yes"),
                    ),
                    types.KeyboardInlineButton(
                        text="Site",
                        type=types.InlineButtonTypeUrl(url="https://example.com"),
                    ),
                ]
            ),
            types.KeyboardInlineButtonRow(
                buttons=[
                    types.KeyboardInlineButton(
                        text="Inline",
                        type=types.InlineButtonTypeSwitchInline(query="cats", same_peer=True),
                    ),
                    types.KeyboardInlineButton(
                        text="Copy",
                        type=types.InlineButtonTypeCopy(copy_text="copied text"),
                    ),
                ]
            ),
            types.KeyboardInlineButtonRow(
                buttons=[
                    types.KeyboardInlineButton(
                        text="Web",
                        type=types.InlineButtonTypeWebView(url="https://web.example.com"),
                    ),
                    types.KeyboardInlineButton(
                        text="Play",
                        type=types.InlineButtonTypeGame(),
                    ),
                ]
            ),
        ]
    )
    game_message = FakeMessage(12, reply_markup=markup, text="buttons")
    game_message.via_bot_id = bot.id
    fake_client.messages_by_chat["news"] = [game_message]
    fake_client.callback_answer = SimpleNamespace(
        message="Done!", url="https://game.example.com", alert=True
    )
    fake_client.inline_results = SimpleNamespace(
        results=[
            SimpleNamespace(
                id="1",
                type="photo",
                title="Cat",
                description=None,
                url=None,
                send_message=SimpleNamespace(message=None, reply_markup=None),
            )
        ],
        next_offset=None,
        query_id=77,
        cache_time=0,
        gallery=False,
        switch_pm=None,
    )

    callback = await service.click_message_button(chat="news", message_id=12, row=0, column=0)
    assert callback["kind"] == "callback"
    assert callback["answer"] == "Done!"
    assert callback["alert"] is True
    request = last_request(fake_client, functions.messages.GetBotCallbackAnswerRequest)
    assert request.data == b"yes"

    url = await service.click_message_button(chat="news", message_id=12, row=0, column=1)
    assert url["kind"] == "url" and url["url"] == "https://example.com"

    switch = await service.click_message_button(chat="news", message_id=12, row=1, column=0)
    assert switch["kind"] == "switch_inline"
    assert switch["query"] == "cats"
    assert switch["inline_results"]["count"] == 1
    assert switch["inline_results"]["results"][0]["title"] == "Cat"

    copied = await service.click_message_button(chat="news", message_id=12, row=1, column=1)
    assert copied["kind"] == "copy" and copied["copy_text"] == "copied text"

    webview = await service.click_message_button(chat="news", message_id=12, row=2, column=0)
    assert webview["kind"] == "webview" and webview["url"] == "https://web.example.com"

    game = await service.click_message_button(chat="news", message_id=12, row=2, column=1)
    assert game["kind"] == "game" and game["url"] == "https://game.example.com"

    played = await service.play_game(chat="news", message_id=12)
    assert played["game"] is True and played["url"] == "https://game.example.com"
    request = last_request(fake_client, functions.messages.GetBotCallbackAnswerRequest)
    assert request.game is True

    with pytest.raises(ValidationError):
        await service.click_message_button(chat="news", message_id=12, row=5, column=0)
    with pytest.raises(ValidationError):
        await service.click_message_button(chat="news", message_id=12, row=0, column=5)
    with pytest.raises(MessageNotFoundError):
        await service.click_message_button(chat="news", message_id=404)

    dice = await service.send_dice(chat="news", emoticon="🎲", silent=True)
    assert dice["dice"]["emoticon"] == "🎲"
    assert dice["message"]["id"] is not None
    request = last_request(fake_client, functions.messages.SendMediaRequest)
    assert isinstance(request.media, types.InputMediaDice)
    assert request.media.emoticon == "🎲"
    assert request.silent is True
    with pytest.raises(ValidationError):
        await service.send_dice(chat="news", emoticon="😀")


async def test_spoiler_media(fake_client, fake_manager, tmp_path: Path) -> None:
    setup_entities(fake_client)
    service = MediaService(fake_manager)
    image = tmp_path / "secret.jpg"
    image.write_bytes(b"secret-photo")
    result = await service.send_spoiler_media(
        chat="news",
        file_path=str(image),
        caption="secret caption",
        spoiler=True,
        noforwards=True,
        silent=True,
    )
    assert result["spoiler"] is True
    assert result["noforwards"] is True
    assert result["media_kind"] == "photo"
    request = last_request(fake_client, functions.messages.SendMediaRequest)
    assert isinstance(request.media, types.InputMediaUploadedPhoto)
    assert request.media.spoiler is True
    assert request.noforwards is True
    assert request.message == "secret caption"
    assert request.silent is True

    document = await service.send_spoiler_media(
        chat="news", file_path=str(image), as_photo=False, spoiler=False
    )
    assert document["media_kind"] == "document"
    request = last_request(fake_client, functions.messages.SendMediaRequest)
    assert isinstance(request.media, types.InputMediaUploadedDocument)
    assert request.media.spoiler is None
    assert request.noforwards is None
