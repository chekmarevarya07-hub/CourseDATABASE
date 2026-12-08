from rest_framework import serializers
from .models import User, UserActivity, UserTopicProgress, SupportTicket, Question, QuestionOption


class UserProfileSerializer(serializers.ModelSerializer):
    rank_name = serializers.CharField(source='get_global_level_display', read_only=True)

    class Meta:
        model = User
        fields = [
            'telegram_id', 'username', 'first_name',
            'exp', 'global_level', 'rank_name',
            'current_streak', 'max_streak', 'streak_shields', 'last_active_at'
        ]


class HeatmapItemSerializer(serializers.ModelSerializer):
    date = serializers.DateField(source='activity_date')
    count = serializers.IntegerField(source='answers_count')

    class Meta:
        model = UserActivity
        fields = ['date', 'count', 'exp_earned']


class TopicProgressSerializer(serializers.ModelSerializer):
    topic_slug = serializers.CharField(source='topic.slug', read_only=True)
    topic_name = serializers.CharField(source='topic.name', read_only=True)
    accuracy_percent = serializers.SerializerMethodField()

    class Meta:
        model = UserTopicProgress
        fields = [
            'topic_slug', 'topic_name', 'current_level',
            'total_answered', 'correct_answered', 'accuracy_percent'
        ]

    def get_accuracy_percent(self, obj) -> float:
        if obj.total_answered == 0:
            return 0.0
        return round((obj.correct_answered / obj.total_answered) * 100, 1)


class SupportTicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupportTicket
        fields = ['id', 'question', 'subject', 'message', 'status', 'created_at']
        read_only_fields = ['id', 'status', 'created_at']


class QuestionOptionSerializer(serializers.ModelSerializer):
    # Поле is_correct специально не отдаем, чтобы нельзя было подсмотреть правильный ответ
    class Meta:
        model = QuestionOption
        fields = ['id', 'text']


class QuestionSerializer(serializers.ModelSerializer):
    topic_slug = serializers.CharField(source='topic.slug', read_only=True)
    options = QuestionOptionSerializer(many=True, read_only=True)

    class Meta:
        model = Question
        fields = ['id', 'topic_slug', 'difficulty', 'text', 'code_snippet', 'time_limit_sec', 'options']
