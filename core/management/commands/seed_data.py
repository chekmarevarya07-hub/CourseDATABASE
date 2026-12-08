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

        # 3. Создание главного пользователя и участников лидерборда
        main_user, _ = User.objects.update_or_create(
            telegram_id=100001,
            defaults={'username': 'varvara_lead', 'first_name': 'Варвара', 'exp': 1650, 'global_level': 4, 'current_streak': 12, 'max_streak': 15, 'streak_shields': 2}
        )

        # Прогресс по разным темам (например, Middle в Git, Junior в SQL)
        levels = {'python': 4, 'sql': 2, 'django': 3, 'git': 5}
        for slug, lvl in levels.items():
            UserTopicProgress.objects.update_or_create(
                user=main_user, topic=topics[slug],
                defaults={'current_level': lvl, 'total_answered': 25, 'correct_answered': 18 + lvl}
            )

        # Календарь активности за последние 14 дней
        today = timezone.now().date()
        for i in range(14):
            d = today - timedelta(days=i)
            cnt = random.randint(3, 12)
            UserActivity.objects.update_or_create(
                user=main_user, activity_date=d,
                defaults={'answers_count': cnt, 'exp_earned': cnt * 25}
            )

        # Генерация 15 других пользователей для массовки в лидерборде
        for i in range(2, 17):
            u, _ = User.objects.update_or_create(
                telegram_id=100000 + i,
                defaults={
                    'username': f'student_dev_{i}',
                    'first_name': f'Участник {i}',
                    'exp': random.randint(150, 3200),
                    'global_level': random.randint(1, 5),
                    'current_streak': random.randint(1, 20)
                }
            )
            UserActivity.objects.update_or_create(
                user=u, activity_date=today,
                defaults={'answers_count': random.randint(2, 10), 'exp_earned': random.randint(50, 300)}
            )

        self.stdout.write(self.style.SUCCESS("Демонстрационные данные успешно загружены!"))