from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.http import FileResponse
from django.http import HttpResponse
from core.views import (
    TelegramAuthView,
    UserProfileView,
    UserHeatmapView,
    TopicsProgressView,
    LeaderboardView,
    SupportTicketCreateView,
    NextQuestionView,
    AnswerQuestionView,
    AchievementsView,
    UserMistakesView,
    UserMistakesSummaryView,
)


def health(request):
    return HttpResponse("ok")


def tma_index(request):
    return FileResponse(
        open(settings.BASE_DIR / 'tma' / 'index.html', 'rb'),
        content_type='text/html',
    )


urlpatterns = [
    path('', tma_index),
    path('tma/', tma_index),
    path('health/', health, name='health'),
    path('admin/', admin.site.urls),
    path('api/auth/telegram', TelegramAuthView.as_view(), name='auth-telegram'),
    path('api/user/profile', UserProfileView.as_view(), name='user-profile'),
    path('api/user/heatmap', UserHeatmapView.as_view(), name='user-heatmap'),
    path('api/user/mistakes/summary', UserMistakesSummaryView.as_view(), name='user-mistakes-summary'),
    path('api/user/mistakes', UserMistakesView.as_view(), name='user-mistakes'),
    path('api/topics/progress', TopicsProgressView.as_view(), name='topics-progress'),
    path('api/leaderboard', LeaderboardView.as_view(), name='leaderboard'),
    path('api/support/ticket', SupportTicketCreateView.as_view(), name='support-ticket'),
    path('api/questions/next', NextQuestionView.as_view(), name='questions-next'),
    path('api/questions/answer', AnswerQuestionView.as_view(), name='questions-answer'),
    path('api/achievements', AchievementsView.as_view(), name='achievements'),
]