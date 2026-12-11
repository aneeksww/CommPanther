"""Событие Google Calendar как доменная модель.

Модель не знает, как выполняется HTTP-запрос: она только проверяет
бизнес-правила события и умеет собрать тело запроса ``events.insert``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from commpanther.constants import (
    ERR_EVENT_SUMMARY,
    ERR_EVENT_TIME,
    ERR_REMINDERS_RANGE,
    MAX_REMINDERS_COUNT,
)
from commpanther.errors import CalendarValidationError


@dataclass(frozen=True, slots=True)
class CalendarEvent:
    """Событие, готовое к отправке в Google Calendar."""

    summary: str
    start: datetime
    end: datetime
    description: str
    source_url: str | None = None
    reminders_minutes: tuple[int, ...] = ()
    time_zone: str = "UTC"

    def to_google_body(self) -> dict[str, Any]:
        """Тело запроса ``events.insert``.

        :raises CalendarValidationError: если нарушены бизнес-правила.
        """

        if not self.summary.strip():
            raise CalendarValidationError(ERR_EVENT_SUMMARY)
        if self.end <= self.start:
            raise CalendarValidationError(ERR_EVENT_TIME)
        if (
            len(self.reminders_minutes) > MAX_REMINDERS_COUNT
            or any(
                isinstance(minutes, bool)
                or not isinstance(minutes, int)
                or minutes < 0
                for minutes in self.reminders_minutes
            )
        ):
            raise CalendarValidationError(ERR_REMINDERS_RANGE)

        body: dict[str, Any] = {
            "summary": self.summary,
            "description": self.description,
            "start": {
                "dateTime": self.start.isoformat(),
                "timeZone": self.time_zone,
            },
            "end": {
                "dateTime": self.end.isoformat(),
                "timeZone": self.time_zone,
            },
            "reminders": {
                "useDefault": False,
                "overrides": [
                    {"method": "popup", "minutes": minutes}
                    for minutes in self.reminders_minutes
                ],
            },
        }
        if self.source_url:
            body["source"] = {"title": "Исходное письмо", "url": self.source_url}
        return body


@dataclass(frozen=True, slots=True)
class CalendarCreationResult:
    """Результат создания события с учётом проверки дубликата."""

    event_id: str
    created: bool
