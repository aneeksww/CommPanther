import os
import sys

from commpanther.config import ensure_dirs_exist
from commpanther.core.gmail_sync import sync_new_emails
from commpanther.errors import AppError
from commpanther.integrations.gmail_client import GmailClient
from commpanther.integrations.google_auth import get_google_credentials
from commpanther.integrations.llm_service import LLMService
from commpanther.storage.local_json import GmailStateStore, ProcessedEmailStore


HELP_TEXT = """
\\help
Команда:
    python scripts/analyze_new_emails.py
    python scripts/analyze_new_emails.py --pending

Что делает:
    Получает новые письма Gmail и анализирует каждое через LLM.
    Сохраняет результат анализа рядом с письмом.
    --pending: доанализировать письма, оставшиеся без результата.
"""


def main():
    print(HELP_TEXT)

    if len(sys.argv) > 1 and sys.argv[1] in {"--help", "help"}:
        return

    pending = "--pending" in sys.argv

    try:
        ensure_dirs_exist()
        email_store = ProcessedEmailStore()

        if pending:
            emails = [
                email_store.get_email(gmail_id)
                for gmail_id in email_store.pending_analysis_ids()
            ]
            emails = [email for email in emails if email]
            print(f"Писем без анализа: {len(emails)}")
        else:
            credentials = get_google_credentials(interactive=False)
            client = GmailClient(credentials)
            mode, emails = sync_new_emails(client, GmailStateStore(), email_store)
            print(f"Режим синхронизации: {mode}")
            print(f"Новых писем: {len(emails)}")

        if not emails:
            print("Нечего анализировать.")
            return

        service = LLMService(
            api_url=os.getenv("LLM_API_URL", "http://localhost:11434/v1/chat/completions"),
            api_key=os.getenv("LLM_API_KEY", "ollama"),
            model=os.getenv("LLM_MODEL", "qwen2.5:3b-instruct"),
            timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "180")),
            use_json_format=os.getenv("LLM_USE_JSON_FORMAT", "true").lower() == "true",
        )

        done = 0
        failed = 0

        for email in emails:
            print("-" * 80)
            print(f"Письмо: {email.subject}")

            try:
                result = service.analyze_email(email)
            except AppError as exc:
                failed += 1
                print(f"Ошибка анализа: {exc.user_message} ({exc.code})")
                continue

            email_store.save_analysis(email.gmail_id, result)
            done += 1
            print(f"Категория: {result.category}")
            print(f"Дедлайн: {result.deadline} ({result.deadline_status})")
            print(f"Суть: {result.summary}")

        print("-" * 80)
        print(f"Проанализировано: {done}, ошибок: {failed}")

        if failed:
            print("Повтори с --pending, чтобы доанализировать оставшиеся.")

    except AppError as exc:
        print(f"Ошибка: {exc.user_message}")
        print(f"Код ошибки: {exc.code}")


if __name__ == "__main__":
    main()