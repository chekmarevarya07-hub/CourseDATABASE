
from html import escape


def format_question(question, topic=None):
    text = ""

    if topic:
        text += f"<b>Тема: {escape(str(topic))}</b>\n\n"

    text += f"<b>Вопрос:</b>\n{escape(question['text'])}"

    code = question.get("code_snippet")

    if code:
        text += (
            "\n\n<b>Код:</b>\n"
            f"<pre><code>{escape(code)}</code></pre>"
        )

    text += "\n\n<b>Выбери правильный ответ:</b>"

    return text
