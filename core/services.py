import random
from datetime import timedelta
from django.utils import timezone
from django.db import transaction
from .models import (
    User, Topic, Question, QuestionOption,
    UserTopicProgress, UserAnswer, UserActivity
)

# базовые очки опыта за правильный ответ
EXP_BY_DIFFICULTY = {
    1: 10,  # Trainee
    2: 20,  # Junior-
    3: 35,  # Junior
    4: 50,  # Junior+
    5: 75,  # Middle
}

# лороги опыта для глобального уровня
GLOBAL_RANK_THRESHOLDS = [
    (5, 3000),  # Middle
    (4, 1500),  # Junior+
    (3, 600),   # Junior
    (2, 200),   # Junior-
    (1, 0),     # Trainee
]


def calculate_global_level(exp: int) -> int:
    for level, threshold in GLOBAL_RANK_THRESHOLDS:
        if exp >= threshold:
            return level
    return 1


def update_user_streak(user: User, today=None) -> dict:
    if today is None:
        today = timezone.now().date()

    shield_used = False

    if user.last_active_at is None:
        user.current_streak = 1
    else:
        delta_days = (today - user.last_active_at).days

        if delta_days == 0:
            pass
        elif delta_days == 1:
            user.current_streak += 1
        elif delta_days == 2 and user.streak_shields > 0:
            user.streak_shields -= 1
            user.current_streak += 1
            shield_used = True
        else:
            user.current_streak = 1

    if user.current_streak > user.max_streak:
        user.max_streak = user.current_streak

    user.last_active_at = today
    user.save(update_fields=['current_streak', 'max_streak', 'streak_shields', 'last_active_at'])

    return {
        "current_streak": user.current_streak,
        "streak_shields": user.streak_shields,
        "shield_used": shield_used
    }


def select_adaptive_question(user: User, topic: Topic) -> Question | None:
    progress, _ = UserTopicProgress.objects.get_or_create(user=user, topic=topic)
    today = timezone.now().date()

    answered_today_ids = UserAnswer.objects.filter(
        user=user,
        answered_at__date=today
    ).values_list('question_id', flat=True)

    available_questions = Question.objects.filter(
        topic=topic,
        difficulty=progress.current_level
    ).exclude(id__in=answered_today_ids)

    # Fallback: если вопросы текущего уровня на сегодня закончились, берем соседний уровень
    if not available_questions.exists():
        available_questions = Question.objects.filter(
            topic=topic
        ).exclude(id__in=answered_today_ids)

    count = available_questions.count()
    if count == 0:
        return None

    random_index = random.randint(0, count - 1)
    return available_questions[random_index]


@transaction.atomic
def process_user_answer(user: User, question: Question, selected_option: QuestionOption) -> dict:
    is_correct = selected_option.is_correct
    today = timezone.now().date()

    # сохраняем ответ в историю
    UserAnswer.objects.create(
        user=user,
        question=question,
        selected_option=selected_option,
        is_correct=is_correct
    )

    # обновляем прогресс по теме и адаптивный уровень
    progress, _ = UserTopicProgress.objects.select_for_update().get_or_create(
        user=user,
        topic=question.topic
    )
    progress.total_answered += 1
    level_changed = None

    if is_correct:
        progress.correct_answered += 1
        progress.consecutive_correct += 1
        progress.consecutive_wrong = 0

        if progress.consecutive_correct >= 2:
            if progress.current_level < 5:
                progress.current_level += 1
                level_changed = "up"
            progress.consecutive_correct = 0
    else:
        progress.consecutive_wrong += 1
        progress.consecutive_correct = 0

        if progress.consecutive_wrong >= 2:
            if progress.current_level > 1:
                progress.current_level -= 1
                level_changed = "down"
            progress.consecutive_wrong = 0

    progress.save()

    # начисление опыта и пересчет уровня
    exp_gained = EXP_BY_DIFFICULTY.get(question.difficulty, 10) if is_correct else 0
    if exp_gained > 0:
        user.exp += exp_gained
        user.global_level = calculate_global_level(user.exp)
        user.save(update_fields=['exp', 'global_level'])

    # обновление стрика
    streak_info = update_user_streak(user, today=today)

    # запись в таблицу дневной активности
    activity, _ = UserActivity.objects.get_or_create(user=user, activity_date=today)
    activity.answers_count += 1
    activity.exp_earned += exp_gained
    activity.save()

    return {
        "is_correct": is_correct,
        "exp_gained": exp_gained,
        "new_topic_level": progress.current_level,
        "level_changed": level_changed,
        "explanation": question.explanation if not is_correct else None,
        "doc_url": question.doc_url if not is_correct else None,
        "streak": streak_info,
    }


def update_achievements(user):
    from .models import Achievement, UserAchievement, UserTopicProgress, UserAnswer, Topic, MockInterview

    progress = {p.topic.slug: p for p in UserTopicProgress.objects.filter(user=user).select_related('topic')}
    answered_topics = set(UserAnswer.objects.filter(user=user).values_list('question__topic', flat=True))

    conditions = {
        'first_step': UserAnswer.objects.filter(user=user).exists(),
        'week_streak': user.max_streak >= 7,
        'month_streak': user.max_streak >= 30,
        'exp_1000': user.exp >= 1000,
        'python_middle': 'python' in progress and progress['python'].current_level >= 5,
        'sql_master': 'sql' in progress and progress['sql'].current_level >= 5,
        'interview_passed': MockInterview.objects.filter(user=user, status='passed').exists(),
        'perfect_10': MockInterview.objects.filter(user=user, score=10).exists(),
        'all_topics': Topic.objects.exists() and Topic.objects.exclude(id__in=answered_topics).count() == 0,
    }

    earned_codes = set(UserAchievement.objects.filter(user=user).values_list('achievement__code', flat=True))
    for code, done in conditions.items():
        if done and code not in earned_codes:
            achievement = Achievement.objects.filter(code=code).first()
            if achievement:
                UserAchievement.objects.create(user=user, achievement=achievement)
                user.exp += achievement.exp_reward
                user.global_level = calculate_global_level(user.exp)
                user.save(update_fields=['exp', 'global_level'])
