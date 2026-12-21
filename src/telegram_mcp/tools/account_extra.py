"""Account profile and session security tools."""

from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from ..services.account_extra import AccountExtraService
from ..services.users import UsersService
from .common import tool


def register_account_extra_tools(server: MCPServer, manager: Any) -> dict[str, Any]:
    service = AccountExtraService(manager)
    users = UsersService(manager)
    tools: dict[str, Any] = {}

    @tool(
        server,
        "get_account_info",
        "اطلاعات کامل حساب فعلی را برمی‌گرداند: نام، نام کاربری، شماره تلفن، بیوگرافی، وضعیت پریمیوم و خلاصه حساب. هیچ رمز یا API hash در خروجی نیست.",
    )
    async def get_account_info() -> dict[str, Any]:
        return await service.get_account_info()

    tools["get_account_info"] = get_account_info

    @tool(
        server,
        "list_active_sessions",
        (
            "نشست‌های فعال (دستگاه‌ها و برنامه‌های واردشده) حساب تلگرام را با صفحه‌بندی برمی‌گرداند: "
            "شناسه نشست، دستگاه، پلتفرم، برنامه، تاریخ ورود و آخرین فعالیت، IP، کشور و اینکه نشست فعلی است یا نه."
        ),
    )
    async def list_active_sessions(
        limit: Annotated[int, Field(ge=1, le=100, description="حداکثر تعداد نشست (1 تا 100).")] = 50,
        offset: Annotated[int, Field(ge=0, description="تعداد نشست‌های صفحه قبل؛ برای صفحه اول 0.")] = 0,
    ) -> dict[str, Any]:
        return await service.list_active_sessions(limit=limit, offset=offset)

    tools["list_active_sessions"] = list_active_sessions

    @tool(
        server,
        "logout_session",
        "یک نشست دیگر را با شناسه hash آن (از list_active_sessions) از حساب خارج می‌کند و دسترسی آن دستگاه را قطع می‌کند.",
    )
    async def logout_session(
        session_hash: Annotated[str | int, Field(description="شناسه hash نشست از خروجی list_active_sessions.")],
    ) -> dict[str, Any]:
        return await service.logout_session(session_hash=session_hash)

    tools["logout_session"] = logout_session

    @tool(
        server,
        "logout_other_sessions",
        "همه نشست‌های فعال دیگر (به جز نشست فعلی) را از حساب خارج می‌کند. برای امنیت حساب پس از تغییر رمز یا گم شدن دستگاه مفید است.",
    )
    async def logout_other_sessions() -> dict[str, Any]:
        return await service.logout_other_sessions()

    tools["logout_other_sessions"] = logout_other_sessions

    @tool(
        server,
        "update_profile",
        "نام، نام خانوادگی یا بیوگرافی حساب تلگرام را تغییر می‌دهد. حداقل یک فیلد لازم است؛ رشته خالی last_name یا about را پاک می‌کند. این تغییر روی حساب واقعی شما اعمال می‌شود.",
    )
    async def update_profile(
        first_name: Annotated[str | None, Field(max_length=64, description="نام جدید (حداکثر 64 کاراکتر).")] = None,
        last_name: Annotated[str | None, Field(max_length=64, description="نام خانوادگی جدید (اختیاری).")] = None,
        about: Annotated[str | None, Field(max_length=70, description="بیوگرافی جدید (حداکثر 70 کاراکتر).")] = None,
    ) -> dict[str, Any]:
        return await service.update_profile(
            first_name=first_name, last_name=last_name, about=about
        )

    tools["update_profile"] = update_profile

    return tools
