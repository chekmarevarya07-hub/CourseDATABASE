from datetime import timedelta
import random
from django.core.management.base import BaseCommand
from django.utils import timezone
from core.models import (
    User, Topic, Question, QuestionOption,
    UserTopicProgress, UserActivity, Achievement
)


class Command(BaseCommand):
    help = "Заполняет БД демонстрационными данными для защиты курсовой работы"

    def handle(self, *args, **kwargs):
        # 1. Создание основных тем
        topics_data = [
            ('python', 'Python', 'Базовый синтаксис, ООП, генераторы, GIL и asyncio'),
            ('sql', 'SQL', 'SELECT-запросы, JOIN, агрегатные функции, индексация и транзакции'),
            ('django', 'Django', 'Модели, ORM, select_related, миграции и DRF'),
            ('git', 'Git', 'Базовые команды, ветвление, rebase, cherry-pick'),
        ]
        topics = {}
        for slug, name, desc in topics_data:
            t, _ = Topic.objects.get_or_create(slug=slug, defaults={'name': name, 'description': desc})
            topics[slug] = t

        # 2. Создание тестовых вопросов разных уровней сложности (1-5)
        q1, _ = Question.objects.get_or_create(
            topic=topics['python'],
            difficulty=3,
            text="Что выведет данный фрагмент кода при вызове функции?",
            code_snippet="def append_item(item, target=[]):\n    target.append(item)\n    return target\n\nprint(append_item(1))\nprint(append_item(2))",
            explanation="Изменяемые значения по умолчанию (списки, словари) создаются один раз при объявлении функции, поэтому список target сохраняет состояние между вызовами.",
            doc_url="https://docs.python.org/3/tutorial/controlflow.html#default-argument-values"
        )
        QuestionOption.objects.get_or_create(question=q1, text="[1] и [1, 2]", is_correct=True)
        QuestionOption.objects.get_or_create(question=q1, text="[1] и [2]", is_correct=False)

        # 2.1. Справочник достижений (такие же, как в мини-приложении)
        achievements_data = [
            ('first_step', 'Первый шаг', 'Ответить на первый вопрос', 'flag', 10),
            ('week_streak', 'Неделя подряд', 'Заниматься 7 дней без перерыва', 'zap', 50),
            ('month_streak', 'Месяц подряд', 'Заниматься 30 дней без перерыва', 'calendar', 200),
            ('python_middle', 'Python Middle', 'Достичь уровня Middle по Python', 'code', 150),
            ('sql_master', 'SQL Master', 'Достичь уровня Middle по SQL', 'database', 150),
            ('interview_passed', 'Прошёл собес', 'Успешно пройти тестовое собеседование', 'check-circle', 100),
            ('exp_1000', '1000 EXP', 'Набрать 1000 очков опыта', 'star', 50),
            ('perfect_10', '10 из 10', 'Ответить верно на все вопросы собеседования', 'target', 150),
            ('all_topics', 'Все темы', 'Ответить хотя бы на один вопрос по каждой теме', 'grid', 100),
        ]
        for code, title, desc, icon, reward in achievements_data:
            Achievement.objects.update_or_create(
                code=code, defaults={'title': title, 'description': desc, 'icon_name': icon, 'exp_reward': reward}
            )

        # 3. Прогресс по темам и календарь активности для первого пользователя (если он уже есть в БД)
        target_user = User.objects.order_by('id').first()
        if target_user:
            levels = {'python': 4, 'sql': 2, 'django': 3, 'git': 5}
            for slug, lvl in levels.items():
                UserTopicProgress.objects.update_or_create(
                    user=target_user, topic=topics[slug],
                    defaults={'current_level': lvl, 'total_answered': 25, 'correct_answered': 18 + lvl}
                )

            today = timezone.now().date()
            for i in range(14):
                d = today - timedelta(days=i)
                cnt = random.randint(3, 12)
                UserActivity.objects.update_or_create(
                    user=target_user, activity_date=d,
                    defaults={'answers_count': cnt, 'exp_earned': cnt * 25}
                )
        self.stdout.write(self.style.SUCCESS("Демонстрационные данные успешно загружены!"))
