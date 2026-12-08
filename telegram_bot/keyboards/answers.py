from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def create_answer_keyboard(options, question_id):
    buttons = []

    for option in options:
        button = InlineKeyboardButton(
            text=option["text"],
            callback_data=f"answer:{question_id}:{option['id']}"
        )
        buttons.append([button])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

