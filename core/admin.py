from django.contrib import admin

from .models import (
    User, Topic, Question, QuestionOption, UserTopicProgress, UserAnswer,
    MockInterview, MockInterviewQuestion, UserActivity, Achievement,
    UserAchievement, SupportTicket,
)

# Заголовки административной панели
admin.site.site_header = "DevSprint — администрирование"
admin.site.site_title = "DevSprint"
admin.site.index_title = "Управление данными бота-тренажёра"


# ---------- Учебный контент ----------

@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ('id', 'slug', 'name')
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}


class QuestionOptionInline(admin.TabularInline):
    # Варианты ответа редактируются прямо на странице вопроса
    model = QuestionOption
    extra = 2


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('id', 'topic', 'difficulty', 'short_text', 'time_limit_sec', 'created_at')
    list_filter = ('topic', 'difficulty')
    search_fields = ('text', 'explanation')
    inlines = [QuestionOptionInline]

    @admin.display(description='Текст вопроса')
    def short_text(self, obj):
        return obj.text[:80]


# ---------- Пользователи Telegram и их прогресс ----------

@admin.register(User)
class TelegramUserAdmin(admin.ModelAdmin):
    list_display = ('telegram_id', 'username', 'first_name', 'exp', 'global_level',
                    'current_streak', 'max_streak', 'streak_shields', 'last_active_at')
    list_filter = ('global_level',)
    search_fields = ('telegram_id', 'username', 'first_name')
    readonly_fields = ('created_at',)


@admin.register(UserTopicProgress)
class UserTopicProgressAdmin(admin.ModelAdmin):
    list_display = ('user', 'topic', 'current_level', 'consecutive_correct',
                    'consecutive_wrong', 'total_answered', 'correct_answered')
    list_filter = ('topic', 'current_level')
    search_fields = ('user__username', 'user__telegram_id')


@admin.register(UserAnswer)
class UserAnswerAdmin(admin.ModelAdmin):
    list_display = ('user', 'question', 'is_correct', 'answered_at')
    list_filter = ('is_correct', 'question__topic')
    search_fields = ('user__username', 'user__telegram_id')
    date_hierarchy = 'answered_at'


@admin.register(UserActivity)
class UserActivityAdmin(admin.ModelAdmin):
    list_display = ('user', 'activity_date', 'answers_count', 'exp_earned')
    search_fields = ('user__username', 'user__telegram_id')
    date_hierarchy = 'activity_date'


# ---------- Тестовые собеседования ----------

class MockInterviewQuestionInline(admin.TabularInline):
    model = MockInterviewQuestion
    extra = 0


@admin.register(MockInterview)
class MockInterviewAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'topic', 'target_level', 'score', 'status', 'started_at')
    list_filter = ('status', 'topic')
    search_fields = ('user__username', 'user__telegram_id')
    inlines = [MockInterviewQuestionInline]


# ---------- Достижения ----------

@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ('code', 'title', 'exp_reward', 'icon_name')
    search_fields = ('code', 'title')


@admin.register(UserAchievement)
class UserAchievementAdmin(admin.ModelAdmin):
    list_display = ('user', 'achievement', 'earned_at')
    list_filter = ('achievement',)
    search_fields = ('user__username', 'user__telegram_id')


# ---------- Обращения в поддержку ----------

@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'subject', 'status', 'created_at')
    list_editable = ('status',)  # статус меняется прямо в списке обращений
    list_filter = ('status',)
    search_fields = ('subject', 'message', 'user__username')
