"""Chat administration tools: notifications, log, invites, joins, bans and photos."""

from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from ..services.chat_admin import ChatAdminService
from .common import (
    ChatArg,
    FileArg,
    IsoDateArg,
    Limit200Arg,
    LimitArg,
    OffsetArg,
    UserArg,
    tool,
)


def register_chat_admin_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    service = ChatAdminService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "get_chat_notifications",
        "تنظیمات اعلان یک چت را برمی‌گرداند: آیا میوت است، زمان پایان میوت، ارسال بی‌صدا و نمایش پیش‌نمایش.",
    )
    async def get_chat_notifications(chat: ChatArg) -> dict[str, Any]:
        return await service.get_chat_notifications(chat=chat)

    tools["get_chat_notifications"] = get_chat_notifications

    @tool(
        server,
        "set_chat_mute",
        (
            "اعلان‌های یک چت را میوت یا آنمیوت می‌کند. muted=true با until (ISO-8601) تا زمان مشخص میوت می‌کند؛ "
            "بدون until میوت طولانی‌مدت اعمال می‌شود. muted=false اعلان‌ها را دوباره فعال می‌کند."
        ),
    )
    async def set_chat_mute(
        chat: ChatArg,
        muted: Annotated[bool, Field(description="true برای میوت، false برای آنمیوت.")] = True,
        until: IsoDateArg = None,
        silent: Annotated[bool | None, Field(description="ارسال اعلان بی‌صدا (اختیاری).")] = None,
        show_previews: Annotated[bool | None, Field(description="نمایش پیش‌نمایش پیام در اعلان (اختیاری).")] = None,
    ) -> dict[str, Any]:
        return await service.set_chat_mute(
            chat=chat, muted=muted, until=until, silent=silent, show_previews=show_previews
        )

    tools["set_chat_mute"] = set_chat_mute

    @tool(
        server,
        "get_admin_log",
        (
            "تاریخچه اکشن‌های ادمین‌های یک کانال یا سوپرگروه را برمی‌گرداند: رویدادها با نوع اکشن، کاربر عامل، "
            "جزئیات و تاریخ. با query، admins، events و max_id/limit می‌توان فیلتر و صفحه‌بندی کرد."
        ),
    )
    async def get_admin_log(
        chat: ChatArg,
        query: Annotated[str | None, Field(max_length=200, description="عبارت جستجو در تاریخچه (اختیاری).")] = None,
        limit: LimitArg = 50,
        max_id: OffsetArg = 0,
        min_id: OffsetArg = 0,
        admins: Annotated[list[str] | None, Field(description="فقط اکشن‌های این ادمین‌ها (آیدی یا @username)؛ اختیاری.")] = None,
        events: Annotated[
            list[str] | None,
            Field(description="فیلتر نوع رویدادها؛ نمونه: [\"ban\",\"promote\",\"info\",\"invite\"]."),
        ] = None,
    ) -> dict[str, Any]:
        return await service.get_admin_log(
            chat=chat,
            query=query,
            limit=limit,
            max_id=max_id,
            min_id=min_id,
            admins=admins,
            events=events,
        )

    tools["get_admin_log"] = get_admin_log

    @tool(
        server,
        "create_invite_link",
        "لینک دعوت جدید برای گروه، سوپرگروه یا کانال می‌سازد. انتخاب‌های اختیاری: عنوان، تاریخ انقضا، محدودیت تعداد استفاده و نیاز به تایید ادمین.",
    )
    async def create_invite_link(
        chat: ChatArg,
        title: Annotated[str | None, Field(max_length=32, description="عنوان دلخواه لینک (اختیاری).")] = None,
        expire_date: IsoDateArg = None,
        usage_limit: Annotated[int | None, Field(ge=1, description="حداکثر تعداد استفاده از لینک (اختیاری).")] = None,
        request_needed: Annotated[bool, Field(description="نیاز به تایید ادمین برای پیوستن.")] = False,
    ) -> dict[str, Any]:
        return await service.create_invite_link(
            chat=chat,
            title=title,
            expire_date=expire_date,
            usage_limit=usage_limit,
            request_needed=request_needed,
        )

    tools["create_invite_link"] = create_invite_link

    @tool(
        server,
        "list_invite_links",
        "لینک‌های دعوت ساخته‌شده توسط حساب شما در یک چت را با صفحه‌بندی برمی‌گرداند: لینک، عنوان، وضعیت ابطال، انقضا، سقف و تعداد استفاده. برای صفحه بعد از next_offset_link و next_offset_date استفاده کنید.",
    )
    async def list_invite_links(
        chat: ChatArg,
        limit: LimitArg = 50,
        offset_date: IsoDateArg = None,
        offset_link: Annotated[str | None, Field(description="مقدار next_offset_link صفحه قبل (اختیاری).")] = None,
        revoked: Annotated[bool | None, Field(description="true فقط لینک‌های باطل‌شده، false فقط فعال، null همه.")] = None,
    ) -> dict[str, Any]:
        return await service.list_invite_links(
            chat=chat,
            limit=limit,
            offset_date=offset_date,
            offset_link=offset_link,
            revoked=revoked,
        )

    tools["list_invite_links"] = list_invite_links

    @tool(
        server,
        "revoke_invite_link",
        "یک لینک دعوت را باطل (revoke) می‌کند تا دیگر کسی با آن عضو نشود.",
    )
    async def revoke_invite_link(
        chat: ChatArg,
        link: Annotated[str, Field(min_length=2, description="لینک دعوت؛ نمونه: https://t.me/+AbCdEf.")],
    ) -> dict[str, Any]:
        return await service.revoke_invite_link(chat=chat, link=link)

    tools["revoke_invite_link"] = revoke_invite_link

    @tool(
        server,
        "delete_invite_link",
        "یک لینک دعوت را برای همیشه از فهرست لینک‌های چت حذف می‌کند.",
    )
    async def delete_invite_link(
        chat: ChatArg,
        link: Annotated[str, Field(min_length=2, description="لینک دعوت؛ نمونه: https://t.me/+AbCdEf.")],
    ) -> dict[str, Any]:
        return await service.delete_invite_link(chat=chat, link=link)

    tools["delete_invite_link"] = delete_invite_link

    @tool(
        server,
        "approve_join_request",
        "درخواست پیوستن یک کاربر به گروه یا کانال دارای تایید ادمین را تایید می‌کند. تلگرام در این نسخه API امکان فهرست‌کردن درخواست‌های در انتظار را نمی‌دهد؛ شناسه کاربر را از منبع دیگری بدهید.",
    )
    async def approve_join_request(chat: ChatArg, user: UserArg) -> dict[str, Any]:
        return await service.approve_join_request(chat=chat, user=user)

    tools["approve_join_request"] = approve_join_request

    @tool(
        server,
        "reject_join_request",
        "درخواست پیوستن یک کاربر به گروه یا کانال را رد می‌کند.",
    )
    async def reject_join_request(chat: ChatArg, user: UserArg) -> dict[str, Any]:
        return await service.reject_join_request(chat=chat, user=user)

    tools["reject_join_request"] = reject_join_request

    @tool(
        server,
        "approve_all_join_requests",
        "همه درخواست‌های پیوستن در انتظار یک چت (یا فقط درخواست‌های یک لینک مشخص) را یکجا تایید می‌کند.",
    )
    async def approve_all_join_requests(
        chat: ChatArg,
        link: Annotated[str | None, Field(description="محدود کردن به درخواست‌های یک لینک دعوت مشخص (اختیاری).")] = None,
    ) -> dict[str, Any]:
        return await service.approve_all_join_requests(chat=chat, link=link)

    tools["approve_all_join_requests"] = approve_all_join_requests

    @tool(
        server,
        "list_banned_members",
        "فهرست کاربران مسدود (banned) یا اخراج‌شده (kicked) یک سوپرگروه یا کانال را با محدودیت‌ها و تاریخ برمی‌گرداند. برای صفحه بعد next_offset را به offset بدهید.",
    )
    async def list_banned_members(
        chat: ChatArg,
        mode: Annotated[
            str,
            Field(description="نوع فهرست: banned (محدودشده‌ها) یا kicked (اخراج‌شده‌ها)."),
        ] = "banned",
        limit: LimitArg = 50,
        offset: OffsetArg = 0,
    ) -> dict[str, Any]:
        return await service.list_banned_members(
            chat=chat, mode=mode, limit=limit, offset=offset
        )

    tools["list_banned_members"] = list_banned_members

    @tool(
        server,
        "ban_member",
        "یک کاربر را در سوپرگروه یا کانال مسدود (ban) می‌کند. با until_date می‌توان بن موقت داد؛ بدون آن بن دائمی است.",
    )
    async def ban_member(
        chat: ChatArg,
        user: UserArg,
        until_date: IsoDateArg = None,
    ) -> dict[str, Any]:
        return await service.ban_member(chat=chat, user=user, until_date=until_date)

    tools["ban_member"] = ban_member

    @tool(
        server,
        "unban_member",
        "محدودیت‌ها و بن یک کاربر را در سوپرگروه یا کانال برمی‌دارد تا دوباره بتواند عضو شود.",
    )
    async def unban_member(chat: ChatArg, user: UserArg) -> dict[str, Any]:
        return await service.unban_member(chat=chat, user=user)

    tools["unban_member"] = unban_member

    @tool(
        server,
        "set_chat_photo",
        "عکس گروه، سوپرگروه یا کانال را با یک فایل محلی تغییر می‌دهد. به دسترسی ادمین با اجازه تغییر اطلاعات نیاز دارد.",
    )
    async def set_chat_photo(chat: ChatArg, file_path: FileArg) -> dict[str, Any]:
        return await service.set_chat_photo(chat=chat, file_path=file_path)

    tools["set_chat_photo"] = set_chat_photo

    @tool(
        server,
        "get_supergroup_info",
        "اطلاعات کامل یک سوپرگروه یا کانال را برمی‌گرداند: توضیحات، تعداد اعضا، حالت انجمن، حالت آهسته، چت لینک‌شده، تایید پیوستن، تنظیمات ارسال مهمان، پیام سنجاق‌شده و تماس صوتی.",
    )
    async def get_supergroup_info(chat: ChatArg) -> dict[str, Any]:
        return await service.get_supergroup_info(chat=chat)

    tools["get_supergroup_info"] = get_supergroup_info

    return tools
