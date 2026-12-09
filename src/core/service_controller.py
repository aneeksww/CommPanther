"""Контроллер жизненного цикла сервиса.

Класс управляет состояниями ``STOPPED → RUNNING → PROCESSING`` и
разрешает только допустимые переходы. Интерфейс больше не решает,
какая кнопка активна: он получает готовый ``ServiceStatus`` и рисует
его. Это классическое разделение ответственности в MVC/MVP.
"""

from __future__ import annotations

import logging
from datetime import datetime

from commpanther.constants import ERR_PROCESSING_FAILED
from commpanther.errors import CommPantherError
from core.ports import Clock, ProcessingService, SystemClock
from models.processing import ProcessingReport
from models.service import ServiceState, ServiceStatus

logger = logging.getLogger(__name__)


class ServiceController:
    """Машина состояний сервиса обработки писем."""

    def __init__(
        self,
        processor: ProcessingService | None = None,
        *,
        clock: Clock | None = None,
    ) -> None:
        self._processor = processor
        self._clock = clock or SystemClock()
        self._state = ServiceState.STOPPED
        self._last_processed_at: datetime | None = None
        self._last_result: str | None = None
        self._error: str | None = None
        self._last_report: ProcessingReport | None = None

    # ------------------------------------------------------------------
    # Наблюдение
    # ------------------------------------------------------------------
    def status(self) -> ServiceStatus:
        return ServiceStatus(
            state=self._state,
            last_processed_at=self._last_processed_at,
            last_result=self._last_result,
            error=self._error,
        )

    @property
    def report(self) -> ProcessingReport | None:
        return self._last_report

    # ------------------------------------------------------------------
    # Команды
    # ------------------------------------------------------------------
    def start(self) -> ServiceStatus:
        """Запустить сервис. Повторный запуск ничего не меняет."""

        if not self._state.can_start:
            return self.status()
        self._state = ServiceState.RUNNING
        self._error = None
        return self.status()

    def stop(self) -> ServiceStatus:
        """Остановить сервис. Из остановленного состояния — no-op."""

        if not self._state.can_stop:
            return self.status()
        self._state = ServiceState.STOPPED
        self._error = None
        return self.status()

    def begin_processing(self) -> ServiceStatus:
        """Перейти в состояние обработки, если сервис запущен."""

        if not self._state.can_process_now:
            return self.status()
        self._state = ServiceState.PROCESSING
        self._error = None
        return self.status()

    def finish_processing(self) -> tuple[ServiceStatus, ProcessingReport | None]:
        """Завершить обработку и вернуть новый статус и отчёт.

        Если сервис уже остановлен (например, пользователь нажал
        «Остановить» во время обработки), поздний callback ничего не
        меняет и отчёт не создаётся.
        """

        if self._state is not ServiceState.PROCESSING:
            return self.status(), None

        try:
            report = (
                self._processor.process_batch()
                if self._processor is not None
                else ProcessingReport()
            )
        except CommPantherError as exc:
            return self._enter_error(exc.user_message), None
        except Exception:  # noqa: BLE001 — граница прикладного сервиса
            logger.exception("Ошибка обработки писем")
            return self._enter_error(ERR_PROCESSING_FAILED), None

        self._last_report = report
        self._last_processed_at = report.finished_at or self._clock.now()
        self._last_result = report.summary_text()
        self._state = ServiceState.RUNNING
        self._error = None
        return self.status(), report

    def fail(self, message: str) -> ServiceStatus:
        """Перевести сервис в состояние ошибки с понятным текстом."""

        return self._enter_error(message)

    # ------------------------------------------------------------------
    # Внутреннее
    # ------------------------------------------------------------------
    def _enter_error(self, message: str) -> ServiceStatus:
        self._state = ServiceState.ERROR
        self._error = message or ERR_PROCESSING_FAILED
        return self.status()
