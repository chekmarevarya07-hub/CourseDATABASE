from html import escape

from aiogram import F, Router
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from aiogram.fsm.context import FSMContext

from services.mistakes import (
    get_mistake_question,
    check_mistake_answer,
)
from services.formatting import format_question
from keyboards.main_menu import main_menu


router = Router()

def create_mistake_keyboard(options, question_id):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=option["text"],
                    callback_data=f"mistake:{question_id}:{option['id']}"
                )
            ]
            for option in options
        ] + [
            [
                InlineKeyboardButton(
                    text="Завершить работу над ошибками",
                    callback_data="mistakes_finish"
                )
            ]
        ]
    )

async def send_mistake(message: Message, state: FSMContext, db_user):
    data = await state.get_data()
    reviewed_ids = data.get("reviewed_ids", [])

    question = await get_mistake_question(
        db_user,
        reviewed_ids
    )

    if question is None:
        await state.clear()

        if reviewed_ids:
            text = (
                "<b>Работа над ошибками завершена!</b>\n\n"
                "Ты повторила все доступные вопросы. "
                "Если ошибки остались, можешь пройти их ещё раз."
            )
        else:
            text = (
                "<b>У тебя пока нет вопросов для повторения!</b>\n\n"
                "Попробуй обычную тренировку."
            )

        await message.answer(
            text,
            reply_markup=main_menu,
            parse_mode="HTML"
        )
        return

    await state.update_data(
        mistake_question_id=question["id"]
    )

    text = "<b>Работа над ошибками</b>\n\n"
    text += format_question(question, question["topic"])

    await message.answer(
        text,
        reply_markup=create_mistake_keyboard(
            question["options"],
            question["id"]
        ),
        parse_mode="HTML"
    )


@router.message(F.text == "Работа над ошибками")
async def open_mistakes(
    message: Message,
    state: FSMContext,
    db_user
):
    await state.clear()
    await state.update_data(reviewed_ids=[])

    await send_mistake(
        message,
        state,
        db_user
    )


@router.callback_query(F.data.startswith("mistake:"))
async def handle_mistake_answer(
    callback: CallbackQuery,
    state: FSMContext,
    db_user
):
    try:
        _, question_id, option_id = callback.data.split(":")
        question_id = int(question_id)
        option_id = int(option_id)

    except (ValueError, AttributeError):
        await callback.answer("Некорректный ответ")
        return

    data = await state.get_data()

    if data.get("mistake_question_id") != question_id:
        await callback.answer(
            "Этот вопрос уже неактуален"
        )
        return

    result = await check_mistake_answer(
        db_user,
        question_id,
        option_id
    )

    if result is None:
        await callback.answer("Вариант ответа не найден")
        return

    reviewed_ids = data.get("reviewed_ids", [])

    if question_id not in reviewed_ids:
        reviewed_ids.append(question_id)

    await state.update_data(
        reviewed_ids=reviewed_ids,
        mistake_question_id=None
    )

    await callback.message.edit_reply_markup(
        reply_markup=None
    )

    await callback.answer()

    if result["is_correct"]:
        text = "<b>Правильно! Ошибка исправлена.</b>"
    else:
        text = (
            "<b>Неправильно.</b>\n"
            "Вопрос останется в списке ошибок."
        )

    text += (
        f"\n\n<b>Правильный ответ:</b> "
        f"{escape(str(result['correct_answer']))}"
        f"\n\n<b>Объяснение:</b>\n"
        f"{escape(str(result['explanation']))}"
    )

    await callback.message.answer(
        text,
        parse_mode="HTML"
    )

    await send_mistake(
        callback.message,
        state,
        db_user
    )
@router.callback_query(F.data == "mistakes_finish")
async def finish_mistakes(callback: CallbackQuery, state: FSMContext):
    await state.clear()

    await callback.message.edit_reply_markup(reply_markup=None)

    await callback.message.answer(
        "Работа над ошибками завершена. Ты вернулась в главное меню.",
        reply_markup=main_menu
    )

    await callback.answer()
