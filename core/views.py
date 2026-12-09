from datetime import timedelta
from django.utils import timezone
from django.db.models import Sum, F, Count, Max
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import NotAuthenticated

from .models import User, Topic, Question, QuestionOption, UserActivity, UserTopicProgress, Achievement, UserAchievement, UserAnswer
from .serializers import (
    UserProfileSerializer, HeatmapItemSerializer,
    TopicProgressSerializer, SupportTicketSerializer, QuestionSerializer
)
from .services import select_adaptive_question, process_user_answer, update_achievements
from .telegram_auth import validate_telegram_init_data, TelegramMiniAppAuthentication


class BaseTMAView(APIView):
    authentication_classes = [TelegramMiniAppAuthentication]

    def get_Authenticated_user(self, request) -> User:
        user = getattr(request, 'user', None)
        if user is not None and isinstance(user, User) and getattr(user, 'telegram_id', None):
            return user

        if settings.DEBUG:
            user, _ = User.objects.get_or_create(
                telegram_id=999999999,
                defaults={
                    'username': 'demo_dev',
                    'first_name': 'Demo',
                    'exp': 0,
                    'global_level': 1,
                    'current_streak': 0,
                    'max_streak': 0,
                    'streak_shields': 1,
                },
            )
            return user

        raise NotAuthenticated('Откройте Mini App из Telegram')

class TelegramAuthView(APIView):
    def post(self, request):
        init_data = request.data.get('initData')
        if not init_data:
            return Response({"error": "Поле initData обязательно"}, status=status.HTTP_400_BAD_REQUEST)

        tg_user = validate_telegram_init_data(init_data, settings.TELEGRAM_BOT_TOKEN)
        user, created = User.objects.update_or_create(
            telegram_id=tg_user['id'],
            defaults={
                'username': tg_user.get('username'),
                'first_name': tg_user.get('first_name'),
            }
        )
        return Response({
            "status": "authenticated",
            "created": created,
            "profile": UserProfileSerializer(user).data
        })


class UserProfileView(BaseTMAView):
    def get(self, request):
        user = self.get_Authenticated_user(request)
        return Response(UserProfileSerializer(user).data)


class UserHeatmapView(BaseTMAView):
    def get(self, request):
        user = self.get_Authenticated_user(request)
        year_ago = timezone.now().date() - timedelta(days=365)
        activities = UserActivity.objects.filter(
            user=user,
            activity_date__gte=year_ago
        ).order_by('activity_date')
        return Response(HeatmapItemSerializer(activities, many=True).data)


class TopicsProgressView(BaseTMAView):
    def get(self, request):
        user = self.get_Authenticated_user(request)
        for topic in Topic.objects.all():
            UserTopicProgress.objects.get_or_create(user=user, topic=topic)

        progress_qs = UserTopicProgress.objects.filter(user=user).select_related('topic')
        return Response(TopicProgressSerializer(progress_qs, many=True).data)


class LeaderboardView(BaseTMAView):
    def get(self, request):
        current_user = self.get_Authenticated_user(request)
        week_ago = timezone.now().date() - timedelta(days=7)

        # топ-50 по общему опыту
        top_exp_qs = User.objects.order_by('-exp', 'id')[:50]
        top_exp = [
            {"rank": idx + 1, "telegram_id": u.telegram_id, "username": u.username, "exp": u.exp, "level": u.global_level}
            for idx, u in enumerate(top_exp_qs)
        ]
        user_exp_rank = User.objects.filter(exp__gt=current_user.exp).count() + 1

        # топ 50 по недельному прохождению
        weekly_qs = (
            UserActivity.objects
            .filter(activity_date__gte=week_ago)
            .values('user__telegram_id', 'user__username')
            .annotate(weekly_exp=Sum('exp_earned'))
            .order_by('-weekly_exp')[:50]
        )
        weekly_sprint = [
            {"rank": idx + 1, "telegram_id": item['user__telegram_id'], "username": item['user__username'], "weekly_exp": item['weekly_exp']}
            for idx, item in enumerate(weekly_qs)
        ]
        my_weekly_exp = UserActivity.objects.filter(
            user=current_user, activity_date__gte=week_ago
        ).aggregate(total=Sum('exp_earned'))['total'] or 0

        top_streak_qs = User.objects.order_by('-current_streak', '-exp')[:50]
        top_streaks = [
            {"rank": idx + 1, "telegram_id": u.telegram_id, "username": u.username, "current_streak": u.current_streak}
            for idx, u in enumerate(top_streak_qs)
        ]
        user_streak_rank = User.objects.filter(current_streak__gt=current_user.current_streak).count() + 1

        return Response({
            "current_user_ranks": {
                "exp_rank": user_exp_rank,
                "streak_rank": user_streak_rank,
                "weekly_exp": my_weekly_exp,
            },
            "top_exp": top_exp,
            "weekly_sprint": weekly_sprint,
            "top_streaks": top_streaks,
        })


class SupportTicketCreateView(BaseTMAView):
    def post(self, request):
        user = self.get_Authenticated_user(request)
        serializer = SupportTicketSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(user=user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class NextQuestionView(BaseTMAView):
    """следующий вопрос по адаптивному алгоритму"""
    def get(self, request):
        user = self.get_Authenticated_user(request)
        slug = request.query_params.get('topic')
        if not slug:
            return Response({"error": "Параметр topic обязателен"}, status=status.HTTP_400_BAD_REQUEST)

        topic = Topic.objects.filter(slug=slug).first()
        if topic is None:
            return Response({"error": "Тема не найдена"}, status=status.HTTP_404_NOT_FOUND)

        question = select_adaptive_question(user, topic)
        if question is None:
            return Response({"question": None, "detail": "На сегодня вопросы по теме закончились"})
        return Response({"question": QuestionSerializer(question).data})


class AnswerQuestionView(BaseTMAView):
    "проверка ответа"
    def post(self, request):
        user = self.get_Authenticated_user(request)
        question_id = request.data.get('question_id')
        option_id = request.data.get('option_id')
        if not question_id or not option_id:
            return Response({"error": "Поля question_id и option_id обязательны"}, status=status.HTTP_400_BAD_REQUEST)

        question = Question.objects.filter(id=question_id).first()
        if question is None:
            return Response({"error": "Вопрос не найден"}, status=status.HTTP_404_NOT_FOUND)

        # проверяем, что выбранный вариант относится именно к этому вопросу
        option = QuestionOption.objects.filter(id=option_id, question=question).first()
        if option is None:
            return Response({"error": "Вариант ответа не относится к этому вопросу"}, status=status.HTTP_400_BAD_REQUEST)

        result = process_user_answer(user, question, option)

        # добавляем правильный вариант, чтобы клиент мог его подсветить
        correct_option = question.options.filter(is_correct=True).first()
        result['correct_option_id'] = correct_option.id if correct_option else None
        result['total_exp'] = user.exp
        result['global_level'] = user.global_level
        return Response(result)


class AchievementsView(BaseTMAView):
    "список достижений, какие получены пользователем"
    def get(self, request):
        user = self.get_Authenticated_user(request)
        update_achievements(user)

        earned = {
            ua.achievement_id: ua.earned_at
            for ua in UserAchievement.objects.filter(user=user)
        }
        data = []
        for a in Achievement.objects.all().order_by('id'):
            data.append({
                "code": a.code,
                "title": a.title,
                "description": a.description,
                "icon_name": a.icon_name,
                "exp_reward": a.exp_reward,
                "earned": a.id in earned,
                "earned_at": earned.get(a.id),
            })
        return Response(data)


class UserMistakesView(BaseTMAView):

    def get(self, request):
        user = self.get_Authenticated_user(request)
        topic = request.query_params.get('topic')
        try:
            limit = min(int(request.query_params.get('limit', 20)), 50)
        except (TypeError, ValueError):
            limit = 20

        qs = (
            UserAnswer.objects
            .filter(user=user, is_correct=False)
            .select_related('question', 'question__topic', 'selected_option')
            .order_by('-id')
        )
        if topic:
            qs = qs.filter(question__topic__slug=topic)

        latest_ids = (
            qs.values('question_id')
            .annotate(last_id=Max('id'))
            .values_list('last_id', flat=True)
        )
        qs = (
            UserAnswer.objects
            .filter(id__in=latest_ids)
            .select_related('question', 'question__topic', 'selected_option')
            .order_by('-id')[:limit]
        )

        items = []
        for ans in qs:
            q = ans.question
            correct = q.options.filter(is_correct=True).first()
            difficulty_label = str(q.difficulty)
            if hasattr(q, 'get_difficulty_display'):
                try:
                    difficulty_label = q.get_difficulty_display()
                except Exception:
                    pass
            items.append({
                'answer_id': ans.id,
                'answered_at': getattr(ans, 'answered_at', None) or getattr(ans, 'created_at', None),
                'topic_slug': q.topic.slug,
                'topic_name': q.topic.name,
                'difficulty': q.difficulty,
                'difficulty_label': difficulty_label,
                'question_id': q.id,
                'question_text': q.text,
                'code_snippet': q.code_snippet or '',
                'selected_option_id': ans.selected_option_id,
                'selected_option_text': ans.selected_option.text if ans.selected_option else None,
                'correct_option_id': correct.id if correct else None,
                'correct_option_text': correct.text if correct else None,
                'explanation': q.explanation or '',
                'doc_url': q.doc_url or '',
            })
        return Response({'count': len(items), 'mistakes': items})


class UserMistakesSummaryView(BaseTMAView):

    def get(self, request):
        user = self.get_Authenticated_user(request)
        qs = UserAnswer.objects.filter(user=user, is_correct=False)
        total = qs.count()
        unique_q = qs.values('question_id').distinct().count()
        by_topic = [
            {
                'topic_slug': row['question__topic__slug'],
                'topic_name': row['question__topic__name'],
                'count': row['count'],
            }
            for row in (
                qs.values('question__topic__slug', 'question__topic__name')
                .annotate(count=Count('id'))
                .order_by('-count')
            )
            if row['question__topic__slug']
        ]
        return Response({
            'total_mistakes': total,
            'unique_questions': unique_q,
            'by_topic': by_topic,
        })
