import re
from datetime import time
from aiogram import F, Router
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from keyboards.main_menu import main_menu
from services.preferences import get_push_time, set_push_time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from services.preferences import (
    get_notification_settings,
    set_user_timezone,
    toggle_notifications
)

router = Router()

class SettingsStates(StatesGroup):
    waiting_for_time = State()
    waiting_for_timezone = State()

@router.message(F.text == "Настройки")
async def open_settings(message: Message, state: FSMContext, db_user):
    await state.clear()

    push_time = await get_push_time(db_user.pk)
    preferences = await get_notification_settings(db_user.pk)

    notification_status = (
        "Включены" if preferences["enabled"] else "Выключены"
    )

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(
                text="Изменить время",
                callback_data="settings:time"
            )],
            [InlineKeyboardButton(
                text="Выбрать часовой пояс",
                callback_data="settings:timezone"
            )],
            [InlineKeyboardButton(
                text="Включить / выключить уведомления",
                callback_data="settings:toggle"
            )],
            [InlineKeyboardButton(
                text="Главное меню",
                callback_data="settings:back"
            )]
        ]
    )

    await message.answer(
        "Настройки DevSprint\n\n"
        f"Утренний буст: {push_time.strftime('%H:%M')}\n"
        f"Часовой пояс: {preferences['timezone']}\n"
        f"Уведомления: {notification_status}\n\n"
        "Время указывается по твоему часовому поясу.",
        reply_markup=keyboard
    )

@router.callback_query(F.data == "settings:time")
async def change_time(callback: CallbackQuery, state: FSMContext):
    await state.set_state(SettingsStates.waiting_for_time)

    await callback.message.answer(
        "Введи новое время в формате ЧЧ:ММ.\n"
        "Например: 08:30"
    )
    await callback.answer()

@router.message(SettingsStates.waiting_for_time)
async def save_time(message: Message, state: FSMContext, db_user):
    value = message.text or ""

    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value):
        await message.answer(
            "Неверный формат времени.\n"
            "Введи время, например: 09:30"
        )
        return

    hours, minutes = map(int, value.split(":"))
    new_time = time(hours, minutes)

    await set_push_time(db_user.pk, new_time)
    await state.clear()

    await message.answer(
        f"Время уведомлений сохранено: {value}",
        reply_markup=main_menu
    )

@router.callback_query(F.data == "settings:back")
async def settings_back(callback: CallbackQuery, state: FSMContext):
    await state.clear()

    await callback.message.answer(
        "Главное меню:",
        reply_markup=main_menu
    )
    await callback.answer()

@router.callback_query(F.data == "settings:timezone")
async def choose_timezone(callback: CallbackQuery, state: FSMContext):
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(
                text="Москва",
                callback_data="settings:zone:Europe/Moscow"
            )],
            [InlineKeyboardButton(
                text="Амстердам",
                callback_data="settings:zone:Europe/Amsterdam"
            )],
            [InlineKeyboardButton(
                text="UTC",
                callback_data="settings:zone:UTC"
            )],
            [InlineKeyboardButton(
                text="Другой часовой пояс",
                callback_data="settings:zone:other"
            )]
        ]
    )

    await callback.message.answer(
        "Выбери свой часовой пояс:",
        reply_markup=keyboard
    )
    await callback.answer()

@router.callback_query(F.data.startswith("settings:zone:"))
async def save_timezone_choice(
    callback: CallbackQuery, state: FSMContext, db_user
):
    zone = callback.data.removeprefix("settings:zone:")

    if zone == "other":
        await state.set_state(SettingsStates.waiting_for_timezone)
        await callback.message.answer(
            "Введи часовой пояс, например Europe/Paris"
        )
    else:
        await set_user_timezone(db_user.pk, zone)
        await callback.message.answer(
            f"Часовой пояс сохранён: {zone}"
        )

    await callback.answer()

@router.message(SettingsStates.waiting_for_timezone)
async def save_custom_timezone(
    message: Message, state: FSMContext, db_user
):
    zone = (message.text or "").strip()

    try:
        ZoneInfo(zone)
    except (ZoneInfoNotFoundError, ValueError):
        await message.answer(
            "Неизвестный часовой пояс. "
            "Попробуй, например, Europe/Paris."
        )
        return

    await set_user_timezone(db_user.pk, zone)
    await state.clear()
    await message.answer(
        f"Часовой пояс сохранён: {zone}",
        reply_markup=main_menu
    )

@router.callback_query(F.data == "settings:toggle")
async def change_notifications(callback: CallbackQuery, db_user):
    enabled = await toggle_notifications(db_user.pk)
    status = "включены" if enabled else "выключены"

    await callback.message.answer(
        f"Уведомления {status}."
    )
    await callback.answer()

