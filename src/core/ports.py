"""Порты прикладного слоя.

Порты — это интерфейсы (``Protocol``), через которые бизнес-логика
обращается к внешнему миру. Благодаря им сервисы не знают, откуда
берутся письма и куда сохраняются события: Gmail, Google Calendar,
тестовая заглушка или база данных подставляются снаружи.

Это принцип инверсии зависимостей: прикладной слой зависит от
абстракций, а адаптеры — от прикладного слоя.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from commpanther.config import AppSettings
from models.analysis import AnalysisResult
from models.calendar import CalendarCreationResult, CalendarEvent
from models.email import EmailMessage
from models.processing import ProcessingReport


class Clock(Protocol):
    """Источник времени; в тестах подменяется фиксированными значениями."""

    def now(self) -> datetime:
        """Текущее время."""


class SystemClock:
    """Системные часы — реализация порта по умолчанию."""

    def now(self) -> datetime:
        return datetime.now()


class EmailGateway(Protocol):
    """Источник писем для обработки."""

    def fetch_pending(self, limit: int | None = None) -> Sequence[EmailMessage]:
        """Вернуть письма, которые ещё не обработаны."""


class EmailAnalyzer(Protocol):
    """Анализатор письма (в финальной версии — LLM)."""

    def analyze(self, email: EmailMessage) -> AnalysisResult:
        """Проанализировать письмо и вернуть категорию и дедлайн."""


class CalendarGateway(Protocol):
    """Порт создания событий Google Calendar."""

    def ensure_event(
        self,
        event: CalendarEvent,
        existing_event_id: str | None = None,
    ) -> CalendarCreationResult:
        """Создать событие, если его ещё нет."""


class SettingsProvider(Protocol):
    """Источник актуальных настроек для бизнес-логики."""

    def __call__(self) -> AppSettings:
        """Вернуть текущие настройки."""


class ProcessingService(Protocol):
    """Прикладной сервис обработки пачки писем."""

    def process_batch(self, limit: int | None = None) -> ProcessingReport:
        """Обработать пачку писем и вернуть отчёт."""
