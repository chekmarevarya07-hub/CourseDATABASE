import logging
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from aiogram.exceptions import TelegramAPIError
from asgiref.sync import sync_to_async
from django.utils import timezone

from bot_preferences.models import BotNotificationSettings
from core.models import Question, UserAnswer

logger = logging.getLogger(__name__)


@sync_to_async
def get_due_boosts():
    now = timezone.now()
    recipients = []

    preferences = BotNotificationSettings.objects.filter(
        enabled=True
    ).select_related("user")

    for pref in preferences:
        local_now = now.astimezone(ZoneInfo(pref.timezone_name))
        push_time = pref.user.daily_push_time

        if (
            local_now.hour == push_time.hour
            and local_now.minute == push_time.minute
            and pref.last_daily_date != local_now.date()
        ):
            recipients.append((
                pref.pk,
                pref.user.telegram_id,
                local_now.date()
            ))

    if not recipients:
        return [], None

    question = Question.objects.order_by("?").first()

    if question is None:
        return [], None

    text = f"Утренний буст DevSprint\n\n{question.text}"

    if question.code_snippet:
        text += f"\n\nКод:\n{question.code_snippet}"

    for number, option in enumerate(question.options.all(), 1):
        text += f"\n{number}. {option.text}"
    text += "\n\nОткрой «Тренировка», чтобы ответить."

    return recipients, text[:4000]


@sync_to_async
def get_due_streaks():
    now = timezone.now()
    recipients = []
    preferences = BotNotificationSettings.objects.filter(
        enabled=True,
        user__current_streak__gt=0
    ).select_related("user")

    for pref in preferences:
        zone = ZoneInfo(pref.timezone_name)
        local_now = now.astimezone(zone)
        today = local_now.date()

        if (
            local_now.hour != 20
            or local_now.minute != 0
            or pref.last_streak_date == today
        ):
            continue

        start_yesterday = datetime.combine(
            today - timedelta(days=1), time.min, tzinfo=zone
        )
        start_today = datetime.combine(
            today, time.min, tzinfo=zone
        )
        start_tomorrow = datetime.combine(
            today + timedelta(days=1), time.min, tzinfo=zone
        )

        answers = UserAnswer.objects.filter(user=pref.user)

        trained_yesterday = answers.filter(
            answered_at__gte=start_yesterday,
            answered_at__lt=start_today
        ).exists()

        trained_today = answers.filter(
            answered_at__gte=start_today,
            answered_at__lt=start_tomorrow
        ).exists()

        if trained_yesterday and not trained_today:
            recipients.append((pref.pk, pref.user.telegram_id, today))

    return recipients


@sync_to_async
def mark_sent(pref_id, field, local_date):
    if field not in ("last_daily_date", "last_streak_date"):
        raise ValueError("Неизвестный тип уведомления")

    BotNotificationSettings.objects.filter(
        pk=pref_id
    ).update(**{field: local_date})


async def send_daily_boost(bot):
    try:
        recipients, text = await get_due_boosts()

        if not text:
            return

        for pref_id, telegram_id, date in recipients:
            try:
                await bot.send_message(telegram_id, text)
                await mark_sent(pref_id, "last_daily_date", date)
            except TelegramAPIError:
                logger.exception("Ошибка отправки утреннего буста пользователю %s", telegram_id)
    except Exception:
        logger.exception("Критическая ошибка в задаче send_daily_boost")


async def send_streak_warning(bot):
    try:
        recipients = await get_due_streaks()

        for pref_id, telegram_id, date in recipients:
            try:
                await bot.send_message(
                    telegram_id,
                    "Спасение стрика DevSprint!\n\n"
                    "Ты ещё не тренировался сегодня. "
                    "Пройди тренировку, чтобы сохранить серию!"
                )
                await mark_sent(pref_id, "last_streak_date", date)
            except TelegramAPIError:
                logger.exception("Ошибка отправки предупреждения пользователю %s", telegram_id)
    except Exception:
        logger.exception("Критическая ошибка в задаче send_streak_warning")