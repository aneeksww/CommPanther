"""Unit-тесты Calendar-клиента и формирования события (этап 3).

Google API не вызывается: используется поддельный service, который
повторяет цепочку ``service.events().insert(...).execute()``.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

import pytest

from commpanther.config import AppSettings
from commpanther.constants import (
    ERR_CALENDAR_API,
    ERR_CALENDAR_DISABLED,
    ERR_CALENDAR_EMPTY_RESPONSE,
    ERR_CALENDAR_READ,
    ERR_DEADLINE_REQUIRED,
    ERR_DEADLINE_UNCONFIRMED,
    ERR_EVENT_DURATION,
    ERR_EVENT_SUMMARY,
    ERR_EVENT_TIME,
    ERR_REMINDERS_RANGE,
    REMINDER_MINUTES,
)
from commpanther.errors import (
    CalendarAPIError,
    CalendarSkipped,
    CalendarValidationError,
)
from integrations.calendar_client import (
    CalendarEvent,
    EmailInfo,
    GoogleCalendarClient,
    build_event,
    reminder_offsets,
)

DEADLINE = datetime(2026, 11, 20, 9, 0, tzinfo=timezone.utc)

EMAIL = EmailInfo(
    message_id="gmail-123",
    subject="Подготовить отчёт",
    sender="boss@example.com",
    source_url="https://mail.google.com/mail/u/0/#inbox/gmail-123",
)


class FakeRequest:
    def __init__(self, result: Any = None, error: Exception | None = None) -> None:
        self._result = result
        self._error = error

    def execute(self) -> Any:
        if self._error is not None:
            raise self._error
        return self._result


class FakeEventsResource:
    def __init__(self) -> None:
        self.insert_result: Any = {"id": "event-1"}
        self.insert_error: Exception | None = None
        self.get_result: Any = {"id": "event-1"}
        self.get_error: Exception | None = None
        self.insert_calls: list[dict[str, Any]] = []
        self.get_calls: list[dict[str, Any]] = []

    def insert(self, **kwargs: Any) -> FakeRequest:
        self.insert_calls.append(kwargs)
        return FakeRequest(self.insert_result, self.insert_error)

    def get(self, **kwargs: Any) -> FakeRequest:
        self.get_calls.append(kwargs)
        return FakeRequest(self.get_result, self.get_error)


class FakeService:
    def __init__(self) -> None:
        self.resource = FakeEventsResource()

    def events(self) -> FakeEventsResource:
        return self.resource


class FakeHttpError(Exception):
    def __init__(self, status: int) -> None:
        super().__init__(f"HTTP {status}")
        self.resp = SimpleNamespace(status=status)


@pytest.fixture()
def service() -> FakeService:
    return FakeService()


@pytest.fixture()
def client(service: FakeService) -> GoogleCalendarClient:
    return GoogleCalendarClient(service)


class TestReminderOffsets:
    @pytest.mark.parametrize(
        ("count", "expected"),
        [
            (0, ()),
            (1, REMINDER_MINUTES[:1]),
            (2, REMINDER_MINUTES[:2]),
            (5, REMINDER_MINUTES),
        ],
    )
    def test_count_is_mapped_to_offsets(
        self, count: int, expected: tuple[int, ...]
    ) -> None:
        assert reminder_offsets(count) == expected

    @pytest.mark.parametrize("count", [-1, 6, True, "2", None])
    def test_invalid_count_is_rejected(self, count: Any) -> None:
        with pytest.raises(CalendarValidationError) as exc_info:
            reminder_offsets(count)
        assert str(exc_info.value) == ERR_REMINDERS_RANGE


class TestBuildEvent:
    def test_confirmed_deadline_creates_event(self) -> None:
        event = build_event(
            EMAIL,
            DEADLINE,
            deadline_confirmed=True,
            settings=AppSettings(reminders_count=2),
        )

        assert event.summary == "Подготовить отчёт"
        assert event.start == DEADLINE
        assert event.end == DEADLINE + timedelta(minutes=30)
        assert event.reminders_minutes == REMINDER_MINUTES[:2]
        assert event.time_zone == "UTC"
        assert "boss@example.com" in event.description
        assert "gmail-123" in event.description
        assert EMAIL.source_url in event.description

    def test_category_is_added_to_summary_and_description(self) -> None:
        event = build_event(
            EMAIL,
            DEADLINE,
            deadline_confirmed=True,
            settings=AppSettings(),
            category="Срочно",
        )
        assert event.summary == "[Срочно] Подготовить отчёт"
        assert "Категория: Срочно" in event.description

    def test_calendar_disabled_skips_event(self) -> None:
        with pytest.raises(CalendarSkipped) as exc_info:
            build_event(
                EMAIL,
                DEADLINE,
                deadline_confirmed=True,
                settings=AppSettings(calendar_enabled=False),
            )
        assert str(exc_info.value) == ERR_CALENDAR_DISABLED

    def test_unconfirmed_deadline_skips_event(self) -> None:
        with pytest.raises(CalendarSkipped) as exc_info:
            build_event(
                EMAIL,
                DEADLINE,
                deadline_confirmed=False,
                settings=AppSettings(),
            )
        assert str(exc_info.value) == ERR_DEADLINE_UNCONFIRMED

    def test_confirmed_but_missing_deadline_is_an_error(self) -> None:
        with pytest.raises(CalendarValidationError) as exc_info:
            build_event(
                EMAIL,
                None,
                deadline_confirmed=True,
                settings=AppSettings(),
            )
        assert str(exc_info.value) == ERR_DEADLINE_REQUIRED

    def test_naive_deadline_is_treated_as_local_time(self) -> None:
        naive = datetime(2026, 11, 20, 9, 0)
        event = build_event(
            EMAIL,
            naive,
            deadline_confirmed=True,
            settings=AppSettings(),
        )
        assert event.start.tzinfo is not None
        assert event.start.utcoffset() == timedelta(0)

    @pytest.mark.parametrize("duration", [0, -15, True, "30"])
    def test_invalid_duration_is_rejected(self, duration: Any) -> None:
        with pytest.raises(CalendarValidationError) as exc_info:
            build_event(
                EMAIL,
                DEADLINE,
                deadline_confirmed=True,
                settings=AppSettings(),
                duration_minutes=duration,
            )
        assert str(exc_info.value) == ERR_EVENT_DURATION

    def test_empty_message_id_is_rejected(self) -> None:
        email = EmailInfo(message_id="  ", subject="Тема", sender="a@b.c")
        with pytest.raises(CalendarValidationError):
            build_event(
                email,
                DEADLINE,
                deadline_confirmed=True,
                settings=AppSettings(),
            )

    def test_empty_subject_gets_fallback(self) -> None:
        email = EmailInfo(message_id="id-1", subject="", sender="a@b.c")
        event = build_event(
            email,
            DEADLINE,
            deadline_confirmed=True,
            settings=AppSettings(),
        )
        assert event.summary == "Письмо без темы"

    def test_invalid_settings_are_rejected(self) -> None:
        with pytest.raises(CalendarValidationError):
            build_event(
                EMAIL,
                DEADLINE,
                deadline_confirmed=True,
                settings=AppSettings(reminders_count=9),
            )


class TestCalendarEventBody:
    def test_body_contains_required_fields(self) -> None:
        event = build_event(
            EMAIL,
            DEADLINE,
            deadline_confirmed=True,
            settings=AppSettings(reminders_count=2),
        )
        body = event.to_google_body()

        assert body["summary"] == "Подготовить отчёт"
        assert body["start"]["dateTime"] == DEADLINE.isoformat()
        assert body["start"]["timeZone"] == "UTC"
        assert body["reminders"] == {
            "useDefault": False,
            "overrides": [
                {"method": "popup", "minutes": REMINDER_MINUTES[0]},
                {"method": "popup", "minutes": REMINDER_MINUTES[1]},
            ],
        }
        assert body["source"]["url"] == EMAIL.source_url

    def test_zero_reminders_means_empty_overrides(self) -> None:
        event = build_event(
            EMAIL,
            DEADLINE,
            deadline_confirmed=True,
            settings=AppSettings(reminders_count=0),
        )
        body = event.to_google_body()
        assert body["reminders"] == {"useDefault": False, "overrides": []}

    def test_empty_summary_is_rejected(self) -> None:
        event = CalendarEvent(
            summary="   ",
            start=DEADLINE,
            end=DEADLINE + timedelta(minutes=30),
            description="",
        )
        with pytest.raises(CalendarValidationError) as exc_info:
            event.to_google_body()
        assert str(exc_info.value) == ERR_EVENT_SUMMARY

    def test_end_before_start_is_rejected(self) -> None:
        event = CalendarEvent(
            summary="Событие",
            start=DEADLINE,
            end=DEADLINE - timedelta(minutes=1),
            description="",
        )
        with pytest.raises(CalendarValidationError) as exc_info:
            event.to_google_body()
        assert str(exc_info.value) == ERR_EVENT_TIME


class TestGoogleCalendarClient:
    def test_create_event_calls_insert(self, client: GoogleCalendarClient) -> None:
        event = build_event(
            EMAIL,
            DEADLINE,
            deadline_confirmed=True,
            settings=AppSettings(),
        )
        event_id = client.create_event(event)

        assert event_id == "event-1"
        service = client._service  # type: ignore[attr-defined]
        assert len(service.resource.insert_calls) == 1
        call = service.resource.insert_calls[0]
        assert call["calendarId"] == "primary"
        assert call["body"]["summary"] == event.summary

    def test_custom_calendar_id_is_used(self, service: FakeService) -> None:
        client = GoogleCalendarClient(service, calendar_id="team@example.com")
        event = build_event(
            EMAIL,
            DEADLINE,
            deadline_confirmed=True,
            settings=AppSettings(),
        )
        client.create_event(event)
        assert service.resource.insert_calls[0]["calendarId"] == "team@example.com"

    def test_api_error_is_wrapped(self, service: FakeService) -> None:
        service.resource.insert_error = RuntimeError("network down")
        client = GoogleCalendarClient(service)
        event = build_event(
            EMAIL,
            DEADLINE,
            deadline_confirmed=True,
            settings=AppSettings(),
        )

        with pytest.raises(CalendarAPIError) as exc_info:
            client.create_event(event)
        assert exc_info.value.user_message == ERR_CALENDAR_API

    def test_api_error_does_not_leak_secrets(self, service: FakeService) -> None:
        service.resource.insert_error = RuntimeError("token=super-secret")
        client = GoogleCalendarClient(service)
        event = build_event(
            EMAIL,
            DEADLINE,
            deadline_confirmed=True,
            settings=AppSettings(),
        )

        with pytest.raises(CalendarAPIError) as exc_info:
            client.create_event(event)

        assert "super-secret" not in exc_info.value.user_message
        assert "super-secret" in str(exc_info.value)

    def test_empty_event_id_is_rejected(self, service: FakeService) -> None:
        service.resource.insert_result = {}
        client = GoogleCalendarClient(service)
        event = build_event(
            EMAIL,
            DEADLINE,
            deadline_confirmed=True,
            settings=AppSettings(),
        )

        with pytest.raises(CalendarAPIError) as exc_info:
            client.create_event(event)
        assert exc_info.value.user_message == ERR_CALENDAR_EMPTY_RESPONSE

    def test_event_exists_returns_true(self, client: GoogleCalendarClient) -> None:
        assert client.event_exists("event-1") is True

    def test_event_exists_returns_false_on_404(
        self, service: FakeService
    ) -> None:
        service.resource.get_error = FakeHttpError(404)
        client = GoogleCalendarClient(service)
        assert client.event_exists("missing") is False

    def test_event_exists_raises_on_other_errors(
        self, service: FakeService
    ) -> None:
        service.resource.get_error = RuntimeError("server error")
        client = GoogleCalendarClient(service)

        with pytest.raises(CalendarAPIError) as exc_info:
            client.event_exists("event-1")
        assert exc_info.value.user_message == ERR_CALENDAR_READ

    def test_empty_event_id_is_not_requested(
        self, client: GoogleCalendarClient
    ) -> None:
        assert client.event_exists("") is False

    def test_ensure_event_skips_existing(self, client: GoogleCalendarClient) -> None:
        event = build_event(
            EMAIL,
            DEADLINE,
            deadline_confirmed=True,
            settings=AppSettings(),
        )
        result = client.ensure_event(event, existing_event_id="event-1")

        assert result.created is False
        assert result.event_id == "event-1"
        service = client._service  # type: ignore[attr-defined]
        assert service.resource.insert_calls == []

    def test_ensure_event_creates_when_missing(
        self, service: FakeService
    ) -> None:
        service.resource.get_error = FakeHttpError(404)
        client = GoogleCalendarClient(service)
        event = build_event(
            EMAIL,
            DEADLINE,
            deadline_confirmed=True,
            settings=AppSettings(),
        )
        result = client.ensure_event(event, existing_event_id="old-id")

        assert result.created is True
        assert result.event_id == "event-1"
        assert len(service.resource.insert_calls) == 1

    def test_ensure_event_without_id_creates(
        self, client: GoogleCalendarClient
    ) -> None:
        event = build_event(
            EMAIL,
            DEADLINE,
            deadline_confirmed=True,
            settings=AppSettings(),
        )
        result = client.ensure_event(event)
        assert result.created is True
        assert result.event_id == "event-1"
