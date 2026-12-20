"""Account-level tools: login, status, logout and current profile."""

from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from ..services.users import UsersService
from .common import tool


def register_account_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    users = UsersService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "telegram_status",
        "وضعیت اتصال و ورود حساب تلگرام را برمی‌گرداند. اگر authorized=false بود، ابتدا telegram_login را صدا بزنید. هیچ رمز یا API hash در خروجی نیست.",
    )
    async def telegram_status() -> dict[str, Any]:
        return await manager.status()

    tools["telegram_status"] = telegram_status

    @tool(
        server,
        "telegram_login",
        (
            "ورود به حساب شخصی تلگرام با شماره تلفن، کد تایید و در صورت نیاز رمز 2FA. "
            "بار اول بدون code صدا بزنید تا کد ارسال شود؛ سپس کد را در فیلد code بفرستید "
            "یا در فایل TELEGRAM_CODE_FILE بگذارید و دوباره صدا بزنید. "
            "پس از موفقیت، نشست در TELEGRAM_SESSION_PATH ذخیره می‌شود و دفعات بعد لازم نیست. "
            "اگر 2FA فعال باشد، فیلد password یا TELEGRAM_PASSWORD_FILE لازم است."
        ),
    )
    async def telegram_login(
        phone: Annotated[
            str | None,
            Field(description="شماره تلفن با پیش‌شماره کشور؛ نمونه: +989120000000. خالی یعنی TELEGRAM_PHONE."),
        ] = None,
        code: Annotated[
            str | None,
            Field(description="کد تایید تلگرام. خالی یعنی خواندن از فایل TELEGRAM_CODE_FILE."),
        ] = None,
        password: Annotated[
            str | None,
            Field(description="رمز تایید دو مرحله‌ای (2FA). خالی یعنی TELEGRAM_PASSWORD یا فایل رمز."),
        ] = None,
    ) -> dict[str, Any]:
        return await manager.login(phone=phone, code=code, password=password)

    tools["telegram_login"] = telegram_login

    @tool(
        server,
        "telegram_logout",
        "از حساب تلگرام خارج می‌شود، نشست را روی سرور تلگرام باطل می‌کند و اتصال را می‌بندد. برای ورود دوباره باید telegram_login را صدا بزنید.",
    )
    async def telegram_logout() -> dict[str, Any]:
        return await manager.logout()

    tools["telegram_logout"] = telegram_logout

    @tool(
        server,
        "get_me",
        "اطلاعات حساب فعلی تلگرام (شناسه، نام، نام کاربری، شماره تلفن و وضعیت) را برمی‌گرداند.",
    )
    async def get_me() -> dict[str, Any]:
        return await users.get_me()

    tools["get_me"] = get_me

    return tools
