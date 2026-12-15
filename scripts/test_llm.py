import os
import sys

from commpanther.errors import AppError
from commpanther.integrations.llm_service import LLMService
from commpanther.models.email import RawEmail


HELP_TEXT = """
\\help
Команда:
    python scripts/test_llm.py
    python scripts/test_llm.py --case urgent
    python scripts/test_llm.py --case unclear
    python scripts/test_llm.py --case no_action

Что делает:
    Отправляет тестовое письмо в LLM и показывает валидированный JSON.
"""

CASES = {
    "urgent": RawEmail(
        gmail_id="test-urgent",
        thread_id="test-urgent",
        sender="client@example.com",
        subject="Согласование договора до 5 ноября",
        received_at="2026-11-03T10:00:00+00:00",
        body_text=(
            "Добрый день! Направляем проект договора. "
            "Нужно согласовать его до 5 ноября, иначе не успеем запустить оплату. "
            "Ответьте, пожалуйста, сегодня."
        ),
        source_link="https://mail.google.com/mail/u/0/#all/test-urgent",
    ),
    "unclear": RawEmail(
        gmail_id="test-unclear",
        thread_id="test-unclear",
        sender="partner@example.com",
        subject="Правки к презентации",
        received_at="2026-11-03T10:00:00+00:00",
        body_text=(
            "Привет! Посмотри, пожалуйста, правки к презентации "
            "где-то на следующей неделе, как будет время."
        ),
        source_link="https://mail.google.com/mail/u/0/#all/test-unclear",
    ),
    "no_action": RawEmail(
        gmail_id="test-no-action",
        thread_id="test-no-action",
        sender="news@shop.example.com",
        subject="Скидки недели",
        received_at="2026-11-03T10:00:00+00:00",
        body_text="Только сегодня скидка 20% на всё. Успей купить!",
        source_link="https://mail.google.com/mail/u/0/#all/test-no-action",
    ),
}


def main():
    print(HELP_TEXT)

    if len(sys.argv) > 1 and sys.argv[1] in {"--help", "help"}:
        return

    case = "urgent"
    if "--case" in sys.argv:
        index = sys.argv.index("--case")
        if index + 1 < len(sys.argv):
            case = sys.argv[index + 1]

    email = CASES.get(case)
    if not email:
        print(f"Неизвестный кейс: {case}. Доступны: urgent, unclear, no_action.")
        return

    service = LLMService(
        api_url=os.getenv("LLM_API_URL", "http://localhost:11434/v1/chat/completions"),
        api_key=os.getenv("LLM_API_KEY", "ollama"),
        model=os.getenv("LLM_MODEL", "qwen2.5:7b-instruct "),
        timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "180")),
        use_json_format=os.getenv("LLM_USE_JSON_FORMAT", "true").lower() == "true",
    )

    try:
        result = service.analyze_email(email)
        print(result.model_dump_json(indent=2))
    except AppError as exc:
        print(f"Ошибка: {exc.user_message}")
        print(f"Код ошибки: {exc.code}")


if __name__ == "__main__":
    main()