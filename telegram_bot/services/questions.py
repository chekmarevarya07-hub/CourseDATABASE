from core.models import Topic, QuestionOption
from core.services import select_adaptive_question
from asgiref.sync import sync_to_async
from core.services import process_user_answer

def get_question_data(user, topic_slug):
    topic = Topic.objects.filter(slug=topic_slug).first()
    if topic is None:
        return None
    question = select_adaptive_question(user, topic)
    if question is None:
        return None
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

async def get_question_for_user(user, topic_slug):
    return await sync_to_async(get_question_data)(user, topic_slug)

@sync_to_async
def check_answer(user, question_id, option_id):
    option = QuestionOption.objects.select_related("question").filter(
        id=option_id,
        question_id=question_id
    ).first()

    if option is None:
        return None
    question = option.question
    result = process_user_answer(user, question, option)
    correct_option = QuestionOption.objects.filter(
        question_id=question_id,
        is_correct=True
    ).first()

    return {
        **result,
        "correct_answer": correct_option.text if correct_option else "Не указан",
        "explanation": question.explanation or "Объяснение отсутствует"
    }

