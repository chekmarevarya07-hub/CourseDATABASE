import hashlib
import hmac
import json
from datetime import date
from urllib.parse import urlencode

from django.test import TestCase, override_settings
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.test import APITestCase

from .models import User, Topic, Question, QuestionOption, UserTopicProgress, UserActivity, SupportTicket, Achievement
from .services import calculate_global_level, update_user_streak, process_user_answer, select_adaptive_question
from .telegram_auth import validate_telegram_init_data


class LevelAndStreakTests(TestCase):
    """Ранги по опыту и стрики с заморозками."""

    def test_global_level(self):
        self.assertEqual(calculate_global_level(0), 1)
        self.assertEqual(calculate_global_level(199), 1)
        self.assertEqual(calculate_global_level(200), 2)
        self.assertEqual(calculate_global_level(600), 3)
        self.assertEqual(calculate_global_level(1650), 4)
        self.assertEqual(calculate_global_level(3000), 5)

    def test_first_day(self):
        user = User.objects.create(telegram_id=1)
        update_user_streak(user, today=date(2026, 11, 1))
        self.assertEqual(user.current_streak, 1)

    def test_same_day(self):
        user = User.objects.create(telegram_id=1, current_streak=5, last_active_at=date(2026, 11, 1))
        update_user_streak(user, today=date(2026, 11, 1))
        self.assertEqual(user.current_streak, 5)

    def test_next_day(self):
        user = User.objects.create(telegram_id=1, current_streak=5, max_streak=5, last_active_at=date(2026, 11, 1))
        update_user_streak(user, today=date(2026, 11, 2))
        self.assertEqual(user.current_streak, 6)
        self.assertEqual(user.max_streak, 6)

    def test_skip_day_with_shield(self):
        user = User.objects.create(telegram_id=1, current_streak=5, streak_shields=2, last_active_at=date(2026, 11, 1))
        info = update_user_streak(user, today=date(2026, 11, 3))
        self.assertTrue(info['shield_used'])
        self.assertEqual(user.current_streak, 6)
        self.assertEqual(user.streak_shields, 1)

    def test_skip_day_without_shield(self):
        user = User.objects.create(telegram_id=1, current_streak=5, streak_shields=0, last_active_at=date(2026, 11, 1))
        update_user_streak(user, today=date(2026, 11, 3))
        self.assertEqual(user.current_streak, 1)

    def test_long_break(self):
        user = User.objects.create(telegram_id=1, current_streak=5, streak_shields=3, last_active_at=date(2026, 11, 1))
        update_user_streak(user, today=date(2026, 11, 5))
        self.assertEqual(user.current_streak, 1)
        self.assertEqual(user.streak_shields, 3)


class AdaptiveTests(TestCase):
    """Адаптивный алгоритм N=2 и начисление опыта."""

    def setUp(self):
        self.user = User.objects.create(telegram_id=42)
        self.topic = Topic.objects.create(slug='python', name='Python')
        self.questions = {}
        for level in range(1, 6):
            q = Question.objects.create(topic=self.topic, difficulty=level, text=f'Вопрос {level}', explanation=f'Пояснение {level}')
            ok = QuestionOption.objects.create(question=q, text='верно', is_correct=True)
            bad = QuestionOption.objects.create(question=q, text='неверно', is_correct=False)
            self.questions[level] = (q, ok, bad)

    def set_level(self, level):
        UserTopicProgress.objects.update_or_create(user=self.user, topic=self.topic, defaults={'current_level': level})

    def get_level(self):
        return UserTopicProgress.objects.get(user=self.user, topic=self.topic).current_level

    def test_two_correct_level_up(self):
        self.set_level(2)
        q, ok, bad = self.questions[2]
        process_user_answer(self.user, q, ok)
        result = process_user_answer(self.user, q, ok)
        self.assertEqual(result['level_changed'], 'up')
        self.assertEqual(self.get_level(), 3)

    def test_two_wrong_level_down(self):
        self.set_level(3)
        q, ok, bad = self.questions[3]
        process_user_answer(self.user, q, bad)
        result = process_user_answer(self.user, q, bad)
        self.assertEqual(result['level_changed'], 'down')
        self.assertEqual(self.get_level(), 2)

    def test_alternating_answers(self):
        self.set_level(3)
        q, ok, bad = self.questions[3]
        for option in [ok, bad, ok, bad]:
            process_user_answer(self.user, q, option)
        self.assertEqual(self.get_level(), 3)

    def test_level_limits(self):
        self.set_level(5)
        q, ok, bad = self.questions[5]
        process_user_answer(self.user, q, ok)
        process_user_answer(self.user, q, ok)
        self.assertEqual(self.get_level(), 5)

        self.set_level(1)
        q, ok, bad = self.questions[1]
        process_user_answer(self.user, q, bad)
        process_user_answer(self.user, q, bad)
        self.assertEqual(self.get_level(), 1)

    def test_exp_and_activity(self):
        self.set_level(4)
        q, ok, bad = self.questions[4]
        result = process_user_answer(self.user, q, ok)
        self.assertEqual(result['exp_gained'], 50)
        result = process_user_answer(self.user, q, bad)
        self.assertEqual(result['exp_gained'], 0)
        self.assertEqual(result['explanation'], 'Пояснение 4')
        activity = UserActivity.objects.get(user=self.user)
        self.assertEqual(activity.answers_count, 2)
        self.assertEqual(activity.exp_earned, 50)

    def test_select_question(self):
        self.set_level(3)
        q = select_adaptive_question(self.user, self.topic)
        self.assertEqual(q.difficulty, 3)


class TelegramAuthTests(TestCase):
    """Проверка подписи initData."""
    TOKEN = '123456:TEST'

    def make_init_data(self, token, user_id=777):
        data = {'auth_date': '1764950000', 'user': json.dumps({'id': user_id, 'first_name': 'Test'})}
        check_string = '\n'.join(f'{k}={v}' for k, v in sorted(data.items()))
        secret_key = hmac.new(b'WebAppData', token.encode(), hashlib.sha256).digest()
        data['hash'] = hmac.new(secret_key, check_string.encode(), hashlib.sha256).hexdigest()
        return urlencode(data)

    def test_valid(self):
        user = validate_telegram_init_data(self.make_init_data(self.TOKEN), self.TOKEN)
        self.assertEqual(user['id'], 777)

    def test_changed_data(self):
        init_data = self.make_init_data(self.TOKEN).replace('777', '778')
        with self.assertRaises(AuthenticationFailed):
            validate_telegram_init_data(init_data, self.TOKEN)

    def test_wrong_token(self):
        with self.assertRaises(AuthenticationFailed):
            validate_telegram_init_data(self.make_init_data('999:OTHER'), self.TOKEN)


@override_settings(DEBUG=True)
class ApiTests(APITestCase):
    """Проверка эндпоинтов REST API."""

    def setUp(self):
        self.headers = {'HTTP_X_TELEGRAM_ID': '100001'}
        topic = Topic.objects.create(slug='sql', name='SQL')
        self.question = Question.objects.create(topic=topic, difficulty=1, text='Вопрос', explanation='Пояснение')
        self.ok = QuestionOption.objects.create(question=self.question, text='верно', is_correct=True)
        self.bad = QuestionOption.objects.create(question=self.question, text='неверно', is_correct=False)

    def test_profile(self):
        response = self.client.get('/api/user/profile', **self.headers)
        self.assertEqual(response.status_code, 200)

    def test_leaderboard(self):
        response = self.client.get('/api/leaderboard', **self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['current_user_ranks']['exp_rank'], 1)

    def test_support_ticket(self):
        data = {'question': self.question.id, 'subject': 'Ошибка', 'message': 'Неверный ответ'}
        response = self.client.post('/api/support/ticket', data, format='json', **self.headers)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(SupportTicket.objects.count(), 1)

    def test_next_question(self):
        response = self.client.get('/api/questions/next', {'topic': 'sql'}, **self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('is_correct', response.data['question']['options'][0])

    def test_next_question_unknown_topic(self):
        response = self.client.get('/api/questions/next', {'topic': 'abc'}, **self.headers)
        self.assertEqual(response.status_code, 404)

    def test_answer(self):
        data = {'question_id': self.question.id, 'option_id': self.bad.id}
        response = self.client.post('/api/questions/answer', data, format='json', **self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['is_correct'])
        self.assertEqual(response.data['correct_option_id'], self.ok.id)

    def test_answer_wrong_option(self):
        other = Question.objects.create(topic=self.question.topic, difficulty=1, text='Другой', explanation='-')
        option = QuestionOption.objects.create(question=other, text='x', is_correct=True)
        data = {'question_id': self.question.id, 'option_id': option.id}
        response = self.client.post('/api/questions/answer', data, format='json', **self.headers)
        self.assertEqual(response.status_code, 400)


@override_settings(DEBUG=True)
class AchievementsTests(APITestCase):
    """Достижения выдаются только при выполнении условия."""

    def setUp(self):
        Achievement.objects.create(code='first_step', title='Первый шаг', description='-', exp_reward=10)
        Achievement.objects.create(code='exp_1000', title='1000 EXP', description='-', exp_reward=50)

    def test_new_user_has_no_achievements(self):
        response = self.client.get('/api/achievements', HTTP_X_TELEGRAM_ID='555')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(any(a['earned'] for a in response.data))

    def test_exp_1000_achievement(self):
        User.objects.create(telegram_id=556, exp=1000)
        response = self.client.get('/api/achievements', HTTP_X_TELEGRAM_ID='556')
        earned = {a['code']: a['earned'] for a in response.data}
        self.assertTrue(earned['exp_1000'])
        self.assertFalse(earned['first_step'])


@override_settings(DEBUG=False)
class ProductionTests(APITestCase):
    """В рабочем режиме без подписи Telegram доступа нет."""

    def test_no_auth(self):
        response = self.client.get('/api/user/profile')
        self.assertEqual(response.status_code, 401)
