from django.db import models
from core.models import User

class BotNotificationSettings(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="bot_notifications"
    )
    timezone_name = models.CharField(
        max_length=64,
        default="UTC"
    )
    enabled = models.BooleanField(default=False)
    last_daily_date = models.DateField(null=True, blank=True)
    last_streak_date = models.DateField(null=True, blank=True)

