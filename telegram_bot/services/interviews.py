import random
from asgiref.sync import sync_to_async
from django.db import transaction
from django.utils import timezone
from core.models import (
    Topic, Question, QuestionOption,
    UserTopicProgress, MockInterview, MockInterviewQuestion,
    UserAnswer
)

TOTAL_QUESTIONS = 10
PASS_SCORE = 7

@sync_to_async
def create_interview(user, topic_slug):
    topic = Topic.objects.get(slug=topic_slug)
    questions = list(
        Question.objects.filter(topic=topic)
        .values("id", "difficulty")
    )

    if len(questions) < TOTAL_QUESTIONS:
        return None
    progress, _ = UserTopicProgress.objects.get_or_create(
        user=user, topic=topic
    )
    random.shuffle(questions)
    questions.sort(
        key=lambda q: abs(q["difficulty"] - progress.current_level)
    )
    selected = questions[:TOTAL_QUESTIONS]

    with transaction.atomic():
        interview = MockInterview.objects.create(
            user=user,
            topic=topic,
            target_level=progress.current_level
        )
        MockInterviewQuestion.objects.bulk_create([
            MockInterviewQuestion(
                interview=interview,
                question_id=q["id"],
                order=i + 1
            )
            for i, q in enumerate(selected)
        ])

    return interview.id

@sync_to_async
def get_interview_question(interview_id, order):
    item = MockInterviewQuestion.objects.select_related(
        "question"
    ).get(interview_id=interview_id, order=order)

    question = item.question

    options = list(
        QuestionOption.objects.filter(question=question)
        .values("id", "text")
    )

    return {
        "id": question.id,
        "text": question.text,
        "code_snippet": question.code_snippet,
        "options": options
    }

@sync_to_async
def save_interview_answer(interview_id, order, option_id, seconds):
    with transaction.atomic():
        item = MockInterviewQuestion.objects.select_for_update().get(
            interview_id=interview_id,
            order=order
        )

        if item.is_correct is not None:
            return None

        option = None

        if option_id is not None:
            option = QuestionOption.objects.filter(
                id=option_id,
                question_id=item.question_id
            ).first()

            if option is None:
                return None

        item.selected_option = option
        item.is_correct = option.is_correct if option else False
        item.time_spent_sec = min(60, max(0, int(seconds)))
        item.save(update_fields=[
            "selected_option",
            "is_correct",
            "time_spent_sec"
        ])
        if not item.is_correct and option is not None:
            UserAnswer.objects.create(
                user=item.interview.user,
                question=item.question,
                selected_option=option,
                is_correct=False
            )

        return item.is_correct

@sync_to_async
def finish_interview(interview_id):
    with transaction.atomic():
        interview = MockInterview.objects.select_for_update().get(
            id=interview_id
        )
        score = MockInterviewQuestion.objects.filter(
            interview=interview,
            is_correct=True
        ).count()
        interview.score = score
        interview.status = "passed" if score >= PASS_SCORE else "failed"
        interview.completed_at = timezone.now()
        interview.save(update_fields=[
            "score", "status", "completed_at"
        ])

    return {
        "score": score,
        "percentage": score * 100 // TOTAL_QUESTIONS,
        "status": interview.status
    }

