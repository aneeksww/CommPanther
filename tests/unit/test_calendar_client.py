"""Google Calendar: событие, напоминания, ошибки и пропуски."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

import commpanther.integrations.calendar_client as calendar_module
# noinspection PyProtectedMember
from commpanther.core.pipeline import _should_create_event
from commpanther.errors import AppError, CalendarSkipped, CalendarValidationError
from commpanther.integrations.calendar_client import (
    CalendarClient,
    build_reminders,
)
from commpanther.models.analysis import AnalysisResult
from commpanther.models.email import RawEmail


def make_email(subject="Письмо"):
    return RawEmail(
        gmail_id="g1",
        thread_id="t1",
        sender="sender@example.com",
        subject=subject,
        received_at="2026-12-11T10:00:00+00:00",
        body_text="Тело",
        source_link="https://mail.google.com/mail/u/0/#all/g1",
    )


def make_analysis(**overrides):
    values = {
        "category": "urgent",
        "rationale": "Срочно",
        "summary": "Кратко о письме",
        "deadline": datetime.now(timezone.utc) + timedelta(days=1),
        "deadline_status": "confirmed",
    }
    values.update(overrides)
    return AnalysisResult(**values)


def test_build_event_contains_required_fields():
    client = object.__new__(CalendarClient)
    email = make_email("Сдать отчёт")
    analysis = make_analysis()

    event = client.build_event(email, analysis, reminders_count=2)

    assert analysis.deadline is not None
    assert event["summary"] == "Сдать отчёт"
    assert event["description"].startswith(analysis.summary)
    assert email.source_link in event["description"]
    assert event["start"]["dateTime"] == analysis.deadline.isoformat()
    start = datetime.fromisoformat(event["start"]["dateTime"])
    end = datetime.fromisoformat(event["end"]["dateTime"])
    assert end - start == timedelta(minutes=30)
    assert event["reminders"]["useDefault"] is False
    assert len(event["reminders"]["overrides"]) == 2


@pytest.mark.parametrize("count", [0, 1, 2, 3, 4, 5])
def test_build_reminders_count_and_limits(count):
    reminders = build_reminders(count)
    assert len(reminders) == count
    for reminder in reminders:
        assert reminder["method"] == "popup"
        assert 0 <= reminder["minutes"] <= 40320


def test_build_reminders_clamps_large_values():
    assert len(build_reminders(99)) == 5


def test_build_event_rejects_empty_subject():
    client = object.__new__(CalendarClient)
    with pytest.raises(CalendarValidationError):
        client.build_event(make_email("   "), make_analysis(), 2)


def test_build_event_skips_without_deadline():
    client = object.__new__(CalendarClient)
    analysis = make_analysis(deadline=None, deadline_status="unclear")
    with pytest.raises(CalendarSkipped):
        client.build_event(make_email(), analysis, 2)


class FakeResponse:
    def __init__(self, status):
        self.status = status


class FakeHttpError(Exception):
    def __init__(self, status):
        super().__init__(f"HTTP {status}")
        self.resp = FakeResponse(status)


class FakeRequest:
    def __init__(self, result, error):
        self._result = result
        self._error = error

    def execute(self):
        if self._error is not None:
            raise self._error
        return self._result


class FakeEvents:
    def __init__(self, result, error):
        self._result = result
        self._error = error
        self.last_body = None

    # noinspection PyPep8Naming
    def insert(self, calendarId, body):
        assert calendarId == "primary"
        self.last_body = body
        return FakeRequest(self._result, self._error)


class FakeCalendar:
    def __init__(self, result=None, error=None):
        self._events = FakeEvents(result, error)

    def events(self):
        return self._events


def make_client(result=None, error=None):
    client = object.__new__(CalendarClient)
    client.calendar = FakeCalendar(result, error)
    return client


def test_create_event_returns_id_and_link():
    client = make_client(result={"id": "evt-1", "htmlLink": "https://calendar/evt-1"})

    event_id, link = client.create_event(make_email(), make_analysis(), 3)

    assert event_id == "evt-1"
    assert link == "https://calendar/evt-1"


def test_create_event_requires_event_id():
    client = make_client(result={"htmlLink": "https://calendar/no-id"})
    with pytest.raises(AppError) as exc:
        client.create_event(make_email(), make_analysis(), 3)
    assert exc.value.code == "CALENDAR_EMPTY_RESPONSE"


@pytest.mark.parametrize(
    ("status", "code", "retryable"),
    [
        (401, "AUTH_EXPIRED", False),
        (403, "CALENDAR_PERMISSION_DENIED", False),
        (429, "CALENDAR_RATE_LIMIT", True),
        (500, "CALENDAR_API_ERROR", True),
    ],
)
def test_create_event_maps_api_errors(monkeypatch, status, code, retryable):
    monkeypatch.setattr(calendar_module, "HttpError", FakeHttpError)
    client = make_client(error=FakeHttpError(status))

    with pytest.raises(AppError) as exc:
        client.create_event(make_email(), make_analysis(), 2)

    assert exc.value.code == code
    assert exc.value.retryable is retryable


def test_event_created_only_for_confirmed_future_deadline():
    future = datetime.now(timezone.utc) + timedelta(hours=2)
    past = datetime.now(timezone.utc) - timedelta(hours=2)

    assert _should_create_event(
        SimpleNamespace(deadline_status="confirmed", deadline=future)
    )
    assert not _should_create_event(
        SimpleNamespace(deadline_status="confirmed", deadline=past)
    )
    assert not _should_create_event(
        SimpleNamespace(deadline_status="unclear", deadline=future)
    )
    assert not _should_create_event(
        SimpleNamespace(deadline_status="absent", deadline=None)
    )


def test_logging_redacts_secrets():
    from commpanther.logging_setup import _redact

    data = {"token": "secret", "nested": {"api_key": "k"}, "ok": "value"}
    redacted = _redact(data)
    assert redacted["token"] == "[REDACTED]"
    assert redacted["nested"]["api_key"] == "[REDACTED]"
    assert redacted["ok"] == "value"
