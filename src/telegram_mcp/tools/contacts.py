"""Contact management tools."""

from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from ..services.contacts import ContactsService
from ..services.users import UsersService
from .common import LimitArg, UserArg, tool


def register_contact_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    service = ContactsService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "list_contacts",
        "مخاطبین ذخیره‌شده در حساب تلگرام را با صفحه‌بندی برمی‌گرداند. با search می‌توان در نام، نام کاربری و شماره تلفن جستجو کرد.",
    )
    async def list_contacts(
        search: Annotated[str | None, Field(description="بخشی از نام، نام کاربری یا شماره تلفن (اختیاری).")] = None,
        limit: LimitArg = 50,
        offset: Annotated[int, Field(ge=0, description="تعداد مخاطبین صفحه قبل؛ برای صفحه اول 0.")] = 0,
    ) -> dict[str, Any]:
        return await service.list_contacts(search=search, limit=limit, offset=offset)

    tools["list_contacts"] = list_contacts

    @tool(
        server,
        "add_contact",
        (
            "یک مخاطب جدید اضافه می‌کند. با user (آیدی یا @username) مخاطب شناخته‌شده اضافه می‌شود و "
            "با phone شماره تلفن با پیش‌شماره کشور جستجو و اضافه می‌شود. برای افزودن با شماره، "
            "first_name لازم است."
        ),
    )
    async def add_contact(
        user: Annotated[str | None, Field(description="شناسه کاربر (آیدی یا @username)؛ با phone جایگزین می‌شود.")] = None,
        phone: Annotated[str | None, Field(description="شماره تلفن با پیش‌شماره کشور؛ نمونه: +989120000000.")] = None,
        first_name: Annotated[str | None, Field(max_length=64, description="نام مخاطب (برای شماره تلفن لازم است).")] = None,
        last_name: Annotated[str | None, Field(max_length=64, description="نام خانوادگی مخاطب (اختیاری).")] = None,
        add_phone_privacy_exception: Annotated[bool, Field(description="اجازه دیدن شماره شما به این مخاطب.")] = False,
    ) -> dict[str, Any]:
        return await service.add_contact(
            user=user,
            phone=phone,
            first_name=first_name,
            last_name=last_name,
            add_phone_privacy_exception=add_phone_privacy_exception,
        )

    tools["add_contact"] = add_contact

    @tool(
        server,
        "delete_contact",
        "یک کاربر را از فهرست مخاطبین حذف می‌کند (حساب کاربر حذف نمی‌شود).",
    )
    async def delete_contact(user: UserArg) -> dict[str, Any]:
        return await service.delete_contact(user=user)

    tools["delete_contact"] = delete_contact

    @tool(
        server,
        "block_contact",
        "یک کاربر را مسدود (بلاک) می‌کند تا نتواند پیام بفرستد یا تماس بگیرد.",
    )
    async def block_contact(user: UserArg) -> dict[str, Any]:
        return await service.block_contact(user=user)

    tools["block_contact"] = block_contact

    @tool(
        server,
        "unblock_contact",
        "مسدودیت (بلاک) یک کاربر را برمی‌دارد.",
    )
    async def unblock_contact(user: UserArg) -> dict[str, Any]:
        return await service.unblock_contact(user=user)

    tools["unblock_contact"] = unblock_contact

    @tool(
        server,
        "list_blocked_contacts",
        "فهرست کاربران و چت‌های مسدودشده را با صفحه‌بندی برمی‌گرداند: شناسه، تاریخ بلاک و اطلاعات کاربر در صورت وجود.",
    )
    async def list_blocked_contacts(
        limit: LimitArg = 50,
        offset: Annotated[int, Field(ge=0, description="تعداد موارد صفحه قبل؛ برای صفحه اول 0.")] = 0,
    ) -> dict[str, Any]:
        return await service.list_blocked_contacts(limit=limit, offset=offset)

    tools["list_blocked_contacts"] = list_blocked_contacts

    @tool(
        server,
        "list_deleted_accounts",
        (
            "حساب‌های کاربری حذف‌شده را که در گفتگوهای حساب شما هستند لیست می‌کند. "
            "تلگرام API مستقلی برای همه اکانت‌های حذف‌شده ندارد؛ این ابزار گفتگوها را بررسی می‌کند."
        ),
    )
    async def list_deleted_accounts(
        limit: LimitArg = 50,
        offset: Annotated[int, Field(ge=0, description="تعداد حساب‌های صفحه قبل؛ برای صفحه اول 0.")] = 0,
    ) -> dict[str, Any]:
        return await service.list_deleted_accounts(limit=limit, offset=offset)

    tools["list_deleted_accounts"] = list_deleted_accounts

    return tools
