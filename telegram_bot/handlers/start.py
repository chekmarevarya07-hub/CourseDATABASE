from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from keyboards.main_menu import main_menu

router = Router()
@router.message(CommandStart())
async def start_handler(message: Message):
    await message.answer(
        "Привет! Добро пожаловать в DevSprint!\n\n"
        "Здесь ты сможешь готовиться к IT-собеседованиям и экзаменам, "
        "проверять свои знания и отслеживать прогресс.\n\n"
        "Выбери подходящий режим и начни тренировку!",
        reply_markup = main_menu
    )
