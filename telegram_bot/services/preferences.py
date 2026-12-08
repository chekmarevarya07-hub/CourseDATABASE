from asgiref.sync import sync_to_async
from core.models import User
from bot_preferences.models import BotNotificationSettings

@sync_to_async
def get_notification_settings(user_id):
    settings, _ = BotNotificationSettings.objects.get_or_create(
        user_id=user_id
    )
    return {
        "timezone": settings.timezone_name,
        "enabled": settings.enabled
    }

@sync_to_async
def set_user_timezone(user_id, timezone_name):
    BotNotificationSettings.objects.update_or_create(
        user_id=user_id,
        defaults={"timezone_name": timezone_name}
    )

@sync_to_async
def toggle_notifications(user_id):
    settings, _ = BotNotificationSettings.objects.get_or_create(
        user_id=user_id
    )
    settings.enabled = not settings.enabled
    settings.save(update_fields=["enabled"])
    return settings.enabled

@sync_to_async
def get_push_time(user_id):
    user = User.objects.get(pk=user_id)
    return user.daily_push_time

@sync_to_async
def set_push_time(user_id, new_time):
    User.objects.filter(pk=user_id).update(
        daily_push_time=new_time
    )
