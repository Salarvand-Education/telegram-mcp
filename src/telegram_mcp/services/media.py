"""Sending and downloading files, photos, voice notes and videos."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ..errors import MediaError, MessageNotFoundError, ValidationError
from ..serializers import serialize_message
from .base import BaseService
from .common import parse_schedule, validate_message_ids
from .messages import _parse_mode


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

        client = await self._client()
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

    async def download_media(
        self, *, chat: str, message_id: int, filename: str | None = None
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
        }
