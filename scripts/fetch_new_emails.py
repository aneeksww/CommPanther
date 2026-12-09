import sys

from commpanther.config import ensure_dirs_exist
from commpanther.core.gmail_sync import sync_new_emails
from commpanther.errors import AppError
from commpanther.integrations.gmail_client import GmailClient
from commpanther.integrations.google_auth import get_google_credentials
from commpanther.storage.local_json import GmailStateStore, ProcessedEmailStore


HELP_TEXT = """
\\help
Команда:
    python scripts/fetch_new_emails.py

Опционально:
    python scripts/fetch_new_emails.py --full

Что делает:
    Получает только новые письма Gmail через History API.
    Пропускает уже обработанные по gmail_id.
    Сохраняет новые письма во временное локальное хранилище.
"""


def main():
    print(HELP_TEXT)

    if len(sys.argv) > 1 and sys.argv[1] in {"--help", "help"}:
        return

    full = "--full" in sys.argv

    try:
        ensure_dirs_exist()
        credentials = get_google_credentials(interactive=False)
        client = GmailClient(credentials)

        state_store = GmailStateStore()
        email_store = ProcessedEmailStore()

        mode, emails = sync_new_emails(client, state_store, email_store, full=full)

        print(f"Режим синхронизации: {mode}")
        print(f"Новых писем: {len(emails)}")
        print(f"Всего в хранилище: {email_store.count()}")

        for email in emails:
            print("-" * 80)
            print(f"gmail_id: {email.gmail_id}")
            print(f"subject: {email.subject}")
            print(f"sender: {email.sender}")
            print(f"received_at: {email.received_at}")
            print(f"source_link: {email.source_link}")
            print(f"body_preview: {email.body_text[:150]}")

        if not emails:
            print("Новых писем нет. Отправь себе письмо и запусти снова.")

    except AppError as exc:
        print(f"Ошибка: {exc.user_message}")
        print(f"Код ошибки: {exc.code}")


if __name__ == "__main__":
    main()