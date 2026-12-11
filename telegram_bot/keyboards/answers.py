from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def create_answer_keyboard(options, question_id):
    buttons = []
    letters = ["А", "Б", "В", "Г", "Д", "Е"]

    for index, option in enumerate(options):
        button = InlineKeyboardButton(
            text=letters[index] if index < len(letters) else str(index + 1),
            callback_data=f"answer:{question_id}:{option['id']}"
        )
        buttons.append(button)

    return InlineKeyboardMarkup(
        inline_keyboard=[buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    )

