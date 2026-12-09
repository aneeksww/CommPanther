from datetime import timedelta

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from commpanther.errors import AppError


REMINDER_MINUTES = [60, 1440, 10080, 20160, 40320]


class CalendarClient:
    def __init__(self, credentials):
        self.calendar = build("calendar", "v3", credentials=credentials)

    def create_event(self, email, analysis, reminders_count):
        start = analysis.deadline
        end = start + timedelta(minutes=30)

        event = {
            "summary": email.subject,
            "description": f"{analysis.summary}\n\nСсылка: {email.source_link}",
            "start": {"dateTime": start.isoformat()},
            "end": {"dateTime": end.isoformat()},
            "reminders": {
                "useDefault": False,
                "overrides": _reminders(reminders_count),
            },
        }

        try:
            created = self.calendar.events().insert(calendarId="primary", body=event).execute()
        except HttpError as exc:
            raise _map_calendar_error(exc) from exc

        return created["id"], created.get("htmlLink", "")


def _reminders(count):
    count = max(1, min(count, 5))
    return [{"method": "popup", "minutes": m} for m in REMINDER_MINUTES[:count]]


def _map_calendar_error(exc):
    status = getattr(exc.resp, "status", None)

    if status == 401:
        return AppError("AUTH_EXPIRED", "Срок авторизации Google истёк.", False, {"status": status})
    if status == 403:
        return AppError("CALENDAR_PERMISSION_DENIED", "Нет доступа к Google Calendar.", False, {"status": status})
    if status == 429:
        return AppError("CALENDAR_RATE_LIMIT", "Слишком много запросов к Google Calendar.", True, {"status": status})

    return AppError("CALENDAR_API_ERROR", "Не удалось создать событие Calendar.", True, {"status": status})