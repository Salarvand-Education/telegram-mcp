"""Fake Telethon client and lightweight objects for unit tests.

No test in this project connects to Telegram.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from telethon import functions, types, utils


def now_utc() -> datetime:
    return datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


def make_user(
    user_id: int = 1,
    first_name: str = "Ali",
    last_name: str = "Rezaei",
    username: str | None = "ali",
    *,
    is_self: bool = False,
    bot: bool = False,
    phone: str | None = "+989120000001",
    access_hash: int = 111,
) -> types.User:
    return types.User(
        id=user_id,
        is_self=is_self,
        bot=bot,
        first_name=first_name,
        last_name=last_name,
        username=username,
        phone=phone,
        access_hash=access_hash,
        status=types.UserStatusOnline(expires=now_utc() + timedelta(hours=1)),
    )


def make_channel(
    channel_id: int = 100,
    title: str = "News Channel",
    *,
    username: str | None = "news",
    broadcast: bool = True,
    megagroup: bool = False,
    access_hash: int = 999,
) -> types.Channel:
    return types.Channel(
        id=channel_id,
        title=title,
        photo=types.ChatPhotoEmpty(),
        date=now_utc(),
        access_hash=access_hash,
        username=username,
        broadcast=broadcast,
        megagroup=megagroup,
        participants_count=42,
    )


def make_chat(chat_id: int = 5, title: str = "Family") -> types.Chat:
    return types.Chat(
        id=chat_id,
        title=title,
        photo=types.ChatPhotoEmpty(),
        participants_count=3,
        date=now_utc(),
        version=1,
    )


class MessageMediaDocument:
    def __init__(self, document: Any) -> None:
        self.document = document


class MessageMediaPhoto:
    def __init__(self, photo: Any) -> None:
        self.photo = photo


class MessageMediaPoll:
    def __init__(self, poll: Any, results: Any = None, correct_answers: Any = None) -> None:
        self.poll = poll
        self.results = results
        self.correct_answers = correct_answers


class FakeMessage:
    """Duck-typed message with the attributes used by the serializers."""

    def __init__(
        self,
        message_id: int = 1,
        *,
        chat_id: int = -100123,
        text: str = "hello",
        sender: Any = None,
        sender_id: int | None = None,
        date: datetime | None = None,
        out: bool = False,
        is_read: bool | None = None,
        reply_to: int | None = None,
        forward_from: Any = None,
        media: Any = None,
        reply_markup: Any = None,
        reactions: Any = None,
        views: int | None = None,
        pinned: bool = False,
        grouped_id: int | None = None,
        edit_date: datetime | None = None,
    ) -> None:
        self.id = message_id
        self.chat_id = chat_id
        self.sender = sender
        self.sender_id = sender_id if sender_id is not None else getattr(sender, "id", None)
        self.peer_id = types.PeerChannel(channel_id=abs(chat_id) if chat_id else 0)
        self.message = text
        self.text = text
        self.date = date or now_utc()
        self.edit_date = edit_date
        self.out = out
        if is_read is not None:
            self.is_read = is_read
        self.pinned = pinned
        self.silent = False
        self.post = False
        self.from_scheduled = False
        self.post_author = None
        self.via_bot_id = None
        self.views = views
        self.forwards = None
        self.replies = None
        self.grouped_id = grouped_id
        self.reply_to_msg_id = reply_to
        self.reply_to = types.MessageReplyHeader(reply_to_msg_id=reply_to) if reply_to else None
        self.fwd_from = forward_from
        self.media = media
        self.reply_markup = reply_markup
        self.reactions = reactions

    @property
    def is_scheduled(self) -> bool:
        return False


class FakeDialog:
    def __init__(
        self,
        entity: Any,
        *,
        last_message: FakeMessage | None = None,
        unread_count: int = 0,
        unread_mentions_count: int = 0,
        pinned: bool = False,
        archived: bool = False,
        muted: bool = False,
    ) -> None:
        self.entity = entity
        self.dialog = types.Dialog(
            peer=types.PeerChannel(channel_id=getattr(entity, "id", 1)),
            top_message=last_message.id if last_message else 0,
            read_inbox_max_id=0,
            read_outbox_max_id=0,
            unread_count=unread_count,
            unread_mentions_count=unread_mentions_count,
            unread_reactions_count=0,
            unread_poll_votes_count=0,
            notify_settings=types.PeerNotifySettings(
                mute_until=now_utc() + timedelta(days=3) if muted else None
            ),
            pinned=pinned,
            folder_id=1 if archived else 0,
        )
        self.message = last_message
        self.date = last_message.date if last_message else now_utc()
        self.id = getattr(entity, "id", None)
        self.name = getattr(entity, "title", None) or getattr(entity, "first_name", None)

    @property
    def archived(self) -> bool:
        return self.dialog.folder_id == 1

    @property
    def unread_count(self) -> int:
        return self.dialog.unread_count or 0

    @property
    def unread_mentions_count(self) -> int:
        return self.dialog.unread_mentions_count or 0

    @property
    def pinned(self) -> bool:
        return bool(self.dialog.pinned)

    @property
    def folder_id(self) -> int | None:
        return self.dialog.folder_id

    @property
    def top_message(self) -> int:
        return self.dialog.top_message or 0


class ChannelParticipantCreator:
    def __init__(self, rank: str = "Owner") -> None:
        self.rank = rank
        self.admin_rights = None


class ChannelParticipantAdmin:
    def __init__(self, rank: str = "Moderator") -> None:
        self.rank = rank
        self.admin_rights = types.ChatAdminRights(delete_messages=True, pin_messages=True)


class ChannelParticipant:
    pass


class FakeParticipantUser:
    """User wrapper accepted by serialize_member."""

    def __init__(self, user: types.User, participant: Any = None) -> None:
        self._user = user
        self.participant = participant or ChannelParticipant()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._user, name)


class FakeClient:
    """In-memory stand-in for TelegramClient covering all service calls."""

    def __init__(self, me: types.User | None = None) -> None:
        self.me = me or make_user(user_id=999, first_name="Me", last_name="Self", username="me_user", is_self=True)
        self.authorized = True
        self.connected = True
        self.calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []
        self.requests: list[Any] = []
        self.entities: dict[Any, Any] = {}
        self.dialogs: list[FakeDialog] = []
        self.messages_by_chat: dict[str, list[FakeMessage]] = {}
        self.participants: dict[int, list[Any]] = {}
        self._next_id = 500
        self.sticker_result: Any = None
        self.sticker_sets: list[Any] = []
        self.saved_gifs: list[Any] = []
        self.available_reactions: list[Any] = []
        self.search_users_result: list[types.User] = []
        self.join_result_chat: Any = None
        self.already_participant = False
        self.raise_on_send: BaseException | None = None

    # ------------------------------------------------------------------
    # Connection / entity helpers
    # ------------------------------------------------------------------
    async def connect(self) -> None:
        self.connected = True

    def is_connected(self) -> bool:
        return self.connected

    async def disconnect(self) -> None:
        self.connected = False

    async def is_user_authorized(self) -> bool:
        return self.authorized

    async def get_me(self, input_peer: bool = False) -> Any:
        self.calls.append(("get_me", (), {}))
        return self.me

    async def log_out(self) -> bool:
        self.calls.append(("log_out", (), {}))
        self.authorized = False
        self.connected = False
        return True

    def _lookup(self, ref: Any) -> Any:
        if ref == "me" or ref == "self":
            return self.me
        if ref in self.entities:
            return self.entities[ref]
        if isinstance(ref, str):
            clean = ref.lstrip("@")
            if clean in self.entities:
                return self.entities[clean]
            if f"@{clean}" in self.entities:
                return self.entities[f"@{clean}"]
        raise ValueError(f"Cannot find any entity corresponding to {ref!r}")

    async def get_entity(self, ref: Any) -> Any:
        self.calls.append(("get_entity", (ref,), {}))
        return self._lookup(ref)

    async def get_input_entity(self, ref: Any) -> Any:
        self.calls.append(("get_input_entity", (ref,), {}))
        entity = self._lookup(ref)
        return utils.get_input_peer(entity)

    def add_entity(self, entity: Any, *aliases: Any) -> None:
        for alias in (getattr(entity, "id", None), getattr(entity, "username", None), *aliases):
            if alias is not None:
                self.entities[alias] = entity

    # ------------------------------------------------------------------
    # Dialogs
    # ------------------------------------------------------------------
    async def iter_dialogs(self, **kwargs: Any):
        self.calls.append(("iter_dialogs", (), dict(kwargs)))
        archived = kwargs.get("archived")
        folder = kwargs.get("folder")
        offset_id = kwargs.get("offset_id", 0)
        for dialog in self.dialogs:
            top = dialog.top_message
            if offset_id and top and top >= offset_id:
                continue
            if folder is not None and dialog.folder_id != folder:
                continue
            if folder is None:
                if archived is True and not dialog.archived:
                    continue
                if archived is False and dialog.archived:
                    continue
            yield dialog

    # ------------------------------------------------------------------
    # Messages
    # ------------------------------------------------------------------
    def _messages(self, chat: Any) -> list[FakeMessage]:
        return self.messages_by_chat.get(str(chat), [])

    async def get_messages(self, entity: Any, **kwargs: Any) -> Any:
        self.calls.append(("get_messages", (entity,), dict(kwargs)))
        messages = self._messages(entity)
        ids = kwargs.get("ids")
        if ids is not None:
            if isinstance(ids, (list, tuple)):
                return [m for m in messages if m.id in ids]
            return next((m for m in messages if m.id == ids), None)

        result = list(messages)
        offset_id = kwargs.get("offset_id") or 0
        if offset_id:
            result = [m for m in result if m.id < offset_id]
        search = kwargs.get("search")
        if search:
            needle = str(search).casefold()
            result = [m for m in result if needle in str(m.message).casefold()]
        from_user = kwargs.get("from_user")
        if from_user is not None:
            target = str(from_user).lstrip("@")
            result = [
                m
                for m in result
                if str(m.sender_id) == target
                or (m.sender is not None and str(getattr(m.sender, "username", "")).lstrip("@") == target)
            ]
        if kwargs.get("reverse"):
            result.reverse()
        limit = kwargs.get("limit")
        if limit is not None:
            result = result[: int(limit)]
        return result

    def _new_message(self, chat: Any, text: str, **extra: Any) -> FakeMessage:
        self._next_id += 1
        chat_id = getattr(self._lookup(chat), "id", 0) if chat in self.entities or chat == "me" else -100123
        message = FakeMessage(
            self._next_id,
            chat_id=chat_id,
            text=text,
            out=True,
            sender=self.me,
            date=now_utc(),
            **extra,
        )
        return message

    async def send_message(self, entity: Any, message: str = "", **kwargs: Any) -> FakeMessage:
        self.calls.append(("send_message", (entity, message), dict(kwargs)))
        if self.raise_on_send is not None:
            raise self.raise_on_send
        return self._new_message(entity, message)

    async def edit_message(self, entity: Any, message: Any = None, text: str = "", **kwargs: Any) -> FakeMessage:
        self.calls.append(("edit_message", (entity, message, text), dict(kwargs)))
        return FakeMessage(int(message), text=text, out=True, sender=self.me, edit_date=now_utc())

    async def forward_messages(self, entity: Any, messages: Any, **kwargs: Any) -> list[FakeMessage]:
        self.calls.append(("forward_messages", (entity, messages), dict(kwargs)))
        ids = messages if isinstance(messages, (list, tuple)) else [messages]
        return [self._new_message(entity, f"forwarded {mid}") for mid in ids]

    async def delete_messages(self, entity: Any, message_ids: Any, **kwargs: Any) -> list[Any]:
        self.calls.append(("delete_messages", (entity, message_ids), dict(kwargs)))
        return []

    async def pin_message(self, entity: Any, message: Any = None, **kwargs: Any) -> None:
        self.calls.append(("pin_message", (entity, message), dict(kwargs)))

    async def unpin_message(self, entity: Any, message: Any = None, **kwargs: Any) -> None:
        self.calls.append(("unpin_message", (entity, message), dict(kwargs)))

    async def send_read_acknowledge(self, entity: Any, **kwargs: Any) -> bool:
        self.calls.append(("send_read_acknowledge", (entity,), dict(kwargs)))
        return True

    async def send_file(self, entity: Any, file: Any, **kwargs: Any) -> FakeMessage:
        self.calls.append(("send_file", (entity, file), dict(kwargs)))
        return self._new_message(entity, kwargs.get("caption") or "")

    async def download_media(self, message: Any, file: Any = None, **kwargs: Any) -> str:
        self.calls.append(("download_media", (message, file), dict(kwargs)))
        target = Path(str(file))
        if str(file).endswith(os.sep) or target.is_dir():
            target = target / f"media_{getattr(message, 'id', 0)}.jpg"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"fake-media-bytes")
        return str(target)

    async def get_participants(self, entity: Any, limit: int | None = None, **kwargs: Any) -> list[Any]:
        self.calls.append(("get_participants", (entity,), {"limit": limit, **kwargs}))
        members = list(self.participants.get(getattr(entity, "id", 0), []))
        return members[:limit] if limit is not None else members

    # ------------------------------------------------------------------
    # High-level helpers that are not raw requests
    # ------------------------------------------------------------------
    async def edit_folder(self, entity: Any, folder: Any) -> Any:
        self.calls.append(("edit_folder", (entity, folder), {}))
        return SimpleNamespace()

    async def edit_admin(self, entity: Any, user: Any, **kwargs: Any) -> Any:
        self.calls.append(("edit_admin", (entity, user), dict(kwargs)))
        return SimpleNamespace()

    async def kick_participant(self, entity: Any, user: Any) -> Any:
        self.calls.append(("kick_participant", (entity, user), {}))
        return SimpleNamespace()

    # ------------------------------------------------------------------
    # Raw request dispatcher
    # ------------------------------------------------------------------
    async def __call__(self, request: Any) -> Any:
        self.requests.append(request)
        name = type(request).__name__
        self.calls.append((f"request:{name}", (request,), {}))

        if name == "GetFullChannelRequest":
            return SimpleNamespace(
                full_chat=SimpleNamespace(
                    about="Channel about",
                    participants_count=123,
                    linked_chat_id=None,
                    slowmode_seconds=None,
                )
            )
        if name == "GetFullChatRequest":
            return SimpleNamespace(
                full_chat=SimpleNamespace(about="Group about", participants=SimpleNamespace(count=3))
            )
        if name == "GetFullUserRequest":
            user = SimpleNamespace(
                id=request.id.user_id if hasattr(request.id, "user_id") else 1,
                first_name="Ali",
                last_name="Rezaei",
                username="ali",
                phone="+989120000001",
                is_self=False,
                bot=False,
                photo=None,
                status=None,
            )
            return SimpleNamespace(
                full_user=SimpleNamespace(
                    about="Bio text",
                    common_chats_count=4,
                    phone_calls_available=True,
                    phone_calls_private=False,
                    blocked=False,
                    can_pin_message=True,
                    user=user,
                )
            )
        if name in {"ToggleDialogPinRequest", "MarkDialogUnreadRequest"}:
            return SimpleNamespace()
        if name == "GetOutboxReadDateRequest":
            return SimpleNamespace(date=now_utc())
        if name == "CreateChatRequest":
            return types.Updates(
                updates=[], users=[], chats=[make_chat(77, request.title)], date=now_utc(), seq=0
            )
        if name == "CreateChannelRequest":
            return types.Updates(
                updates=[],
                users=[],
                chats=[
                    make_channel(
                        88,
                        request.title,
                        username=None,
                        broadcast=bool(request.broadcast),
                        megagroup=bool(request.megagroup),
                    )
                ],
                date=now_utc(),
                seq=0,
            )
        if name in {
            "UpdateUsernameRequest",
            "InviteToChannelRequest",
            "AddChatUserRequest",
            "DeleteChatUserRequest",
            "LeaveChannelRequest",
            "EditAdminRequest",
            "EditChatAdminRequest",
        }:
            return types.Updates(updates=[], users=[], chats=[], date=now_utc(), seq=0)
        if name in {"ImportChatInviteRequest", "JoinChannelRequest"}:
            if self.already_participant:
                from telethon.errors import UserAlreadyParticipantError

                raise UserAlreadyParticipantError(request)
            chat = self.join_result_chat or make_channel(300, "Joined Chat", username="joined_chat")
            return types.Updates(updates=[], users=[], chats=[chat], date=now_utc(), seq=0)
        if name == "CheckChatInviteRequest":
            chat = self.join_result_chat or make_channel(300, "Joined Chat", username="joined_chat")
            return SimpleNamespace(chat=chat)
        if name == "GetAllStickersRequest":
            return SimpleNamespace(sets=list(self.sticker_sets))
        if name == "GetStickerSetRequest":
            return self.sticker_result
        if name == "GetSavedGifsRequest":
            return SimpleNamespace(gifs=list(self.saved_gifs))
        if name == "GetAvailableReactionsRequest":
            return SimpleNamespace(reactions=list(self.available_reactions))
        if name == "SendMediaRequest":
            return self._new_message("me", getattr(request, "message", "") or "")
        if name in {
            "SendVoteRequest",
            "SendReactionRequest",
            "SetTypingRequest",
            "UpdateStatusRequest",
            "EditPeerFoldersRequest",
        }:
            return SimpleNamespace()
        if name == "SearchRequest":
            return SimpleNamespace(users=list(self.search_users_result), chats=[])
        raise AssertionError(f"Unhandled fake request: {name}")


class FakeManager:
    """Minimal manager accepted by BaseService and tools."""

    def __init__(self, client: FakeClient, settings: Any = None) -> None:
        self.client = client
        self.settings = settings or SimpleNamespace(download_dir=Path("downloads"))
        self.status_result: dict[str, Any] = {"authorized": True, "session_exists": True}
        self.login_result: dict[str, Any] = {"authorized": True, "already_authorized": False, "user": {"id": 999}}
        self.logout_result: dict[str, Any] = {"logged_out": True, "was_connected": True}
        self.login_error: BaseException | None = None
        self.closed = False

    async def get_client(self) -> FakeClient:
        return self.client

    async def status(self) -> dict[str, Any]:
        return self.status_result

    async def login(self, **kwargs: Any) -> dict[str, Any]:
        self.client.calls.append(("manager.login", (), dict(kwargs)))
        if self.login_error is not None:
            raise self.login_error
        return self.login_result

    async def logout(self) -> dict[str, Any]:
        return self.logout_result

    async def close(self) -> None:
        self.closed = True
