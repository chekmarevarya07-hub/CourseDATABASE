import asyncio
import time
from contextlib import suppress
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup,
    InlineKeyboardButton, ReplyKeyboardRemove
)
from keyboards.topics import topics_menu
from keyboards.main_menu import main_menu
from states.interview import InterviewStates
from services.interviews import (
    TOTAL_QUESTIONS,
    create_interview,
    get_interview_question,
    save_interview_answer,
    finish_interview
)

router = Router()
ANSWER_TIME = 60


@router.message(F.text == "Собеседование")
async def start_interview(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(InterviewStates.choosing_topic)

    await message.answer(
        "Экспресс-собеседование\n\n"
        "Тебя ждут 10 вопросов. На каждый даётся 60 секунд.\n"
        "Выбери тему:",
        reply_markup=topics_menu
    )


@router.message(
    InterviewStates.choosing_topic,
    F.text.in_(["Python", "SQL", "Django", "Git"])
)
async def choose_interview_topic(
    message: Message, state: FSMContext, db_user, bot: Bot
):
    topic_slug = message.text.lower()
    interview_id = await create_interview(db_user, topic_slug)

    if interview_id is None:
        await message.answer(
            "Для собеседования пока недостаточно вопросов. "
            "Нужно минимум 10 разных вопросов по выбранной теме.",
            reply_markup=topics_menu
        )
        return

    await message.answer(
        f"Собеседование по теме {message.text} начинается!",
        reply_markup=ReplyKeyboardRemove()
    )

    await show_interview_question(
        bot, message.chat.id, state, interview_id, 1
    )


async def show_interview_question(
    bot: Bot, chat_id: int, state: FSMContext,
    interview_id: int, number: int
):
    if number > TOTAL_QUESTIONS:
        result = await finish_interview(interview_id)
        await state.clear()

        verdict = (
            "Прошёл" if result["status"] == "passed"
            else "Не прошёл"
        )

        await bot.send_message(
            chat_id,
            f"Собеседование завершено!\n\n"
            f"Правильных ответов: {result['score']} из 10\n"
            f"Результат: {result['percentage']}%\n"
            f"Вердикт: {verdict}",
            reply_markup=main_menu
        )
        return

    question = await get_interview_question(interview_id, number)
    buttons = [
        [InlineKeyboardButton(
            text=option["text"],
            callback_data=f"interview:{interview_id}:{number}:{option['id']}"
        )]
        for option in question["options"]
    ]

    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    text = f"Вопрос {number}/10\n\n{question['text']}"

    if question["code_snippet"]:
        text += f"\n\nКод:\n{question['code_snippet']}"
    sent = await bot.send_message(
        chat_id, text, reply_markup=keyboard
    )

    await state.update_data(
        interview_id=interview_id,
        question_number=number,
        deadline=time.monotonic() + ANSWER_TIME
    )

    await state.set_state(InterviewStates.answering_question)
    asyncio.create_task(
        question_timeout(
            bot, chat_id, sent.message_id,
            state, interview_id, number
        )
    )


async def question_timeout(
    bot: Bot, chat_id: int, message_id: int,
    state: FSMContext, interview_id: int, number: int
):
    await asyncio.sleep(ANSWER_TIME)

    data = await state.get_data()
    current_state = await state.get_state()

    if (
        current_state != InterviewStates.answering_question.state
        or data.get("interview_id") != interview_id
        or data.get("question_number") != number
    ):
        return

    saved = await save_interview_answer(
        interview_id, number, None, ANSWER_TIME
    )

    if saved is None:
        return

    with suppress(TelegramBadRequest):
        await bot.edit_message_reply_markup(
            chat_id=chat_id,
            message_id=message_id,
            reply_markup=None
        )

    await bot.send_message(
        chat_id, "Время вышло! Переходим к следующему вопросу."
    )

    await show_interview_question(
        bot, chat_id, state, interview_id, number + 1
    )


@router.callback_query(F.data.startswith("interview:"))
async def interview_answer(
    callback: CallbackQuery, state: FSMContext, bot: Bot
):
    try:
        _, interview_id, number, option_id = callback.data.split(":")
        interview_id = int(interview_id)
        number = int(number)
        option_id = int(option_id)
    except (ValueError, AttributeError):
        await callback.answer("Некорректный ответ")
        return

    data = await state.get_data()
    current_state = await state.get_state()

    if (
        current_state != InterviewStates.answering_question.state
        or data.get("interview_id") != interview_id
        or data.get("question_number") != number
    ):
        await callback.answer("Вопрос уже обработан")
        return

    deadline = data["deadline"]

    if time.monotonic() >= deadline:
        await callback.answer("Время вышло")
        return

    elapsed = max(0, min(60, int(60 - (deadline - time.monotonic()))))

    saved = await save_interview_answer(
        interview_id, number, option_id, elapsed
    )

    if saved is None:
        await callback.answer("Ответ уже обработан или недействителен")
        return

    await callback.answer("Ответ принят")

    if callback.message:
        with suppress(TelegramBadRequest):
            await bot.edit_message_reply_markup(
                chat_id=callback.message.chat.id,
                message_id=callback.message.message_id,
                reply_markup=None
            )

    await show_interview_question(
        bot, callback.from_user.id, state,
        interview_id, number + 1
    )
