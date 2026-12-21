"""Story, nearby and close-relation tools."""

from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from pydantic import Field

from ..services.stories import StoriesService
from .common import CaptionArg, FileArg, LimitArg, UserArg, tool


def register_story_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    service = StoriesService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "list_stories",
        (
            "استوری‌های مخاطبین و حساب‌های موجود در لیست استوری تلگرام را با صفحه‌بندی برمی‌گرداند. "
            "هر مورد شامل اطلاعات صاحب استوری، max_read_id و لیست استوری‌ها با رسانه، کپشن، تاریخ انقضا و بازدید است."
        ),
    )
    async def list_stories(
        limit: LimitArg = 20,
        offset: Annotated[int, Field(ge=0, description="تعداد صاحبان استوری صفحه قبل؛ برای صفحه اول 0.")] = 0,
    ) -> dict[str, Any]:
        return await service.list_stories(limit=limit, offset=offset)

    tools["list_stories"] = list_stories

    @tool(
        server,
        "get_user_stories",
        "استوری‌های یک کاربر مشخص را با صفحه‌بندی برمی‌گرداند؛ شامل شناسه استوری، رسانه، کپشن، تاریخ و بازدید.",
    )
    async def get_user_stories(
        user: UserArg,
        limit: Annotated[int, Field(ge=1, le=100, description="حداکثر تعداد استوری (1 تا 100).")] = 50,
        offset: Annotated[int, Field(ge=0, description="تعداد استوری‌های صفحه قبل؛ برای صفحه اول 0.")] = 0,
    ) -> dict[str, Any]:
        return await service.get_user_stories(user=user, limit=limit, offset=offset)

    tools["get_user_stories"] = get_user_stories

    @tool(
        server,
        "mark_stories_read",
        "استوری‌های یک کاربر را خوانده‌شده (seen) علامت می‌زند. اگر max_id را ندهید، تا آخرین استوری موجود خوانده می‌شود.",
    )
    async def mark_stories_read(
        user: UserArg,
        max_id: Annotated[int | None, Field(gt=0, description="خوانده‌شدن استوری‌ها تا این شناسه (اختیاری).")] = None,
    ) -> dict[str, Any]:
        return await service.mark_stories_read(user=user, max_id=max_id)

    tools["mark_stories_read"] = mark_stories_read

    @tool(
        server,
        "hide_stories",
        "استوری‌های یک کاربر را از لیست استوری خود مخفی می‌کند یا با hidden=false دوباره نمایش می‌دهد.",
    )
    async def hide_stories(
        user: UserArg,
        hidden: Annotated[bool, Field(description="true برای مخفی کردن استوری‌ها، false برای نمایش دوباره.")] = True,
    ) -> dict[str, Any]:
        return await service.hide_stories(user=user, hidden=hidden)

    tools["hide_stories"] = hide_stories

    @tool(
        server,
        "download_story",
        "رسانه یک استوری مشخص را در پوشه دانلود سرور (TELEGRAM_DOWNLOAD_DIR) ذخیره می‌کند و مسیر، نام و حجم فایل را برمی‌گرداند.",
    )
    async def download_story(
        user: UserArg,
        story_id: Annotated[int, Field(gt=0, description="شناسه عددی استوری.")],
        filename: Annotated[str | None, Field(description="نام فایل مقصد داخل پوشه دانلود (اختیاری)؛ نمونه: story.jpg")] = None,
    ) -> dict[str, Any]:
        return await service.download_story(user=user, story_id=story_id, filename=filename)

    tools["download_story"] = download_story

    @tool(
        server,
        "post_story",
        (
            "یک استوری جدید از فایل تصویر یا ویدیوی محلی در حساب خودتان منتشر می‌کند. "
            "privacy یکی از all، contacts یا close_friends است. period مدت نمایش به ثانیه "
            "(بین 21600 تا 86400) و caption متن اختیاری استوری است."
        ),
    )
    async def post_story(
        file_path: FileArg,
        caption: Annotated[str | None, Field(max_length=2048, description="کپشن استوری (اختیاری).")] = None,
        period: Annotated[int, Field(ge=21600, le=86400, description="مدت نمایش استوری به ثانیه: 21600، 43200 یا 86400.")] = 86400,
        privacy: Annotated[
            Literal["all", "contacts", "close_friends"],
            Field(description="چه کسانی استوری را ببینند: همه، مخاطبین یا دوستان نزدیک."),
        ] = "all",
        pinned: Annotated[bool, Field(description="پین کردن استوری در پروفایل.")] = False,
        noforwards: Annotated[bool, Field(description="جلوگیری از فوروارد و ذخیره استوری توسط دیگران.")] = True,
    ) -> dict[str, Any]:
        return await service.post_story(
            file_path=file_path,
            caption=caption,
            period=period,
            privacy=privacy,
            pinned=pinned,
            noforwards=noforwards,
        )

    tools["post_story"] = post_story

    @tool(
        server,
        "list_nearby_users",
        (
            "کاربران نزدیک (People Nearby) را بر اساس موقعیت جغرافیایی برمی‌گرداند. "
            "به مختصات latitude و longitude نیاز دارد. با online_only=true فقط کاربران آنلاین برگردانده می‌شوند."
        ),
    )
    async def list_nearby_users(
        latitude: Annotated[float, Field(ge=-90, le=90, description="عرض جغرافیایی بین -90 تا 90.")],
        longitude: Annotated[float, Field(ge=-180, le=180, description="طول جغرافیایی بین -180 تا 180.")],
        limit: LimitArg = 20,
        offset: Annotated[int, Field(ge=0, description="تعداد کاربران صفحه قبل؛ برای صفحه اول 0.")] = 0,
        online_only: Annotated[bool, Field(description="true یعنی فقط کاربران آنلاین.")] = True,
    ) -> dict[str, Any]:
        return await service.list_nearby_users(
            latitude=latitude,
            longitude=longitude,
            limit=limit,
            offset=offset,
            online_only=online_only,
        )

    tools["list_nearby_users"] = list_nearby_users

    return tools
