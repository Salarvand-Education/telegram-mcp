"""Sending and downloading files, photos, voice notes and videos."""

from __future__ import annotations

import mimetypes
import os
import secrets
from pathlib import Path
from typing import Any

from telethon import functions, types

from ..errors import MediaError, MessageNotFoundError, ValidationError
from ..serializers import serialize_media, serialize_message
from .base import BaseService
from .common import (
    parse_schedule,
    resolve_entity,
    resolve_input_peer,
    serialize_raw_send,
    validate_message_ids,
)
from .messages import _parse_mode
from .rate_limit import wait_for_send_slot

DOWNLOAD_MEDIA_TYPES = {
    "all",
    "photo",
    "video",
    "video_note",
    "voice",
    "audio",
    "gif",
    "sticker",
    "document",
}


def _actual_media_type(media_data: dict[str, Any] | None) -> str | None:
    if not media_data:
        return None
    if media_data.get("type") == "photo":
        return "photo"
    if media_data.get("type") == "document":
        return str(media_data.get("kind") or "document")
    return str(media_data.get("type") or "other")


class MediaService(BaseService):
    @staticmethod
    def _validate_file(file_path: str) -> Path:
        if not isinstance(file_path, str) or not file_path.strip():
            raise ValidationError("مسیر فایل خالی است.")
        path = Path(file_path).expanduser().resolve()
        if not path.exists():
            raise MediaError("فایل پیدا نشد.", hint=f"مسیر بررسی‌شده: {path}")
        if not path.is_file():
            raise MediaError("مسیر داده‌شده یک فایل نیست.", hint=f"مسیر بررسی‌شده: {path}")
        return path

    async def _send_media(
        self,
        *,
        chat: str,
        file_path: str,
        caption: str | None,
        reply_to: int | None,
        parse_mode: str | None,
        schedule_date: str | None,
        silent: bool,
        force_document: bool,
        voice_note: bool = False,
        video_note: bool = False,
        supports_streaming: bool = False,
        attributes: list[Any] | None = None,
    ) -> dict[str, Any]:
        path = self._validate_file(file_path)
        if caption is not None and len(caption) > 1024:
            raise ValidationError("کپشن رسانه بیشتر از 1024 کاراکتر است.")
        if reply_to is not None:
            reply_to = validate_message_ids(reply_to)[0]
        schedule = parse_schedule(schedule_date)

        kwargs: dict[str, Any] = {
            "caption": caption,
            "force_document": bool(force_document),
            "parse_mode": _parse_mode(parse_mode),
            "silent": bool(silent),
        }
        if reply_to is not None:
            kwargs["reply_to"] = reply_to
        if schedule is not None:
            kwargs["schedule"] = schedule
        if voice_note:
            kwargs["voice_note"] = True
        if video_note:
            kwargs["video_note"] = True
        if supports_streaming:
            kwargs["supports_streaming"] = True
        if attributes is not None:
            kwargs["attributes"] = attributes

        client = await self._client()
        await wait_for_send_slot(self._manager)
        message = await client.send_file(chat, str(path), **kwargs)
        if isinstance(message, (list, tuple)):
            message = message[0] if message else None
        return {
            "message": serialize_message(message) if message is not None else None,
            "file_name": path.name,
            "scheduled": schedule is not None,
        }

    async def send_file(
        self,
        *,
        chat: str,
        file_path: str,
        caption: str | None = None,
        reply_to: int | None = None,
        force_document: bool = False,
        parse_mode: str | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        return await self._send_media(
            chat=chat,
            file_path=file_path,
            caption=caption,
            reply_to=reply_to,
            parse_mode=parse_mode,
            schedule_date=schedule_date,
            silent=silent,
            force_document=force_document,
        )

    async def send_photo(
        self,
        *,
        chat: str,
        file_path: str,
        caption: str | None = None,
        reply_to: int | None = None,
        parse_mode: str | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        return await self._send_media(
            chat=chat,
            file_path=file_path,
            caption=caption,
            reply_to=reply_to,
            parse_mode=parse_mode,
            schedule_date=schedule_date,
            silent=silent,
            force_document=False,
        )

    async def send_voice(
        self,
        *,
        chat: str,
        file_path: str,
        caption: str | None = None,
        reply_to: int | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        result = await self._send_media(
            chat=chat,
            file_path=file_path,
            caption=caption,
            reply_to=reply_to,
            parse_mode=None,
            schedule_date=schedule_date,
            silent=silent,
            force_document=False,
            voice_note=True,
        )
        result["voice_note"] = True
        return result

    async def send_video(
        self,
        *,
        chat: str,
        file_path: str,
        caption: str | None = None,
        reply_to: int | None = None,
        video_note: bool = False,
        parse_mode: str | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
        supports_streaming: bool = True,
    ) -> dict[str, Any]:
        result = await self._send_media(
            chat=chat,
            file_path=file_path,
            caption=caption,
            reply_to=reply_to,
            parse_mode=parse_mode,
            schedule_date=schedule_date,
            silent=silent,
            force_document=False,
            video_note=video_note,
            supports_streaming=supports_streaming,
        )
        result["video_note"] = bool(video_note)
        return result

    async def send_audio(
        self,
        *,
        chat: str,
        file_path: str,
        caption: str | None = None,
        title: str | None = None,
        performer: str | None = None,
        duration: int | None = None,
        reply_to: int | None = None,
        parse_mode: str | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        if duration is not None:
            if isinstance(duration, bool) or not isinstance(duration, int) or duration < 0:
                raise ValidationError("مدت آهنگ (duration) باید عدد صحیح نامنفی بر حسب ثانیه باشد.")
        if title is not None and len(title) > 128:
            raise ValidationError("عنوان آهنگ بیشتر از 128 کاراکتر است.")
        if performer is not None and len(performer) > 128:
            raise ValidationError("نام خواننده بیشتر از 128 کاراکتر است.")
        attributes = [
            types.DocumentAttributeAudio(
                duration=int(duration or 0),
                title=title or None,
                performer=performer or None,
            )
        ]
        result = await self._send_media(
            chat=chat,
            file_path=file_path,
            caption=caption,
            reply_to=reply_to,
            parse_mode=parse_mode,
            schedule_date=schedule_date,
            silent=silent,
            force_document=False,
            supports_streaming=True,
            attributes=attributes,
        )
        result["audio"] = {"title": title, "performer": performer, "duration": duration}
        return result

    async def send_album(
        self,
        *,
        chat: str,
        file_paths: list[str],
        caption: str | None = None,
        captions: list[str | None] | None = None,
        reply_to: int | None = None,
        parse_mode: str | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        if not isinstance(file_paths, list) or not 2 <= len(file_paths) <= 10:
            raise ValidationError("آلبوم باید بین 2 تا 10 فایل داشته باشد.")
        paths = [self._validate_file(item) for item in file_paths]
        if captions is not None:
            if not isinstance(captions, list) or len(captions) != len(paths):
                raise ValidationError("تعداد کپشن‌های آلبوم باید با تعداد فایل‌ها برابر باشد.")
            caption_values: list[str | None] = []
            for item in captions:
                if item is not None and len(item) > 1024:
                    raise ValidationError("کپشن رسانه بیشتر از 1024 کاراکتر است.")
                caption_values.append(item)
            caption_arg: Any = caption_values
        elif caption is not None:
            if len(caption) > 1024:
                raise ValidationError("کپشن رسانه بیشتر از 1024 کاراکتر است.")
            caption_arg = [caption] + [None] * (len(paths) - 1)
        else:
            caption_arg = None
        if reply_to is not None:
            reply_to = validate_message_ids(reply_to)[0]
        schedule = parse_schedule(schedule_date)
        kwargs: dict[str, Any] = {
            "caption": caption_arg,
            "parse_mode": _parse_mode(parse_mode),
            "silent": bool(silent),
        }
        if reply_to is not None:
            kwargs["reply_to"] = reply_to
        if schedule is not None:
            kwargs["schedule"] = schedule
        client = await self._client()
        await wait_for_send_slot(self._manager)
        result = await client.send_file(chat, [str(path) for path in paths], **kwargs)
        messages = list(result) if isinstance(result, (list, tuple)) else ([result] if result is not None else [])
        return {
            "messages": [serialize_message(message) for message in messages],
            "count": len(messages),
            "file_names": [path.name for path in paths],
            "scheduled": schedule is not None,
        }

    async def send_gif_file(
        self,
        *,
        chat: str,
        file_path: str,
        caption: str | None = None,
        reply_to: int | None = None,
        parse_mode: str | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        result = await self._send_media(
            chat=chat,
            file_path=file_path,
            caption=caption,
            reply_to=reply_to,
            parse_mode=parse_mode,
            schedule_date=schedule_date,
            silent=silent,
            force_document=False,
            attributes=[types.DocumentAttributeAnimated()],
        )
        result["gif"] = True
        return result

    async def _send_raw_media(
        self,
        *,
        chat: str,
        media: Any,
        reply_to: int | None,
        schedule_date: str | None,
        silent: bool,
    ) -> dict[str, Any]:
        if reply_to is not None:
            reply_to = validate_message_ids(reply_to)[0]
        schedule = parse_schedule(schedule_date)
        client = await self._client()
        entity = await resolve_entity(client, chat)
        peer = await resolve_input_peer(client, chat)
        request = functions.messages.SendMediaRequest(
            peer=peer,
            media=media,
            message="",
            reply_to=types.InputReplyToMessage(reply_to_msg_id=reply_to) if reply_to is not None else None,
            random_id=secrets.randbits(63),
            silent=bool(silent) or None,
            schedule_date=schedule,
        )
        await wait_for_send_slot(self._manager)
        result = await client(request)
        message = await serialize_raw_send(
            client, result, entity, chat_ref=chat, scheduled=schedule is not None
        )
        return {"scheduled": schedule is not None, "message": message}

    async def send_spoiler_media(
        self,
        *,
        chat: str,
        file_path: str,
        caption: str | None = None,
        as_photo: bool = True,
        spoiler: bool = True,
        noforwards: bool = False,
        reply_to: int | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        """Send a single photo/document with Telegram's blur (spoiler) flag."""

        path = self._validate_file(file_path)
        if caption is not None and len(caption) > 1024:
            raise ValidationError("کپشن رسانه بیشتر از 1024 کاراکتر است.")
        if reply_to is not None:
            reply_to = validate_message_ids(reply_to)[0]
        schedule = parse_schedule(schedule_date)
        mime_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        client = await self._client()
        uploaded = await client.upload_file(str(path))
        if as_photo and mime_type.startswith("image/") and mime_type != "image/gif":
            media: Any = types.InputMediaUploadedPhoto(
                file=uploaded, spoiler=bool(spoiler) or None
            )
            media_kind = "photo"
        else:
            media = types.InputMediaUploadedDocument(
                file=uploaded,
                mime_type=mime_type,
                attributes=[types.DocumentAttributeFilename(file_name=path.name)],
                spoiler=bool(spoiler) or None,
            )
            media_kind = "document"
        entity = await resolve_entity(client, chat)
        peer = await resolve_input_peer(client, chat)
        request = functions.messages.SendMediaRequest(
            peer=peer,
            media=media,
            message=caption or "",
            silent=bool(silent) or None,
            noforwards=bool(noforwards) or None,
            reply_to=types.InputReplyToMessage(reply_to_msg_id=reply_to)
            if reply_to is not None
            else None,
            schedule_date=schedule,
            random_id=secrets.randbits(63),
        )
        await wait_for_send_slot(self._manager)
        result = await client(request)
        message = await serialize_raw_send(
            client, result, entity, chat_ref=chat, scheduled=schedule is not None
        )
        return {
            "file_name": path.name,
            "media_kind": media_kind,
            "spoiler": bool(spoiler),
            "noforwards": bool(noforwards),
            "scheduled": schedule is not None,
            "message": message,
        }

    async def send_location(
        self,
        *,
        chat: str,
        latitude: float,
        longitude: float,
        reply_to: int | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        for name, value, low, high in (
            ("latitude", latitude, -90, 90),
            ("longitude", longitude, -180, 180),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= float(value) <= high:
                raise ValidationError(
                    f"مقدار {name} باید عددی بین {low} تا {high} باشد."
                )
        media = types.InputMediaGeoPoint(
            geo_point=types.InputGeoPoint(lat=float(latitude), long=float(longitude))
        )
        result = await self._send_raw_media(
            chat=chat,
            media=media,
            reply_to=reply_to,
            schedule_date=schedule_date,
            silent=silent,
        )
        result["location"] = {"latitude": float(latitude), "longitude": float(longitude)}
        return result

    async def send_contact(
        self,
        *,
        chat: str,
        phone_number: str,
        first_name: str,
        last_name: str = "",
        reply_to: int | None = None,
        schedule_date: str | None = None,
        silent: bool = False,
    ) -> dict[str, Any]:
        from ..client import normalize_phone

        phone = normalize_phone(phone_number)
        if not isinstance(first_name, str) or not first_name.strip():
            raise ValidationError("نام مخاطب نمی‌تواند خالی باشد.")
        if len(first_name) > 64 or len(last_name or "") > 64:
            raise ValidationError("نام یا نام خانوادگی مخاطب بیشتر از 64 کاراکتر است.")
        media = types.InputMediaContact(
            phone_number=phone,
            first_name=first_name.strip(),
            last_name=(last_name or "").strip(),
            vcard="",
        )
        result = await self._send_raw_media(
            chat=chat,
            media=media,
            reply_to=reply_to,
            schedule_date=schedule_date,
            silent=silent,
        )
        result["contact"] = {
            "phone_number": phone,
            "first_name": first_name.strip(),
            "last_name": (last_name or "").strip(),
        }
        return result

    async def download_media(
        self,
        *,
        chat: str,
        message_id: int,
        filename: str | None = None,
        media_type: str = "all",
    ) -> dict[str, Any]:
        ids = validate_message_ids(message_id)
        client = await self._client()
        message = await client.get_messages(chat, ids=ids[0])
        if isinstance(message, (list, tuple)):
            message = message[0] if message else None
        if message is None:
            raise MessageNotFoundError(ids[0])
        media = getattr(message, "media", None)
        if media is None or type(media).__name__ == "MessageMediaEmpty":
            raise MediaError("این پیام فایل یا رسانه ندارد.")
        if media_type not in DOWNLOAD_MEDIA_TYPES:
            raise ValidationError(
                "نوع رسانه درخواستی نامعتبر است.",
                hint="مقادیر مجاز: " + "، ".join(sorted(DOWNLOAD_MEDIA_TYPES)),
            )
        actual_type = _actual_media_type(serialize_media(media))
        if media_type != "all" and media_type != actual_type:
            raise MediaError(
                f"نوع رسانه این پیام {actual_type or 'نامشخص'} است، نه {media_type}.",
                hint="برای دانلود بدون بررسی نوع، media_type را all بگذارید.",
            )

        download_dir = Path(self._manager.settings.download_dir).expanduser().resolve()
        download_dir.mkdir(parents=True, exist_ok=True)

        if filename is not None:
            if not isinstance(filename, str) or not filename.strip():
                raise ValidationError("نام فایل خالی است.")
            candidate = filename.strip()
            if "/" in candidate or "\\" in candidate:
                raise ValidationError(
                    "نام فایل نباید شامل مسیر باشد.",
                    hint="فقط نام فایل را بفرستید؛ نمونه: photo.jpg. پوشه دانلود از TELEGRAM_DOWNLOAD_DIR تعیین می‌شود.",
                )
            safe_name = candidate
            if safe_name in {"", ".", ".."}:
                raise ValidationError("نام فایل نامعتبر است.")
            target = download_dir / safe_name
            if target.resolve().parent != download_dir:
                raise ValidationError("مسیر فایل باید داخل پوشه دانلود باشد.")
            destination = str(target)
        else:
            # A trailing separator tells Telethon to choose a name inside the folder.
            destination = str(download_dir) + os.sep

        result = await client.download_media(message, file=destination)
        if not result:
            raise MediaError("دانلود رسانه ناموفق بود.", hint="ممکن است فایل حذف شده یا دسترسی لازم نباشد.")
        saved = Path(result).expanduser().resolve()
        if not saved.exists():
            raise MediaError("فایل دانلودشده پیدا نشد.")
        return {
            "chat": chat,
            "message_id": ids[0],
            "path": str(saved),
            "filename": saved.name,
            "size": saved.stat().st_size,
            "media_type": actual_type,
        }
