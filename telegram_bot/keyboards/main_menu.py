from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="Тренировка"),
            KeyboardButton(text="Собеседование")
        ],
        [
            KeyboardButton(text="Работа над ошибками")
        ],
        [
            KeyboardButton(text="Открыть TMA"),
            KeyboardButton(text="Настройки")
        ]
    ],
    resize_keyboard=True
)
