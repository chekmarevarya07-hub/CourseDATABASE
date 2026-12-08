from django.db import models
from django.utils import timezone


class User(models.Model):
    RANK_CHOICES = [
        (1, 'Trainee'),
        (2, 'Junior-'),
        (3, 'Junior'),
        (4, 'Junior+'),
        (5, 'Middle'),
    ]

    telegram_id = models.BigIntegerField(unique=True, db_index=True, verbose_name="Telegram ID")
    username = models.CharField(max_length=150, null=True, blank=True)
    first_name = models.CharField(max_length=150, null=True, blank=True)

    exp = models.PositiveIntegerField(default=0, db_index=True, verbose_name="Опыт (EXP)")
    global_level = models.PositiveSmallIntegerField(choices=RANK_CHOICES, default=1, verbose_name="Глобальный ранг")

    current_streak = models.PositiveIntegerField(default=0, verbose_name="Текущий стрик (дней)")
    max_streak = models.PositiveIntegerField(default=0, verbose_name="Максимальный стрик")
    streak_shields = models.PositiveSmallIntegerField(default=1, verbose_name="Заморозки стрика")
    last_active_at = models.DateField(null=True, blank=True, verbose_name="Дата последней активности")

    daily_push_time = models.TimeField(default="09:00:00", verbose_name="Время уведомления (Daily Push)")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'users'
        indexes = [
            models.Index(fields=['telegram_id'], name='idx_users_telegram_id'),
            models.Index(fields=['-exp'], name='idx_users_exp_desc'),
            models.Index(fields=['-current_streak'], name='idx_users_streak_desc'),
        ]

    def __str__(self):
        return f"{self.username or self.telegram_id} (Lvl {self.global_level})"


class Topic(models.Model):
    slug = models.SlugField(max_length=50, unique=True)  # python, sql, django, git
    name = models.CharField(max_length=100, verbose_name="Название темы")
    description = models.TextField(blank=True, verbose_name="Описание направления")

    class Meta:
        db_table = 'topics'

    def __str__(self):
        return self.name


class Question(models.Model):
    DIFFICULTY_CHOICES = [
        (1, 'Уровень 1 — Trainee'),
        (2, 'Уровень 2 — Junior-'),
        (3, 'Уровень 3 — Junior'),
        (4, 'Уровень 4 — Junior+'),
        (5, 'Уровень 5 — Middle'),
    ]

    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name='questions')
    difficulty = models.PositiveSmallIntegerField(choices=DIFFICULTY_CHOICES, default=1)
    text = models.TextField(verbose_name="Текст вопроса")
    code_snippet = models.TextField(null=True, blank=True, verbose_name="Фрагмент кода (Code Snippet)")
    explanation = models.TextField(verbose_name="Разбор вопроса (для Работы над ошибками)")
    doc_url = models.URLField(null=True, blank=True, verbose_name="Ссылка на документацию")
    time_limit_sec = models.PositiveSmallIntegerField(default=60, verbose_name="Лимит времени (сек)")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'questions'
        indexes = [
            models.Index(fields=['topic', 'difficulty'], name='idx_question_topic_diff'),
        ]

    def __str__(self):
        return f"[{self.topic.name} | Lvl {self.difficulty}] {self.text[:40]}..."


class QuestionOption(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='options')
    text = models.CharField(max_length=500, verbose_name="Вариант ответа")
    is_correct = models.BooleanField(default=False, verbose_name="Верный ответ")

    class Meta:
        db_table = 'question_options'


class UserTopicProgress(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='topic_progress')
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name='user_progress')
    current_level = models.PositiveSmallIntegerField(default=1, verbose_name="Текущий уровень в теме (1-5)")

    consecutive_correct = models.PositiveSmallIntegerField(default=0, verbose_name="Верных подряд")
    consecutive_wrong = models.PositiveSmallIntegerField(default=0, verbose_name="Неверных подряд")

    total_answered = models.PositiveIntegerField(default=0)
    correct_answered = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'user_topic_progress'
        unique_together = ('user', 'topic')
        indexes = [
            models.Index(fields=['user', 'topic'], name='idx_utp_user_topic'),
        ]


class UserAnswer(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    selected_option = models.ForeignKey(QuestionOption, on_delete=models.SET_NULL, null=True)
    is_correct = models.BooleanField()
    answered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'user_answers'
        indexes = [
            models.Index(fields=['user', 'answered_at'], name='idx_user_ans_date'),
            models.Index(fields=['user', 'is_correct'], name='idx_user_ans_mistakes'),
        ]


class MockInterview(models.Model):
    STATUS_CHOICES = [
        ('in_progress', 'В процессе'),
        ('passed', 'Прошёл'),
        ('failed', 'Не прошёл'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='interviews')
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE)
    target_level = models.PositiveSmallIntegerField(choices=Question.DIFFICULTY_CHOICES, default=3)
    score = models.PositiveSmallIntegerField(default=0, verbose_name="Набранные баллы (из 10)")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='in_progress')
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'mock_interviews'


class MockInterviewQuestion(models.Model):
    interview = models.ForeignKey(MockInterview, on_delete=models.CASCADE, related_name='interview_questions')
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    order = models.PositiveSmallIntegerField(verbose_name="Порядковый номер (1-10)")
    selected_option = models.ForeignKey(QuestionOption, on_delete=models.SET_NULL, null=True, blank=True)
    is_correct = models.BooleanField(null=True, blank=True)
    time_spent_sec = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = 'mock_interview_questions'
        unique_together = ('interview', 'order')


class UserActivity(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='activities')
    activity_date = models.DateField(default=timezone.now)
    answers_count = models.PositiveIntegerField(default=0, verbose_name="Количество ответов за день")
    exp_earned = models.PositiveIntegerField(default=0, verbose_name="Заработано EXP за день")

    class Meta:
        db_table = 'user_activity'
        unique_together = ('user', 'activity_date')
        indexes = [
            models.Index(fields=['user', 'activity_date'], name='idx_activity_user_date'),
        ]


class Achievement(models.Model):
    code = models.CharField(max_length=50, unique=True)
    title = models.CharField(max_length=100, verbose_name="Название медали")
    description = models.TextField(verbose_name="Условие получения")
    icon_name = models.CharField(max_length=100, default="medal_default")
    exp_reward = models.PositiveIntegerField(default=50)

    class Meta:
        db_table = 'achievements'


class UserAchievement(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='achievements')
    achievement = models.ForeignKey(Achievement, on_delete=models.CASCADE)
    earned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'user_achievements'
        unique_together = ('user', 'achievement')


class SupportTicket(models.Model):
    STATUS_CHOICES = [
        ('open', 'Открыт'),
        ('in_review', 'В работе'),
        ('resolved', 'Решён'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='support_tickets')
    question = models.ForeignKey(Question, on_delete=models.SET_NULL, null=True, blank=True,
                                 verbose_name="Связанный вопрос")
    subject = models.CharField(max_length=200, verbose_name="Тема обращения")
    message = models.TextField(verbose_name="Описание ошибки / проблемы")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'support_tickets'