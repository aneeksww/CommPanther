"""Тестовые адаптеры для демонстрации бизнес-логики без внешних сервисов.

Этот модуль — пример того, как подключаются реальные Gmail, LLM и
Google Calendar: они реализуют те же порты, что и классы ниже. Интерфейс
и прикладной слой при этом не меняются.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import timedelta

from commpanther.config import AppSettings
from core.email_processing import EmailProcessingService
from core.ports import Clock, SystemClock
from core.service_controller import ServiceController
from models.analysis import AnalysisResult, DeadlineConfidence, EmailCategory
from models.calendar import CalendarCreationResult, CalendarEvent
from models.deadline import Deadline
from models.email import EmailMessage

DEMO_EMAIL = EmailMessage(
    message_id="demo-1",
    subject="Подготовить отчёт к встрече",
    sender="boss@example.com",
    source_url="https://mail.google.com/mail/u/0/#inbox/demo-1",
)


class DemoEmailGateway:
    """Отдаёт одно тестовое письмо."""

    def __init__(self, email: EmailMessage = DEMO_EMAIL) -> None:
        self._email = email

    def fetch_pending(self, limit: int | None = None) -> Sequence[EmailMessage]:
        return (self._email,)


class DemoEmailAnalyzer:
    """Имитация ИИ: задача с подтверждённым дедлайном."""

    def __init__(self, clock: Clock | None = None) -> None:
        self._clock = clock or SystemClock()

    def analyze(self, email: EmailMessage) -> AnalysisResult:
        return AnalysisResult(
            category=EmailCategory.TASK,
            deadline=Deadline.confirmed_at(
                self._clock.now() + timedelta(days=1)
            ),
            confidence=DeadlineConfidence.HIGH,
            summary=f"Требуется действие по письму: {email.display_subject}",
            requires_action=True,
        )


class DemoCalendarGateway:
    """Имитация Google Calendar: событие всегда создаётся."""

    def ensure_event(
        self,
        event: CalendarEvent,
        existing_event_id: str | None = None,
    ) -> CalendarCreationResult:
        if existing_event_id:
            return CalendarCreationResult(event_id=existing_event_id, created=False)
        return CalendarCreationResult(event_id="demo-event-1", created=True)


def build_demo_processor(
    settings_provider: Callable[[], AppSettings],
) -> EmailProcessingService:
    """Собрать настоящий прикладной сервис на тестовых адаптерах."""

    return EmailProcessingService(
        emails=DemoEmailGateway(),
        analyzer=DemoEmailAnalyzer(),
        calendar=DemoCalendarGateway(),
        settings_provider=settings_provider,
    )


def build_demo_controller(
    settings_provider: Callable[[], AppSettings],
) -> ServiceController:
    """Контроллер сервиса с демонстрационным конвейером."""

    return ServiceController(processor=build_demo_processor(settings_provider))


__all__ = [
    "DEMO_EMAIL",
    "DemoCalendarGateway",
    "DemoEmailAnalyzer",
    "DemoEmailGateway",
    "build_demo_controller",
    "build_demo_processor",
]
