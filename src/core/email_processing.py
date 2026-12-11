"""Прикладной сервис обработки писем.

Класс ``EmailProcessingService`` — сердце бизнес-логики. Он не знает,
откуда берутся письма и как устроен Google Calendar: источники данных
передаются через порты. Сервис:

1. получает пачку писем;
2. анализирует каждое письмо;
3. решает, нужен ли дедлайн в календаре;
4. создаёт событие через порт Calendar;
5. складывает результат в неизменяемый отчёт.

Ошибка одного письма не прерывает обработку остальных, а технические
подробности не попадают в пользовательские сообщения.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime

from commpanther.config import AppSettings
from commpanther.constants import (
    ERR_ANALYSIS_FAILED,
    ERR_PROCESSING_FAILED,
    INFO_CALENDAR_EVENT_CREATED,
    INFO_DEADLINE_NOT_ACTIONABLE,
)
from commpanther.errors import (
    CalendarAPIError,
    CalendarSkipped,
    CommPantherError,
)
from core.ports import (
    CalendarGateway,
    Clock,
    EmailAnalyzer,
    EmailGateway,
    SystemClock,
)
from models.analysis import AnalysisResult
from models.calendar import CalendarEvent
from models.email import EmailMessage
from models.processing import (
    ProcessingOutcome,
    ProcessingRecord,
    ProcessingReport,
    ProcessingStage,
)

logger = logging.getLogger(__name__)


def _safe_message(exc: Exception, fallback: str) -> str:
    """Безопасный текст ошибки для пользователя.

    Технические подробности (токены, тела ответов, адреса) остаются в
    логе. В интерфейс попадает только заранее заданный ``user_message``.
    """

    if isinstance(exc, CommPantherError):
        return exc.user_message
    return fallback


class EmailProcessingService:
    """Оркестратор обработки писем на основе портов."""

    def __init__(
        self,
        *,
        emails: EmailGateway,
        analyzer: EmailAnalyzer,
        calendar: CalendarGateway,
        settings_provider: Callable[[], AppSettings],
        clock: Clock | None = None,
        logger_: logging.Logger | None = None,
    ) -> None:
        self._emails = emails
        self._analyzer = analyzer
        self._calendar = calendar
        self._settings_provider = settings_provider
        self._clock = clock or SystemClock()
        self._logger = logger_ or logger

    def process_batch(self, limit: int | None = None) -> ProcessingReport:
        """Обработать пачку писем.

        Ошибка получения писем пробрасывается наружу: это сбой всего
        цикла, а не отдельного письма. Ошибки анализа и календаря
        изолируются внутри ``process_one``.
        """

        started_at = self._clock.now()
        emails = tuple(self._emails.fetch_pending(limit=limit))
        records = tuple(self.process_one(email) for email in emails)
        finished_at = self._clock.now()
        return ProcessingReport(
            records=records,
            started_at=started_at,
            finished_at=finished_at,
        )

    def process_one(self, email: EmailMessage) -> ProcessingRecord:
        """Полный цикл обработки одного письма."""

        processed_at = self._clock.now()

        try:
            analysis = self._analyzer.analyze(email)
        except Exception as exc:  # noqa: BLE001 — граница внешнего анализатора
            self._logger.exception(
                "Не удалось проанализировать письмо %s", email.message_id
            )
            return self._failed_record(
                email,
                ERR_ANALYSIS_FAILED,
                exc,
                processed_at,
                stage=ProcessingStage.FAILED,
            )

        if not analysis.has_actionable_deadline:
            return ProcessingRecord(
                email=email,
                outcome=ProcessingOutcome.SKIPPED,
                stage=ProcessingStage.SKIPPED,
                message=INFO_DEADLINE_NOT_ACTIONABLE,
                analysis=analysis,
                processed_at=processed_at,
            )

        try:
            settings = self._settings_provider()
        except Exception as exc:  # noqa: BLE001 — настройки приходят извне
            self._logger.exception("Не удалось получить настройки")
            return self._failed_record(
                email,
                ERR_PROCESSING_FAILED,
                exc,
                processed_at,
                stage=ProcessingStage.FAILED,
                analysis=analysis,
            )

        try:
            event = self._build_event(email, analysis, settings)
        except CalendarSkipped as exc:
            return ProcessingRecord(
                email=email,
                outcome=ProcessingOutcome.SKIPPED,
                stage=ProcessingStage.SKIPPED,
                message=exc.user_message,
                analysis=analysis,
                processed_at=processed_at,
            )
        except CommPantherError as exc:
            self._logger.warning(
                "Событие не собрано для письма %s: %s",
                email.message_id,
                exc,
            )
            return self._failed_record(
                email,
                ERR_PROCESSING_FAILED,
                exc,
                processed_at,
                stage=ProcessingStage.CALENDAR_PLANNED,
                analysis=analysis,
            )

        try:
            calendar_result = self._calendar.ensure_event(event)
        except CalendarSkipped as exc:
            return ProcessingRecord(
                email=email,
                outcome=ProcessingOutcome.SKIPPED,
                stage=ProcessingStage.SKIPPED,
                message=exc.user_message,
                analysis=analysis,
                processed_at=processed_at,
            )
        except CalendarAPIError as exc:
            self._logger.exception(
                "Ошибка Calendar при обработке письма %s", email.message_id
            )
            return self._failed_record(
                email,
                ERR_PROCESSING_FAILED,
                exc,
                processed_at,
                stage=ProcessingStage.CALENDAR_SAVED,
                analysis=analysis,
            )
        except Exception as exc:  # noqa: BLE001 — граница внешнего API
            self._logger.exception(
                "Неожиданная ошибка Calendar при обработке письма %s",
                email.message_id,
            )
            return self._failed_record(
                email,
                ERR_PROCESSING_FAILED,
                exc,
                processed_at,
                stage=ProcessingStage.CALENDAR_SAVED,
                analysis=analysis,
            )

        return ProcessingRecord(
            email=email,
            outcome=ProcessingOutcome.PROCESSED,
            stage=ProcessingStage.CALENDAR_SAVED,
            message=INFO_CALENDAR_EVENT_CREATED,
            analysis=analysis,
            calendar_result=calendar_result,
            processed_at=processed_at,
        )

    def _build_event(
        self,
        email: EmailMessage,
        analysis: AnalysisResult,
        settings: AppSettings,
    ) -> CalendarEvent:
        # Импорт внутри метода оставлен намеренно: интеграционный модуль
        # Calendar — один из адаптеров, и сервис не должен тянуть его при
        # простом импорте прикладного слоя.
        from integrations.calendar_client import build_event

        return build_event(
            email,
            analysis.deadline.value,
            deadline_confirmed=analysis.deadline.confirmed,
            settings=settings,
            category=analysis.category_label,
        )

    def _failed_record(
        self,
        email: EmailMessage,
        fallback: str,
        exc: Exception,
        processed_at: datetime,
        *,
        stage: ProcessingStage,
        analysis: AnalysisResult | None = None,
    ) -> ProcessingRecord:
        return ProcessingRecord(
            email=email,
            outcome=ProcessingOutcome.FAILED,
            stage=stage,
            message=fallback,
            analysis=analysis,
            error=_safe_message(exc, fallback),
            processed_at=processed_at,
        )
