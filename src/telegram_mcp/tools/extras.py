"""Stickers, GIFs, emoji, polls, reactions and presence tools."""

from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from pydantic import Field

from ..services.interactions import InteractionsService
from ..services.presence import PresenceService
from ..services.stickers import StickersService
from .common import (
    AccessHashArg,
    CaptionArg,
    ChatArg,
    DocumentIdArg,
    FileReferenceArg,
    Limit200Arg,
    LimitArg,
    MessageIdArg,
    OffsetArg,
    ReplyToArg,
    ScheduleArg,
    SilentArg,
    TextArg,
    tool,
)


def register_extra_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    stickers = StickersService(manager)
    interactions = InteractionsService(manager)
    presence = PresenceService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "list_sticker_sets",
        "لیست استیکرست‌های نصب‌شده روی حساب تلگرام را برمی‌گرداند: شناسه، عنوان، short_name و تعداد استیکرها.",
    )
    async def list_sticker_sets(
        limit: LimitArg = 50,
        offset: Annotated[int, Field(ge=0, description="تعداد استیکرست‌های صفحه قبل؛ برای صفحه بعد از next_offset استفاده کنید.")] = 0,
    ) -> dict[str, Any]:
        return await stickers.list_sticker_sets(limit=limit, offset=offset)

    tools["list_sticker_sets"] = list_sticker_sets

    @tool(
        server,
        "list_stickers",
        (
            "استیکرهای یک استیکرست را با صفحه‌بندی برمی‌گرداند. هر استیکر شامل شناسه، access_hash، "
            "file_reference (Base64)، ایموجی‌ها، نوع و ابعاد است؛ همین مقادیر را به send_sticker بدهید."
        ),
    )
    async def list_stickers(
        set_name: Annotated[str, Field(min_length=1, description="نام کوتاه استیکرست (short_name) از list_sticker_sets.")],
        limit: LimitArg = 50,
        offset: OffsetArg = 0,
    ) -> dict[str, Any]:
        return await stickers.list_stickers(set_name=set_name, limit=limit, offset=offset)

    tools["list_stickers"] = list_stickers

    @tool(
        server,
        "send_sticker",
        "یک استیکر را با استفاده از شناسه، access_hash و file_reference که از list_stickers گرفته‌اید به چت می‌فرستد.",
    )
    async def send_sticker(
        chat: ChatArg,
        sticker_id: DocumentIdArg,
        access_hash: AccessHashArg,
        file_reference: FileReferenceArg = None,
        reply_to: ReplyToArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await stickers.send_sticker(
            chat=chat,
            sticker_id=sticker_id,
            access_hash=access_hash,
            file_reference=file_reference,
            reply_to=reply_to,
            schedule_date=schedule_date,
            silent=silent,
        )

    tools["send_sticker"] = send_sticker

    @tool(
        server,
        "list_saved_gifs",
        "گیف‌های ذخیره‌شده (Saved GIFs) حساب تلگرام را برمی‌گرداند: شناسه، access_hash، file_reference، حجم و ابعاد.",
    )
    async def list_saved_gifs(
        limit: LimitArg = 50,
        offset: Annotated[int, Field(ge=0, description="تعداد گیف‌های صفحه قبل؛ برای صفحه بعد از next_offset استفاده کنید.")] = 0,
    ) -> dict[str, Any]:
        return await stickers.list_saved_gifs(limit=limit, offset=offset)

    tools["list_saved_gifs"] = list_saved_gifs

    @tool(
        server,
        "send_gif",
        "یک گیف ذخیره‌شده را با شناسه، access_hash و file_reference از list_saved_gifs و با کپشن اختیاری ارسال می‌کند. برای گیف محلی از send_file استفاده کنید.",
    )
    async def send_gif(
        chat: ChatArg,
        document_id: DocumentIdArg,
        access_hash: AccessHashArg,
        file_reference: FileReferenceArg = None,
        caption: CaptionArg = None,
        reply_to: ReplyToArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await stickers.send_gif(
            chat=chat,
            document_id=document_id,
            access_hash=access_hash,
            file_reference=file_reference,
            caption=caption,
            reply_to=reply_to,
            schedule_date=schedule_date,
            silent=silent,
        )

    tools["send_gif"] = send_gif

    @tool(
        server,
        "list_emojis",
        (
            "لیست ایموجی‌های استاندارد یونیکد را به صورت دسته‌بندی‌شده برمی‌گرداند "
            "(smileys، gestures، hearts، animals، food، activities، travel، objects، symbols، flags). "
            "اگر category خالی باشد همه دسته‌ها برمی‌گردد."
        ),
    )
    async def list_emojis(
        category: Annotated[
            str | None,
            Field(description="نام دسته (اختیاری)؛ نمونه: smileys، hearts، flags."),
        ] = None,
    ) -> dict[str, Any]:
        return await stickers.list_emojis(category=category)

    tools["list_emojis"] = list_emojis

    @tool(
        server,
        "send_emojis",
        "یک یا چند ایموجی را به صورت پیام متنی به چت می‌فرستد (با repeat بین 1 تا 10 تکرار).",
    )
    async def send_emojis(
        chat: ChatArg,
        emoji: Annotated[str, Field(min_length=1, max_length=64, description="ایموجی یا متن کوتاه ایموجی؛ نمونه: 😀 یا 🔥🎉")],
        repeat: Annotated[int, Field(ge=1, le=10, description="تعداد تکرار ایموجی (1 تا 10).")] = 1,
        reply_to: ReplyToArg = None,
        schedule_date: ScheduleArg = None,
    ) -> dict[str, Any]:
        return await stickers.send_emojis(
            chat=chat,
            emoji=emoji,
            repeat=repeat,
            reply_to=reply_to,
            schedule_date=schedule_date,
        )

    tools["send_emojis"] = send_emojis

    @tool(
        server,
        "list_available_reactions",
        "لیست ری‌اکشن‌های ایموجی مجاز تلگرام (ReactionEmoji) را با عنوان، فعال بودن و ویژه‌بودن پریمیوم برمی‌گرداند.",
    )
    async def list_available_reactions(
        limit: Limit200Arg = 100,
        offset: Annotated[int, Field(ge=0, description="تعداد ری‌اکشن‌های صفحه قبل؛ برای صفحه بعد از next_offset استفاده کنید.")] = 0,
    ) -> dict[str, Any]:
        return await stickers.list_available_reactions(limit=limit, offset=offset)

    tools["list_available_reactions"] = list_available_reactions

    @tool(
        server,
        "create_poll",
        (
            "یک نظرسنجی در چت می‌سازد. options بین 2 تا 10 گزینه است. "
            "برای نظرسنجی ناشناس is_anonymous=true (پیش‌فرض)، برای چندجوابی allows_multiple_answers=true "
            "و برای آزمونی quiz_mode=true به همراه correct_option_index (شماره گزینه صحیح از صفر) بدهید."
        ),
    )
    async def create_poll(
        chat: ChatArg,
        question: Annotated[str, Field(min_length=1, max_length=300, description="متن سوال نظرسنجی (حداکثر 300 کاراکتر).")],
        options: Annotated[
            list[str],
            Field(min_length=2, max_length=10, description="گزینه‌های نظرسنجی؛ 2 تا 10 رشته غیرتکراری."),
        ],
        is_anonymous: Annotated[bool, Field(description="true یعنی رأی‌دهندگان ناشناس‌اند.")] = True,
        allows_multiple_answers: Annotated[bool, Field(description="true یعنی کاربر می‌تواند چند گزینه انتخاب کند.")] = False,
        quiz_mode: Annotated[bool, Field(description="true یعنی نظرسنجی آزمونی با یک گزینه صحیح.")] = False,
        correct_option_index: Annotated[
            int | None,
            Field(ge=0, le=9, description="شماره گزینه صحیح از صفر (فقط برای quiz_mode)."),
        ] = None,
        reply_to: ReplyToArg = None,
        schedule_date: ScheduleArg = None,
        silent: SilentArg = False,
    ) -> dict[str, Any]:
        return await interactions.create_poll(
            chat=chat,
            question=question,
            options=options,
            is_anonymous=is_anonymous,
            allows_multiple_answers=allows_multiple_answers,
            quiz_mode=quiz_mode,
            correct_option_index=correct_option_index,
            reply_to=reply_to,
            schedule_date=schedule_date,
            silent=silent,
        )

    tools["create_poll"] = create_poll

    @tool(
        server,
        "vote_poll",
        "به یک نظرسنجی رأی می‌دهد. options لیست شماره گزینه‌ها از صفر است؛ برای نظرسنجی چندجوابی چند شماره بدهید. لیست خالی رأی را برمی‌دارد.",
    )
    async def vote_poll(
        chat: ChatArg,
        message_id: MessageIdArg,
        options: Annotated[
            list[int],
            Field(max_length=10, description="شماره گزینه‌های رأی از صفر؛ نمونه: [0] یا [0,2]."),
        ],
    ) -> dict[str, Any]:
        return await interactions.vote_poll(chat=chat, message_id=message_id, options=options)

    tools["vote_poll"] = vote_poll

    @tool(
        server,
        "react_to_message",
        "به یک پیام ری‌اکشن ایموجی می‌زند. اگر emoji خالی یا null باشد، ری‌اکشن شما از پیام برداشته می‌شود. با big=true انیمیشن بزرگ‌تر نمایش داده می‌شود.",
    )
    async def react_to_message(
        chat: ChatArg,
        message_id: MessageIdArg,
        emoji: Annotated[str | None, Field(max_length=32, description="ایموجی ری‌اکشن؛ نمونه: 👍. خالی یعنی برداشتن ری‌اکشن.")] = None,
        big: Annotated[bool, Field(description="نمایش افکت بزرگ ری‌اکشن.")] = False,
    ) -> dict[str, Any]:
        return await interactions.react_to_message(
            chat=chat, message_id=message_id, emoji=emoji, big=big
        )

    tools["react_to_message"] = react_to_message

    @tool(
        server,
        "get_reactions",
        "ری‌اکشن‌های یک پیام را برمی‌گرداند: ایموجی، تعداد، اینکه شما انتخاب کرده‌اید یا نه و نوع ری‌اکشن.",
    )
    async def get_reactions(chat: ChatArg, message_id: MessageIdArg) -> dict[str, Any]:
        return await interactions.get_reactions(chat=chat, message_id=message_id)

    tools["get_reactions"] = get_reactions

    @tool(
        server,
        "get_reaction_users",
        "فهرست کاربرانی که به یک پیام ری‌اکشن داده‌اند را با کاربر، ایموجی (یا شناسه ایموجی سفارشی)، تاریخ و صفحه‌بندی برمی‌گرداند. با reaction می‌توان только یک ایموجی را فیلتر کرد.",
    )
    async def get_reaction_users(
        chat: ChatArg,
        message_id: MessageIdArg,
        reaction: Annotated[str | None, Field(max_length=32, description="فیلتر روی یک ایموجی مشخص؛ نمونه: 👍 (اختیاری).")] = None,
        limit: LimitArg = 100,
        offset: Annotated[str | None, Field(description="مقدار next_offset صفحه قبل (اختیاری).")] = None,
    ) -> dict[str, Any]:
        return await interactions.get_reaction_users(
            chat=chat,
            message_id=message_id,
            reaction=reaction,
            limit=limit,
            offset=offset,
        )

    tools["get_reaction_users"] = get_reaction_users

    @tool(
        server,
        "remove_reaction",
        "ری‌اکشن حساب شما را از یک پیام برمی‌دارد.",
    )
    async def remove_reaction(chat: ChatArg, message_id: MessageIdArg) -> dict[str, Any]:
        return await interactions.remove_reaction(chat=chat, message_id=message_id)

    tools["remove_reaction"] = remove_reaction

    @tool(
        server,
        "set_online",
        "وضعیت حساب را آنلاین یا آفلاین می‌کند. online=false یعنی آفلاین (مخفی از دیگران تا پیام بعدی).",
    )
    async def set_online(
        online: Annotated[bool, Field(description="true برای آنلاین، false برای آفلاین.")] = True,
    ) -> dict[str, Any]:
        return await presence.set_online(online=online)

    tools["set_online"] = set_online

    @tool(
        server,
        "send_typing",
        (
            "در یک چت وضعیت «در حال تایپ» یا اکشن دیگری را نشان می‌دهد. "
            "اکشن‌ها: typing، upload_photo، record_audio، upload_video، record_video، "
            "upload_document، choose_sticker، cancel."
        ),
    )
    async def send_typing(
        chat: ChatArg,
        action: Annotated[
            Literal[
                "typing",
                "upload_photo",
                "record_audio",
                "upload_video",
                "record_video",
                "upload_document",
                "choose_sticker",
                "cancel",
            ],
            Field(description="نوع اکشن وضعیت؛ پیش‌فرض typing."),
        ] = "typing",
    ) -> dict[str, Any]:
        return await presence.send_typing(chat=chat, action=action)

    tools["send_typing"] = send_typing

    return tools
