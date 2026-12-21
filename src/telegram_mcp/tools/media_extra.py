"""Extra media tools: audio metadata, albums, local GIFs, location and contact."""

from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from ..services.media import MediaService
from .common import (
    CaptionArg,
    ChatArg,
    FileArg,
    ParseModeArg,
    ReplyToArg,
    ScheduleArg,
    SilentArg,
    tool,
)


def register_media_extra_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    media = MediaService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "send_audio",
        "فایل صوتی محلی را به صورت آهنگ با اطلاعات (metadata) عنوان، خواننده و مدت ارسال می‌کند. کپشن، ریپلای، زمان‌بندی و ارسال بی‌صدا پشتیبانی می‌شوند.",
    )
    async def send_audio(
        chat: ChatArg,
        file_path: FileArg,
        caption: CaptionArg = None,
        title: Annotated[str | None, Field(max_length=128, description="عنوان آهنگ (metadata).")] = None,
        performer: Annotated[str | None, Field(max_length=128, description="نام خواننده یا گروه (metadata).")] = None,
        duration: Annotated[int | None, Field(ge=0, description="مدت آهنگ به ثانیه (metadata).")] = None,
        reply_to: ReplyToArg = None,
        parse_mode: ParseModeArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await media.send_audio(
            chat=chat,
            file_path=file_path,
            caption=caption,
            title=title,
            performer=performer,
            duration=duration,
            reply_to=reply_to,
            parse_mode=parse_mode,
            schedule_date=schedule_date,
            silent=silent,
        )

    tools["send_audio"] = send_audio

    @tool(
        server,
        "send_album",
        (
            "چند عکس یا ویدیو (2 تا 10 فایل) را به صورت آلبوم ارسال می‌کند. "
            "caption برای اولین فایل آلبوم قرار می‌گیرد؛ برای کپشن جداگانه هر فایل از captions استفاده کنید. "
            "ریپلای، زمان‌بندی و ارسال بی‌صدا پشتیبانی می‌شوند."
        ),
    )
    async def send_album(
        chat: ChatArg,
        file_paths: Annotated[
            list[str],
            Field(min_length=2, max_length=10, description="مسیر 2 تا 10 فایل روی ماشین سرور MCP."),
        ],
        caption: CaptionArg = None,
        captions: Annotated[
            list[str | None] | None,
            Field(description="لیست کپشن برای هر فایل (هم‌اندازه file_paths)؛ اختیاری."),
        ] = None,
        reply_to: ReplyToArg = None,
        parse_mode: ParseModeArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await media.send_album(
            chat=chat,
            file_paths=file_paths,
            caption=caption,
            captions=captions,
            reply_to=reply_to,
            parse_mode=parse_mode,
            schedule_date=schedule_date,
            silent=silent,
        )

    tools["send_album"] = send_album

    @tool(
        server,
        "send_gif_file",
        "فایل گیف محلی (GIF یا MP4) را به صورت گیف متحرک تلگرام با کپشن اختیاری و ریپلای ارسال می‌کند.",
    )
    async def send_gif_file(
        chat: ChatArg,
        file_path: FileArg,
        caption: CaptionArg = None,
        reply_to: ReplyToArg = None,
        parse_mode: ParseModeArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await media.send_gif_file(
            chat=chat,
            file_path=file_path,
            caption=caption,
            reply_to=reply_to,
            parse_mode=parse_mode,
            schedule_date=schedule_date,
            silent=silent,
        )

    tools["send_gif_file"] = send_gif_file

    @tool(
        server,
        "send_location",
        "موقعیت جغرافیایی (latitude و longitude) را به صورت پیام نقشه به چت می‌فرستد. ریپلای، زمان‌بندی و ارسال بی‌صدا پشتیبانی می‌شوند.",
    )
    async def send_location(
        chat: ChatArg,
        latitude: Annotated[float, Field(ge=-90, le=90, description="عرض جغرافیایی بین -90 تا 90.")],
        longitude: Annotated[float, Field(ge=-180, le=180, description="طول جغرافیایی بین -180 تا 180.")],
        reply_to: ReplyToArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await media.send_location(
            chat=chat,
            latitude=latitude,
            longitude=longitude,
            reply_to=reply_to,
            schedule_date=schedule_date,
            silent=silent,
        )

    tools["send_location"] = send_location

    @tool(
        server,
        "send_contact",
        "یک مخاطب (شماره تلفن، نام و نام خانوادگی) را به صورت کارت مخاطب به چت می‌فرستد. ریپلای، زمان‌بندی و ارسال بی‌صدا پشتیبانی می‌شوند.",
    )
    async def send_contact(
        chat: ChatArg,
        phone_number: Annotated[str, Field(description="شماره تلفن با پیش‌شماره کشور؛ نمونه: +989120000000.")],
        first_name: Annotated[str, Field(min_length=1, max_length=64, description="نام مخاطب.")],
        last_name: Annotated[str, Field(max_length=64, description="نام خانوادگی مخاطب (اختیاری).")] = "",
        reply_to: ReplyToArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await media.send_contact(
            chat=chat,
            phone_number=phone_number,
            first_name=first_name,
            last_name=last_name,
            reply_to=reply_to,
            schedule_date=schedule_date,
            silent=silent,
        )

    tools["send_contact"] = send_contact

    @tool(
        server,
        "send_spoiler_media",
        (
            "یک عکس یا فایل را با حالت اسپویلر (تار و مخفی تا لمس) ارسال می‌کند. با spoiler=false می‌توان تار بودن را خاموش کرد، "
            "با noforwards=true از فوروارد شدن جلوگیری کرد و ریپلای، زمان‌بندی و ارسال بی‌صدا را تنظیم کرد. کپشن به صورت متن ساده است."
        ),
    )
    async def send_spoiler_media(
        chat: ChatArg,
        file_path: FileArg,
        caption: CaptionArg = None,
        as_photo: Annotated[bool, Field(description="true یعنی ارسال به صورت عکس (برای تصاویر)؛ false یعنی فایل سند.")] = True,
        spoiler: Annotated[bool, Field(description="تار کردن پیش‌نمایش رسانه تا لمس.")] = True,
        noforwards: Annotated[bool, Field(description="جلوگیری از فوروارد شدن رسانه.")] = False,
        reply_to: ReplyToArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await media.send_spoiler_media(
            chat=chat,
            file_path=file_path,
            caption=caption,
            as_photo=as_photo,
            spoiler=spoiler,
            noforwards=noforwards,
            reply_to=reply_to,
            schedule_date=schedule_date,
            silent=silent,
        )

    tools["send_spoiler_media"] = send_spoiler_media

    return tools
