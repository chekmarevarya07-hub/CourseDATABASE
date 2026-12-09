import asyncio
import logging
import os
import sys
from pathlib import Path

import django
from aiogram import Bot, Dispatcher
from aiohttp import web
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from django.utils import timezone
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

env_path = PROJECT_ROOT / ".env"
load_dotenv(env_path)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from handlers.admin import router as admin_router
from handlers.interview import router as interview_router
from handlers.mini_app import router as mini_app_router
from handlers.mistakes import router as mistakes_router
from handlers.settings import router as settings_router
from handlers.start import router as start_router
from handlers.training import router as training_router
from middlewares.logging import LoggingMiddleware
from middlewares.registration import UserRegistrationMiddleware
from tasks.notifications import send_daily_boost, send_streak_warning

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("Токен бота не найден в файле .env")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def healthcheck(request: web.Request) -> web.Response:
    """Простой ответ для проверки доступности сервиса"""
    return web.Response(text="OK", status=200)


async def start_http_server() -> web.AppRunner:
    """Запускает HTTP-сервер HTML из папки tma"""
    port = int(os.getenv("PORT", "10000"))
    tma_dir = PROJECT_ROOT / "tma"
    index_path = tma_dir / "index.html"

    async def serve_index(request: web.Request) -> web.StreamResponse:
        if index_path.is_file():
            return web.FileResponse(index_path)
        logger.warning("index.html not found at: %s", index_path)
        return web.Response(text="OK", status=200)

    app = web.Application()
    app.router.add_get("/", serve_index)
    app.router.add_get("/tma", serve_index)
    app.router.add_get("/tma/", serve_index)
    app.router.add_get("/health", healthcheck)

    if tma_dir.is_dir():
        app.router.add_static("/tma/", path=tma_dir, name="tma")
        app.router.add_static("/", path=tma_dir, name="tma_root")

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host="0.0.0.0", port=port)
    await site.start()
    logger.info(
        "HTTP server started on 0.0.0.0:%s (index exists: %s, path: %s)",
        port,
        index_path.is_file(),
        index_path,
    )
    return runner

async def main() -> None:
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    dp.message.middleware(UserRegistrationMiddleware())
    dp.callback_query.middleware(UserRegistrationMiddleware())
    dp.message.outer_middleware(LoggingMiddleware())
    dp.callback_query.outer_middleware(LoggingMiddleware())

    dp.include_router(start_router)
    dp.include_router(training_router)
    dp.include_router(mistakes_router)
    dp.include_router(interview_router)
    dp.include_router(admin_router)
    dp.include_router(settings_router)
    dp.include_router(mini_app_router)

    scheduler = AsyncIOScheduler(timezone=timezone.get_default_timezone())
    scheduler.add_job(
        send_daily_boost,
        trigger="cron",
        minute="*",
        args=[bot],
        id="daily_boost",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        send_streak_warning,
        trigger="cron",
        minute="*",
        args=[bot],
        id="streak_warning",
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()

    http_runner = None
    if os.getenv("BOT_HTTP_SERVER") == "1":
        http_runner = await start_http_server()

    try:
        await dp.start_polling(bot)
    finally:
        if scheduler.running:
            scheduler.shutdown(wait=False)
        if http_runner:
            await http_runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())