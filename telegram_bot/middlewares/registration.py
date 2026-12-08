from aiogram import BaseMiddleware
from services.users import get_or_create_user

class UserRegistrationMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        telegram_user = data.get("event_from_user")
        if telegram_user is not None:
            data["db_user"] = await get_or_create_user(telegram_user)
        return await handler(event, data)
