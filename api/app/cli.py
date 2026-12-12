"""Developer commands.

uv run python -m app.cli setup                  write local .env files, run migrations
uv run python -m app.cli export-content         copy rules and copy the page shows to web/
uv run python -m app.cli set-telegram-webhook URL
"""

from __future__ import annotations

import argparse
import asyncio
import json
import secrets
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = API_DIR.parent / "web"
CONTENT_DIR = WEB_DIR / "src" / "content"


def _write_if_missing(path: Path, content: str) -> bool:
    if path.exists():
        print(f"kept      {path.relative_to(API_DIR.parent)} (already exists)")
        return False
    path.write_text(content, encoding="utf-8")
    print(f"wrote     {path.relative_to(API_DIR.parent)}")
    return True


def setup() -> None:
    admin_token = secrets.token_urlsafe(32)
    _write_if_missing(
        API_DIR / ".env",
        "\n".join(
            [
                "ENVIRONMENT=development",
                "DATABASE_URL=sqlite+aiosqlite:///./parley.db",
                "WEB_ORIGINS=http://localhost:3000",
                "PUBLIC_WEB_URL=http://localhost:3000",
                f"CONVERSATION_SECRET={secrets.token_urlsafe(48)}",
                f"ADMIN_TOKEN={admin_token}",
                "# Optional. Without them Parley uses its rules, an in-memory CRM and log alerts.",
                "# GROQ_API_KEY=",
                "# GEMINI_API_KEY=",
                "# HUBSPOT_TOKEN=",
                "# ALERT_WEBHOOK_URL=",
                "",
            ]
        ),
    )
    if WEB_DIR.exists():
        _write_if_missing(
            WEB_DIR / ".env.local",
            "\n".join(
                [
                    "NEXT_PUBLIC_API_URL=http://localhost:8000",
                    "NEXT_PUBLIC_SITE_URL=http://localhost:3000",
                    "PARLEY_API_URL=http://localhost:8000",
                    f"ADMIN_TOKEN={admin_token}",
                    "ADMIN_USER=owner",
                    f"ADMIN_PASSWORD={secrets.token_urlsafe(12)}",
                    "",
                ]
            ),
        )
        print("The owner view login (ADMIN_USER, ADMIN_PASSWORD) is in web/.env.local.")
    print("Note: if api/.env already existed, check that ADMIN_TOKEN matches web/.env.local.")

    from alembic import command
    from alembic.config import Config

    config = Config(str(API_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(API_DIR / "migrations"))
    command.upgrade(config, "head")
    print("database  migrated to the latest schema")


def export_content() -> None:
    from app.web_content import web_content

    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    for name, data in web_content().items():
        path = CONTENT_DIR / name
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote     {path.relative_to(API_DIR.parent)}")


def set_telegram_webhook(api_url: str) -> None:
    import httpx

    from app.channels.telegram_client import TelegramClient
    from app.core.config import get_settings

    settings = get_settings()
    if not settings.telegram_bot_token or not settings.telegram_webhook_secret:
        sys.exit("Set TELEGRAM_BOT_TOKEN and TELEGRAM_WEBHOOK_SECRET first.")
    if not api_url.startswith("https://"):
        sys.exit("Telegram needs an https URL.")

    async def _run() -> None:
        async with httpx.AsyncClient() as http:
            assert settings.telegram_bot_token and settings.telegram_webhook_secret
            client = TelegramClient(settings.telegram_bot_token.get_secret_value(), http)
            await client.set_webhook(
                f"{api_url.rstrip('/')}/telegram/webhook",
                settings.telegram_webhook_secret.get_secret_value(),
            )

    asyncio.run(_run())
    print("Telegram webhook set.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup", help="write local .env files and migrate the database")
    commands.add_parser("export-content", help="write the rules and copy the web page shows")
    webhook = commands.add_parser("set-telegram-webhook", help="point the bot at this API")
    webhook.add_argument("api_url")
    args = parser.parse_args()
    if args.command == "setup":
        setup()
    elif args.command == "export-content":
        export_content()
    else:
        set_telegram_webhook(args.api_url)


if __name__ == "__main__":
    main()
