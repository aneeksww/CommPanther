"""Состояние сервиса как доменная модель."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from commpanther.constants import (
    LABEL_NEVER,
    STATUS_ERROR,
    STATUS_PROCESSING,
    STATUS_RUNNING,
    STATUS_STOPPED,
)


class ServiceState(Enum):
    """Состояния фонового сервиса."""

    STOPPED = "stopped"
    RUNNING = "running"
    PROCESSING = "processing"
    ERROR = "error"

    @property
    def label(self) -> str:
        return {
            ServiceState.STOPPED: STATUS_STOPPED,
            ServiceState.RUNNING: STATUS_RUNNING,
            ServiceState.PROCESSING: STATUS_PROCESSING,
            ServiceState.ERROR: STATUS_ERROR,
        }[self]

    @property
    def color(self) -> str:
        """Цвет индикатора. Текст статуса показывается всегда."""

        return {
            ServiceState.STOPPED: "#8a8a8a",
            ServiceState.RUNNING: "#2fa84f",
            ServiceState.PROCESSING: "#e0a100",
            ServiceState.ERROR: "#d9534f",
        }[self]

    @property
    def can_start(self) -> bool:
        return self in (ServiceState.STOPPED, ServiceState.ERROR)

    @property
    def can_stop(self) -> bool:
        return self in (ServiceState.RUNNING, ServiceState.PROCESSING)

    @property
    def can_process_now(self) -> bool:
        return self is ServiceState.RUNNING


@dataclass(frozen=True, slots=True)
class ServiceStatus:
    """Снимок состояния сервиса для отображения и передачи в UI."""

    state: ServiceState = ServiceState.STOPPED
    last_processed_at: datetime | None = None
    last_result: str | None = None
    error: str | None = None

    @property
    def last_processed_text(self) -> str:
        if self.last_processed_at is None:
            return LABEL_NEVER
        return self.last_processed_at.strftime("%d.%m.%Y %H:%M:%S")

    @property
    def is_healthy(self) -> bool:
        return self.state is not ServiceState.ERROR
