import sys
import django
import asyncio
import os
from pathlib import Path
from aiogram import Bot, Dispatcher
from dotenv import load_dotenv
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
env_path = PROJECT_ROOT / ".env"
load_dotenv(env_path)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()
from handlers.start import router as start_router
from handlers.training import router as training_router
from middlewares.registration import UserRegistrationMiddleware
import logging
from middlewares.logging import LoggingMiddleware
from handlers.interview import router as interview_router
from handlers.admin import router as admin_router
from handlers.settings import router as settings_router
from handlers.mini_app import router as mini_app_router
from handlers.mistakes import router as mistakes_router
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from django.utils import timezone
from tasks.notifications import (
    send_daily_boost,
    send_streak_warning
)

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("Токен бота не найден в файле .env")


async def main():
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    logging.basicConfig(level=logging.INFO)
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

    scheduler = AsyncIOScheduler(
        timezone=timezone.get_default_timezone()
    )
    scheduler.add_job(
        send_daily_boost,
        trigger="cron",
        minute="*",
        args=[bot],
        id="daily_boost",
        max_instances=1,
        coalesce=True
    )
    scheduler.add_job(
        send_streak_warning,
        trigger="cron",
        minute="*",
        args=[bot],
        id="streak_warning",
        max_instances=1,
        coalesce=True
    )
    scheduler.start()

    try:
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
if __name__ == "__main__":
    asyncio.run(main())