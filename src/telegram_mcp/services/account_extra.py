"""Account profile, security sessions and active login management."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from telethon import functions, types

from ..errors import MediaError, ValidationError
from ..serializers import iso, serialize_photo, serialize_user
from .base import BaseService
from .common import input_user, validate_limit


def serialize_session(item: Any) -> dict[str, Any]:
    return {
        "hash": str(getattr(item, "hash")) if getattr(item, "hash", None) is not None else None,
        "device_model": getattr(item, "device_model", None),
        "platform": getattr(item, "platform", None),
        "system_version": getattr(item, "system_version", None),
        "api_id": getattr(item, "api_id", None),
        "app_name": getattr(item, "app_name", None),
        "app_version": getattr(item, "app_version", None),
        "date_created": iso(getattr(item, "date_created", None)),
        "date_active": iso(getattr(item, "date_active", None)),
        "ip": getattr(item, "ip", None),
        "country": getattr(item, "country", None),
        "region": getattr(item, "region", None),
        "current": bool(getattr(item, "current", False)),
        "official_app": bool(getattr(item, "official_app", False)),
        "password_pending": bool(getattr(item, "password_pending", False)),
        "call_requests_disabled": getattr(item, "call_requests_disabled", None),
        "encrypted_requests_disabled": getattr(item, "encrypted_requests_disabled", None),
    }


def _parse_hash(value: str | int) -> int:
    if isinstance(value, bool):
        raise ValidationError("شناسه نشست (session_hash) نامعتبر است.")
    try:
        parsed = int(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise ValidationError("شناسه نشست (session_hash) باید عدد صحیح باشد.") from exc
    if parsed == 0:
        raise ValidationError("شناسه نشست (session_hash) نامعتبر است.")
    return parsed


class AccountExtraService(BaseService):
    async def get_account_info(self) -> dict[str, Any]:
        client = await self._client()
        me = await client.get_me()
        if me is None:
            raise ValidationError("اطلاعات حساب فعلی دریافت نشد.")
        full_user = None
        source = me
        try:
            full = await client(functions.users.GetFullUserRequest(id=input_user(me)))
            full_user = getattr(full, "full_user", None)
            richer = getattr(full_user, "user", None)
            if isinstance(richer, types.User) or "User" in type(richer).__name__:
                source = richer
        except Exception as exc:
            if "RPCError" not in [klass.__name__ for klass in type(exc).__mro__]:
                raise
        user = serialize_user(source, full_user)
        security: dict[str, Any] | None = None
        try:
            password = await client(functions.account.GetPasswordRequest())
        except Exception as exc:
            if "RPCError" not in [klass.__name__ for klass in type(exc).__mro__]:
                raise
            password = None
        if password is not None:
            security = {
                "two_factor_enabled": bool(getattr(password, "has_password", False)),
                "hint": getattr(password, "hint", None),
                "has_recovery": bool(getattr(password, "has_recovery", False)),
                "has_secure_values": bool(getattr(password, "has_secure_values", False)),
                "email_unconfirmed_pattern": getattr(password, "email_unconfirmed_pattern", None),
                "pending_reset_date": iso(getattr(password, "pending_reset_date", None)),
            }
        return {
            "user": user,
            "account": {
                "id": user.get("id"),
                "name": user.get("name"),
                "first_name": user.get("first_name"),
                "last_name": user.get("last_name"),
                "username": user.get("username"),
                "usernames": user.get("usernames"),
                "phone": user.get("phone"),
                "bio": user.get("about"),
                "is_premium": user.get("is_premium"),
                "is_verified": user.get("is_verified"),
                "is_bot": user.get("is_bot"),
                "has_photo": user.get("has_photo"),
                "common_chats_count": user.get("common_chats_count"),
                "phone_calls_available": user.get("phone_calls_available"),
                "phone_calls_private": user.get("phone_calls_private"),
                "security": security,
            },
        }

    async def get_2fa_status(self) -> dict[str, Any]:
        """Read-only cloud password status. Never returns secrets or SRP data."""

        client = await self._client()
        password = await client(functions.account.GetPasswordRequest())
        return {
            "enabled": bool(getattr(password, "has_password", False)),
            "hint": getattr(password, "hint", None),
            "has_recovery": bool(getattr(password, "has_recovery", False)),
            "has_secure_values": bool(getattr(password, "has_secure_values", False)),
            "email_unconfirmed_pattern": getattr(password, "email_unconfirmed_pattern", None),
            "pending_reset_date": iso(getattr(password, "pending_reset_date", None)),
            "read_only": True,
        }

    async def set_profile_photo(self, *, file_path: str) -> dict[str, Any]:
        if not isinstance(file_path, str) or not file_path.strip():
            raise ValidationError("مسیر فایل عکس خالی است.")
        path = Path(file_path).expanduser().resolve()
        if not path.exists() or not path.is_file():
            raise MediaError("فایل عکس پیدا نشد.", hint=f"مسیر بررسی‌شده: {path}")
        client = await self._client()
        uploaded = await client.upload_file(str(path))
        result = await client(
            functions.photos.UploadProfilePhotoRequest(file=uploaded)
        )
        photo = getattr(result, "photo", None)
        if photo is None:
            photos = getattr(result, "photos", None) or []
            photo = photos[0] if photos else None
        return {
            "updated": True,
            "file_name": path.name,
            "photo": serialize_photo(photo),
            "result_type": type(result).__name__ if result is not None else None,
        }

    async def delete_profile_photo(self, *, photo_id: str | int | None = None) -> dict[str, Any]:
        client = await self._client()
        me = await client.get_me()
        if me is None:
            raise ValidationError("اطلاعات حساب فعلی دریافت نشد.")
        result = await client(
            functions.photos.GetUserPhotosRequest(
                user_id=input_user(me), offset=0, max_id=0, limit=100
            )
        )
        photos = list(getattr(result, "photos", None) or [])
        selected = None
        if photo_id is not None:
            if isinstance(photo_id, bool):
                raise ValidationError("شناسه عکس پروفایل نامعتبر است.")
            needle = str(photo_id).strip()
            selected = next(
                (item for item in photos if str(getattr(item, "id", "")) == needle), None
            )
            if selected is None:
                raise ValidationError("عکس پروفایل با این شناسه پیدا نشد.")
        else:
            selected = photos[0] if photos else None
        if selected is None:
            raise MediaError("عکس پروفایل قابل حذفی وجود ندارد.")
        raw_ref = getattr(selected, "file_reference", b"") or b""
        input_photo = types.InputPhoto(
            id=int(getattr(selected, "id")),
            access_hash=int(getattr(selected, "access_hash", 0) or 0),
            file_reference=raw_ref,
        )
        await client(functions.photos.DeletePhotosRequest(id=[input_photo]))
        deleted_id = str(getattr(selected, "id"))
        return {"deleted": True, "photo_id": deleted_id}

    async def list_active_sessions(
        self, *, limit: int = 50, offset: int = 0
    ) -> dict[str, Any]:
        limit = validate_limit(limit, maximum=100)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValidationError("مقدار offset باید عدد صحیح نامنفی باشد.")
        client = await self._client()
        result = await client(functions.account.GetAuthorizationsRequest())
        items = list(getattr(result, "authorizations", None) or [])
        total = len(items)
        page = items[offset : offset + limit]
        sessions = [serialize_session(item) for item in page]
        has_more = offset + limit < total
        return {
            "sessions": sessions,
            "count": len(sessions),
            "total": total,
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }

    async def logout_session(self, *, session_hash: str | int) -> dict[str, Any]:
        parsed = _parse_hash(session_hash)
        client = await self._client()
        await client(functions.account.ResetAuthorizationRequest(hash=parsed))
        return {"logged_out": True, "session_hash": str(parsed)}

    async def logout_other_sessions(self) -> dict[str, Any]:
        client = await self._client()
        result = await client(functions.account.GetAuthorizationsRequest())
        items = list(getattr(result, "authorizations", None) or [])
        targets = [
            item
            for item in items
            if not bool(getattr(item, "current", False)) and getattr(item, "hash", None) is not None
        ]
        reset_hashes: list[str] = []
        for item in targets:
            await client(functions.account.ResetAuthorizationRequest(hash=int(getattr(item, "hash"))))
            reset_hashes.append(str(getattr(item, "hash")))
        return {
            "logged_out_others": True,
            "terminated_count": len(reset_hashes),
            "terminated_hashes": reset_hashes,
            "kept_current": True,
        }

    async def update_profile(
        self,
        *,
        first_name: str | None = None,
        last_name: str | None = None,
        about: str | None = None,
    ) -> dict[str, Any]:
        if first_name is None and last_name is None and about is None:
            raise ValidationError("حداقل یکی از فیلدهای first_name، last_name یا about لازم است.")
        clean_first: str | None = None
        clean_last: str | None = None
        clean_about: str | None = None
        if first_name is not None:
            clean_first = first_name.strip() if isinstance(first_name, str) else ""
            if not clean_first:
                raise ValidationError("نام نمی‌تواند خالی باشد.")
            if len(clean_first) > 64:
                raise ValidationError("نام بیشتر از 64 کاراکتر است.")
        if last_name is not None:
            clean_last = last_name.strip() if isinstance(last_name, str) else ""
            if len(clean_last) > 64:
                raise ValidationError("نام خانوادگی بیشتر از 64 کاراکتر است.")
        if about is not None:
            clean_about = about.strip() if isinstance(about, str) else ""
            if len(clean_about) > 70:
                raise ValidationError("بیوگرافی (about) بیشتر از 70 کاراکتر است.")
        client = await self._client()
        result = await client(
            functions.account.UpdateProfileRequest(
                first_name=clean_first,
                last_name=clean_last,
                about=clean_about,
            )
        )
        user = serialize_user(result) if result is not None and hasattr(result, "id") else None
        return {
            "updated": True,
            "changes": {
                "first_name": clean_first,
                "last_name": clean_last,
                "about": clean_about,
            },
            "user": user,
        }
