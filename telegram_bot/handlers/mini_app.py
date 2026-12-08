import os
from aiogram import F, Router
from aiogram.types import (
    Message,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo
)

router = Router()

@router.message(F.text == "Открыть TMA")
async def open_mini_app(message: Message):
    url = os.getenv("TMA_URL", "").strip()

    if not url.startswith("https://"):
        await message.answer(
            "Telegram Mini App пока не подключено.\n"
            "Приложение находится в разработке."
        )
        return

    if message.chat.type != "private":
        await message.answer(
            "Открой Mini App в личном чате с ботом."
        )
        return

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Запустить DevSprint",
                    web_app=WebAppInfo(url=url)
                )
            ]
        ]
    )

    await message.answer(
        "Открой DevSprint Mini App, чтобы посмотреть "
        "свой прогресс, рейтинг и достижения.",
        reply_markup=keyboard
    )
