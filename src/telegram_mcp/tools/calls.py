"""Group voice chat and live location tools."""

from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from ..services.calls import CallsService
from .common import (
    ChatArg,
    LimitArg,
    MessageIdArg,
    ReplyToArg,
    SilentArg,
    tool,
)


def register_call_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    service = CallsService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "get_group_call_info",
        "اطلاعات تماس صوتی فعال یک گروه، سوپرگروه یا کانال را برمی‌گرداند: شناسه تماس، عنوان، تعداد شرکت‌کنندگان، وضعیت ضبط، میوت بودن ورود و زمان شروع زمان‌بندی‌شده. اگر تماسی فعال نباشد active=false است.",
    )
    async def get_group_call_info(chat: ChatArg) -> dict[str, Any]:
        return await service.get_group_call_info(chat=chat)

    tools["get_group_call_info"] = get_group_call_info

    @tool(
        server,
        "list_group_call_participants",
        "شرکت‌کنندگان تماس صوتی فعال یک گروه یا کانال را با وضعیت میوت، خروج، ویدیو و اطلاعات کاربر برمی‌گرداند. با offset (مقدار next_offset) صفحه‌بندی می‌شود.",
    )
    async def list_group_call_participants(
        chat: ChatArg,
        limit: LimitArg = 100,
        offset: Annotated[str, Field(description="مقدار next_offset صفحه قبل؛ برای صفحه اول رشته خالی.")] = "",
    ) -> dict[str, Any]:
        return await service.list_group_call_participants(
            chat=chat, limit=limit, offset=offset
        )

    tools["list_group_call_participants"] = list_group_call_participants

    @tool(
        server,
        "join_group_call",
        "به تماس صوتی فعال یک گروه یا کانال با حساب فعلی می‌پیوندد (به صورت پیش‌فرض بی‌صدا). این ابزار عضویت API را انجام می‌دهد؛ پخش یا شنیدن صدای واقعی به کلاینت WebRTC نیاز دارد.",
    )
    async def join_group_call(
        chat: ChatArg,
        muted: Annotated[bool, Field(description="ورود با میکروفون بسته (muted).")] = True,
    ) -> dict[str, Any]:
        return await service.join_group_call(chat=chat, muted=muted)

    tools["join_group_call"] = join_group_call

    @tool(
        server,
        "leave_group_call",
        "از تماس صوتی فعال یک گروه یا کانال خارج می‌شود. اگر source را ندهید، مقدار ذخیره‌شده از join_group_call یا منبع حساب فعلی استفاده می‌شود.",
    )
    async def leave_group_call(
        chat: ChatArg,
        source: Annotated[int | None, Field(ge=0, description="شماره منبع (source) از خروجی join_group_call (اختیاری).")] = None,
    ) -> dict[str, Any]:
        return await service.leave_group_call(chat=chat, source=source)

    tools["leave_group_call"] = leave_group_call

    @tool(
        server,
        "send_live_location",
        "موقعیت مکانی زنده (Live Location) را با مدت نمایش مشخص به چت می‌فرستد. با heading جهت و با proximity_alert_radius شعاع هشدار نزدیکی را تنظیم کنید.",
    )
    async def send_live_location(
        chat: ChatArg,
        latitude: Annotated[float, Field(ge=-90, le=90, description="عرض جغرافیایی بین -90 تا 90.")],
        longitude: Annotated[float, Field(ge=-180, le=180, description="طول جغرافیایی بین -180 تا 180.")],
        period: Annotated[int, Field(ge=60, le=86400, description="مدت نمایش زنده به ثانیه (60 تا 86400).")] = 900,
        heading: Annotated[int | None, Field(ge=0, le=359, description="زاویه جهت حرکت بین 0 تا 359 درجه (اختیاری).")] = None,
        proximity_alert_radius: Annotated[int | None, Field(ge=0, description="شعاع هشدار نزدیکی (اختیاری).")] = None,
        reply_to: ReplyToArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await service.send_live_location(
            chat=chat,
            latitude=latitude,
            longitude=longitude,
            period=period,
            heading=heading,
            proximity_alert_radius=proximity_alert_radius,
            reply_to=reply_to,
            silent=silent,
        )

    tools["send_live_location"] = send_live_location

    @tool(
        server,
        "stop_live_location",
        "ارسال موقعیت مکانی زنده را برای یک پیام مشخص متوقف می‌کند.",
    )
    async def stop_live_location(chat: ChatArg, message_id: MessageIdArg) -> dict[str, Any]:
        return await service.stop_live_location(chat=chat, message_id=message_id)

    tools["stop_live_location"] = stop_live_location

    return tools
