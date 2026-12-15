"""Unit-тесты прикладного конвейера обработки писем.

Внешние сервисы заменены портами-заглушками: тесты не ходят в сеть,
не требуют OAuth и не зависят от Tkinter.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from commpanther.config import AppSettings
from commpanther.constants import (
    ERR_ANALYSIS_FAILED,
    ERR_CALENDAR_DISABLED,
    ERR_PROCESSING_FAILED,
    INFO_CALENDAR_EVENT_CREATED,
    INFO_DEADLINE_NOT_ACTIONABLE,
)
from commpanther.errors import CalendarAPIError
from core.email_processing import EmailProcessingService
from models.analysis import AnalysisResult, DeadlineConfidence, EmailCategory
from models.calendar import CalendarCreationResult
from models.deadline import Deadline
from models.email import EmailMessage
from models.processing import ProcessingOutcome

NOW = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)


class FixedClock:
    def now(self) -> datetime:
        return NOW


EMAIL = EmailMessage(
    message_id="gmail-1",
    subject="Подготовить отчёт",
    sender="boss@example.com",
    source_url="https://mail.google.com/mail/u/0/#inbox/gmail-1",
)
OTHER_EMAIL = EmailMessage(
    message_id="gmail-2",
    subject="Позвонить клиенту",
    sender="client@example.com",
)


def actionable(category: EmailCategory = EmailCategory.TASK) -> AnalysisResult:
    return AnalysisResult(
        category=category,
        deadline=Deadline.confirmed_at(NOW),
        confidence=DeadlineConfidence.HIGH,
        requires_action=True,
    )


class FakeEmailGateway:
    def __init__(self, emails=(), error: Exception | None = None) -> None:
        self.emails = tuple(emails)
        self.error = error
        self.calls: list[int | None] = []

    def fetch_pending(self, limit: int | None = None):
        self.calls.append(limit)
        if self.error is not None:
            raise self.error
        return self.emails


class FakeAnalyzer:
    def __init__(
        self,
        results: dict[str, AnalysisResult] | None = None,
        errors: dict[str, Exception] | None = None,
    ) -> None:
        self.results = results or {}
        self.errors = errors or {}
        self.calls: list[EmailMessage] = []

    def analyze(self, email: EmailMessage) -> AnalysisResult:
        self.calls.append(email)
        if email.message_id in self.errors:
            raise self.errors[email.message_id]
        return self.results.get(email.message_id, actionable())


class FakeCalendar:
    def __init__(
        self,
        result: CalendarCreationResult | None = None,
        error: Exception | None = None,
    ) -> None:
        self.result = result or CalendarCreationResult(event_id="event-1", created=True)
        self.error = error
        self.calls: list[object] = []

    def ensure_event(self, event, existing_event_id=None):
        self.calls.append(event)
        if self.error is not None:
            raise self.error
        return self.result


class TestSuccessfulProcessing:
    def test_actionable_email_creates_calendar_event(self) -> None:
        gateway = FakeEmailGateway([EMAIL])
        analyzer = FakeAnalyzer({EMAIL.message_id: actionable()})
        calendar = FakeCalendar()
        service = EmailProcessingService(
            emails=gateway,
            analyzer=analyzer,
            calendar=calendar,
            settings_provider=lambda: AppSettings(),
            clock=FixedClock(),
        )

        report = service.process_batch()

        assert report.total == 1
        assert report.processed == 1
        assert report.failed == 0
        record = report.records[0]
        assert record.outcome is ProcessingOutcome.PROCESSED
        assert record.calendar_result is not None
        assert record.calendar_result.event_id == "event-1"
        assert record.message == INFO_CALENDAR_EVENT_CREATED
        assert len(calendar.calls) == 1
        assert "Задача" in calendar.calls[0].summary

    def test_limit_is_passed_to_gateway(self) -> None:
        gateway = FakeEmailGateway([EMAIL])
        service = EmailProcessingService(
            emails=gateway,
            analyzer=FakeAnalyzer(),
            calendar=FakeCalendar(),
            settings_provider=lambda: AppSettings(),
            clock=FixedClock(),
        )
        service.process_batch(limit=5)
        assert gateway.calls == [5]


class TestSkippedProcessing:
    def test_calendar_disabled_skips_event(self) -> None:
        calendar = FakeCalendar()
        service = EmailProcessingService(
            emails=FakeEmailGateway([EMAIL]),
            analyzer=FakeAnalyzer({EMAIL.message_id: actionable()}),
            calendar=calendar,
            settings_provider=lambda: AppSettings(calendar_enabled=False),
            clock=FixedClock(),
        )

        record = service.process_batch().records[0]

        assert record.outcome is ProcessingOutcome.SKIPPED
        assert record.message == ERR_CALENDAR_DISABLED
        assert calendar.calls == []

    @pytest.mark.parametrize(
        "analysis",
        [
            AnalysisResult(
                deadline=Deadline.confirmed_at(NOW),
                confidence=DeadlineConfidence.LOW,
            ),
            AnalysisResult(
                deadline=Deadline.unconfirmed_at(NOW),
                confidence=DeadlineConfidence.HIGH,
            ),
            AnalysisResult(),
        ],
    )
    def test_untrusted_deadline_is_skipped(self, analysis: AnalysisResult) -> None:
        calendar = FakeCalendar()
        service = EmailProcessingService(
            emails=FakeEmailGateway([EMAIL]),
            analyzer=FakeAnalyzer({EMAIL.message_id: analysis}),
            calendar=calendar,
            settings_provider=lambda: AppSettings(),
            clock=FixedClock(),
        )

        record = service.process_batch().records[0]

        assert record.outcome is ProcessingOutcome.SKIPPED
        assert record.message == INFO_DEADLINE_NOT_ACTIONABLE
        assert calendar.calls == []


class TestFailureIsolation:
    def test_analyzer_error_does_not_leak_technical_details(self) -> None:
        service = EmailProcessingService(
            emails=FakeEmailGateway([EMAIL]),
            analyzer=FakeAnalyzer(
                errors={EMAIL.message_id: RuntimeError("token=SECRET")}
            ),
            calendar=FakeCalendar(),
            settings_provider=lambda: AppSettings(),
            clock=FixedClock(),
        )

        record = service.process_batch().records[0]

        assert record.outcome is ProcessingOutcome.FAILED
        assert record.message == ERR_ANALYSIS_FAILED
        assert record.error == ERR_ANALYSIS_FAILED
        assert "SECRET" not in (record.error or "")
        assert "SECRET" not in record.message

    def test_calendar_error_uses_safe_user_message(self) -> None:
        service = EmailProcessingService(
            emails=FakeEmailGateway([EMAIL]),
            analyzer=FakeAnalyzer({EMAIL.message_id: actionable()}),
            calendar=FakeCalendar(
                error=CalendarAPIError(
                    "token=SECRET",
                    user_message=ERR_PROCESSING_FAILED,
                )
            ),
            settings_provider=lambda: AppSettings(),
            clock=FixedClock(),
        )

        record = service.process_batch().records[0]

        assert record.outcome is ProcessingOutcome.FAILED
        assert record.error == ERR_PROCESSING_FAILED
        assert "SECRET" not in (record.error or "")

    def test_one_failure_does_not_stop_the_batch(self) -> None:
        analyzer = FakeAnalyzer(
            results={OTHER_EMAIL.message_id: actionable()},
            errors={EMAIL.message_id: RuntimeError("boom")},
        )
        service = EmailProcessingService(
            emails=FakeEmailGateway([EMAIL, OTHER_EMAIL]),
            analyzer=analyzer,
            calendar=FakeCalendar(),
            settings_provider=lambda: AppSettings(),
            clock=FixedClock(),
        )

        report = service.process_batch()

        assert report.total == 2
        assert report.failed == 1
        assert report.processed == 1
        assert report.is_success is False

    def test_fetch_error_is_not_swallowed(self) -> None:
        service = EmailProcessingService(
            emails=FakeEmailGateway(error=RuntimeError("imap down")),
            analyzer=FakeAnalyzer(),
            calendar=FakeCalendar(),
            settings_provider=lambda: AppSettings(),
            clock=FixedClock(),
        )

        with pytest.raises(RuntimeError, match="imap down"):
            service.process_batch()
