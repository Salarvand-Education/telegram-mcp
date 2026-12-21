"""Domain errors with Persian messages and translation of Telethon errors."""

from __future__ import annotations

from pathlib import Path
from typing import Any


class TelegramMCPError(Exception):
    """Base error returned to MCP clients as clean JSON."""

    code = "TELEGRAM_ERROR"
    default_hint: str | None = None

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        hint: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        self.hint = hint if hint is not None else self.default_hint

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.hint:
            data["hint"] = self.hint
        return data


class ConfigError(TelegramMCPError):
    code = "CONFIG_ERROR"


class ValidationError(TelegramMCPError):
    code = "VALIDATION_ERROR"


class NotAuthorizedError(TelegramMCPError):
    code = "NOT_AUTHORIZED"
    default_hint = (
        "ابزار telegram_login را صدا بزنید یا در ترمینال دستور "
        "`telegram-mcp login` را اجرا کنید."
    )


class AuthCodeRequiredError(TelegramMCPError):
    code = "AUTH_CODE_REQUIRED"

    def __init__(self, code_file: Path | None = None, phone_hint: str | None = None) -> None:
        if code_file is not None:
            message = (
                "کد تایید تلگرام لازم است. کد را در فایل زیر بگذارید و دوباره تلاش کنید: "
                f"{code_file}"
            )
            hint = "یا فیلد code را در فراخوانی telegram_login بفرستید."
        else:
            message = "کد تایید تلگرام لازم است."
            hint = "فیلد code را در فراخوانی telegram_login بفرستید."
        if phone_hint:
            hint = f"{hint} شماره مقصد: {phone_hint}"
        super().__init__(message, hint=hint)


class AuthTwoFactorRequiredError(TelegramMCPError):
    code = "AUTH_2FA_REQUIRED"
    default_hint = (
        "فیلد password را بفرستید، TELEGRAM_PASSWORD_FILE را تنظیم کنید "
        "یا در ترمینال دستور `telegram-mcp login` را اجرا کنید."
    )

    def __init__(self) -> None:
        super().__init__("این حساب رمز تایید دو مرحله‌ای (2FA) دارد و رمز لازم است.")


class ChatNotFoundError(TelegramMCPError):
    code = "CHAT_NOT_FOUND"

    def __init__(self, ref: Any = None) -> None:
        suffix = f": {ref}" if ref is not None else ""
        super().__init__(
            f"چت یا کاربر پیدا نشد{suffix}.",
            hint="آیدی عددی، @username یا لینک معتبر بفرستید. برای پیدا کردن chat_id از list_chats یا search_chats استفاده کنید.",
        )


class MessageNotFoundError(TelegramMCPError):
    code = "MESSAGE_NOT_FOUND"

    def __init__(self, message_id: Any = None) -> None:
        suffix = f": {message_id}" if message_id is not None else ""
        super().__init__(f"پیام پیدا نشد{suffix}.")


class MediaError(TelegramMCPError):
    code = "MEDIA_ERROR"


class ToolError(TelegramMCPError):
    """Generic Persian error raised by tools for expected failures."""

    code = "TOOL_ERROR"


# Telethon exception class name -> (code, Persian message, hint)
_ERROR_MAP: dict[str, tuple[str, str, str | None]] = {
    "SessionPasswordNeededError": (
        "AUTH_2FA_REQUIRED",
        "این حساب رمز تایید دو مرحله‌ای (2FA) دارد و رمز لازم است.",
        "رمز 2FA را در فیلد password یا فایل TELEGRAM_PASSWORD_FILE بفرستید.",
    ),
    "PasswordHashInvalidError": (
        "AUTH_PASSWORD_INVALID",
        "رمز تایید دو مرحله‌ای اشتباه است.",
        None,
    ),
    "PhoneCodeInvalidError": (
        "AUTH_CODE_INVALID",
        "کد تایید واردشده اشتباه است.",
        "کد جدید را از تلگرام بخوانید و دوباره تلاش کنید.",
    ),
    "PhoneCodeEmptyError": (
        "AUTH_CODE_INVALID",
        "کد تایید خالی است.",
        None,
    ),
    "PhoneCodeExpiredError": (
        "AUTH_CODE_EXPIRED",
        "کد تایید منقضی شده است.",
        "دوباره telegram_login را صدا بزنید تا کد جدید فرستاده شود.",
    ),
    "PhoneNumberInvalidError": (
        "PHONE_INVALID",
        "شماره تلفن نامعتبر است.",
        "شماره را با پیش‌شماره کشور بفرستید؛ مثلاً +989120000000.",
    ),
    "PhoneNumberBannedError": (
        "PHONE_BANNED",
        "این شماره تلفن در تلگرام مسدود شده است.",
        None,
    ),
    "AuthKeyUnregisteredError": (
        "SESSION_INVALID",
        "نشست تلگرام معتبر نیست یا از حساب خارج شده است.",
        "دستور `telegram-mcp login` را دوباره اجرا کنید.",
    ),
    "SessionRevokedError": (
        "SESSION_INVALID",
        "نشست تلگرام باطل شده است.",
        "دستور `telegram-mcp login` را دوباره اجرا کنید.",
    ),
    "SessionExpiredError": (
        "SESSION_INVALID",
        "نشست تلگرام منقضی شده است.",
        "دستور `telegram-mcp login` را دوباره اجرا کنید.",
    ),
    "AuthKeyInvalidError": (
        "SESSION_INVALID",
        "کلید نشست تلگرام نامعتبر است.",
        "دستور `telegram-mcp login` را دوباره اجرا کنید.",
    ),
    "UserDeactivatedError": (
        "ACCOUNT_DEACTIVATED",
        "این حساب تلگرام غیرفعال شده است.",
        None,
    ),
    "UserDeactivatedBanError": (
        "ACCOUNT_BANNED",
        "این حساب تلگرام مسدود شده است.",
        None,
    ),
    "FloodWaitError": (
        "FLOOD_WAIT",
        "تلگرام موقتاً درخواست‌های زیاد را محدود کرده است.",
        "کمی صبر کنید و دوباره تلاش کنید.",
    ),
    "FloodPremiumWaitError": (
        "FLOOD_WAIT",
        "تلگرام موقتاً درخواست‌های زیاد را محدود کرده است.",
        "کمی صبر کنید و دوباره تلاش کنید.",
    ),
    "SlowModeWaitError": (
        "SLOW_MODE_WAIT",
        "حالت آهسته گروه فعال است و باید چند ثانیه صبر کنید.",
        None,
    ),
    "ChatWriteForbiddenError": (
        "CHAT_WRITE_FORBIDDEN",
        "شما اجازه ارسال پیام در این چت را ندارید.",
        None,
    ),
    "ChatSendMediaForbiddenError": (
        "MEDIA_FORBIDDEN",
        "شما اجازه ارسال رسانه در این چت را ندارید.",
        None,
    ),
    "ChatSendStickersForbiddenError": (
        "STICKER_FORBIDDEN",
        "شما اجازه ارسال استیکر در این چت را ندارید.",
        None,
    ),
    "ChatSendGifsForbiddenError": (
        "GIF_FORBIDDEN",
        "شما اجازه ارسال گیف در این چت را ندارید.",
        None,
    ),
    "ChatSendInlineForbiddenError": (
        "INLINE_FORBIDDEN",
        "شما اجازه ارسال دکمه شیشه‌ای در این چت را ندارید.",
        None,
    ),
    "ChatAdminRequiredError": (
        "ADMIN_REQUIRED",
        "این عملیات به دسترسی ادمین نیاز دارد.",
        None,
    ),
    "ChatCreatorRequiredError": (
        "CREATOR_REQUIRED",
        "این عملیات فقط توسط سازنده گروه یا کانال ممکن است.",
        None,
    ),
    "ChannelPrivateError": (
        "CHANNEL_PRIVATE",
        "این کانال یا گروه خصوصی است و شما به آن دسترسی ندارید.",
        None,
    ),
    "ChatForbiddenError": (
        "CHAT_FORBIDDEN",
        "شما به این گروه دسترسی ندارید.",
        None,
    ),
    "ChannelInvalidError": (
        "CHAT_NOT_FOUND",
        "کانال یا گروه پیدا نشد.",
        None,
    ),
    "ChatInvalidError": (
        "CHAT_NOT_FOUND",
        "گروه پیدا نشد.",
        None,
    ),
    "UsernameNotOccupiedError": (
        "USERNAME_NOT_FOUND",
        "این نام کاربری در تلگرام وجود ندارد.",
        None,
    ),
    "UsernameInvalidError": (
        "USERNAME_INVALID",
        "نام کاربری نامعتبر است.",
        None,
    ),
    "UsernamesTooManyError": (
        "USERNAME_LIMIT",
        "تعداد نام‌های کاربری به سقف مجاز تلگرام رسیده است.",
        None,
    ),
    "MessageIdInvalidError": (
        "MESSAGE_NOT_FOUND",
        "شناسه پیام نامعتبر است.",
        None,
    ),
    "MessageEmptyError": (
        "MESSAGE_NOT_FOUND",
        "پیام پیدا نشد یا حذف شده است.",
        None,
    ),
    "MessageAuthorRequiredError": (
        "MESSAGE_NOT_OWNED",
        "فقط فرستنده پیام می‌تواند آن را ویرایش یا حذف کند.",
        None,
    ),
    "MessageEditTimeExpiredError": (
        "EDIT_TIME_EXPIRED",
        "زمان مجاز ویرایش این پیام تمام شده است.",
        None,
    ),
    "MessageNotModifiedError": (
        "MESSAGE_NOT_MODIFIED",
        "متن پیام تغییری نکرده است.",
        None,
    ),
    "MessageTooLongError": (
        "MESSAGE_TOO_LONG",
        "متن پیام از حد مجاز تلگرام طولانی‌تر است.",
        None,
    ),
    "UserAlreadyParticipantError": (
        "ALREADY_MEMBER",
        "شما از قبل عضو این گروه یا کانال هستید.",
        None,
    ),
    "UserNotParticipantError": (
        "NOT_PARTICIPANT",
        "کاربر یا حساب شما عضو این گروه یا کانال نیست.",
        None,
    ),
    "InviteHashExpiredError": (
        "INVITE_EXPIRED",
        "لینک دعوت منقضی شده است.",
        None,
    ),
    "InviteHashInvalidError": (
        "INVITE_INVALID",
        "لینک دعوت نامعتبر است.",
        None,
    ),
    "InviteHashEmptyError": (
        "INVITE_INVALID",
        "لینک دعوت نامعتبر است.",
        None,
    ),
    "UserPrivacyRestrictedError": (
        "PRIVACY_RESTRICTED",
        "تنظیمات حریم خصوصی کاربر اجازه این عملیات را نمی‌دهد.",
        None,
    ),
    "UserChannelsTooMuchError": (
        "TOO_MANY_CHANNELS",
        "کاربر در کانال‌ها یا گروه‌های زیادی عضو است.",
        None,
    ),
    "UsersTooMuchError": (
        "TOO_MANY_USERS",
        "تعداد کاربران از حد مجاز این عملیات بیشتر است.",
        None,
    ),
    "ChatTooMuchError": (
        "TOO_MANY_CHATS",
        "شما در گروه‌ها یا کانال‌های زیادی عضو هستید.",
        None,
    ),
    "PollClosedError": (
        "POLL_CLOSED",
        "این نظرسنجی بسته شده است.",
        None,
    ),
    "OptionInvalidError": (
        "POLL_OPTION_INVALID",
        "گزینه انتخاب‌شده برای این نظرسنجی معتبر نیست.",
        None,
    ),
    "ReactionInvalidError": (
        "REACTION_INVALID",
        "این ری‌اکشن برای این چت مجاز نیست.",
        None,
    ),
    "ReactionsTooManyError": (
        "REACTION_LIMIT",
        "تعداد ری‌اکشن‌ها از حد مجاز بیشتر است.",
        None,
    ),
    "FilePartsInvalidError": (
        "FILE_INVALID",
        "فایل نامعتبر است یا کامل ارسال نشده است.",
        None,
    ),
    "FilePartMissingError": (
        "FILE_INVALID",
        "بخشی از فایل ارسال نشده است. دوباره تلاش کنید.",
        None,
    ),
    "MediaEmptyError": (
        "MEDIA_EMPTY",
        "پیام رسانه‌ای ندارد.",
        None,
    ),
    "BotResponseTimeoutError": (
        "BOT_TIMEOUT",
        "ربات تلگرام به‌موقع پاسخ نداد.",
        None,
    ),
    "UserBlockedError": (
        "USER_BLOCKED",
        "کاربر شما را مسدود کرده و ارسال پیام ممکن نیست.",
        None,
    ),
    "YouBlockedUserError": (
        "YOU_BLOCKED_USER",
        "شما این کاربر را مسدود کرده‌اید؛ برای تعامل ابتدا آنبلاک کنید.",
        "از unblock_contact استفاده کنید.",
    ),
    "ChatGuestSendForbiddenError": (
        "GUEST_SEND_FORBIDDEN",
        "ارسال پیام برای مهمان یا کاربر جدید در این چت مجاز نیست.",
        None,
    ),
    "ChatRestrictedError": (
        "CHAT_RESTRICTED",
        "حساب شما در این چت محدود شده است.",
        None,
    ),
    "ChatSendPlainForbiddenError": (
        "PLAIN_FORBIDDEN",
        "ارسال پیام متنی در این چت مجاز نیست.",
        None,
    ),
    "ChatSendPhotosForbiddenError": (
        "PHOTO_FORBIDDEN",
        "شما اجازه ارسال عکس در این چت را ندارید.",
        None,
    ),
    "ChatSendVideosForbiddenError": (
        "VIDEO_FORBIDDEN",
        "شما اجازه ارسال ویدیو در این چت را ندارید.",
        None,
    ),
    "ChatSendVoicesForbiddenError": (
        "VOICE_FORBIDDEN",
        "شما اجازه ارسال پیام صوتی در این چت را ندارید.",
        None,
    ),
    "ChatSendAudiosForbiddenError": (
        "AUDIO_FORBIDDEN",
        "شما اجازه ارسال فایل صوتی در این چت را ندارید.",
        None,
    ),
    "ChatSendDocsForbiddenError": (
        "DOCUMENT_FORBIDDEN",
        "شما اجازه ارسال فایل در این چت را ندارید.",
        None,
    ),
    "ChatSendPollForbiddenError": (
        "POLL_FORBIDDEN",
        "شما اجازه ارسال نظرسنجی در این چت را ندارید.",
        None,
    ),
    "ChatSendGameForbiddenError": (
        "GAME_FORBIDDEN",
        "شما اجازه ارسال بازی در این چت را ندارید.",
        None,
    ),
    "ChatSendGeoForbiddenError": (
        "LOCATION_FORBIDDEN",
        "شما اجازه ارسال موقعیت مکانی در این چت را ندارید.",
        None,
    ),
    "ChatPollClosedError": (
        "POLL_CLOSED",
        "این نظرسنجی بسته شده است.",
        None,
    ),
    "MediaCaptionTooLongError": (
        "CAPTION_TOO_LONG",
        "کپشن رسانه از حد مجاز تلگرام طولانی‌تر است.",
        "کپشن را کوتاه‌تر کنید؛ حداکثر 1024 کاراکتر.",
    ),
    "PhotoInvalidDimensionsError": (
        "PHOTO_INVALID",
        "ابعاد عکس نامعتبر است.",
        None,
    ),
    "PhotoSaveFileInvalidError": (
        "PHOTO_INVALID",
        "ذخیره عکس ناموفق بود یا فایل عکس معتبر نیست.",
        None,
    ),
    "PhotoExtInvalidError": (
        "PHOTO_INVALID",
        "فرمت یا پسوند عکس پشتیبانی نمی‌شود.",
        None,
    ),
    "FileReferenceExpiredError": (
        "FILE_REFERENCE_EXPIRED",
        "اعتبار ارجاع فایل تمام شده است.",
        "فهرست را دوباره بگیرید و از file_reference تازه استفاده کنید.",
    ),
    "FileReferenceInvalidError": (
        "FILE_REFERENCE_INVALID",
        "ارجاع فایل نامعتبر است.",
        "فهرست را دوباره بگیرید و از file_reference تازه استفاده کنید.",
    ),
    "ChatAboutTooLongError": (
        "ABOUT_TOO_LONG",
        "توضیحات چت از حد مجاز تلگرام طولانی‌تر است.",
        None,
    ),
    "ChatTitleEmptyError": (
        "TITLE_EMPTY",
        "عنوان چت نمی‌تواند خالی باشد.",
        None,
    ),
    "ParticipantIdInvalidError": (
        "PARTICIPANT_INVALID",
        "شناسه عضو برای این عملیات نامعتبر است.",
        None,
    ),
    "UserAdminInvalidError": (
        "USER_ADMIN_INVALID",
        "این کاربر ادمین معتبر این چت نیست.",
        None,
    ),
    "AdminRankInvalidError": (
        "ADMIN_RANK_INVALID",
        "عنوان ادمین نامعتبر است.",
        None,
    ),
    "ChatAdminInviteRequiredError": (
        "INVITE_ADMIN_REQUIRED",
        "برای دعوت کاربر به این چت باید ادمین باشید.",
        None,
    ),
    "InviteHashTooMuchError": (
        "INVITE_LIMIT",
        "تعداد لینک‌های دعوت یا تلاش‌ها از حد مجاز بیشتر است.",
        None,
    ),
    "InviteForbiddenError": (
        "INVITE_FORBIDDEN",
        "ساخت لینک دعوت در این چت مجاز نیست.",
        None,
    ),
    "InviteRevokedError": (
        "INVITE_REVOKED",
        "این لینک دعوت باطل شده است.",
        None,
    ),
    "ChannelPublicGroupNaError": (
        "CHAT_NOT_FOUND",
        "این گروه یا کانال عمومی وجود ندارد یا عمومی نیست.",
        None,
    ),
    "ChannelTooLargeError": (
        "CHANNEL_TOO_LARGE",
        "این کانال بیش از حد بزرگ است و این عملیات روی آن ممکن نیست.",
        None,
    ),
    "ChannelsTooMuchError": (
        "TOO_MANY_CHANNELS",
        "شما در کانال‌ها یا گروه‌های زیادی عضو هستید.",
        None,
    ),
    "BroadcastForbiddenError": (
        "BROADCAST_FORBIDDEN",
        "ارسال پست در کانال پخش برای شما مجاز نیست.",
        None,
    ),
    "BotMethodInvalidError": (
        "BOT_METHOD_INVALID",
        "این متد برای ربات‌ها قابل استفاده نیست.",
        None,
    ),
    "BotInlineDisabledError": (
        "INLINE_DISABLED",
        "حالت اینلاین این ربات غیرفعال است.",
        None,
    ),
    "BotInlineTimeoutError": (
        "BOT_TIMEOUT",
        "ربات در پاسخ به جستجوی اینلاین دیر کرد.",
        None,
    ),
    "BotScoreNotModifiedError": (
        "BOT_SCORE_NOT_MODIFIED",
        "امتیاز بازی تغییری نکرده است.",
        None,
    ),
    "GameInvalidError": (
        "GAME_INVALID",
        "بازی انتخاب‌شده معتبر نیست.",
        None,
    ),
    "MessagePollClosedError": (
        "POLL_CLOSED",
        "این نظرسنجی بسته شده است.",
        None,
    ),
    "UsernamePurchaseAvailableError": (
        "USERNAME_PURCHASE",
        "این نام کاربری قابل خرید است، نه ثبت مستقیم.",
        None,
    ),
    "PhonePasswordFloodError": (
        "PHONE_FLOOD",
        "تلگرام موقتاً درخواست‌های این شماره را محدود کرده است.",
        "بعداً دوباره تلاش کنید.",
    ),
    "PasswordRecoveryNaError": (
        "RECOVERY_UNAVAILABLE",
        "بازیابی رمز 2FA برای این حساب در دسترس نیست.",
        None,
    ),
    "EmailInvalidError": (
        "EMAIL_INVALID",
        "ایمیل واردشده نامعتبر است.",
        None,
    ),
    "EmailCodeInvalidError": (
        "EMAIL_CODE_INVALID",
        "کد ایمیل اشتباه است.",
        None,
    ),
    "GroupCallInvalidError": (
        "GROUP_CALL_INVALID",
        "تماس صوتی گروهی پیدا نشد یا پایان یافته است.",
        None,
    ),
    "GroupCallForbiddenError": (
        "GROUP_CALL_FORBIDDEN",
        "شما اجازه دسترسی به این تماس صوتی گروهی را ندارید.",
        None,
    ),
    "GroupCallAlreadyStartedError": (
        "GROUP_CALL_STARTED",
        "تماس صوتی گروهی از قبل فعال است.",
        None,
    ),
    "GroupCallNotActiveError": (
        "GROUP_CALL_INACTIVE",
        "تماس صوتی گروهی فعال نیست.",
        None,
    ),
    "TakeoutInvalidError": (
        "EXPORT_INVALID",
        "درخواست خروجی گرفتن از داده‌ها نامعتبر است.",
        None,
    ),
    "StorageCheckFailedError": (
        "STORAGE_ERROR",
        "بررسی فضای ذخیره‌سازی تلگرام ناموفق بود.",
        None,
    ),
    "TimeoutError": (
        "TIMEOUT",
        "زمان انتظار برای پاسخ تلگرام تمام شد.",
        "دوباره تلاش کنید.",
    ),
}


def _class_names(exc: BaseException) -> list[str]:
    return [klass.__name__ for klass in type(exc).__mro__]


def translate_error(exc: BaseException) -> TelegramMCPError:
    """Convert any exception into a Persian :class:`TelegramMCPError`."""

    if isinstance(exc, TelegramMCPError):
        return exc

    names = _class_names(exc)
    for name in names:
        if name in _ERROR_MAP:
            code, message, hint = _ERROR_MAP[name]
            if name in {"FloodWaitError", "FloodPremiumWaitError"}:
                seconds = getattr(exc, "seconds", None)
                if isinstance(seconds, int):
                    message = f"تلگرام موقتاً درخواست‌های زیاد را محدود کرده است. {seconds} ثانیه صبر کنید."
            return TelegramMCPError(message, code=code, hint=hint)

    if isinstance(exc, (TimeoutError,)):
        code, message, hint = _ERROR_MAP["TimeoutError"]
        return TelegramMCPError(message, code=code, hint=hint)

    if isinstance(exc, ValueError):
        return ValidationError("مقدار ورودی نامعتبر است.")

    if isinstance(exc, (ConnectionError, OSError)):
        return TelegramMCPError(
            "اتصال به تلگرام برقرار نشد.",
            code="CONNECTION_ERROR",
            hint="اتصال اینترنت و دسترسی به سرورهای تلگرام را بررسی کنید.",
        )

    # Unknown RPC errors: keep the class name, never the raw server text.
    if "RPCError" in names:
        rpc_name = type(exc).__name__
        return TelegramMCPError(
            f"تلگرام درخواست را رد کرد ({rpc_name}).",
            code="TELEGRAM_RPC_ERROR",
            hint="پارامترها و دسترسی حساب را بررسی کنید.",
        )

    return TelegramMCPError(
        "خطای داخلی سرور رخ داد.",
        code="INTERNAL_ERROR",
        hint="لاگ سرور را بررسی کنید و دوباره تلاش کنید.",
    )
