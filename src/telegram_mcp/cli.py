"""Command-line entry point: serve, login, status, logout."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import os
import sys
from collections.abc import Sequence

from . import __version__
from .client import TelegramClientManager
from .config import Settings
from .errors import AuthCodeRequiredError, AuthTwoFactorRequiredError, TelegramMCPError, translate_error
from .logging_utils import setup_logging
from .server import run_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="telegram-mcp",
        description="سرور MCP تلگرام برای حساب شخصی (Telethon + MCP Python SDK).",
    )
    parser.add_argument("--version", action="store_true", help="نمایش نسخه و خروج")
    sub = parser.add_subparsers(dest="command")

    serve = sub.add_parser("serve", help="اجرای سرور MCP (پیش‌فرض: stdio)")
    serve.add_argument(
        "--transport",
        choices=["stdio", "streamable-http"],
        default=os.getenv("TELEGRAM_TRANSPORT", "stdio"),
        help="نوع انتقال: stdio (پیش‌فرض) یا streamable-http",
    )
    serve.add_argument("--host", default=None, help="آدرس گوش دادن HTTP (پیش‌فرض از env)")
    serve.add_argument("--port", type=int, default=None, help="پورت HTTP (پیش‌فرض از env)")
    serve.add_argument("--path", default=None, help="مسیر endpoint در HTTP (پیش‌فرض /mcp)")
    serve.add_argument("--log-level", default=None, help="سطح لاگ: DEBUG، INFO، WARNING، ERROR")

    login = sub.add_parser("login", help="ورود اولیه تعاملی به حساب تلگرام")
    login.add_argument("--phone", default=None, help="شماره تلفن با پیش‌شماره کشور")
    login.add_argument("--force-sms", action="store_true", help="درخواست کد جدید حتی اگر کد قبلی ارسال شده باشد")

    sub.add_parser("status", help="نمایش وضعیت ورود حساب")
    sub.add_parser("logout", help="خروج از حساب و باطل کردن نشست")
    return parser


def _print_json(data: object) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _load_settings() -> Settings:
    settings = Settings.from_env()
    setup_logging(settings.log_level, settings.secrets())
    return settings


async def _login_command(settings: Settings, args: argparse.Namespace) -> int:
    manager = TelegramClientManager(settings)
    try:
        status = await manager.status()
        if status.get("authorized"):
            print("حساب از قبل وارد شده است. نیازی به ورود دوباره نیست.")
            _print_json({"ok": True, "data": status})
            return 0

        phone = args.phone or settings.phone
        if not phone:
            phone = input("شماره تلفن با پیش‌شماره کشور (نمونه +989120000000): ").strip()
        force_new_code = bool(args.force_sms)
        last_error: TelegramMCPError | None = None

        for attempt in range(1, 4):
            try:
                result = await manager.login(
                    phone=phone,
                    interactive=True,
                    force_new_code=force_new_code,
                    code_provider=lambda prompt: input(prompt),
                    password_provider=lambda prompt: getpass.getpass(prompt),
                )
                _print_json({"ok": True, "data": result})
                print("ورود موفق بود. نشست ذخیره شد؛ از این پس نیازی به کد نیست.")
                return 0
            except AuthCodeRequiredError as exc:
                last_error = exc
                print(f"خطا: {exc.message}", file=sys.stderr)
                if exc.hint:
                    print(f"راهنما: {exc.hint}", file=sys.stderr)
                print("کد خالی بود. دوباره تلاش کنید یا کد را در TELEGRAM_CODE_FILE بگذارید.", file=sys.stderr)
            except AuthTwoFactorRequiredError as exc:
                last_error = exc
                print(f"خطا: {exc.message}", file=sys.stderr)
                if exc.hint:
                    print(f"راهنما: {exc.hint}", file=sys.stderr)
            except TelegramMCPError as exc:
                last_error = exc
                print(f"خطا: {exc.message}", file=sys.stderr)
                if exc.code in {"AUTH_CODE_INVALID", "AUTH_PASSWORD_INVALID", "AUTH_2FA_REQUIRED"} and attempt < 3:
                    print("دوباره تلاش کنید.", file=sys.stderr)
                    continue
                if exc.hint:
                    print(f"راهنما: {exc.hint}", file=sys.stderr)
                return 1
            except (KeyboardInterrupt, EOFError):
                print("\nورود لغو شد.", file=sys.stderr)
                return 130
            except Exception as exc:
                last_error = translate_error(exc)
                print(f"خطا: {last_error.message}", file=sys.stderr)
                if last_error.hint:
                    print(f"راهنما: {last_error.hint}", file=sys.stderr)
                return 1
            force_new_code = False

        if last_error is not None:
            print(f"ورود ناموفق بود: {last_error.message}", file=sys.stderr)
        return 1
    finally:
        await manager.close()


async def _status_command(settings: Settings) -> int:
    manager = TelegramClientManager(settings)
    try:
        status = await manager.status()
        _print_json({"ok": True, "data": status})
        return 0
    except Exception as exc:
        error = translate_error(exc)
        _print_json({"ok": False, "error": error.to_dict()})
        return 1
    finally:
        await manager.close()


async def _logout_command(settings: Settings) -> int:
    manager = TelegramClientManager(settings)
    try:
        result = await manager.logout()
        _print_json({"ok": True, "data": result})
        return 0
    except Exception as exc:
        error = translate_error(exc)
        _print_json({"ok": False, "error": error.to_dict()})
        return 1
    finally:
        await manager.close()


def _serve_command(settings: Settings, args: argparse.Namespace) -> int:
    if args.log_level:
        setup_logging(args.log_level.upper(), settings.secrets())
    manager = TelegramClientManager(settings)
    run_server(
        manager,
        transport=args.transport,
        host=args.host,
        port=args.port,
        path=args.path,
    )
    return 0


def main(argv: Sequence[str] | None = None) -> None:
    """CLI entry point. No subcommand starts the stdio MCP server."""

    raw_argv = list(sys.argv[1:] if argv is None else argv)
    # Allow `telegram-mcp --transport streamable-http` as a shortcut for serve.
    if raw_argv and raw_argv[0].startswith("--") and raw_argv[0] not in {"--help", "-h", "--version"}:
        raw_argv = ["serve", *raw_argv]

    parser = build_parser()
    args = parser.parse_args(raw_argv)

    if args.version:
        print(__version__)
        return

    command = args.command or "serve"
    try:
        if command == "serve":
            # Normalize when no subcommand was used.
            for name, default in (("transport", "stdio"), ("host", None), ("port", None), ("path", None), ("log_level", None)):
                if not hasattr(args, name):
                    setattr(args, name, default)
            settings = _load_settings()
            raise SystemExit(_serve_command(settings, args))
        settings = _load_settings()
        if command == "login":
            raise SystemExit(asyncio.run(_login_command(settings, args)))
        if command == "status":
            raise SystemExit(asyncio.run(_status_command(settings)))
        if command == "logout":
            raise SystemExit(asyncio.run(_logout_command(settings)))
        parser.error("دستور ناشناخته")
    except TelegramMCPError as exc:
        print(f"خطا: {exc.message}", file=sys.stderr)
        if exc.hint:
            print(f"راهنما: {exc.hint}", file=sys.stderr)
        raise SystemExit(2) from None
    except KeyboardInterrupt:
        print("\nعملیات لغو شد.", file=sys.stderr)
        raise SystemExit(130) from None


if __name__ == "__main__":
    main()
