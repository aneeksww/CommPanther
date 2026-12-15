from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from commpanther.errors import AppError


CATEGORY_TITLES = {
    "urgent": "CommPanther — Срочно",
    "important": "CommPanther — Важно",
    "later": "CommPanther — Можно позже",
    "no_action": "CommPanther — Без действий",
}


class DocsClient:
    def __init__(self, credentials, state_store):
        self.docs = build("docs", "v1", credentials=credentials)
        self.state_store = state_store

    def append_record(self, email, analysis):
        doc_id = self.state_store.get(analysis.category)

        try:
            if not doc_id:
                doc = self.docs.documents().create(
                    body={"title": CATEGORY_TITLES[analysis.category]}
                ).execute()
                doc_id = doc["documentId"]
                self.state_store.set(analysis.category, doc_id)

            self.docs.documents().batchUpdate(
                documentId=doc_id,
                body={
                    "requests": [
                        {"insertText": {"location": {"index": 1}, "text": _format_record(email, analysis)}}
                    ]
                },
            ).execute()
        except HttpError as exc:
            raise _map_docs_error(exc) from exc

        return doc_id


def _format_record(email, analysis):
    lines = [
        f"Тема: {email.subject or '(без темы)'}",
        f"От: {email.sender}",
        f"Дата: {email.received_at}",
        f"Суть: {analysis.summary}",
    ]
    if analysis.actions:
        lines.append("Действия: " + "; ".join(analysis.actions))
    if analysis.deadline:
        lines.append(f"Дедлайн: {analysis.deadline.isoformat()} ({analysis.deadline_status})")
    lines.append(f"Ссылка: {email.source_link}")
    lines.append("-" * 40)
    return "\n".join(lines) + "\n"


def _map_docs_error(exc):
    status = getattr(exc.resp, "status", None)

    if status == 401:
        return AppError("AUTH_EXPIRED", "Срок авторизации Google истёк.", False, {"status": status})
    if status == 403:
        return AppError("DOCS_PERMISSION_DENIED", "Нет доступа к Google Docs.", False, {"status": status})
    if status == 429:
        return AppError("DOCS_RATE_LIMIT", "Слишком много запросов к Google Docs.", True, {"status": status})

    return AppError("DOCS_API_ERROR", "Не удалось обновить Google Docs.", True, {"status": status})