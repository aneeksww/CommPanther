"""Результаты обработки писем.

Эти объекты — язык, на котором прикладной слой общается с интерфейсом.
Они неизменяемы и не зависят от CustomTkinter, поэтому их легко
проверять unit-тестами.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from models.analysis import AnalysisResult
from models.calendar import CalendarCreationResult
from models.email import EmailMessage


class ProcessingStage(str, Enum):
    """Этап конвейера, на котором завершилась обработка письма."""

    FETCHED = "fetched"
    ANALYZED = "analyzed"
    CALENDAR_PLANNED = "calendar_planned"
    CALENDAR_SAVED = "calendar_saved"
    SKIPPED = "skipped"
    FAILED = "failed"


class ProcessingOutcome(str, Enum):
    """Итог обработки одного письма."""

    PROCESSED = "processed"
    SKIPPED = "skipped"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class ProcessingRecord:
    """Итог обработки одного письма."""

    email: EmailMessage
    outcome: ProcessingOutcome
    stage: ProcessingStage
    message: str
    analysis: AnalysisResult | None = None
    calendar_result: CalendarCreationResult | None = None
    error: str | None = None
    processed_at: datetime | None = None

    @property
    def is_success(self) -> bool:
        return self.outcome is ProcessingOutcome.PROCESSED

    @property
    def is_failure(self) -> bool:
        return self.outcome is ProcessingOutcome.FAILED


def _plural_ru(number: int, one: str, few: str, many: str) -> str:
    """Выбрать форму слова для русского числа."""

    tail_two = number % 100
    tail_one = number % 10
    if 11 <= tail_two <= 14:
        return many
    if tail_one == 1:
        return one
    if 2 <= tail_one <= 4:
        return few
    return many


@dataclass(frozen=True, slots=True)
class ProcessingReport:
    """Итог обработки пачки писем."""

    records: tuple[ProcessingRecord, ...] = ()
    started_at: datetime | None = None
    finished_at: datetime | None = None
    message: str | None = None

    @property
    def total(self) -> int:
        return len(self.records)

    @property
    def processed(self) -> int:
        return sum(
            1 for record in self.records
            if record.outcome is ProcessingOutcome.PROCESSED
        )

    @property
    def skipped(self) -> int:
        return sum(
            1 for record in self.records
            if record.outcome is ProcessingOutcome.SKIPPED
        )

    @property
    def failed(self) -> int:
        return sum(
            1 for record in self.records
            if record.outcome is ProcessingOutcome.FAILED
        )

    @property
    def is_success(self) -> bool:
        return self.failed == 0

    @property
    def has_work(self) -> bool:
        return self.total > 0

    def summary_text(self) -> str:
        """Понятный пользователю итог обработки."""

        if self.message:
            return self.message
        if not self.has_work:
            return "Писем для обработки не найдено."

        parts: list[str] = []
        if self.processed:
            parts.append(
                f"обработано {self.processed} "
                f"{_plural_ru(self.processed, 'письмо', 'письма', 'писем')}"
            )
        if self.skipped:
            parts.append(f"пропущено {self.skipped}")
        if self.failed:
            parts.append(f"ошибок {self.failed}")
        return "Обработка завершена: " + ", ".join(parts) + "."
