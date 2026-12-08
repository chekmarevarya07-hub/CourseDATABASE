import os
from aiogram import Bot, Router
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.exceptions import TelegramAPIError
from services.support import (
    get_open_tickets,
    get_ticket,
    close_ticket
)

router = Router()

ADMIN_IDS = {
    int(value.strip())
    for value in os.getenv("ADMIN_IDS", "").split(",")
    if value.strip().isdigit()
}

@router.message(Command("myid"))
async def show_my_id(message: Message):
    await message.answer(
        f"Твой Telegram ID: {message.from_user.id}"
    )

@router.message(Command("tickets"))
async def show_tickets(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("Нет доступа.")
        return

    tickets = await get_open_tickets()

    if not tickets:
        await message.answer("Открытых обращений нет.")
        return

    for ticket in tickets:
        await message.answer(
            f"Обращение №{ticket['id']}\n"
            f"Тема: {ticket['subject']}\n"
            f"Сообщение: {ticket['message'][:500]}\n\n"
            f"Для ответа: /reply {ticket['id']} текст"
        )

@router.message(Command("reply"))
async def reply_to_ticket(message: Message, bot: Bot):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("Нет доступа.")
        return

    parts = message.text.split(maxsplit=2)

    if len(parts) < 3 or not parts[1].isdigit():
        await message.answer(
            "Формат: /reply <id> <текст ответа>"
        )
        return

    ticket_id = int(parts[1])
    reply_text = parts[2]
    ticket = await get_ticket(ticket_id)

    if ticket is None:
        await message.answer("Активное обращение не найдено.")
        return

    try:
        await bot.send_message(
            chat_id=ticket["user__telegram_id"],
            text=(
                f"Ответ техподдержки DevSprint\n\n"
                f"Обращение №{ticket_id}\n"
                f"{reply_text}"
            )
        )
    except TelegramAPIError:
        await message.answer(
            "Не удалось отправить ответ пользователю."
        )
        return

    await close_ticket(ticket_id)
    await message.answer("Ответ отправлен. Обращение закрыто.")
