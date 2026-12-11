"""Заглушка клиента фонового процесса (этап 4).

На этапах 0–3 интерфейс работает на тестовых данных. Реальный IPC
подключит участник С; здесь зафиксирован минимальный контракт, чтобы
окно не зависело от конкретной реализации транспорта.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ServiceStatus:
    state: str = "stopped"
    last_processed_at: str | None = None
    last_result: str | None = None
    error: str | None = None


class IpcClient(Protocol):
    """Команды, которые окно будет отправлять фоновому процессу."""

    def get_status(self) -> ServiceStatus:
        """Текущий статус сервиса."""

    def start_service(self) -> ServiceStatus:
        """Запустить сервис."""

    def stop_service(self) -> ServiceStatus:
        """Остановить сервис."""

    def process_now(self) -> ServiceStatus:
        """Запустить ручную обработку писем."""


class StubIpcClient:
    """Тестовая реализация без реального фонового процесса."""

    def __init__(self) -> None:
        self._status = ServiceStatus()

    def get_status(self) -> ServiceStatus:
        return self._status

    def start_service(self) -> ServiceStatus:
        self._status = ServiceStatus(state="running")
        return self._status

    def stop_service(self) -> ServiceStatus:
        self._status = ServiceStatus(state="stopped")
        return self._status

    def process_now(self) -> ServiceStatus:
        return self._status
