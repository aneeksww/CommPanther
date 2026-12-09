"""Доменные модели CommPanther."""

from __future__ import annotations

from models.analysis import AnalysisResult, DeadlineConfidence, EmailCategory
from models.calendar import CalendarCreationResult, CalendarEvent
from models.deadline import Deadline
from models.email import EmailMessage
from models.processing import (
    ProcessingOutcome,
    ProcessingRecord,
    ProcessingReport,
    ProcessingStage,
)
from models.service import ServiceState, ServiceStatus

__all__ = [
    "AnalysisResult",
    "CalendarCreationResult",
    "CalendarEvent",
    "Deadline",
    "DeadlineConfidence",
    "EmailCategory",
    "EmailMessage",
    "ProcessingOutcome",
    "ProcessingRecord",
    "ProcessingReport",
    "ProcessingStage",
    "ServiceState",
    "ServiceStatus",
]
