"""Клиент Google Calendar (зона Developer N).

Клиент принимает готовые ``credentials`` снаружи: это позволяет
unit-тестам работать на мок-объекте без сети. Решение «создавать ли
событие» принимает конвейер (``core/pipeline.py``), а не этот модуль;
здесь только формирование события, напоминания и маппинг ошибок API.
"""

from __future__ import annotations

from datetime import timedelta

from commpanther.constants import (
    DEFAULT_EVENT_DURATION_MINUTES,
    ERR_DEADLINE_REQUIRED,
    ERR_EVENT_SUMMARY,
    ERR_GOOGLE_LIBS_MISSING,
    REMINDER_MINUTES,
)
from commpanther.errors import (
    AppError,
    CalendarSkipped,
    CalendarValidationError,
)

try:  # pragma: no cover - зависит от установленных Google-библиотек
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
except ImportError:  # pragma: no cover
    build = None

    class HttpError(Exception):
        """Заглушка, чтобы модуль импортировался без Google-библиотек."""

        def __init__(self, resp=None):
            super().__init__("HttpError")
            self.resp = resp


class CalendarClient:
    def __init__(self, credentials):
        if build is None:
            raise AppError("CALENDAR_LIBS_MISSING", ERR_GOOGLE_LIBS_MISSING)
        self.calendar = build("calendar", "v3", credentials=credentials)

    @staticmethod
    def build_event(email, analysis, reminders_count: int) -> dict:
        """Собрать тело события без обращения к API (удобно тестировать)."""

        title = (getattr(email, "subject", "") or "").strip()
        if not title:
            title = (analysis.summary or "").strip()[:80] or "(без темы)"

        deadline = analysis.deadline
        if deadline is None:
            raise CalendarSkipped(ERR_DEADLINE_REQUIRED)

        start = deadline
        end = start + timedelta(minutes=DEFAULT_EVENT_DURATION_MINUTES)

        return {
            "summary": title,
            "description": f"{analysis.summary}\n\nСсылка: {email.source_link}",
            "start": {"dateTime": start.isoformat()},
            "end": {"dateTime": end.isoformat()},
            "reminders": {
                "useDefault": False,
                "overrides": build_reminders(reminders_count),
            },
        }

    def create_event(self, email, analysis, reminders_count):
        event = self.build_event(email, analysis, reminders_count)

        try:
            created = (
                self.calendar.events()
                .insert(calendarId="primary", body=event)
                .execute()
            )
        except HttpError as exc:
            raise _map_calendar_error(exc) from exc

        event_id = created.get("id")
        if not event_id:
            raise AppError(
                "CALENDAR_EMPTY_RESPONSE",
                "Google Calendar не вернул идентификатор события.",
            )
        return event_id, created.get("htmlLink", "")


def build_reminders(count: int) -> list[dict]:
    """Напоминания: 0 — без напоминаний, максимум 5 пользовательских."""

    try:
        count = int(count)
    except (TypeError, ValueError):
        count = 0
    count = max(0, min(count, len(REMINDER_MINUTES)))
    return [
        {"method": "popup", "minutes": minutes}
        for minutes in REMINDER_MINUTES[:count]
    ]


def _map_calendar_error(exc):
    status = getattr(getattr(exc, "resp", None), "status", None)

    if status == 401:
        return AppError(
            "AUTH_EXPIRED",
            "Срок авторизации Google истёк.",
            False,
            {"status": status},
        )
    if status == 403:
        return AppError(
            "CALENDAR_PERMISSION_DENIED",
            "Нет доступа к Google Calendar.",
            False,
            {"status": status},
        )
    if status == 429:
        return AppError(
            "CALENDAR_RATE_LIMIT",
            "Слишком много запросов к Google Calendar.",
            True,
            {"status": status},
        )

    return AppError(
        "CALENDAR_API_ERROR",
        "Не удалось создать событие Calendar.",
        True,
        {"status": status},
    )


__all__ = ["CalendarClient", "build_reminders"]
