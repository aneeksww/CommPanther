import os
import sys

from commpanther.config import ensure_dirs_exist
from commpanther.core.gmail_sync import sync_new_emails
from commpanther.core.pipeline import process_email
from commpanther.errors import AppError
from commpanther.integrations.calendar_client import CalendarClient
from commpanther.integrations.docs_client import DocsClient
from commpanther.integrations.gmail_client import GmailClient
from commpanther.integrations.google_auth import get_google_credentials
from commpanther.integrations.llm_service import LLMService
from commpanther.storage.local_json import DocsStateStore, GmailStateStore, ProcessedEmailStore


HELP_TEXT = """
\\help
Команда:
    python scripts/run_pipeline.py
    python scripts/run_pipeline.py --calendar

Что делает:
    Новые письма -> анализ -> Google Docs -> Google Calendar.
    Дообрабатывает письма с незавершённым конвейером.
    --calendar: включить создание событий Calendar.
"""


def main():
    print(HELP_TEXT)

    if len(sys.argv) > 1 and sys.argv[1] in {"--help", "help"}:
        return

    calendar_enabled = "--calendar" in sys.argv

    try:
        ensure_dirs_exist()
        credentials = get_google_credentials(interactive=False)
        client = GmailClient(credentials)
        email_store = ProcessedEmailStore()

        mode, emails = sync_new_emails(client, GmailStateStore(), email_store)
        print(f"Режим: {mode}, новых писем: {len(emails)}")

        llm = LLMService(
            api_url=os.getenv("LLM_API_URL", "http://localhost:11434/v1/chat/completions"),
            api_key=os.getenv("LLM_API_KEY", "ollama"),
            model=os.getenv("LLM_MODEL", "qwen2.5:7b-instruct"),
            timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "180")),
        )
        docs_client = DocsClient(credentials, DocsStateStore())
        calendar_client = CalendarClient(credentials)

        targets = list(emails)
        known = {email.gmail_id for email in targets}
        for gid in email_store.pending_pipeline_ids():
            if gid not in known:
                pending_email = email_store.get_email(gid)
                if pending_email:
                    targets.append(pending_email)

        done = 0
        failed = 0
        for email in targets:
            print("-" * 80)
            print(f"Письмо: {email.subject}")
            try:
                category = process_email(
                    email, llm, email_store, docs_client, calendar_client,
                    calendar_enabled, 2,
                )
                done += 1
                record = email_store.get_record(email.gmail_id)
                print(f"Категория: {category}")
                print(f"Docs: {record.get('docs_updated')}, Calendar: {record.get('calendar_done')}")
            except AppError as exc:
                failed += 1
                print(f"Ошибка: {exc.user_message} ({exc.code})")

        print("-" * 80)
        print(f"Конвейер завершён: {done}, ошибок: {failed}")

    except AppError as exc:
        print(f"Ошибка: {exc.user_message}")
        print(f"Код ошибки: {exc.code}")


if __name__ == "__main__":
    main()