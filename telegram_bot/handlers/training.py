from aiogram import F, Router
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from keyboards.main_menu import main_menu
from keyboards.topics import topics_menu
from keyboards.answers import create_answer_keyboard
from services.questions import get_question_for_user, check_answer
from states.training import TrainingStates
from services.formatting import format_question
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from html import escape


router = Router()

def format_answer_options(options):
    letters = ["А", "Б", "В", "Г", "Д", "Е"]
    lines = []

    for index, option in enumerate(options):
        letter = letters[index] if index < len(letters) else str(index + 1)
        lines.append(f"{letter}. {escape(str(option['text']))}")

    return "\n".join(lines)

@router.message(F.text == "Тренировка")
async def open_training(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(TrainingStates.choosing_topic)
    await message.answer(
        "Выбери тему для тренировки:",
        reply_markup=topics_menu
    )

@router.message(F.text == "Назад")
async def back_to_menu(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Главное меню:",
        reply_markup=main_menu
    )

@router.message(
    TrainingStates.choosing_topic,
    F.text.in_(["Python", "SQL", "Django", "Git"])
)
async def choose_topic(message: Message, state: FSMContext, db_user):
    topic_slug = message.text.lower()
    question = await get_question_for_user(db_user, topic_slug)

    if question is None:
        await message.answer(
            "По этой теме пока нет доступных вопросов. "
            "Выбери другую тему:",
            reply_markup=topics_menu
        )
        return

    await state.update_data(
        topic=topic_slug,
        question_id=question["id"]
    )
    await state.set_state(TrainingStates.answering_question)
    question_text = format_question(question, message.text)
    question_text += "\n\n" + format_answer_options(question["options"])

    await message.answer(
        question_text,
        reply_markup=create_answer_keyboard(
            question["options"],
            question["id"]
        ),
        parse_mode="HTML"
    )

@router.callback_query(F.data.startswith("answer:"))
async def handle_answer(callback: CallbackQuery, state: FSMContext, db_user):
    try:
        _, question_id, option_id = callback.data.split(":")
        question_id = int(question_id)
        option_id = int(option_id)
    except (ValueError, AttributeError):
        await callback.answer("Некорректный ответ")
        return

    data = await state.get_data()
    current_state = await state.get_state()

    if (
        current_state != TrainingStates.answering_question.state
        or data.get("question_id") != question_id
    ):
        await callback.answer("Этот вопрос уже неактуален")
        return

    result = await check_answer(db_user, question_id, option_id)

    if result is None:
        await callback.answer("Вариант ответа не найден")
        return

    await state.update_data(question_id=None)
    await state.set_state(TrainingStates.choosing_topic)
    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)

    if result["is_correct"]:
        status = "<b>Правильно!</b>"
    else:
        status = "<b>Неправильно.</b>"

    response = (
        f"{status}\n\n"
        f"<b>Правильный ответ:</b> "
        f"{escape(str(result['correct_answer']))}\n\n"
        f"<b>Объяснение:</b>\n"
        f"{escape(str(result['explanation']))}\n\n"
        f"<b>Получено EXP:</b> +{result['exp_gained']}\n"
        f"<b>Текущий уровень:</b> {result['new_topic_level']}"
    )

    if result["level_changed"] == "up":
        response += "\n<b>Уровень сложности повышен!</b>"
    elif result["level_changed"] == "down":
        response += "\n<b>Уровень сложности понижен.</b>"

    response += "\n\nНажми «Следующий вопрос», чтобы продолжить."

    next_keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Следующий вопрос",
                    callback_data="training:next"
                )
            ]
        ]
    )
    await callback.message.answer(
        response,
        reply_markup=next_keyboard,
        parse_mode = "HTML"
    )

@router.callback_query(F.data == "training:next")
async def next_training_question(
    callback: CallbackQuery,
    state: FSMContext,
    db_user
):
    current_state = await state.get_state()

    if current_state != TrainingStates.choosing_topic.state:
        await callback.answer("Сейчас нельзя перейти к следующему вопросу")
        return

    data = await state.get_data()
    topic_slug = data.get("topic")

    if not topic_slug:
        await callback.answer("Сначала выбери тему")
        return

    question = await get_question_for_user(db_user, topic_slug)

    await callback.answer()

    if question is None:
        await callback.message.answer(
            "На сегодня доступные вопросы по этой теме закончились. "
            "Можешь выбрать другую тему.",
            reply_markup=topics_menu
        )
        return

    await state.update_data(question_id=question["id"])
    await state.set_state(TrainingStates.answering_question)

    question_text = format_question(question, topic_slug.upper())
    question_text += "\n\n" + format_answer_options(question["options"])

    await callback.message.answer(
        question_text,
        reply_markup=create_answer_keyboard(
            question["options"],
            question["id"]
        ),
        parse_mode="HTML"
    )


