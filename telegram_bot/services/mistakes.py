from asgiref.sync import sync_to_async
from django.db.models import OuterRef, Subquery
from core.models import Question, QuestionOption, UserAnswer


@sync_to_async
def get_mistake_question(user, excluded_ids=None):
    excluded_ids = excluded_ids or []

    latest_answer = UserAnswer.objects.filter(
        user=user,
        question_id=OuterRef("pk")
    ).order_by("-answered_at", "-id").values("is_correct")[:1]

    question = (
        Question.objects.filter(
            id__in=UserAnswer.objects.filter(
                user=user
            ).values("question_id")
        )
        .annotate(last_correct=Subquery(latest_answer))
        .filter(last_correct=False)
        .exclude(id__in=excluded_ids)
        .select_related("topic")
        .prefetch_related("options")
        .order_by("id")
        .first()
    )

    if question is None:
        return None

    return {
        "id": question.id,
        "topic": question.topic.name,
        "text": question.text,
        "code_snippet": question.code_snippet,
        "options": [
            {
                "id": option.id,
                "text": option.text
            }
            for option in question.options.all()
        ]
    }


@sync_to_async
def check_mistake_answer(user, question_id, option_id):
    option = QuestionOption.objects.filter(
        id=option_id,
        question_id=question_id
    ).select_related("question").first()

    if option is None:
        return None

    UserAnswer.objects.create(
        user=user,
        question=option.question,
        selected_option=option,
        is_correct=option.is_correct
    )

    correct_option = QuestionOption.objects.filter(
        question_id=question_id,
        is_correct=True
    ).first()

    return {
        "is_correct": option.is_correct,
        "correct_answer": correct_option.text if correct_option else "",
        "explanation": option.question.explanation
    }
