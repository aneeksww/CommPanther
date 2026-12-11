"""Unit-тесты машины состояний сервиса.

Контроллер не зависит от Tkinter: это чистая логика переходов
``STOPPED → RUNNING → PROCESSING → RUNNING/ERROR``.
"""

from __future__ import annotations

from datetime import datetime, timezone

from commpanther.constants import ERR_PROCESSING_FAILED
from commpanther.errors import CommPantherError
from core.service_controller import ServiceController
from models.processing import ProcessingReport
from models.service import ServiceState

NOW = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)


class FixedClock:
    def now(self) -> datetime:
        return NOW


class FakeProcessor:
    def __init__(
        self,
        report: ProcessingReport | None = None,
        error: Exception | None = None,
    ) -> None:
        self.report = report or ProcessingReport(
            message="Обработка завершена.",
            finished_at=NOW,
        )
        self.error = error
        self.calls = 0

    def process_batch(self, limit: int | None = None) -> ProcessingReport:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.report


class TestTransitions:
    def test_initial_state_is_stopped(self) -> None:
        controller = ServiceController()
        status = controller.status()
        assert status.state is ServiceState.STOPPED
        assert status.last_processed_at is None
        assert controller.report is None

    def test_start_moves_to_running(self) -> None:
        controller = ServiceController()
        assert controller.start().state is ServiceState.RUNNING

    def test_start_is_idempotent(self) -> None:
        controller = ServiceController()
        controller.start()
        assert controller.start().state is ServiceState.RUNNING

    def test_stop_without_start_is_noop(self) -> None:
        controller = ServiceController()
        assert controller.stop().state is ServiceState.STOPPED

    def test_begin_requires_running(self) -> None:
        controller = ServiceController()
        assert controller.begin_processing().state is ServiceState.STOPPED

    def test_begin_after_start_moves_to_processing(self) -> None:
        controller = ServiceController()
        controller.start()
        assert controller.begin_processing().state is ServiceState.PROCESSING

    def test_stop_during_processing(self) -> None:
        controller = ServiceController()
        controller.start()
        controller.begin_processing()
        assert controller.stop().state is ServiceState.STOPPED

    def test_start_after_error_is_allowed(self) -> None:
        controller = ServiceController()
        controller.fail("сбой")
        assert controller.status().state is ServiceState.ERROR
        assert controller.start().state is ServiceState.RUNNING


class TestProcessing:
    def test_finish_without_processing_does_nothing(self) -> None:
        processor = FakeProcessor()
        controller = ServiceController(processor)

        status, report = controller.finish_processing()

        assert status.state is ServiceState.STOPPED
        assert report is None
        assert processor.calls == 0

    def test_finish_runs_processor_and_updates_status(self) -> None:
        processor = FakeProcessor()
        controller = ServiceController(processor, clock=FixedClock())
        controller.start()
        controller.begin_processing()

        status, report = controller.finish_processing()

        assert status.state is ServiceState.RUNNING
        assert report is processor.report
        assert controller.report is processor.report
        assert status.last_processed_at == NOW
        assert status.last_result == "Обработка завершена."
        assert processor.calls == 1

    def test_late_callback_after_stop_is_ignored(self) -> None:
        processor = FakeProcessor()
        controller = ServiceController(processor)
        controller.start()
        controller.begin_processing()
        controller.stop()

        status, report = controller.finish_processing()

        assert status.state is ServiceState.STOPPED
        assert report is None
        assert processor.calls == 0

    def test_without_processor_produces_empty_report(self) -> None:
        controller = ServiceController()
        controller.start()
        controller.begin_processing()

        status, report = controller.finish_processing()

        assert status.state is ServiceState.RUNNING
        assert report is not None
        assert report.total == 0
        assert status.last_result == "Писем для обработки не найдено."


class TestErrors:
    def test_domain_error_uses_user_message(self) -> None:
        processor = FakeProcessor(
            error=CommPantherError(
                "internal details",
                user_message="Не удалось получить письма.",
            )
        )
        controller = ServiceController(processor)
        controller.start()
        controller.begin_processing()

        status, report = controller.finish_processing()

        assert status.state is ServiceState.ERROR
        assert status.error == "Не удалось получить письма."
        assert report is None

    def test_unexpected_error_hides_technical_details(self) -> None:
        processor = FakeProcessor(error=RuntimeError("token=SECRET"))
        controller = ServiceController(processor)
        controller.start()
        controller.begin_processing()

        status, _ = controller.finish_processing()

        assert status.state is ServiceState.ERROR
        assert status.error == ERR_PROCESSING_FAILED
        assert "SECRET" not in (status.error or "")
