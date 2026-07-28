from anthropic import Anthropic
from app.config import settings

_client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)

CLAUDE_MODEL = "claude-sonnet-5"

SYSTEM_PROMPT = (
    "Ты — ассистент, отвечающий на вопросы строго на основе предоставленного "
    "контекста из документа пользователя. Если ответа нет в контексте, "
    "честно скажи, что не можешь найти эту информацию в документе. "
    "Не выдумывай факты."
)

# TODO: временный мок, вернуть реальный вызов, когда пополню баланс Anthropic API
MOCK_MODE = True


def generate_answer(context: str, question: str, history: list[dict]) -> str:
    if MOCK_MODE:
        return (
            f"[MOCK ОТВЕТ — реальный вызов Claude отключён]\n\n"
            f"Вопрос: {question}\n\n"
            f"Найденный контекст ({len(context)} символов):\n{context[:300]}..."
        )

    messages = history + [
        {
            "role": "user",
            "content": f"Контекст из документа:\n\n{context}\n\nВопрос: {question}",
        }
    ]

    response = _client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=messages,
    )
    return response.content[0].text