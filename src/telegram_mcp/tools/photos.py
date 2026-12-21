"""Profile and chat photo tools."""

from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from ..services.photos import PhotosService
from .common import ChatArg, LimitArg, OffsetArg, UserArg, tool


def register_photo_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    service = PhotosService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "list_profile_photos",
        "عکس‌های پروفایل یک کاربر را با شناسه، ابعاد، تاریخ و صفحه‌بندی برمی‌گرداند. برای صفحه بعد از next_offset یا next_max_id استفاده کنید.",
    )
    async def list_profile_photos(
        user: UserArg,
        limit: LimitArg = 20,
        offset: OffsetArg = 0,
        max_id: Annotated[int, Field(ge=0, description="فقط عکس‌های قدیمی‌تر از این شناسه (از next_max_id صفحه قبل)؛ برای صفحه اول 0.")] = 0,
    ) -> dict[str, Any]:
        return await service.list_profile_photos(
            user=user, limit=limit, offset=offset, max_id=max_id
        )

    tools["list_profile_photos"] = list_profile_photos

    @tool(
        server,
        "download_profile_photo",
        "عکس پروفایل یک کاربر را روی دیسک سرور دانلود می‌کند. بدون photo_id جدیدترین عکس دانلود می‌شود؛ photo_id را از list_profile_photos بگیرید.",
    )
    async def download_profile_photo(
        user: UserArg,
        photo_id: Annotated[str | int | None, Field(description="شناسه عکس از list_profile_photos (اختیاری).")] = None,
        filename: Annotated[str | None, Field(max_length=120, description="نام فایل بدون مسیر (اختیاری)؛ نمونه: avatar.jpg.")] = None,
    ) -> dict[str, Any]:
        return await service.download_profile_photo(
            user=user, photo_id=photo_id, filename=filename
        )

    tools["download_profile_photo"] = download_profile_photo

    @tool(
        server,
        "list_chat_photos",
        "عکس‌های گروه، سوپرگروه یا کانال را از پیام‌های تغییر عکس با تاریخ و شناسه عکس برمی‌گرداند و با offset صفحه‌بندی می‌کند.",
    )
    async def list_chat_photos(
        chat: ChatArg,
        limit: LimitArg = 20,
        offset: OffsetArg = 0,
    ) -> dict[str, Any]:
        return await service.list_chat_photos(chat=chat, limit=limit, offset=offset)

    tools["list_chat_photos"] = list_chat_photos

    return tools
