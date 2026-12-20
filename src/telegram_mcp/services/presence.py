"""Online status and typing actions."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from telethon import functions, types

from ..errors import ValidationError
from .base import BaseService
from .common import resolve_input_peer

TYPING_ACTIONS: dict[str, Callable[[], Any]] = {
    "typing": types.SendMessageTypingAction,
    # Telethon 1.46 requires the upload progress field for these actions.
    "upload_photo": lambda: types.SendMessageUploadPhotoAction(progress=0),
    "record_audio": types.SendMessageRecordAudioAction,
    "upload_video": lambda: types.SendMessageUploadVideoAction(progress=0),
    "record_video": types.SendMessageRecordVideoAction,
    "upload_document": lambda: types.SendMessageUploadDocumentAction(progress=0),
    "choose_sticker": types.SendMessageChooseStickerAction,
    "cancel": types.SendMessageCancelAction,
}


class PresenceService(BaseService):
    async def set_online(self, *, online: bool = True) -> dict[str, Any]:
        client = await self._client()
        await client(functions.account.UpdateStatusRequest(offline=not bool(online)))
        return {"online": bool(online)}

    async def send_typing(self, *, chat: str, action: str = "typing") -> dict[str, Any]:
        clean = (action or "").strip().lower()
        if clean not in TYPING_ACTIONS:
            raise ValidationError(
                "نوع اکشن تایپ نامعتبر است.",
                hint="مقادیر مجاز: " + "، ".join(TYPING_ACTIONS.keys()),
            )
        client = await self._client()
        peer = await resolve_input_peer(client, chat)
        await client(
            functions.messages.SetTypingRequest(peer=peer, action=TYPING_ACTIONS[clean]())
        )
        return {"chat": chat, "action": clean, "sent": True}
