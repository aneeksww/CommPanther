"""Unit-тесты доменных моделей.

Проверяют бизнес-правила, а не интерфейс: когда дедлайн считается
действительным, как считается отчёт и какие данные попадают в событие.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from commpanther.constants import ERR_EMAIL_ID, INFO_PROCESSED
from commpanther.errors import CalendarValidationError, DomainValidationError
from models.analysis import AnalysisResult, DeadlineConfidence, EmailCategory
from models.calendar import CalendarEvent
from models.deadline import Deadline
from models.email import EmailMessage
from models.processing import (
    ProcessingOutcome,
    ProcessingRecord,
    ProcessingReport,
    ProcessingStage,
)
from models.service import ServiceState, ServiceStatus

NOW = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)


def _email(**overrides) -> EmailMessage:
    data = {
        "message_id": "gmail-1",
        "subject": "Подготовить отчёт",
        "sender": "boss@example.com",
        "source_url": "https://mail.google.com/mail/u/0/#inbox/gmail-1",
    }
    data.update(overrides)
    return EmailMessage(**data)


def _record(outcome: ProcessingOutcome, **overrides) -> ProcessingRecord:
    data = {
        "email": _email(),
        "outcome": outcome,
        "stage": ProcessingStage.ANALYZED,
        "message": "готово",
        "processed_at": NOW,
    }
    data.update(overrides)
    return ProcessingRecord(**data)


class TestDeadline:
    def test_confirmed_deadline_is_actionable(self) -> None:
        deadline = Deadline.confirmed_at(NOW)
        assert deadline.is_actionable is True
        assert deadline.needs_clarification is False

    def test_absent_deadline_is_not_actionable(self) -> None:
        deadline = Deadline.absent()
        assert deadline.value is None
        assert deadline.is_actionable is False
        assert deadline.needs_clarification is True

    def test_unconfirmed_deadline_needs_clarification(self) -> None:
        deadline = Deadline.unconfirmed_at(NOW)
        assert deadline.value == NOW
        assert deadline.confirmed is False
        assert deadline.is_actionable is False


class TestAnalysisResult:
    def test_confirmed_high_confidence_deadline_is_actionable(self) -> None:
        result = AnalysisResult(
            category=EmailCategory.TASK,
            deadline=Deadline.confirmed_at(NOW),
            confidence=DeadlineConfidence.HIGH,
        )
        assert result.has_actionable_deadline is True
        assert result.category_label == "Задача"

    @pytest.mark.parametrize(
        "confidence",
        [DeadlineConfidence.LOW, DeadlineConfidence.NONE],
    )
    def test_low_confidence_is_not_actionable(
        self, confidence: DeadlineConfidence
    ) -> None:
        result = AnalysisResult(
            deadline=Deadline.confirmed_at(NOW),
            confidence=confidence,
        )
        assert result.has_actionable_deadline is False

    def test_unconfirmed_deadline_is_not_actionable(self) -> None:
        result = AnalysisResult(
            deadline=Deadline.unconfirmed_at(NOW),
            confidence=DeadlineConfidence.HIGH,
        )
        assert result.has_actionable_deadline is False

    @pytest.mark.parametrize(
        ("category", "label"),
        [
            (EmailCategory.MEETING, "Встреча"),
            (EmailCategory.BILLING, "Счёт"),
            (EmailCategory.NEWSLETTER, "Рассылка"),
            (EmailCategory.PERSONAL, "Личное"),
            (EmailCategory.OTHER, "Прочее"),
        ],
    )
    def test_category_labels(self, category: EmailCategory, label: str) -> None:
        assert category.label == label


class TestEmailMessage:
    def test_empty_subject_uses_fallback(self) -> None:
        assert _email(subject="   ").display_subject == "Письмо без темы"

    def test_source_url_is_detected(self) -> None:
        assert _email().has_source_url is True
        assert _email(source_url=None).has_source_url is False
        assert _email(source_url="  ").has_source_url is False

    def test_blank_id_is_rejected(self) -> None:
        with pytest.raises(DomainValidationError) as exc_info:
            _email(message_id="  ").validate()
        assert str(exc_info.value) == ERR_EMAIL_ID

    def test_valid_email_returns_itself(self) -> None:
        email = _email()
        assert email.validate() is email


class TestCalendarEventRules:
    def test_event_requires_summary(self) -> None:
        event = CalendarEvent(
            summary="  ",
            start=NOW,
            end=NOW + timedelta(minutes=30),
            description="",
        )
        with pytest.raises(CalendarValidationError):
            event.to_google_body()

    def test_event_requires_positive_duration(self) -> None:
        event = CalendarEvent(
            summary="Событие",
            start=NOW,
            end=NOW,
            description="",
        )
        with pytest.raises(CalendarValidationError):
            event.to_google_body()

    def test_event_body_contains_reminders_and_source(self) -> None:
        event = CalendarEvent(
            summary="Событие",
            start=NOW,
            end=NOW + timedelta(minutes=30),
            description="Описание",
            source_url="https://example.com/mail",
            reminders_minutes=(10, 60),
        )
        body = event.to_google_body()
        assert body["summary"] == "Событие"
        assert body["reminders"]["useDefault"] is False
        assert [item["minutes"] for item in body["reminders"]["overrides"]] == [10, 60]
        assert body["source"]["url"] == "https://example.com/mail"


class TestProcessingReport:
    def test_empty_report_has_no_work(self) -> None:
        report = ProcessingReport()
        assert report.total == 0
        assert report.has_work is False
        assert report.is_success is True
        assert report.summary_text() == "Писем для обработки не найдено."

    def test_one_processed_email_uses_singular(self) -> None:
        report = ProcessingReport(
            records=(_record(ProcessingOutcome.PROCESSED),),
            started_at=NOW,
            finished_at=NOW,
        )
        assert report.total == 1
        assert report.processed == 1
        assert report.is_success is True
        assert report.summary_text() == INFO_PROCESSED

    @pytest.mark.parametrize(
        ("count", "word"),
        [(2, "письма"), (5, "писем"), (11, "писем"), (21, "письмо")],
    )
    def test_plural_forms(self, count: int, word: str) -> None:
        records = tuple(
            _record(ProcessingOutcome.PROCESSED) for _ in range(count)
        )
        report = ProcessingReport(records=records)
        assert report.summary_text() == (
            f"Обработка завершена: обработано {count} {word}."
        )

    def test_failed_and_skipped_are_counted(self) -> None:
        report = ProcessingReport(
            records=(
                _record(ProcessingOutcome.PROCESSED),
                _record(ProcessingOutcome.SKIPPED),
                _record(ProcessingOutcome.FAILED),
            )
        )
        assert (report.processed, report.skipped, report.failed) == (1, 1, 1)
        assert report.is_success is False
        summary = report.summary_text()
        assert "обработано 1 письмо" in summary
        assert "пропущено 1" in summary
        assert "ошибок 1" in summary

    def test_explicit_message_wins(self) -> None:
        report = ProcessingReport(message="Своё сообщение")
        assert report.summary_text() == "Своё сообщение"


class TestServiceStatus:
    def test_never_processed(self) -> None:
        status = ServiceStatus()
        assert status.last_processed_text == "ещё не выполнялась"
        assert status.is_healthy is True

    def test_processed_time_is_formatted(self) -> None:
        status = ServiceStatus(
            state=ServiceState.RUNNING,
            last_processed_at=NOW,
        )
        assert status.last_processed_text == "05.12.2026 10:00:00"

    def test_error_state_is_unhealthy(self) -> None:
        status = ServiceStatus(state=ServiceState.ERROR, error="сбой")
        assert status.is_healthy is False
