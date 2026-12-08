from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

topics_menu = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="Python"),
            KeyboardButton(text="SQL")
        ],
        [
            KeyboardButton(text="Django"),
            KeyboardButton(text="Git")
        ],
        [
            KeyboardButton(text="Назад")
        ]
    ],
    resize_keyboard=True
)
